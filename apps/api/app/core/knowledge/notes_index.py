"""Unchanged sections cost nothing to re-index because the embedding cache is keyed by chunk text."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.knowledge.ingest_embed import _add_embedding_spend, _embed_batch
from app.core.knowledge.ingest_extract import CHUNK_OVERLAP, CHUNK_SIZE
from app.core.knowledge.ingest_job import IngestionJob
from app.core.knowledge.ingest_writes import _replace_chunks
from app.core.knowledge.sources import NOTES_INDEX_TITLE, finish_source, notes_index_source
from app.db.models import Agent
from app.rag.chunker import split_text

if TYPE_CHECKING:
    from app.core.memory.notes_text import NoteSection

logger = logging.getLogger(__name__)

NOTE_SOURCE_TYPE = "note"


class NotesUnavailable(Exception):
    """The embedder refused or failed, so the notes could not be indexed and nothing was saved."""


def note_title(heading: str) -> str:
    """The citation title: "Notes · October offer". It must never read as guidance, which verification strips."""
    return f"{NOTES_INDEX_TITLE} · {heading}"[:500] if heading else NOTES_INDEX_TITLE


def note_chunks(sections: Sequence[NoteSection]) -> list[dict]:
    """No minimum-size merge, unlike documents: a one-line fact must stay findable on its own."""
    chunks: list[dict] = []
    for position, section in enumerate(sections):
        context = f"{NOTES_INDEX_TITLE} › {section.heading}" if section.heading else NOTES_INDEX_TITLE
        prefix = f"[Context: {context}]"
        body = "\n".join(part for part in (f"## {section.heading}" if section.heading else "", section.body) if part)
        room = max(CHUNK_SIZE // 2, CHUNK_SIZE - len(prefix) - 1)
        for piece in split_text(body, room, CHUNK_OVERLAP):
            chunks.append({
                "text": f"{prefix}\n{piece}",
                "title": note_title(section.heading),
                "metadata": {
                    "section": position,
                    "chunk_index": len(chunks),
                    "context": context,
                    "heading_path": context,
                    "header": section.heading,
                },
            })
    return chunks


async def index_notes(db: AsyncSession, *, agent: Agent, sections: Sequence[NoteSection]) -> int:
    """Embeds first, then swaps chunks in the caller's transaction; the caller commits, then clears the cache."""
    chunks = note_chunks(sections)
    try:
        vectors, sent = await _embed_batch([chunk["text"] for chunk in chunks])
    except Exception as exc:  # noqa: BLE001 - any failure means the notes cannot be searched; the caller saves nothing
        logger.warning("Notes for agent %s could not be embedded: %s", agent.id, type(exc).__name__)
        raise NotesUnavailable(str(exc)) from exc

    source = await notes_index_source(db, agent=agent)
    for chunk in chunks:
        chunk["metadata"]["source_id"] = str(source.id)
    _add_embedding_spend(source, sent)
    await _replace_chunks(
        db,
        job=IngestionJob(
            source_id=source.id, user_id=agent.user_id, agent_id=agent.id,
            source_type=NOTE_SOURCE_TYPE, title=NOTES_INDEX_TITLE,
        ),
        chunks=chunks,
        embeddings=vectors,
        title=NOTES_INDEX_TITLE,
        source_url=None,
    )
    await finish_source(
        db, source, chunk_count=len(chunks),
        size_bytes=sum(len(chunk["text"].encode("utf-8")) for chunk in chunks),
    )
    return len(sent)
