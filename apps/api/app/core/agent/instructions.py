from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Agent

logger = logging.getLogger(__name__)


async def load_agent_instructions(
    db: AsyncSession | None, *, user_id: str, agent_id: str,
) -> str:
    if db is None or not user_id or not agent_id:
        return ""

    try:
        row = await db.execute(
            select(Agent.system_prompt).where(
                Agent.id == agent_id, Agent.user_id == user_id
            )
        )
        stored = row.scalar_one_or_none()
        return stored.strip() if isinstance(stored, str) else ""
    except Exception:
        logger.exception("Could not load instructions for agent %s.", agent_id)
        return ""
