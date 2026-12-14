import re
import uuid
import logging

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from pydantic import BaseModel, Field, field_validator

from app.core.inbox import transitions
from app.core.inbox.email_alert_limits import (
    HANDOFF_RATE_LIMITED_MESSAGE,
    current_alert_client,
)
from app.core.security import rate_limit
from app.db.base import after_commit
from app.db.models import Escalation, Conversation
from app.tools.base import BaseTool, ToolContext, ToolResult
from app.workers.jobs import enqueue_escalation_alert

logger = logging.getLogger(__name__)


def _generate_ticket_id() -> str:
    short = uuid.uuid4().hex[:6].upper()
    return f"ESC-{short}"


_PRIORITY_RANK = {"low": 0, "medium": 1, "high": 2, "critical": 3}
_URGENT_CODES = frozenset({"guardrail_self_harm"})
_HIGH_CODES = frozenset({"legal_matter"})

# Never left waiting, whatever the agent's confidence: money disputes, security problems, legal threats, outages.
_HIGH_RISK = re.compile(
    r"\b(?:chargebacks?|disputes?|fraud\w*|unauthori[sz]ed|stolen|hack(?:ed|er|ing)?|compromis\w*|breach\w*|"
    r"leak(?:ed|s)?|lawyers?|attorneys?|solicitors?|legal\s+action|lawsuits?|court|outages?|downtime|"
    r"(?:is|are|went|been)\s+down|production|data\s+loss|lost\s+(?:our|all|my)\s+data|security\s+incident|"
    r"(?:double|twice)[\s-]charged|charged\s+twice|duplicate\s+charges?|got\s+hold\s+of|"
    r"(?:did\s*n[o']?t|never)\s+(?:start|make|authori[sz]e|place)|suspicious\s+(?:activity|logins?|charges?)|"
    r"someone\s+(?:else\s+)?(?:has|got|gained)\s+(?:access|into))\b",
    re.IGNORECASE,
)

# Requests that lose their point once the order ships: cancelling it, refunding it, or changing where it goes.
_TIME_SENSITIVE = re.compile(
    r"\b(?:cancel(?:l?ed|l?ing|lations?|s)?|refunds?|refunded|refunding|money\s+back"
    r"|(?:change|update|correct|fix|edit)\s+(?:the\s+|my\s+|our\s+)?(?:shipping\s+|delivery\s+)?address"
    r"|wrong\s+(?:shipping\s+|delivery\s+)?address)\b",
    re.IGNORECASE,
)


def _calculate_priority(
    *,
    sentiment: str = "neutral",
    category: str = "general",
    reason_code: str | None = None,
    text: str = "",
) -> str:
    """Urgency, never the agent's confidence: a confident hand-off of a chargeback is still urgent."""
    if reason_code in _URGENT_CODES:
        return "critical"
    if reason_code in _HIGH_CODES or _HIGH_RISK.search(text or "") or sentiment in ("frustrated", "angry"):
        return "high"
    if (
        category in ("billing", "account") or sentiment == "negative" or reason_code == "customer_requested"
        or _TIME_SENSITIVE.search(text or "")
    ):
        return "medium"
    return "low"


def _at_least(priority: str, floor: str | None) -> str:
    return floor if _PRIORITY_RANK.get(floor or "", -1) > _PRIORITY_RANK.get(priority, 0) else priority


class HandoffRateLimited(Exception):
    """Raised when a visitor IP exceeds the per-agent handoff ticket cap."""

    def __init__(self, decision: rate_limit.Decision) -> None:
        super().__init__(HANDOFF_RATE_LIMITED_MESSAGE)
        self.decision = decision


class EscalationHandler:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(
        self,
        conversation_id: str,
        query: str,
        reason: str,
        confidence_score: float,
        classification: dict | None = None,
        docs_searched: list[str] | None = None,
        reason_code: str | None = None,
        priority_floor: str | None = None,
        notify: bool = True,
        extra_context: dict | None = None,
    ) -> dict:
        classification = classification or {}
        priority = _at_least(
            _calculate_priority(
                sentiment=classification.get("sentiment", "neutral"),
                category=classification.get("category", "general"),
                reason_code=reason_code,
                text=f"{query}\n{reason}",
            ),
            priority_floor,
        )

        # One open ticket per conversation: a later hand-off joins it instead of showing a second reference.
        # Scoped by the conversation's own agent, like every ticket query.
        existing = (
            await self.db.execute(
                select(Escalation).where(
                    Escalation.conversation_id == conversation_id,
                    Escalation.agent_id
                    == select(Conversation.agent_id).where(Conversation.id == conversation_id).scalar_subquery(),
                    Escalation.status.in_(("pending", "assigned")),
                ).order_by(Escalation.created_at.desc()).limit(1)
            )
        ).scalars().first()
        if existing is not None:
            if _PRIORITY_RANK.get(priority, 0) > _PRIORITY_RANK.get(existing.priority or "low", 0):
                existing.priority = priority
            if reason_code in _URGENT_CODES:
                existing.reason_code = str(reason_code)[:40]
            if reason and reason not in (existing.reason or ""):
                existing.reason = f"{existing.reason or ''}\nLater: {reason}".strip()[:2000]
            if extra_context:
                merged_ctx = dict(existing.context or {})
                merged_ctx.update(extra_context)
                existing.context = merged_ctx
            await self.db.flush()
            return {
                "ticket_id": existing.ticket_id,
                "priority": existing.priority,
                "reason": existing.reason,
                "status": existing.status,
                "already_open": True,
            }

        client_ctx = current_alert_client()
        if client_ctx is not None:
            decision = await rate_limit.enforce(
                "handoff",
                identities={
                    "ip_hour": f"{client_ctx.agent_id}:{client_ctx.raw_ip}",
                    "ip_day": f"{client_ctx.agent_id}:{client_ctx.raw_ip}",
                },
            )
            if not decision.allowed:
                raise HandoffRateLimited(decision)

        ticket_id = _generate_ticket_id()

        context = {
            **(extra_context or {}),
            "query": query,
            "classification": classification,
            "docs_searched": docs_searched or [],
            "confidence_score": confidence_score,
        }

        escalation = Escalation(
            conversation_id=conversation_id,
            # Tenant comes from the conversation inside this INSERT, never from the caller.
            # Keep the conversation UPDATE after this row: trg_conversations_thread_consistency requires it.
            user_id=select(Conversation.user_id)
            .where(Conversation.id == conversation_id)
            .scalar_subquery(),
            agent_id=select(Conversation.agent_id)
            .where(Conversation.id == conversation_id)
            .scalar_subquery(),
            ticket_id=ticket_id,
            status="pending",
            priority=priority,
            reason=reason,
            reason_code=(reason_code or None) and str(reason_code)[:40],
            context=context,
        )
        self.db.add(escalation)

        transitions.record_creation(
            self.db,
            escalation,
            actor="agent",
            actor_kind="system",
            reason=f"Escalated by the agent: {reason}"[:2000],
        )

        await self.db.execute(
            update(Conversation)
            .where(Conversation.id == conversation_id)
            .values(status="escalated")
        )

        await self.db.flush()

        if notify and isinstance(getattr(self.db, "info", None), dict):
            ip_hash = client_ctx.ip_hash if client_ctx is not None else None
            after_commit(
                self.db,
                lambda tid=ticket_id, iph=ip_hash: enqueue_escalation_alert(
                    tid, client_ip_hash=iph
                ),
            )

        return {
            "ticket_id": ticket_id,
            "priority": priority,
            "reason": reason,
            "status": "pending",
        }


class EscalateInput(BaseModel):
    """Input for the escalate_to_human tool."""
    reason: str = Field(
        ...,
        min_length=10,
        description=(
            "Why you are escalating, in one to three sentences: what did you try, "
            "what information is missing, and what the customer needs."
        ),
    )
    confidence_score: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Your confidence that the customer's issue requires a human.",
    )
    customer_query: str = Field(
        default="",
        description="The original customer query that triggered escalation.",
    )
    customer_message: str = Field(
        default="",
        description=(
            "One or two plain sentences for the customer: why you are handing "
            "this to a person and what happens next. No tool names, no system "
            "details. Leave empty to use a standard message."
        ),
    )

    # Trim rather than reject: a refusal costs a model round trip, and nothing reads the length.
    @field_validator("reason")
    @classmethod
    def _trim_reason(cls, value: str) -> str:
        return value.strip()[:MAX_REASON_CHARS]

    @field_validator("customer_query")
    @classmethod
    def _trim_query(cls, value: str) -> str:
        return value.strip()[:MAX_QUERY_CHARS]

    @field_validator("customer_message")
    @classmethod
    def _trim_customer_message(cls, value: str) -> str:
        return value.strip()[:600]


MAX_REASON_CHARS = 500
MAX_QUERY_CHARS = 2000


class EscalateToHumanTool(BaseTool):
    @property
    def name(self) -> str:
        return "escalate_to_human"

    @property
    def description(self) -> str:
        return (
            "Escalate the conversation to a human support agent. Use when you "
            "cannot answer confidently, sources conflict, the customer requests "
            "a human, or the issue requires actions you cannot perform. Fill "
            "customer_message with one or two plain sentences telling the "
            "customer why and what happens next."
        )

    @property
    def input_schema(self) -> type[BaseModel]:
        return EscalateInput

    @property
    def timeout_seconds(self) -> int:
        # Longer than the DB statement timeout, so a slow write fails in the database and the savepoint undoes it.
        from app.config import get_settings

        return int(get_settings().DB_STATEMENT_TIMEOUT_MS / 1000) + 5

    @property
    def requires_db(self) -> bool:
        return True

    @property
    def is_terminal(self) -> bool:
        return True

    async def execute(
        self,
        tool_input: BaseModel,
        context: ToolContext,
    ) -> ToolResult:
        inp: EscalateInput = tool_input

        handler = EscalationHandler(db=context.db)

        try:
            # A failed write undoes only this ticket, so the turn's hand-off still has a working session.
            async with context.db.begin_nested():
                ticket = await handler.create(
                    conversation_id=context.conversation_id,
                    query=inp.customer_query or "Escalated by agent",
                    reason=inp.reason,
                    confidence_score=inp.confidence_score,
                )

            logger.info(
                "escalate_to_human: ticket=%s, priority=%s",
                ticket["ticket_id"], ticket["priority"],
            )

            return ToolResult(
                success=True,
                data={
                    "response_type": "escalate",
                    "ticket_id": ticket["ticket_id"],
                    "priority": ticket["priority"],
                    "reason": inp.reason,
                    # handoff.finalise_handoff composes the customer-facing sentence from this and the ticket.
                    "customer_message": inp.customer_message,
                    "message": (
                        "I want to make sure you get the right help. "
                        "I've created a support ticket and a team member "
                        "will follow up with you shortly."
                    ),
                },
                is_terminal=True,
            )

        except HandoffRateLimited:
            logger.info(
                "escalate_to_human: rate limited for conversation=%s",
                context.conversation_id,
            )
            return ToolResult(
                success=False,
                error=HANDOFF_RATE_LIMITED_MESSAGE,
                data={
                    "response_type": "escalate",
                    "rate_limited": True,
                    "reason": "Handoff rate limit reached for this visitor IP.",
                    "message": HANDOFF_RATE_LIMITED_MESSAGE,
                },
                is_terminal=True,
            )

        except Exception:
            logger.exception("Failed to create escalation ticket")
            return ToolResult(
                success=False,
                error="Failed to create escalation ticket, but a human will follow up.",
                data={
                    "response_type": "escalate",
                    "reason": inp.reason,
                    "message": (
                        "I'm connecting you with our support team. "
                        "Someone will be in touch shortly."
                    ),
                },
                is_terminal=True,
            )
