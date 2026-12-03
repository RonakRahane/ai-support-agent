"""Every query is built on _scoped(); state changes go through transitions.apply_transition."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from sqlalchemy import and_, bindparam, func, literal_column, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.inbox import transitions
from app.core.inbox.transitions import IllegalTransition  # noqa: F401 - re-exported for routes
from app.core.time import utc_now
from app.db.models import AgentRun, AnswerFeedback, Escalation, Message, SupportThreadEvent
from app.db.tables.common import SENTIMENT_LABELS
from app.core.inbox.ticket_summary import _iso, _message_sentiment, _summarise

from app.core.inbox.reply import record_feedback, send_human_reply, send_human_reply_to_conversation  # noqa: E402, F401

ALL_STATUSES = ("pending", "assigned", "resolved", "closed")

OPEN_STATES = transitions.OPEN_STATES
THREAD_STATES = transitions.THREAD_STATES


PRIORITY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}
PRIORITY_RANK_UNKNOWN = 4

# Literal CASE, not sqlalchemy.case: bound params stop the planner using the expression index.
# Migrations copy this string exactly; a mismatch silently sorts the whole open queue.
QUEUE_RANK_SQL = (
    "(CASE escalations.priority "
    + " ".join(f"WHEN '{name}' THEN {rank}" for name, rank in PRIORITY_RANK.items())
    + f" ELSE {PRIORITY_RANK_UNKNOWN} END)"
)

TRANSCRIPT_LIMIT = 40


UNASSIGNED = "unassigned"

UNSCORED = "unscored"


def _sentiment_filter(sentiment: str):
    if sentiment == UNSCORED:
        return and_(
            Escalation.sentiment_override.is_(None),
            Escalation.sentiment_current.is_(None),
        )
    if sentiment not in SENTIMENT_LABELS:
        raise ValueError(
            f"Unknown sentiment {sentiment!r}. Expected one of "
            f"{', '.join(sorted(SENTIMENT_LABELS))} or {UNSCORED!r}."
        )
    return func.coalesce(Escalation.sentiment_override, Escalation.sentiment_current) == sentiment


def _states(states) -> Any:
    """Rendered into the SQL, not bound, so partial open-queue indexes match; only checked states reach it."""
    return bindparam(None, list(states), expanding=True, literal_execute=True)


def _scoped(user_id: str, agent_id: str | None):
    """One home for the tenant filters so no query can omit them; user_id is never optional."""
    if not user_id:
        raise ValueError("Inbox reads require a tenant. Refusing an unscoped query.")

    clauses = [Escalation.user_id == user_id]
    if agent_id:
        clauses.append(Escalation.agent_id == agent_id)
    return clauses


async def list_escalations(
    db: AsyncSession,
    user_id: str,
    *,
    agent_id: str | None = None,
    status: str | None = None,
    state: str | None = None,
    queue: str | None = None,
    priority: str | None = None,
    sentiment: str | None = None,
    assignee: str | None = None,
    min_age_hours: float | None = None,
    max_age_hours: float | None = None,
    limit: int = 25,
    offset: int = 0,
    order: str = "priority",
) -> list[dict[str, Any]]:
    query = select(Escalation, Escalation.agent_id).where(*_scoped(user_id, agent_id))

    if state:
        if state not in THREAD_STATES:
            raise ValueError(
                f"Unknown state {state!r}. Expected one of {', '.join(THREAD_STATES)}."
            )
        query = query.where(Escalation.state.in_(_states([state])))
    elif status == "open":
        query = query.where(Escalation.state.in_(_states(OPEN_STATES)))
    elif status in (None, "all"):
        pass
    elif status not in ALL_STATUSES:
        raise ValueError(
            f"Unknown status {status!r}. Expected 'all', 'open', or one of "
            f"{', '.join(ALL_STATUSES)}."
        )
    else:
        query = query.where(Escalation.status == status)

    if queue:
        query = query.where(Escalation.queue == queue)

    if priority:
        if priority not in PRIORITY_RANK:
            raise ValueError(
                f"Unknown priority {priority!r}. Expected one of "
                f"{', '.join(sorted(PRIORITY_RANK))}."
            )
        query = query.where(Escalation.priority == priority)

    if assignee:
        if assignee == UNASSIGNED:
            query = query.where(Escalation.assigned_to.is_(None))
        else:
            query = query.where(Escalation.assigned_to == assignee)

    if sentiment:
        query = query.where(_sentiment_filter(sentiment))

    now = utc_now()
    if min_age_hours is not None:
        if min_age_hours < 0:
            raise ValueError("An age filter cannot be negative.")
        query = query.where(Escalation.created_at <= now - timedelta(hours=min_age_hours))
    if max_age_hours is not None:
        if max_age_hours < 0:
            raise ValueError("An age filter cannot be negative.")
        query = query.where(Escalation.created_at >= now - timedelta(hours=max_age_hours))

    if order == "newest":
        query = query.order_by(Escalation.created_at.desc())
    else:
        query = query.order_by(literal_column(QUEUE_RANK_SQL).asc(), Escalation.created_at.asc())

    rows = (await db.execute(query.limit(limit).offset(offset))).all()
    return [_summarise(escalation, agent) for escalation, agent in rows]


async def count_by_status(
    db: AsyncSession, user_id: str, *, agent_id: str | None = None,
) -> dict[str, int]:
    rows = (
        await db.execute(
            select(Escalation.status, Escalation.state, func.count(Escalation.id))
            .where(*_scoped(user_id, agent_id))
            .group_by(Escalation.status, Escalation.state)
        )
    ).all()

    counts = {status: 0 for status in ALL_STATUSES}
    by_state = {state: 0 for state in THREAD_STATES}
    for status, state, count in rows:
        counts[status or "pending"] = counts.get(status or "pending", 0) + count
        if state:
            by_state[state] = by_state.get(state, 0) + count
    counts["open"] = counts["pending"] + counts["assigned"]
    counts["by_state"] = by_state
    return counts


async def get_escalation(
    db: AsyncSession, ticket_id: str, user_id: str, *, agent_id: str | None = None,
) -> dict[str, Any] | None:
    """Returns None for a missing ticket and for another merchant's alike; callers must give the same 404."""
    row = (
        await db.execute(
            select(Escalation, Escalation.agent_id)
            .where(Escalation.ticket_id == ticket_id, *_scoped(user_id, agent_id))
        )
    ).first()
    if row is None:
        return None

    escalation, agent = row
    # Newest first, then reversed: the limit keeps the tail of the chat, where the escalation happened.
    messages = list(
        reversed(
            (
                await db.execute(
                    select(Message)
                    .where(Message.conversation_id == escalation.conversation_id)
                    .order_by(Message.created_at.desc())
                    .limit(TRANSCRIPT_LIMIT)
                )
            ).scalars().all()
        )
    )

    events = (
        await db.execute(
            select(SupportThreadEvent)
            .where(SupportThreadEvent.escalation_id == escalation.id)
            .order_by(SupportThreadEvent.created_at.asc())
        )
    ).scalars().all()

    detail = _summarise(escalation, agent)
    detail["context"] = escalation.context or {}
    detail["resolution_notes"] = escalation.resolution_notes
    detail["transcript"] = [
        {
            "role": m.role,
            "author_id": m.author_id,
            "content": m.content,
            "created_at": m.created_at.isoformat() if m.created_at else None,
            "delivered_at": _iso(getattr(m, "delivered_at", None)),
            "sentiment": _message_sentiment(m),
        }
        for m in messages
    ]
    ratings = (
        await db.execute(
            select(
                AnswerFeedback.rating,
                AnswerFeedback.comment,
                AnswerFeedback.source,
                AnswerFeedback.created_at,
                AgentRun.trace_id,
            )
            .join(AgentRun, AgentRun.id == AnswerFeedback.agent_run_id)
            .where(
                AgentRun.conversation_id == escalation.conversation_id,
                AnswerFeedback.user_id == user_id,
            )
            .order_by(AnswerFeedback.created_at.asc())
        )
    ).all()
    detail["feedback"] = [
        {
            "rating": r.rating,
            "comment": r.comment or "",
            "source": r.source,
            "created_at": _iso(r.created_at),
            "trace_id": r.trace_id,
        }
        for r in ratings
    ]

    detail["history"] = [
        {
            "from_state": event.from_state,
            "to_state": event.to_state,
            "actor": event.actor,
            "actor_kind": event.actor_kind,
            "reason": event.reason,
            "from_assignee": event.from_assignee,
            "to_assignee": event.to_assignee,
            "created_at": event.created_at.isoformat() if event.created_at else None,
        }
        for event in events
    ]
    return detail


async def _load_for_write(
    db: AsyncSession, ticket_id: str, user_id: str, agent_id: str | None,
) -> tuple[Escalation, str | None] | None:
    row = (
        await db.execute(
            select(Escalation, Escalation.agent_id)
            .where(Escalation.ticket_id == ticket_id, *_scoped(user_id, agent_id))
            # Lock the ticket row only, so concurrent read-decide-write calls cannot interleave; the chat stays free.
            .with_for_update(of=Escalation)
        )
    ).first()
    if row is None:
        return None
    return row[0], row[1]
