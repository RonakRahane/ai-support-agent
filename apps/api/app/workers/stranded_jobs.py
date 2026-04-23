from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache.layer import CACHE_VERSION
from app.core.knowledge.ingest_job import IngestionJob, reindex_job
from app.core.knowledge.sources import fail_source, recount_chunks
from app.core.memory.short_term import _get_redis
from app.core.time import utc_now
from app.db.models import (
    KnowledgeSource,
)
from app.workers.jobs import (
    SWEEP_STRANDED,
    enqueue_ingestion,
)
from app.workers.runner import (
    _recorded,
    _session_factory,
    is_running,
)

logger = logging.getLogger(__name__)


STRANDED_AFTER_MINUTES = 15

WORKING_STATUSES = ("UPLOADED", "VALIDATING", "EXTRACTING", "EXTRACTED", "CHUNKING",
                    "EMBEDDING", "INDEXING")


MAX_RESUME_ATTEMPTS = 3

RESUME_ATTEMPT_TTL_SECONDS = 24 * 3600

_RESUME_PREFIX = f"{CACHE_VERSION}:job:resumes:"

_STRANDED_NO_ORIGINAL = (
    "Processing stopped unexpectedly and could not be resumed — the server "
    "restarted while this document was being indexed. Nothing was stored; "
    "delete this source and upload it again."
)
_STRANDED_EXHAUSTED = (
    "Processing stopped unexpectedly several times and could not be completed, "
    "even after retrying from the file you uploaded. Something about this "
    "document is not processing — delete it and upload it again, or contact "
    "support and mention this document."
)


async def _reground_qa(session: AsyncSession, job: IngestionJob) -> None:
    """Never raises (ingestion already committed; arq would re-run it all). Also runs after a failed re-index."""
    from app.core.cache.layer import invalidate_agent_knowledge
    from app.core.knowledge.qa_reindex import reground_source_pairs

    try:
        source = await session.get(KnowledgeSource, job.source_id)
        if source is None:
            return
        result = await reground_source_pairs(session, source)
        await session.commit()
    except Exception:
        await session.rollback()
        logger.exception(
            "Could not re-ground Q&A pairs for source %s; they stay in the review "
            "queue as stale.", job.source_id,
        )
        return

    if result.reindexed:
        # Only when a chunk moved: the re-indexed pair lands after ingest_source invalidated, so drop caches again.
        await invalidate_agent_knowledge(job.agent_id)


async def stranded_sources(db: AsyncSession, *, older_than_minutes: int = STRANDED_AFTER_MINUTES):
    cutoff = utc_now() - timedelta(minutes=older_than_minutes)
    rows = (
        await db.execute(
            select(KnowledgeSource)
            .where(
                KnowledgeSource.status.in_(WORKING_STATUSES),
                KnowledgeSource.updated_at < cutoff,
            )
            .order_by(KnowledgeSource.updated_at)
            .limit(200)
        )
    ).scalars().all()

    return [row for row in rows if not await is_running("source", str(row.id))]


async def sweep_stranded_job(ctx: dict) -> int:
    return await _recorded(ctx, name=SWEEP_STRANDED, work=_sweep_stranded)


async def _sweep_stranded() -> int:
    acted = 0
    async with _session_factory()() as session:
        for source in await stranded_sources(session):
            logger.error(
                "Source %s has been %s since %s with nothing running.",
                source.id, source.status, source.updated_at,
            )

            # Count surviving chunks: a failed re-index leaves the old set live, and 0 would blame a working document.
            surviving = await recount_chunks(session, source)

            job = reindex_job(source)
            if job is None:
                await fail_source(
                    session, source, _STRANDED_NO_ORIGINAL, surviving_chunks=surviving,
                )
                await session.commit()
                acted += 1
                continue

            attempt = await _record_resume_attempt(source.id)
            if attempt > MAX_RESUME_ATTEMPTS:
                logger.error(
                    "Source %s has stranded %d times; failing it rather than "
                    "re-queueing again.", source.id, attempt - 1,
                )
                await fail_source(
                    session, source, _STRANDED_EXHAUSTED, surviving_chunks=surviving,
                )
                await session.commit()
                await _reground_qa(session, job)
                acted += 1
                continue

            # Commit before enqueueing: the worker reads on another connection, and the new updated_at stops a re-queue.
            source.status = "EXTRACTING"
            source.failure_reason = None
            await session.commit()

            await enqueue_ingestion(job)
            logger.info(
                "Re-queued stranded source %s for re-indexing (attempt %d).",
                source.id, attempt,
            )
            acted += 1

    if acted:
        logger.error("Stranded sweep acted on %d source(s) that no worker was processing.", acted)
    return acted


async def _record_resume_attempt(source_id: Any) -> int:
    key = f"{_RESUME_PREFIX}{source_id}"
    try:
        redis = _get_redis()
        count = int(await redis.incr(key) or 1)
        await redis.expire(key, RESUME_ATTEMPT_TTL_SECONDS)
        return count
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not count resume attempts for source %s: %s", source_id, exc)
        return 1
