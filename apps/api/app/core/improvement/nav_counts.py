from __future__ import annotations

from datetime import timedelta

from sqlalchemy import and_, func, or_, select
from sqlalchemy.dialects.postgresql import aggregate_order_by
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.improvement import suggestions as queue
from app.core.inbox import transitions
from app.core.time import utc_now
from app.db.models import Agent, AgentMemory, Escalation, ImprovementSuggestion, KnowledgeGap

# The newest unclaimed tickets the dashboard alerts on, by id; older ones are already in the count.
LATEST_TICKETS = 20
CRITICAL = "critical"


def _unclaimed(user_id: str, agent_id: str) -> tuple:
    """The inbox's Unclaimed queue for one agent: handed to a person and not picked up yet."""
    return (
        Escalation.user_id == user_id,
        Escalation.agent_id == agent_id,
        Escalation.state == transitions.ESCALATED,
    )


def _tickets(user_id: str, agent_id: str) -> dict:
    """Unclaimed tickets as columns of the one statement: how many, how many critical, the newest ids."""
    newest = (
        select(Escalation.ticket_id, Escalation.priority, Escalation.created_at)
        .where(*_unclaimed(user_id, agent_id))
        .order_by(Escalation.created_at.desc())
        .limit(LATEST_TICKETS)
        .cte("newest_unclaimed")
    )
    return {
        "open_tickets": select(func.count(Escalation.id)).where(*_unclaimed(user_id, agent_id)).scalar_subquery(),
        "critical_tickets": (
            select(func.count(Escalation.id))
            .where(*_unclaimed(user_id, agent_id), Escalation.priority == CRITICAL)
            .scalar_subquery()
        ),
        "latest": select(
            func.array_agg(aggregate_order_by(newest.c.ticket_id, newest.c.created_at.desc()))
        ).scalar_subquery(),
        "latest_critical": (
            select(func.array_agg(newest.c.ticket_id)).where(newest.c.priority == CRITICAL).scalar_subquery()
        ),
    }


async def ready_count(db: AsyncSession, *, user_id: str, agent_id: str) -> int | None:
    counts = await nav_counts(db, user_id=user_id, agent_id=agent_id)
    return None if counts is None else counts["ready"]


async def nav_counts(db: AsyncSession, *, user_id: str, agent_id: str) -> dict | None:
    from sqlalchemy import DateTime, cast

    from app.core.improvement.replay import stale_after_s

    owned = select(Agent.id).where(Agent.id == agent_id, Agent.user_id == user_id).exists()
    ready = (
        select(func.count(ImprovementSuggestion.id))
        .select_from(ImprovementSuggestion)
        .outerjoin(
            AgentMemory,
            and_(AgentMemory.id == ImprovementSuggestion.memory_id,
                 AgentMemory.user_id == ImprovementSuggestion.user_id),
        )
        .where(
            ImprovementSuggestion.user_id == user_id,
            ImprovementSuggestion.agent_id == agent_id,
            ImprovementSuggestion.status == "ready",
            or_(
                ImprovementSuggestion.kind != queue.KIND_RULE,
                AgentMemory.status.notin_(("active", "archived")),
            ),
        )
        .scalar_subquery()
    )
    # As learn._prefer: a question waits unless its answer is being checked or live; a stalled check doesn't count.
    cutoff = utc_now() - timedelta(seconds=stale_after_s())
    answer = ImprovementSuggestion
    match = and_(
        answer.user_id == KnowledgeGap.user_id,
        answer.agent_id == KnowledgeGap.agent_id,
        answer.kind == queue.KIND_ANSWER,
        or_(answer.gap_id == KnowledgeGap.id, answer.cluster_key == KnowledgeGap.cluster_key),
    )
    open_row = answer.status.in_(queue.OPEN_STATUSES)
    checking = or_(
        and_(answer.status == "testing", answer.updated_at > cutoff),
        and_(
            answer.status != "testing",
            answer.evidence["auto"]["state"].astext == "checking",
            cast(answer.evidence["auto"]["at"].astext, DateTime(timezone=True)) > cutoff,
        ),
    )
    answered = or_(
        select(answer.id).where(match, open_row, checking).exists(),
        and_(
            select(answer.id).where(match, answer.status == "applied").exists(),
            ~select(answer.id).where(match, open_row).exists(),
        ),
    )
    waiting = (
        select(func.count(KnowledgeGap.id))
        .where(
            KnowledgeGap.user_id == user_id,
            KnowledgeGap.agent_id == agent_id,
            KnowledgeGap.status == "open",
            ~answered,
        )
        .scalar_subquery()
    )
    tickets = _tickets(user_id, agent_id)
    row = (
        await db.execute(
            select(
                owned.label("owned"), ready.label("ready"), waiting.label("waiting"),
                *(column.label(name) for name, column in tickets.items()),
            )
        )
    ).one()
    if not row.owned:
        return None
    critical = set(row.latest_critical or ())
    return {
        "ready": int(row.ready or 0),
        "waiting": int(row.waiting or 0),
        "open_tickets": int(row.open_tickets or 0),
        "critical_tickets": int(row.critical_tickets or 0),
        "latest_tickets": [{"ticket_id": ticket, "critical": ticket in critical} for ticket in row.latest or ()],
    }
