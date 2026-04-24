"""Only activating an entry puts it into the prompt."""

from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, verify_token
# The store filters by agent_id alone, so this ownership check is the only tenant check.
from app.api.dependencies.ownership import owned_agent as _owned_agent
from app.core.memory.store import MAX_MEMORY_TOKENS, SECTIONS, list_for_agent
from app.core.memory.manual_entries import DuplicateMemory, create_manual
from app.core.memory.bundle import MAX_IMPORT_CHARS, export_bundle, parse_bundle
from app.core.memory.bundle_import import import_bundle
from app.core.memory.provenance import provenance_of
from app.db.base import get_db
from app.db.models import AgentMemory, AgentMemoryVersion, Conversation

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/agents", tags=["memory"])

_STATUSES = ("proposed", "active", "archived")


class MemoryCreateRequest(BaseModel):
    section: str = Field(..., description=f"One of {SECTIONS}.")
    title: str = Field(..., min_length=1, max_length=200)
    summary: str = Field(..., min_length=1, max_length=2000)
    details_md: str = Field(default="", max_length=20000)


class MemoryImportRequest(BaseModel):
    bundle_md: str = Field(..., min_length=1, max_length=MAX_IMPORT_CHARS)


async def _owned_memory(
    db: AsyncSession, agent_id: str, memory_id: str, user: User,
) -> AgentMemory:
    """Loads one entry or 404s; user_id stays in the filter so tenant isolation holds if agents are shared."""
    try:
        uuid.UUID(str(memory_id))
    except ValueError:
        raise HTTPException(status_code=404, detail="Memory entry not found")

    entry = (
        await db.execute(
            select(AgentMemory).where(
                AgentMemory.id == memory_id,
                AgentMemory.agent_id == agent_id,
                AgentMemory.user_id == user.id,
            )
        )
    ).scalar_one_or_none()

    if entry is None:
        raise HTTPException(status_code=404, detail="Memory entry not found")
    return entry


@router.get("/{agent_id}/memories")
async def list_memories(
    agent_id: str,
    status: str | None = Query(default=None),
    section: str | None = Query(default=None),
    limit: int = Query(default=500, ge=1, le=500),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    await _owned_agent(db, agent_id, user.id)

    if status is not None and status not in _STATUSES:
        raise HTTPException(status_code=400, detail=f"status must be one of {_STATUSES}")
    if section is not None and section not in SECTIONS:
        raise HTTPException(status_code=400, detail=f"section must be one of {SECTIONS}")

    entries = await list_for_agent(db, agent_id)
    used_tokens = sum(e.token_estimate or 0 for e in entries if e.status == "active")

    if status is not None:
        entries = [e for e in entries if e.status == status]
    if section is not None:
        entries = [e for e in entries if e.section == section]

    return {
        "memories": [_serialize(entry) for entry in entries[:limit]],
        "budget": {
            "used_tokens": used_tokens,
            "max_tokens": MAX_MEMORY_TOKENS,
        },
    }


@router.post("/{agent_id}/memories", status_code=201)
async def create_memory(
    agent_id: str,
    req: MemoryCreateRequest,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    await _owned_agent(db, agent_id, user.id)

    if req.section not in SECTIONS:
        raise HTTPException(status_code=400, detail=f"section must be one of {SECTIONS}")

    try:
        entry = await create_manual(
            db,
            user_id=user.id,
            agent_id=agent_id,
            section=req.section,
            title=req.title,
            summary=req.summary,
            details_md=req.details_md,
            author=user.id,
        )
    except DuplicateMemory as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    await db.commit()
    logger.info(
        "Memory %s created manually for agent %s by %s (proposed).",
        entry.id, agent_id, user.id,
    )
    return {**_serialize(entry), "details_md": entry.details_md}


# Declared before /{memory_id}: FastAPI matches in order, so /export would otherwise be read as an id.


@router.get("/{agent_id}/memories/export")
async def export_memories(
    agent_id: str,
    status: str | None = Query(default=None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    await _owned_agent(db, agent_id, user.id)

    if status is not None and status not in _STATUSES:
        raise HTTPException(status_code=400, detail=f"status must be one of {_STATUSES}")

    entries = await list_for_agent(db, agent_id, status=status)
    bundle = export_bundle(entries, agent_id=agent_id)

    return PlainTextResponse(
        content=bundle,
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="agent-{agent_id}-memory.md"',
        },
    )


@router.post("/{agent_id}/memories/import")
async def import_memories(
    agent_id: str,
    req: MemoryImportRequest,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    """Imports as proposals only; a claimed source thread counts only if this user and agent own it."""
    await _owned_agent(db, agent_id, user.id)

    try:
        parsed = parse_bundle(req.bundle_md)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not parsed:
        raise HTTPException(
            status_code=400,
            detail=(
                "No memory entries found. A bundle is the markdown produced by the "
                "export route: each entry begins with `---` front matter carrying at "
                "least `section` and `title`."
            ),
        )

    claimed = {
        (item.source_thread_id or "").strip()
        for item in parsed
        if item.source_thread_id and not item.error
    }
    known: set[str] = set()
    if claimed:
        candidates = []
        for value in claimed:
            try:
                candidates.append(str(uuid.UUID(value)))
            except ValueError:
                continue
        if candidates:
            rows = (
                await db.execute(
                    select(Conversation.id).where(
                        Conversation.id.in_(candidates),
                        Conversation.user_id == user.id,
                        Conversation.agent_id == agent_id,
                    )
                )
            ).scalars().all()
            known = {str(row) for row in rows}

    try:
        report = await import_bundle(
            db,
            user_id=user.id,
            agent_id=agent_id,
            imported_by=user.id,
            parsed=parsed,
            known_thread_ids=known,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await db.commit()
    return report


@router.get("/{agent_id}/memories/{memory_id}")
async def get_memory(
    agent_id: str,
    memory_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    await _owned_agent(db, agent_id, user.id)
    entry = await _owned_memory(db, agent_id, memory_id, user)

    versions = (
        await db.execute(
            select(AgentMemoryVersion)
            .where(AgentMemoryVersion.memory_id == entry.id)
            .order_by(AgentMemoryVersion.version.desc())
        )
    ).scalars().all()

    return {
        **_serialize(entry),
        "details_md": entry.details_md,
        "versions": [
            {
                "version": v.version,
                "details_md": v.details_md,
                "changed_by": v.changed_by,
                "change_reason": v.change_reason,
                "created_at": v.created_at.isoformat() if v.created_at else None,
            }
            for v in versions
        ],
    }


def _serialize(entry: AgentMemory) -> dict:
    return {
        "id": str(entry.id),
        "agent_id": entry.agent_id,
        "section": entry.section,
        "title": entry.title,
        "summary": entry.summary,
        "status": entry.status,
        "confidence": entry.confidence,
        "source_thread_id": entry.source_thread_id,
        "source_run_id": entry.source_run_id,
        "provenance": provenance_of(entry),
        "token_estimate": entry.token_estimate,
        "included_count": entry.used_count,
        "last_included_at": entry.last_used_at.isoformat() if entry.last_used_at else None,
        "used_count": entry.used_count,
        "last_used_at": entry.last_used_at.isoformat() if entry.last_used_at else None,
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
        "updated_at": entry.updated_at.isoformat() if entry.updated_at else None,
        "activated_at": entry.activated_at.isoformat() if entry.activated_at else None,
        "activated_by": entry.activated_by,
    }
