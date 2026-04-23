from __future__ import annotations

import logging
import uuid

from arq.worker import Retry
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.knowledge.ingest import EmbeddingUnavailable, ingest_source, reindex_source
from app.core.knowledge.ingest_job import IngestionJob
from app.db.models import (
    Document,
    KnowledgeSource,
)
from app.workers.jobs import (
    GENERATE_QA,
    INGEST_SOURCE,
)
from app.workers.runner import (
    BACKOFF_BASE_SECONDS,
    BACKOFF_CAP_SECONDS,
    MAX_TRIES,
    _as_uuid,
    _guarded,
    _session_factory,
)

logger = logging.getLogger(__name__)


RATE_LIMIT_RETRY_FLOOR_SECONDS = 60


TERMINAL_STATUSES = ("READY", "FAILED")


async def ingest_source_job(ctx: dict, payload: dict) -> str:
    """Skips a READY or FAILED source as a stale retry unless re-indexing; infrastructure errors go to arq's retry."""
    job = IngestionJob(**{**payload, "source_id": _as_uuid(payload["source_id"])})
    job_try = int(ctx.get("job_try") or 1)

    async def work() -> str:
        async with _session_factory()() as session:
            source = await session.get(KnowledgeSource, job.source_id)
            if source is None:
                logger.info("Source %s no longer exists; ingestion skipped.", job.source_id)
                return "deleted"

            if source.status in TERMINAL_STATUSES and not job.reindex_run:
                logger.info(
                    "Source %s is already %s; not re-ingesting.", job.source_id, source.status
                )
                return source.status

            if job_try > 1 and not job.reindex_run:
                await _discard_partial_chunks(
                    session, job.source_id,
                    user_id=job.user_id, agent_id=job.agent_id,
                )

            try:
                if job.reindex_run:
                    return await reindex_source(session, source, job)

                return await ingest_source(session, source, job)
            except EmbeddingUnavailable as exc:
                if job_try >= MAX_TRIES:
                    raise
                defer = max(
                    min(BACKOFF_BASE_SECONDS * (2 ** (job_try - 1)), BACKOFF_CAP_SECONDS),
                    RATE_LIMIT_RETRY_FLOOR_SECONDS,
                )
                logger.info(
                    "Source %s paused — %s; retrying in %ds.",
                    job.source_id, exc, defer,
                )
                raise Retry(defer=defer) from exc

    return await _guarded(
        ctx,
        name=INGEST_SOURCE,
        kind="source",
        ref=str(job.source_id),
        work=work,
        detail={"source_id": str(job.source_id), "user_id": job.user_id,
                "source_type": job.source_type},
    )


async def _quarantine_qa(session: AsyncSession, job: IngestionJob) -> int:
    from app.core.knowledge.qa_reindex import quarantine_source_pairs

    try:
        count = await quarantine_source_pairs(
            session,
            source_id=job.source_id,
            user_id=job.user_id,
            reason=(
                "The document was re-indexed, so the passages this pair was "
                "checked against were replaced. It is out of the index until it "
                "has been checked against the new version."
            ),
        )
        await session.commit()
        return count
    except Exception:
        await session.rollback()
        logger.exception(
            "Could not quarantine Q&A pairs for source %s before its re-index; "
            "approved pairs may briefly cite replaced chunks.", job.source_id,
        )
        return 0


async def generate_qa_job(
    ctx: dict, *, source_id: str, user_id: str, agent_id: str,
) -> dict:
    from app.core.knowledge.qa_generation import generate_for_source

    async def work() -> dict:
        async with _session_factory()() as session:
            source = await session.get(KnowledgeSource, _as_uuid(source_id))
            if source is None:
                logger.info("Source %s no longer exists; Q&A generation skipped.", source_id)
                return {"source_id": source_id, "skipped": "deleted"}

            if source.status != "READY":
                logger.info(
                    "Source %s is %s, not READY; Q&A generation skipped.",
                    source_id, source.status,
                )
                return {"source_id": source_id, "skipped": source.status}

            result = await generate_for_source(session, source)
            await session.commit()
            return {"source_id": source_id, **result.summary()}

    return await _guarded(
        ctx,
        name=GENERATE_QA,
        kind="qa",
        ref=str(source_id),
        work=work,
        detail={"source_id": str(source_id), "user_id": user_id, "agent_id": agent_id},
    )


async def _discard_partial_chunks(
    session: AsyncSession, source_id: uuid.UUID, *, user_id: str, agent_id: str,
) -> None:
    """Scoped by tenant and agent too: a worker has no request context, and a stale id must not reach another tenant."""
    result = await session.execute(
        delete(Document).where(
            Document.parent_doc_id == source_id,
            Document.user_id == user_id,
            Document.agent_id == agent_id,
        )
    )
    removed = result.rowcount or 0
    await session.commit()
    if removed:
        logger.warning(
            "Retry of source %s discarded %d chunk(s) from a previous attempt.",
            source_id, removed,
        )
