"""Foreign and unknown agents get the same 404, never a 403."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Agent

AGENT_NOT_FOUND = "Agent not found"


async def owned_agent(db: AsyncSession, agent_id: str, user_id: str, *, lock: bool = False) -> Agent:
    """lock=True takes FOR UPDATE so concurrent saves of agent.config queue and cannot erase each other."""
    query = select(Agent).where(Agent.id == agent_id, Agent.user_id == user_id)
    if lock:
        query = query.with_for_update()
    agent = (await db.execute(query)).scalar_one_or_none()
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=AGENT_NOT_FOUND)
    return agent


async def owned_agent_id(db: AsyncSession, agent_id: str | None, user_id: str) -> str | None:
    if agent_id is None:
        return None
    owned = (
        await db.execute(select(Agent.id).where(Agent.id == agent_id, Agent.user_id == user_id))
    ).scalar_one_or_none()
    if owned is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=AGENT_NOT_FOUND)
    return agent_id
