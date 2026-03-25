"""A deleted gap comes back only if its question fails again after the delete."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.time import utc_now
from app.db.models import GapSuppression


async def delete_gap(db: AsyncSession, *, user_id: str, gap_id: str) -> bool:
    """Deletes the gap and remembers it in one statement; deleted_at uses the app clock that also stamps runs."""
    try:
        wanted = uuid.UUID(str(gap_id))
    except ValueError:
        return False

    recorded = (
        await db.execute(
            text(
                "WITH gone AS ("
                "  DELETE FROM knowledge_gaps WHERE id = :gap_id AND user_id = :user_id"
                "  RETURNING user_id, agent_id, cluster_key"
                ") "
                "INSERT INTO gap_suppressions (user_id, agent_id, cluster_key, deleted_at) "
                "SELECT user_id, agent_id, cluster_key, :deleted_at FROM gone "
                "ON CONFLICT (agent_id, cluster_key) DO UPDATE SET deleted_at = EXCLUDED.deleted_at "
                "RETURNING agent_id"
            ),
            {"gap_id": wanted, "user_id": user_id, "deleted_at": utc_now()},
        )
    ).first()
    return recorded is not None


async def deleted_clusters(db: AsyncSession, *, user_id: str, agent_id: str) -> dict[str, datetime]:
    rows = (
        await db.execute(
            select(GapSuppression.cluster_key, GapSuppression.deleted_at).where(
                GapSuppression.user_id == user_id, GapSuppression.agent_id == agent_id,
            )
        )
    ).all()
    return {row.cluster_key: row.deleted_at for row in rows}
