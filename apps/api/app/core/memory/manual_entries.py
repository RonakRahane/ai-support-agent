from __future__ import annotations

import logging

from sqlalchemy import delete as sql_delete
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.memory.provenance import manual_provenance
from app.core.memory.similarity import DUPLICATE_SIMILARITY, similarity
from app.core.memory.store import _forget_guidance, list_for_agent, propose
from app.db.models import AgentMemory, AgentMemoryVersion

logger = logging.getLogger(__name__)


class DuplicateMemory(ValueError):
    def __init__(self, message: str, *, existing: AgentMemory) -> None:
        super().__init__(message)
        self.existing = existing


async def find_near_duplicate(
    db: AsyncSession,
    *,
    agent_id: str,
    section: str,
    title: str,
    summary: str,
    exclude_id: str | None = None,
) -> AgentMemory | None:
    claim = f"{title} {summary}"
    for entry in await list_for_agent(db, agent_id):
        if entry.status == "archived" or entry.section != section:
            continue
        if exclude_id and str(entry.id) == str(exclude_id):
            continue
        if similarity(claim, f"{entry.title} {entry.summary}") >= DUPLICATE_SIMILARITY:
            return entry
    return None


async def create_manual(
    db: AsyncSession,
    *,
    user_id: str,
    agent_id: str,
    section: str,
    title: str,
    summary: str,
    details_md: str,
    author: str,
    confidence: float = 1.0,
) -> AgentMemory:
    """Always created proposed: activate is the single door to the prompt, so a human always approves."""
    twin = await find_near_duplicate(
        db, agent_id=agent_id, section=section, title=title, summary=summary,
    )
    if twin is not None:
        raise DuplicateMemory(
            f"This agent already has an entry saying the same thing: "
            f"{twin.title!r} ({twin.status}). Edit that one instead, or reword "
            f"this so the difference is clear.",
            existing=twin,
        )

    await _forget_guidance(db, agent_id)
    return await propose(
        db,
        user_id=user_id,
        agent_id=agent_id,
        section=section,
        title=title,
        summary=summary,
        details_md=details_md,
        source_thread_id=manual_provenance(author),
        source_run_id=manual_provenance(author),
        confidence=confidence,
    )


async def delete_entry(
    db: AsyncSession, memory_id: str, *, agent_id: str, deleted_by: str,
) -> AgentMemory | None:
    """Deletes versions too (a purge must leave no copy); refuses while active, so archive first."""
    entry = (
        await db.execute(
            select(AgentMemory).where(
                AgentMemory.id == memory_id, AgentMemory.agent_id == agent_id
            )
        )
    ).scalar_one_or_none()
    if entry is None:
        return None
    if entry.status == "active":
        raise ValueError(
            "An active memory entry cannot be deleted; archive it first so the "
            "change in the agent's behaviour is recorded separately from the erasure."
        )

    logger.warning(
        "Memory %s (agent %s, section %s, title %r, status %s, provenance %s) "
        "deleted with its version history by %s.",
        memory_id, agent_id, entry.section, entry.title, entry.status,
        entry.source_thread_id, deleted_by,
    )

    await db.execute(
        sql_delete(AgentMemoryVersion).where(AgentMemoryVersion.memory_id == entry.id)
    )
    await db.delete(entry)
    await db.flush()
    await _forget_guidance(db, agent_id)
    return entry
