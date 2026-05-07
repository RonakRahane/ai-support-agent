"""Run columns only, never customer text; this cross-tenant SQL is used only by an admin route."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

_RECENT_RUNS = text(
    """
    SELECT
        r.trace_id,
        r.created_at,
        r.agent_id,
        a.name            AS agent_name,
        r.source,
        r.outcome,
        r.status,
        r.wall_time_ms,
        r.tool_call_count,
        r.prompt_tokens,
        r.completion_tokens,
        r.total_cost_usd,
        r.confidence_score,
        r.verification_passed,
        r.model
    FROM agent_runs r
    LEFT JOIN agents a ON a.id = r.agent_id
    WHERE (CAST(:outcome AS text) IS NULL OR r.outcome = :outcome)
    ORDER BY r.created_at DESC
    LIMIT :limit
    """
)


async def recent_runs(db: AsyncSession, *, limit: int = 50, outcome: str | None = None) -> list[dict]:
    rows = (
        await db.execute(_RECENT_RUNS, {"limit": limit, "outcome": outcome or None})
    ).mappings().all()
    out: list[dict] = []
    for row in rows:
        record = dict(row)
        created = record.get("created_at")
        record["created_at"] = created.isoformat() if hasattr(created, "isoformat") else created
        out.append(record)
    return out
