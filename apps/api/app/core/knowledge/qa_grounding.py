from __future__ import annotations

import uuid
from typing import Awaitable, Callable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.agent.groundedness import verify_groundedness
from app.db.models import Document


def as_source(chunk: Document) -> dict:
    return {"title": chunk.title or "Source", "content": chunk.content or ""}


def citation_for(chunk: Document) -> dict:
    meta = chunk.metadata_ or {}
    return {
        "kind": "chunk",
        "chunk_id": str(chunk.id),
        "title": chunk.title or "Source",
        "page": meta.get("page"),
        "page_end": meta.get("page_end"),
        "heading_path": meta.get("heading_path") or meta.get("context") or "",
        "source_id": str(chunk.parent_doc_id) if chunk.parent_doc_id else None,
    }


async def gate(
    answer: str,
    chunks: list[Document],
    *,
    judge: Callable[[str, list[dict]], Awaitable[bool | None]] | None = None,
) -> tuple[bool, float, str]:
    result = await verify_groundedness(answer, [as_source(c) for c in chunks], judge=judge)
    confidence = float(result.details.get("confidence", 0.0))
    return result.passed, confidence, result.reason


async def source_chunks(
    db: AsyncSession, source_id: uuid.UUID, *, user_id: str, agent_id: str,
) -> list[Document]:
    """Tenant and agent are required keywords: a wrong id would launder another tenant's text into a pair."""
    rows = (
        await db.execute(
            select(Document)
            .where(
                Document.parent_doc_id == source_id,
                Document.user_id == user_id,
                Document.agent_id == agent_id,
            )
            .order_by(Document.chunk_index)
        )
    ).scalars().all()
    return list(rows)
