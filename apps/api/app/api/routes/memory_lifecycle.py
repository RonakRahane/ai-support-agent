from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, verify_token

# The store filters by agent_id alone, so this ownership check is the only tenant check.
from app.api.dependencies.ownership import owned_agent as _owned_agent
from app.api.routes.memory import _owned_memory, _serialize
from app.core.billing.limits import require_room_for_memory
from app.core.memory.manual_entries import delete_entry
from app.core.memory.store import activate, archive, edit_details
from app.db.base import get_db

router = APIRouter(prefix="/api/v1/agents", tags=["memory"])


class MemoryEditRequest(BaseModel):
    details_md: str = Field(..., description="The full replacement markdown for this entry.")
    reason: str = Field(default="", max_length=500)


class MemoryArchiveRequest(BaseModel):
    reason: str = Field(default="", max_length=500)


@router.post("/{agent_id}/memories/{memory_id}/activate")
async def activate_memory(
    agent_id: str,
    memory_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    await _owned_agent(db, agent_id, user.id)
    await _owned_memory(db, agent_id, memory_id, user)
    await require_room_for_memory(db, user.id, agent_id)

    entry = await activate(db, memory_id, agent_id=agent_id, activated_by=user.id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Memory entry not found")

    await db.commit()
    return _serialize(entry)


@router.patch("/{agent_id}/memories/{memory_id}")
async def edit_memory(
    agent_id: str,
    memory_id: str,
    req: MemoryEditRequest,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    await _owned_agent(db, agent_id, user.id)
    await _owned_memory(db, agent_id, memory_id, user)

    entry = await edit_details(
        db,
        memory_id,
        agent_id=agent_id,
        details_md=req.details_md,
        changed_by=user.id,
        reason=req.reason,
    )
    if entry is None:
        raise HTTPException(status_code=404, detail="Memory entry not found")

    await db.commit()
    return {**_serialize(entry), "details_md": entry.details_md}


@router.post("/{agent_id}/memories/{memory_id}/archive")
async def archive_memory(
    agent_id: str,
    memory_id: str,
    req: MemoryArchiveRequest,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    await _owned_agent(db, agent_id, user.id)
    await _owned_memory(db, agent_id, memory_id, user)

    entry = await archive(
        db, memory_id, agent_id=agent_id, archived_by=user.id, reason=req.reason,
    )
    if entry is None:
        raise HTTPException(status_code=404, detail="Memory entry not found")

    await db.commit()
    return _serialize(entry)


@router.delete("/{agent_id}/memories/{memory_id}", status_code=200)
async def delete_memory(
    agent_id: str,
    memory_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    await _owned_agent(db, agent_id, user.id)
    entry = await _owned_memory(db, agent_id, memory_id, user)

    if entry.status == "active":
        raise HTTPException(
            status_code=409,
            detail=(
                "This entry is active and is shaping the agent's answers right now. "
                "Archive it first — then it can be deleted."
            ),
        )

    try:
        removed = await delete_entry(db, memory_id, agent_id=agent_id, deleted_by=user.id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if removed is None:
        raise HTTPException(status_code=404, detail="Memory entry not found")

    await db.commit()
    return {
        "deleted": True,
        "id": str(memory_id),
        "title": removed.title,
        "section": removed.section,
        "versions_destroyed": True,
    }
