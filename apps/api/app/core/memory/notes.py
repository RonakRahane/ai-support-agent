"""Saves run one at a time per agent and keep the replaced text as a version."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import and_, delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.billing.limits import require_room_for_notes
from app.core.billing.plans import PlanDefinition
from app.core.knowledge.notes_index import NOTE_SOURCE_TYPE, index_notes
from app.core.memory.notes_text import append_quick_note, append_section, entry_section, split_sections
from app.core.memory.store import archive
from app.core.time import utc_now
from app.db.models import Agent, AgentMemory, AgentNote, AgentNoteVersion, KnowledgeSource, User

logger = logging.getLogger(__name__)

# A ceiling whatever the plan says (the platform's own plan is unlimited): the notes are embedded on every save.
NOTES_MAX_CHARS = 200_000

VERSIONS_KEPT = 50


class NoteConflict(Exception):
    """The notes were saved by someone else after the editor loaded them."""

    def __init__(self, version: int) -> None:
        super().__init__(f"The notes are at version {version}.")
        self.version = version


class NotesTooLong(ValueError):
    pass


@dataclass(frozen=True)
class NotesView:
    note: AgentNote | None
    sections: int
    indexed: bool
    editor_email: str | None = None


async def read_notes(db: AsyncSession, *, agent_id: str, user_id: str) -> NotesView:
    """One statement: the note, who last saved it, and whether its index is in place."""
    row = (
        await db.execute(
            select(AgentNote, User.email, KnowledgeSource.chunk_count)
            .outerjoin(User, User.id == AgentNote.updated_by)
            .outerjoin(KnowledgeSource, and_(
                KnowledgeSource.agent_id == AgentNote.agent_id,
                KnowledgeSource.user_id == AgentNote.user_id,
                KnowledgeSource.source_type == NOTE_SOURCE_TYPE,
            ))
            .where(AgentNote.agent_id == agent_id, AgentNote.user_id == user_id)
            .limit(1)
        )
    ).first()
    if row is None:
        return NotesView(note=None, sections=0, indexed=True)
    note, email, chunk_count = row
    sections = len(split_sections(note.content_md))
    return NotesView(note=note, sections=sections, indexed=sections == 0 or bool(chunk_count), editor_email=email)


async def save_notes(
    db: AsyncSession, *, agent: Agent, content_md: str, base_version: int, edited_by: str,
    plan: PlanDefinition | None,
) -> NotesView:
    """Saving the same text again re-indexes it without a new version."""
    return await _write(
        db, agent=agent, edited_by=edited_by, plan=plan, base_version=base_version,
        change=lambda _current: content_md,
    )


async def remember_note(
    db: AsyncSession, *, agent: Agent, note: str, edited_by: str, plan: PlanDefinition | None,
) -> NotesView:
    return await _write(
        db, agent=agent, edited_by=edited_by, plan=plan,
        change=lambda current: append_quick_note(current, note),
    )


async def move_entry_to_notes(
    db: AsyncSession, *, agent: Agent, entry: AgentMemory, moved_by: str, plan: PlanDefinition | None,
) -> NotesView:
    """The entry becomes a notes section and leaves the prompt; both happen in the caller's one transaction."""
    view = await _write(
        db, agent=agent, edited_by=moved_by, plan=plan,
        change=lambda current: append_section(
            current, entry_section(entry.title, entry.summary, entry.details_md or ""),
        ),
    )
    await archive(db, str(entry.id), agent_id=agent.id, archived_by=moved_by, reason="moved to notes")
    return view


async def _write(
    db: AsyncSession,
    *,
    agent: Agent,
    edited_by: str,
    plan: PlanDefinition | None,
    change: Callable[[str], str],
    base_version: int | None = None,
) -> NotesView:
    if not edited_by:
        raise ValueError("Notes are written by a person; edited_by is required.")

    # Per-agent lock until commit or rollback: two saves cannot both pass the version check
    # or interleave their chunk swaps, and a first save cannot be inserted twice.
    await db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"agent-notes:{agent.id}"},
    )
    note = (
        await db.execute(
            select(AgentNote).where(AgentNote.agent_id == agent.id, AgentNote.user_id == agent.user_id)
        )
    ).scalar_one_or_none()
    current = note.content_md if note is not None else ""
    if base_version is not None and base_version != (note.version if note is not None else 0):
        raise NoteConflict(note.version if note is not None else 0)

    content = change(current).replace("\r\n", "\n")
    if len(content) > NOTES_MAX_CHARS:
        raise NotesTooLong(f"Notes can be at most {NOTES_MAX_CHARS:,} characters.")
    require_room_for_notes(plan, chars=len(content), current=len(current))

    sections = split_sections(content)
    await index_notes(db, agent=agent, sections=sections)
    if note is None or content != current:
        note = await _store(db, agent=agent, note=note, content=content, edited_by=edited_by)
    return NotesView(note=note, sections=len(sections), indexed=True)


async def _store(
    db: AsyncSession, *, agent: Agent, note: AgentNote | None, content: str, edited_by: str,
) -> AgentNote:
    now = utc_now()
    if note is None:
        note = AgentNote(
            user_id=agent.user_id, agent_id=agent.id, content_md=content, version=1,
            updated_by=edited_by, created_at=now, updated_at=now,
        )
        db.add(note)
        await db.flush()
        return note

    db.add(AgentNoteVersion(
        note_id=note.id, user_id=note.user_id, agent_id=note.agent_id, version=note.version,
        content_md=note.content_md, changed_by=note.updated_by, changed_at=note.updated_at,
    ))
    note.content_md = content
    note.version += 1
    note.updated_by = edited_by
    note.updated_at = now
    await db.flush()

    if note.version > VERSIONS_KEPT + 1:
        oldest = (
            select(AgentNoteVersion.id)
            .where(AgentNoteVersion.agent_id == note.agent_id, AgentNoteVersion.note_id == note.id)
            .order_by(AgentNoteVersion.version.desc())
            .offset(VERSIONS_KEPT)
        )
        await db.execute(
            delete(AgentNoteVersion).where(
                AgentNoteVersion.agent_id == note.agent_id, AgentNoteVersion.id.in_(oldest),
            )
        )
    logger.info("Notes for agent %s saved as version %d by %s.", agent.id, note.version, edited_by)
    return note
