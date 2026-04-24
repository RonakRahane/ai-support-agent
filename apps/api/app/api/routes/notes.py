"""Only a person writes notes, never the agent or the improvement loop."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, verify_token
from app.api.dependencies.ownership import owned_agent as _owned_agent
from app.api.routes.memory import _owned_memory
from app.core.billing.limits import note_chars_allowed, plan_for
from app.core.cache import invalidate_agent_knowledge
from app.core.knowledge.notes_index import NotesUnavailable
from app.core.memory.notes import (
    NoteConflict,
    NotesTooLong,
    NotesView,
    move_entry_to_notes,
    read_notes,
    remember_note,
    save_notes,
)
from app.core.security.rate_limit_http import limit_by_user
from app.db.base import get_db
from app.db.models import Agent

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/agents", tags=["notes"])

# Every write embeds the changed sections (a provider call), so writes share the uploads' rate limit.
_WRITE_LIMIT = [Depends(limit_by_user("upload"))]

CONFLICT_DETAIL = "These notes were changed after you opened them."
UNAVAILABLE_DETAIL = "Notes could not be indexed right now, so nothing was saved. Try again in a minute."


class NotesSaveRequest(BaseModel):
    content_md: str = Field(..., description="The whole notes document, in markdown.")
    version: int = Field(..., ge=0, description="The version the edit started from; 0 before the first save.")


class RememberRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1000)


@router.get("/{agent_id}/notes")
async def get_notes(
    agent_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    await _owned_agent(db, agent_id, user.id)
    view = await read_notes(db, agent_id=agent_id, user_id=user.id)
    return _payload(view, viewer=user.id, max_chars=note_chars_allowed(await plan_for(db, user.id)))


@router.put("/{agent_id}/notes", dependencies=_WRITE_LIMIT)
async def put_notes(
    agent_id: str,
    req: NotesSaveRequest,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    agent = await _owned_agent(db, agent_id, user.id)
    return await _written(db, agent, user, lambda plan: save_notes(
        db, agent=agent, content_md=req.content_md, base_version=req.version, edited_by=user.id, plan=plan,
    ))


@router.post("/{agent_id}/notes/remember", dependencies=_WRITE_LIMIT)
async def post_remember(
    agent_id: str,
    req: RememberRequest,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    agent = await _owned_agent(db, agent_id, user.id)
    if not req.text.strip():
        raise HTTPException(status_code=422, detail="Write what the agent should remember.")
    return await _written(db, agent, user, lambda plan: remember_note(
        db, agent=agent, note=req.text, edited_by=user.id, plan=plan,
    ))


@router.post("/{agent_id}/memories/{memory_id}/move-to-notes", dependencies=_WRITE_LIMIT)
async def post_move_to_notes(
    agent_id: str,
    memory_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    agent = await _owned_agent(db, agent_id, user.id)
    entry = await _owned_memory(db, agent_id, memory_id, user)
    moved = {"id": str(entry.id), "title": entry.title}
    payload = await _written(db, agent, user, lambda plan: move_entry_to_notes(
        db, agent=agent, entry=entry, moved_by=user.id, plan=plan,
    ))
    return {**payload, "moved": moved}


async def _written(
    db: AsyncSession,
    agent: Agent,
    user: User,
    write: Callable[..., Awaitable[NotesView]],
) -> dict:
    plan = await plan_for(db, user.id)
    # Refusals raise before any row is written; get_db's rollback then releases the notes lock.
    try:
        view = await write(plan)
    except NoteConflict as exc:
        raise HTTPException(status_code=409, detail=CONFLICT_DETAIL) from exc
    except NotesTooLong as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except NotesUnavailable as exc:
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from exc

    await db.commit()
    # Clear after the commit: clearing earlier lets a concurrent search re-cache the old chunks.
    await invalidate_agent_knowledge(agent.id)
    return _payload(view, viewer=user.id, max_chars=note_chars_allowed(plan))


def _payload(view: NotesView, *, viewer: str, max_chars: int | None) -> dict:
    note = view.note
    content = note.content_md if note is not None else ""
    return {
        "content_md": content,
        "version": note.version if note is not None else 0,
        "updated_by": note.updated_by if note is not None else None,
        "updated_by_you": note is not None and note.updated_by == viewer,
        "updated_by_email": view.editor_email,
        "updated_at": note.updated_at.isoformat() if note is not None and note.updated_at else None,
        "chars": len(content),
        "max_chars": max_chars,
        "sections": view.sections,
        "indexed": view.indexed,
    }
