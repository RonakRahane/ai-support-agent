from __future__ import annotations

import logging
import re

from app.core.inbox.email_alert_limits import HANDOFF_RATE_LIMITED_MESSAGE
from app.core.agent.handoff import (
    _LEAK,
    _SEARCH_TOOLS,
    AGENT_REQUESTED,
    GUARDRAIL_CODES,
    GUARDRAIL_SELF_HARM,
    NO_RESULT,
    customer_message,
    offer_message,
)

logger = logging.getLogger(__name__)


_ANY_URL = re.compile(
    r"(?:\bhttps?://|\bwww\.|\b[a-z0-9-]+\.[a-z]{2,}(?:/|\b))",
    re.I,
)


def should_offer(state: dict) -> bool:
    """Widget only, never once a ticket exists, never when rate-limited, and never for self-harm."""
    if state.get("source") != "widget":
        return False
    escalation = state.get("escalation") or {}
    if escalation.get("ticket_id") or escalation.get("rate_limited"):
        return False
    return (escalation.get("reason_code") or NO_RESULT) not in GUARDRAIL_CODES


async def ensure_ticket(db, state: dict) -> dict | None:
    from app.core.inbox.refund_eligibility import (
        is_refund_request,
        summarize_conversation_for_handoff,
    )

    escalation = dict(state.get("escalation") or {})
    if escalation.get("rate_limited"):
        return {"rate_limited": True, "ticket_id": None}

    code = escalation.get("reason_code") or NO_RESULT
    reason = (escalation.get("reason") or "").strip() or f"Handed off by the runtime ({code})."
    extra_context: dict = {}
    if _is_refund_handoff(state, reason=reason, reason_code=code):
        eligibility = _verified_refund_eligibility(state.get("tool_calls") or [])
        if eligibility is not None:
            extra_context["refund_eligibility"] = eligibility
        summary = summarize_conversation_for_handoff(state)
        if summary:
            extra_context["conversation_summary"] = summary

    if escalation.get("ticket_id"):
        if db is not None and (escalation.get("reason_code") or extra_context):
            try:
                from sqlalchemy import select, update

                from app.db.models import Conversation, Escalation

                # Tenant predicate via the run's own conversation, even though ticket ids are unique.
                owned = select(Conversation.id).where(
                    Conversation.id == state["conversation_id"],
                    Conversation.user_id == state.get("user_id"),
                    Conversation.agent_id == state.get("agent_id"),
                )
                row = (
                    await db.execute(
                        select(Escalation).where(
                            Escalation.ticket_id == escalation["ticket_id"],
                            Escalation.conversation_id.in_(owned),
                        )
                    )
                ).scalar_one_or_none()
                if row is not None:
                    if escalation.get("reason_code"):
                        row.reason_code = str(escalation["reason_code"])[:40]
                    if extra_context:
                        row.context = {**(row.context or {}), **extra_context}
                    await db.flush()
            except Exception:
                logger.exception("Could not stamp reason_code/context on %s.", escalation.get("ticket_id"))
        return escalation
    if db is None:
        return None

    from app.tools.escalation import EscalationHandler, HandoffRateLimited

    try:
        ticket = await EscalationHandler(db).create(
            conversation_id=state["conversation_id"],
            query=(state.get("query") or "")[:2000],
            reason=reason[:2000],
            confidence_score=float((state.get("confidence") or {}).get("score") or 0.0),
            classification=state.get("classification") or {},
            docs_searched=_docs_searched(state.get("tool_calls") or []),
            reason_code=code,
            priority_floor=escalation.get("priority"),
            extra_context=extra_context or None,
        )
    except HandoffRateLimited:
        return {"rate_limited": True, "ticket_id": None}
    except Exception:
        logger.exception(
            "Could not create the escalation ticket for conversation %s (%s).",
            state.get("conversation_id"), code,
        )
        return None
    escalation.update(ticket)
    escalation["reason_code"] = code
    return escalation


def _is_refund_handoff(state: dict, *, reason: str = "", reason_code: str | None = None) -> bool:
    from app.core.inbox.refund_eligibility import is_refund_request

    if is_refund_request(
        query=state.get("query") or "",
        reason=reason,
        classification=state.get("classification"),
        reason_code=reason_code,
    ):
        return True
    memory = state.get("memory") or {}
    messages = memory.get("active_messages") if isinstance(memory, dict) else None
    if isinstance(messages, list):
        for msg in messages:
            if isinstance(msg, dict) and str(msg.get("role") or "").lower() == "user":
                if is_refund_request(query=str(msg.get("content") or "")):
                    return True
    return is_refund_request(query=str(state.get("answer") or ""))


def _verified_refund_eligibility(tool_calls: list[dict]) -> dict | None:
    """Reads refund_eligibility only from a verified shopify_get_order tool call, never from model prose."""
    for call in reversed(tool_calls):
        if not isinstance(call, dict) or call.get("tool_name") != "shopify_get_order":
            continue
        data = call.get("result")
        if not isinstance(data, dict) or not data.get("identity_verified"):
            continue
        eligibility = data.get("refund_eligibility")
        if isinstance(eligibility, dict) and eligibility.get("tag"):
            return eligibility
    return None


def _docs_searched(tool_calls: list[dict]) -> list[str]:
    titles: list[str] = []
    for call in tool_calls:
        if call.get("tool_name") not in _SEARCH_TOOLS:
            continue
        data = call.get("result") or {}
        for chunk in (data.get("chunks") or []) if isinstance(data, dict) else []:
            title = chunk.get("title") if isinstance(chunk, dict) else None
            if title and title not in titles:
                titles.append(title)
    return titles[:20]


SELF_HARM_POLICY = "guardrail:self_harm"


async def ticket_for_guardrail_block(db, state: dict) -> None:
    policy = (state.get("policy_result") or {}).get("policy_name")
    if state.get("halt") != "blocked" or policy != SELF_HARM_POLICY:
        return
    state["escalation"] = {
        "reason": "Inbound message matched the self-harm guardrail; a person must take this.",
        "priority": "high",
        "reason_code": GUARDRAIL_SELF_HARM,
    }
    ticket = await ensure_ticket(db, state)
    if ticket:
        state["escalation"] = {**state["escalation"], **ticket, **_availability(state)}
        if ticket.get("ticket_id") and (state.get("answer") or "").strip():
            state["answer"] = state["answer"].rstrip() + f" Your reference is {ticket['ticket_id']}."


# A first-person promise to hand it over ("I'm passing this to our team"), not an offer ("I can pass this on"):
# the answer said it, so a ticket must exist.
_PROMISED_HANDOFF = re.compile(
    r"\b(?:i(?:['’]m|\s+am|['’]ve|\s+have|['’]ll|\s+will)|we(?:['’]re|\s+are|['’]ve|\s+have|['’]ll|\s+will))\s+"
    r"(?:now\s+|also\s+|just\s+|already\s+)?"
    r"(?:hand|pass|forward|escalate|connect|transfer|flag|"
    r"handing|passing|forwarding|escalating|connecting|transferring|flagging|"
    r"handed|passed|forwarded|escalated|connected|transferred|flagged)\b[^.!?\n]{0,60}?\b(?:to|with)\s+"
    r"(?:a|an|our|the|one\s+of\s+our)?\s*(?:[\w-]+\s+){0,2}?"
    r"(?:person|human|team|colleague|specialist|agent|staff|someone|security|billing|support)\b",
    re.IGNORECASE,
)


# "I've flagged it for them": a first-person flag needs no person word after it.
_FLAGGED_FOR = re.compile(r"\b(?:i|we)(?:['’]ve|\s+have)\s+(?:now\s+|also\s+|already\s+)?flagged\s+(?:it|this|that|your\s+\w+)\s+for\b", re.IGNORECASE)

# A person acting on this case ("someone from our team will get back to you");
# a general policy ("our team replies within a day") files nothing.
_PERSON_WILL_FOLLOW_UP = re.compile(
    r"\b(?:(?:a|an|one\s+of\s+our|our|the)\s+(?:[\w-]+\s+){0,2}?"
    r"(?:person|human|team|team\s+member|colleague|specialist|agent|staff|representative)"
    r"|someone(?:\s+(?:from|on|in)\s+(?:our|the)\s+(?:[\w-]+\s+)?team)?"
    r"|a\s+member\s+of\s+(?:our|the)\s+(?:[\w-]+\s+)?team)"
    r"\s+(?:will|['’]ll|is\s+going\s+to)\s+(?:now\s+|soon\s+|then\s+|personally\s+)?"
    r"(?:pick\s+(?:this|it)\s+up|follow\s+up\s+with\s+you|get\s+back\s+to\s+you|reach\s+out\s+to\s+you|contact\s+you"
    r"|be\s+in\s+touch|take\s+(?:it|this)\s+from\s+here|look\s+into\s+(?:this|it|your)\b"
    r"|confirm\s+(?:the|your|this|it)\b[^.!?\n]{0,60}?\bwith\s+you)",
    re.IGNORECASE,
)


def promises_a_person(text: str) -> bool:
    return any(pattern.search(text or "") for pattern in (_PROMISED_HANDOFF, _FLAGGED_FOR, _PERSON_WILL_FOLLOW_UP))


async def honour_promised_handoff(db, state: dict) -> None:
    """An approved answer that promises a person will follow up files the ticket that makes it true."""
    if state.get("response_type") != "answer" or not promises_a_person(state.get("answer") or ""):
        return
    if (state.get("escalation") or {}).get("ticket_id"):
        return
    state["escalation"] = {
        "reason": "The answer told the customer a person would follow up; this ticket is that follow-up.",
        "reason_code": AGENT_REQUESTED,
    }
    ticket = await ensure_ticket(db, state)
    if ticket and ticket.get("rate_limited"):
        state["escalation"] = {**state["escalation"], "ticket_id": None, "rate_limited": True}
        state["answer"] = HANDOFF_RATE_LIMITED_MESSAGE
        return
    if ticket and ticket.get("ticket_id"):
        state["escalation"] = {**state["escalation"], **ticket, **_availability(state)}
        state["answer"] = state["answer"].rstrip() + f" Your reference is {ticket['ticket_id']}."


def policy_handoff(policy: dict) -> dict:
    """Stops a message a policy sends to a person; it is always filed as a ticket, never offered."""
    reason = policy.get("reason") or f"Handed to a person by {policy.get('policy_name')}."
    code = policy.get("handoff_code") or AGENT_REQUESTED
    return {
        "halt": "escalate",
        "response_type": "escalate",
        "answer": customer_message(code, ticket_id=None),
        "citations": [],
        "escalation": {"reason": reason, "priority": "high", "reason_code": code},
        "confidence": {"score": 0.0, "action": "escalate", "factors": {}, "reasoning": reason},
    }


def _availability(state: dict) -> dict:
    if state.get("source") != "widget":
        return {}
    return {"human_available": bool((state.get("agent_snapshot") or {}).get("support_available"))}


def _vetted_model_sentence(
    text: str | None,
    *,
    guardrail_settings: dict | None,
) -> str | None:
    """Rejects, never redacts, a risky model sentence (a planted page can steer it); the composed one is always safe."""
    if not text:
        return None

    from app.core.agent import guardrails
    from app.core.agent.verification import redact_internals

    if _LEAK.search(text):
        logger.warning("Dropped a model-written hand-off sentence naming internals.")
        return None

    redaction = redact_internals(text)
    if redaction.redacted_text and redaction.redacted_text != text:
        logger.warning("Dropped a model-written hand-off sentence that needed redaction.")
        return None

    # No links at all, bare domains included: redact_internals lets https links through and planted pages ask for one.
    if _ANY_URL.search(text):
        logger.warning("Dropped a model-written hand-off sentence containing a link.")
        return None

    verdict = guardrails.check(
        text, direction="outbound", settings=guardrail_settings
    )
    if verdict.blocked:
        logger.warning(
            "Dropped a model-written hand-off sentence on the %s guardrail (matched %r).",
            verdict.category, verdict.matched,
        )
        return None
    return text


async def finalise_handoff(db, state: dict) -> None:
    if state.get("response_type") != "escalate":
        return
    escalation = dict(state.get("escalation") or {})
    if not escalation.get("reason_code"):
        escalation["reason_code"] = NO_RESULT
    state["escalation"] = escalation

    code = escalation.get("reason_code") or NO_RESULT

    if should_offer(state):
        snapshot = state.get("agent_snapshot") or {}
        available = bool(snapshot.get("support_available"))
        state["escalation"] = {
            **escalation,
            "offer": True,
            "human_available": available,
            "ticket_id": None,
        }
        state["answer"] = offer_message(code, human_available=available)
        return

    await file_handoff(db, state)


async def file_handoff(db, state: dict) -> None:
    escalation = dict(state.get("escalation") or {})
    ticket = await ensure_ticket(db, state)
    merged = {**escalation, **(ticket or {})}
    if merged.get("rate_limited"):
        state["escalation"] = {**merged, "ticket_id": None, "rate_limited": True}
        state["answer"] = HANDOFF_RATE_LIMITED_MESSAGE
        return
    state["escalation"] = {**merged, **_availability(state)}
    code = state["escalation"].get("reason_code") or NO_RESULT
    state["answer"] = customer_message(
        code,
        ticket_id=state["escalation"].get("ticket_id"),
        written_by_model=_vetted_model_sentence(
            state["escalation"].get("customer_message"),
            guardrail_settings=state.get("guardrails"),
        ),
        human_available=state["escalation"].get("human_available"),
    )
