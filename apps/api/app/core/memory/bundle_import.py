"""Every imported entry arrives proposed; a matching title replaces the text and keeps a version."""

from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.memory.bundle import MAX_IMPORT_ENTRIES, ParsedEntry
from app.core.memory.provenance import is_manual_provenance, manual_provenance, provenance_of
from app.core.memory.store import (
    _forget_guidance,
    _record_version,
    edit_details,
    list_for_agent,
    propose,
)

logger = logging.getLogger(__name__)


async def import_bundle(
    db: AsyncSession,
    *,
    user_id: str,
    agent_id: str,
    imported_by: str,
    parsed: list[ParsedEntry],
    known_thread_ids: set[str] | None = None,
) -> dict:
    """Proposes only; claimed status is ignored and unknown thread ids become manual provenance."""
    if len(parsed) > MAX_IMPORT_ENTRIES:
        raise ValueError(
            f"Bundle holds {len(parsed)} entries; the limit is {MAX_IMPORT_ENTRIES}."
        )

    known_thread_ids = known_thread_ids or set()
    existing = {
        (e.section, e.title.strip().lower()): e
        for e in await list_for_agent(db, agent_id)
        if e.status != "archived"
    }

    created: list[dict] = []
    updated: list[dict] = []
    unchanged: list[dict] = []
    rejected: list[dict] = []
    downgraded = 0

    for item in parsed:
        if item.error:
            rejected.append({"title": item.title, "reason": item.error})
            continue

        notes: list[str] = []
        if item.claimed_status and item.claimed_status != "proposed":
            downgraded += 1
            notes.append(
                f"the file said status: {item.claimed_status}; imported entries are "
                "always proposed and need approval before the agent uses them"
            )

        match = existing.get((item.section, item.title.strip().lower()))
        if match is not None:
            if (match.details_md or "").strip() == (item.details_md or "").strip():
                unchanged.append({"id": str(match.id), "title": match.title})
                continue
            await edit_details(
                db,
                str(match.id),
                agent_id=agent_id,
                details_md=item.details_md,
                changed_by=imported_by,
                reason=f"imported bundle by {imported_by}",
            )
            updated.append({
                "id": str(match.id),
                "title": match.title,
                "status": match.status,
                "notes": notes + [
                    "matched an existing entry by title; its text was replaced and "
                    "the previous version kept"
                ],
            })
            continue

        thread_id = (item.source_thread_id or "").strip()
        if thread_id and thread_id in known_thread_ids:
            source_thread_id = thread_id
            source_run_id = (item.source_run_id or "").strip() or thread_id
        else:
            if thread_id and not is_manual_provenance(thread_id):
                notes.append(
                    f"source_thread_id {thread_id!r} is not a conversation this agent "
                    f"had, so provenance is recorded as written by {imported_by}"
                )
            source_thread_id = source_run_id = manual_provenance(imported_by)

        entry = await propose(
            db,
            user_id=user_id,
            agent_id=agent_id,
            section=item.section,
            title=item.title,
            summary=item.summary,
            details_md=item.details_md,
            source_thread_id=source_thread_id,
            source_run_id=source_run_id,
            confidence=item.confidence if item.confidence is not None else 0.5,
        )
        await _record_version(
            db, entry, changed_by=imported_by, reason=f"imported bundle by {imported_by}",
        )
        created.append({
            "id": str(entry.id),
            "title": entry.title,
            "status": entry.status,
            "provenance": provenance_of(entry),
            "notes": notes,
        })

    await db.flush()
    logger.info(
        "Agent %s memory import by %s: %d created, %d updated, %d unchanged, "
        "%d rejected, %d status downgrades.",
        agent_id, imported_by, len(created), len(updated), len(unchanged),
        len(rejected), downgraded,
    )
    await _forget_guidance(db, agent_id)
    return {
        "created": created,
        "updated": updated,
        "unchanged": unchanged,
        "rejected": rejected,
        "status_downgrades": downgraded,
    }
