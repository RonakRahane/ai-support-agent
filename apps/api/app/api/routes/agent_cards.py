"""Counts cover customer traffic only; a rate with nothing to average is None, not 0."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.agent.guardrails import normalise as normalise_guardrails
from app.core.agent.tuning import effective_tuning
from app.core.analytics.scope import percent
from app.db.models import Agent, AgentRun, Conversation, Message


class AgentResponse(BaseModel):
    id: str
    user_id: str
    name: str
    description: Optional[str] = None
    system_prompt: Optional[str] = None
    model: str
    avatar: Optional[str] = None
    is_active: bool
    config: Optional[dict[str, Any]] = None
    temperature: float = 0.0
    escalation_threshold: float = 0.0
    guardrails: dict[str, Any] = Field(default_factory=dict)
    support_available: bool = False
    support_available_at: Optional[datetime] = None
    escalation_alerts_enabled: bool = True
    escalation_email: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    conversation_count: int = 0
    message_count: int = 0
    total_tokens_used: int = 0
    runs: int = 0
    answer_rate: Optional[float] = None
    avg_confidence: Optional[float] = None
    avg_latency_ms: Optional[int] = None
    stored_conversations: int = 0
    stored_messages: int = 0


def _agent_response(agent: Agent, stats: dict | None = None) -> AgentResponse:
    stats = stats or {}
    tuning = _tuning(agent)
    return AgentResponse(
        id=agent.id,
        user_id=agent.user_id,
        name=agent.name,
        description=agent.description,
        system_prompt=agent.system_prompt,
        model=agent.model,
        avatar=agent.avatar,
        is_active=agent.is_active,
        config=agent.config or {},
        temperature=tuning.temperature,
        escalation_threshold=tuning.escalation_threshold,
        guardrails=normalise_guardrails(agent.guardrails),
        support_available=bool(getattr(agent, "support_available", False)),
        support_available_at=getattr(agent, "support_available_at", None),
        escalation_alerts_enabled=bool(getattr(agent, "escalation_alerts_enabled", True)),
        escalation_email=getattr(agent, "escalation_email", None),
        created_at=agent.created_at,
        updated_at=agent.updated_at,
        conversation_count=stats.get("conversation_count", 0),
        message_count=stats.get("message_count", 0),
        total_tokens_used=stats.get("total_tokens_used", 0),
        runs=stats.get("runs", 0),
        answer_rate=stats.get("answer_rate"),
        avg_confidence=stats.get("avg_confidence"),
        avg_latency_ms=stats.get("avg_latency_ms"),
        stored_conversations=stats.get("stored_conversations", 0),
        stored_messages=stats.get("stored_messages", 0),
    )


def _tuning(agent: Agent):
    return effective_tuning(agent.temperature, agent.escalation_threshold)


async def _agents_with_stats(
    db: AsyncSession, user_id: str, *, agent_id: str | None = None
) -> list[tuple[Agent, dict]]:
    from sqlalchemy import case

    owned = select(Agent.id).where(Agent.user_id == user_id)
    if agent_id is not None:
        owned = owned.where(Agent.id == agent_id)
    mine = owned.scalar_subquery()

    customer_run = or_(AgentRun.source.is_(None), AgentRun.source != "dashboard")
    customer_conversation = or_(
        Conversation.source.is_(None), Conversation.source != "dashboard"
    )

    runs = (
        select(
            AgentRun.agent_id.label("agent_id"),
            func.count().label("runs"),
            func.count(func.distinct(AgentRun.conversation_id)).label("conv_count"),
            func.count(case((AgentRun.outcome == "answered", 1))).label("answered"),
            # Answered runs only: every hand-off stores a confidence of 0.0.
            func.avg(case((AgentRun.outcome == "answered", AgentRun.confidence_score))).label("avg_conf"),
            func.avg(AgentRun.wall_time_ms).label("avg_latency"),
            func.sum(
                func.coalesce(AgentRun.prompt_tokens, 0)
                + func.coalesce(AgentRun.completion_tokens, 0)
            ).label("tokens"),
        )
        .where(AgentRun.agent_id.in_(mine), customer_run)
        .group_by(AgentRun.agent_id)
        .cte("run_rollup")
    )

    messages = (
        select(
            Conversation.agent_id.label("agent_id"),
            func.count(Message.id).label("msg_count"),
        )
        .join(Message, Message.conversation_id == Conversation.id)
        .where(Conversation.agent_id.in_(mine), customer_conversation, Message.role == "user")
        .group_by(Conversation.agent_id)
        .cte("message_rollup")
    )

    stored = (
        select(
            Conversation.agent_id.label("agent_id"),
            func.count(func.distinct(Conversation.id)).label("stored_conversations"),
            func.count(Message.id).label("stored_messages"),
        )
        .outerjoin(Message, Message.conversation_id == Conversation.id)
        .where(Conversation.agent_id.in_(mine))
        .group_by(Conversation.agent_id)
        .cte("stored_rollup")
    )

    rows = (
        await db.execute(
            select(
                Agent,
                runs.c.runs,
                runs.c.conv_count,
                runs.c.answered,
                runs.c.avg_conf,
                runs.c.avg_latency,
                runs.c.tokens,
                messages.c.msg_count,
                stored.c.stored_conversations,
                stored.c.stored_messages,
            )
            .outerjoin(runs, runs.c.agent_id == Agent.id)
            .outerjoin(messages, messages.c.agent_id == Agent.id)
            .outerjoin(stored, stored.c.agent_id == Agent.id)
            .where(
                Agent.user_id == user_id,
                *([Agent.id == agent_id] if agent_id is not None else []),
            )
            .order_by(Agent.created_at.asc())
        )
    ).all()

    out: list[tuple[Agent, dict]] = []
    for row in rows:
        agent = row[0]
        total_runs = int(row.runs or 0)
        answered = int(row.answered or 0)
        out.append((agent, {
            "conversation_count": int(row.conv_count or 0),
            "message_count": int(row.msg_count or 0),
            "total_tokens_used": int(row.tokens or 0),
            "answer_rate": percent(answered, total_runs),
            "avg_confidence": round(float(row.avg_conf), 3) if row.avg_conf is not None else None,
            "avg_latency_ms": int(row.avg_latency) if row.avg_latency is not None else None,
            "runs": total_runs,
            "stored_conversations": int(row.stored_conversations or 0),
            "stored_messages": int(row.stored_messages or 0),
        }))
    return out
