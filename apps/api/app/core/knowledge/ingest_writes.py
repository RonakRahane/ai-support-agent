from __future__ import annotations

import logging

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.knowledge.ingest_job import IngestionJob
from app.core.knowledge.sources import fail_source, recount_chunks
from app.db.models import Document, KnowledgeSource

logger = logging.getLogger(__name__)


_REINDEX_KEPT_PREVIOUS = (
    " The previous version of this document is still indexed and searchable, so "
    "your customers are unaffected — nothing was lost."
)


async def _replace_chunks(
    db: AsyncSession,
    *,
    job: IngestionJob,
    chunks: list[dict],
    embeddings: list,
    title: str,
    source_url: str | None,
) -> int:
    """One transaction (old chunks or new, never a mix); DELETE runs before any add so autoflush keeps inserts."""
    removed = await db.execute(
        delete(Document).where(
            Document.parent_doc_id == job.source_id,
            Document.user_id == job.user_id,
            Document.agent_id == job.agent_id,
        )
    )

    for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
        db.add(
            Document(
                user_id=job.user_id,
                agent_id=job.agent_id,
                title=chunk.get("title") or title,
                content=chunk["text"],
                source_type=job.source_type,
                source_url=source_url,
                chunk_index=i,
                parent_doc_id=job.source_id,
                embedding=embedding,
                metadata_=chunk.get("metadata", {}),
            )
        )

    return removed.rowcount or 0


async def _advance(db: AsyncSession, source: KnowledgeSource, status: str) -> None:
    source.status = status
    await db.commit()


async def _fail(
    db: AsyncSession,
    source: KnowledgeSource,
    reason: str,
    *,
    job: IngestionJob | None = None,
    diagnostics: dict | None = None,
) -> str:
    # Read before the rollback expires the instance: a lazy reload here raises MissingGreenlet and hides the real error.
    source_id = source.id

    await db.rollback()

    fresh = await db.get(KnowledgeSource, source_id)
    if fresh is None:
        logger.warning("Source %s vanished before its failure could be recorded.", source_id)
        return "FAILED"

    surviving = await recount_chunks(db, fresh)
    if surviving and job is not None and job.reindex_run:
        reason = f"{reason}{_REINDEX_KEPT_PREVIOUS}"

    await fail_source(
        db, fresh, reason, surviving_chunks=surviving, page_diagnostics=diagnostics
    )
    await db.commit()
    return "FAILED"
