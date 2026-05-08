"""Deleting a trace keeps its run's credit ledger line."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.account.purge import _scope


async def delete_trace(db: AsyncSession, *, user_id: str, trace_id: str) -> bool:
    """False when the caller owns none of it. Steps have no tenant column, so they are scoped through their chat."""
    clause, params = _scope(user_id, None)
    removed = (
        await db.execute(
            text(
                f"WITH run AS (DELETE FROM agent_runs WHERE trace_id = :trace_id AND {clause} RETURNING 1),"
                " steps AS (DELETE FROM decision_traces d USING conversations c"
                "           WHERE d.trace_id = :trace_id AND c.id = d.conversation_id AND c.user_id = :user_id"
                "           RETURNING 1),"
                f" tools AS (DELETE FROM tool_calls WHERE trace_id = :trace_id AND {clause} RETURNING 1)"
                " SELECT (SELECT count(*) FROM run) + (SELECT count(*) FROM steps) + (SELECT count(*) FROM tools)"
            ),
            {**params, "trace_id": trace_id},
        )
    ).scalar()
    await db.commit()
    return bool(removed)


async def delete_ticket(
    db: AsyncSession, *, user_id: str, ticket_id: str, agent_id: str | None = None,
) -> bool:
    """A chat left with no ticket moves to resolved; the statement still sees the deleted ticket, hence ticket_id <>."""
    clause, params = _scope(user_id, agent_id)
    deleted = (
        await db.execute(
            text(
                f"WITH gone AS (DELETE FROM escalations WHERE ticket_id = :ticket_id AND {clause}"
                "               RETURNING conversation_id),"
                " reset AS (UPDATE conversations c SET status = 'resolved' FROM gone"
                "            WHERE c.id = gone.conversation_id AND c.user_id = :user_id AND c.status = 'escalated'"
                "              AND NOT EXISTS (SELECT 1 FROM escalations e"
                "                               WHERE e.conversation_id = gone.conversation_id"
                "                                 AND e.user_id = :user_id AND e.ticket_id <> :ticket_id)"
                "            RETURNING c.id)"
                " SELECT (SELECT count(*) FROM gone) AS deleted, (SELECT count(*) FROM reset) AS reset"
            ),
            {**params, "ticket_id": ticket_id},
        )
    ).one()
    await db.commit()
    return bool(deleted.deleted)
