from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import invalidate_agent_knowledge
from app.core.billing.metering import KnowledgeWork, meter_knowledge
from app.core.knowledge.diagnostics import page_diagnostics
from app.core.knowledge.intake_checks import storage_room_refusal
from app.core.knowledge.sources import finish_source
from app.core.resilience.circuit_breaker import ProviderUnavailableError
from app.core.storage import StorageUnavailable
from app.db.models import KnowledgeSource
from app.rag.parser import describe_pages, readable_pages, unreadable_page_numbers
from app.rag.sitecrawl import CrawlStats
from app.core.knowledge.ingest_job import IngestionJob
from app.core.knowledge.ingest_extract import (
    _Extraction,
    _Unreadable,
    _chunk_extraction,
    _extract,
    _no_text_reason,
)
from app.core.knowledge.ingest_embed import (
    MAX_EMBED_ATTEMPTS,
    _QUOTA,
    _REJECTED,
    _UNAVAILABLE,
    _adopt_plan,
    _describe_failure,
    _embed_failure_kind,
    _embed_with_resume,
    _embedding_plan,
    _record_refused_attempt,
    reset_refused_attempts,
)
from app.core.knowledge.ingest_writes import _advance, _fail, _replace_chunks

logger = logging.getLogger(__name__)


_NO_CHUNKS = (
    "Text was extracted but produced no indexable chunks. The document is likely "
    "too short or contains only images and formatting."
)
_EMBED_FAILED = (
    "The document was read but could not be indexed for search. This is usually "
    "temporary — delete this source and upload it again."
)
_EMBED_REFUSED = (
    "The document was read but could not be indexed for search, because our "
    "indexing service refused the request. This is a problem on our side, not "
    "with your document, and your file is kept — retry once it is resolved; "
    "there is no need to upload it again."
)
_EMBED_QUOTA = (
    "The document was read, but indexing stopped because our search provider's "
    "usage limit was reached. Nothing is wrong with your document and nothing "
    "needs to be uploaded again — retry once the limit resets."
)
_EMBED_UNAVAILABLE = (
    "The document was read, but indexing stopped because our search provider "
    "was temporarily unavailable. Nothing is wrong with your document and "
    "nothing needs to be uploaded again — retry in a little while."
)
_INDEX_FAILED = (
    "The document was processed but its chunks could not be saved. Nothing was "
    "stored — delete this source and upload it again."
)


def _stored_size(extraction: _Extraction) -> int:
    if extraction.size_bytes is not None:
        return extraction.size_bytes
    return sum(len((page.get("text") or "").encode("utf-8")) for page in extraction.pages)


class _SourceGone(Exception):
    """The merchant deleted the source mid-run; stop quietly."""


class EmbeddingUnavailable(ProviderUnavailableError):
    def __init__(self, reason: str) -> None:
        super().__init__("cohere", reason)


class EmbeddingRateLimited(EmbeddingUnavailable):
    """Embedding refused for rate or quota (HTTP 429); handled like EmbeddingUnavailable."""


async def run_ingestion(job: IngestionJob) -> None:
    from app.db.base import get_session_factory

    try:
        async with get_session_factory()() as session:
            source = await session.get(KnowledgeSource, job.source_id)
            if source is None:
                logger.info("Source %s no longer exists; ingestion skipped.", job.source_id)
                return

            if job.reindex_run:
                await reindex_source(session, source, job)
            else:
                await ingest_source(session, source, job)
    except EmbeddingUnavailable as exc:
        logger.info(
            "Source %s left at EMBEDDING to be resumed — %s.", job.source_id, exc,
        )
    except Exception:
        logger.exception("Ingestion job for source %s died outside the pipeline.", job.source_id)


async def reindex_source(
    db: AsyncSession, source: KnowledgeSource, job: IngestionJob
) -> str:
    from app.workers.stranded_jobs import _reground_qa
    from app.workers.ingestion_jobs import _quarantine_qa

    await _quarantine_qa(db, job)
    status = await ingest_source(db, source, job)
    await _reground_qa(db, job)
    return status


async def ingest_source(
    db: AsyncSession, source: KnowledgeSource, job: IngestionJob
) -> str:
    diagnostics: dict | None = None

    async def progress(stats: CrawlStats) -> None:
        source.crawl_stats = stats.to_dict()
        try:
            await db.commit()
        except Exception:  # noqa: BLE001 — a progress write is not the crawl
            await db.rollback()
            if await db.get(KnowledgeSource, source.id) is None:
                raise _SourceGone() from None
            logger.warning("Progress write for source %s failed; continuing.", source.id)

    try:
        extraction = await _extract(db, job, progress if job.crawl_scope == "site" else None)
        if extraction.crawl_stats is not None:
            source.crawl_stats = extraction.crawl_stats
        diagnostics = page_diagnostics(extraction.pages)
        readable = readable_pages(extraction.pages)
        if not readable:
            return await _fail(
                db, source, _no_text_reason(job, extraction.pages),
                job=job, diagnostics=diagnostics,
            )

        unreadable = unreadable_page_numbers(extraction.pages)
        if unreadable:
            logger.warning(
                "Source %s indexed without pages %s: no text layer and no OCR available.",
                source.id, describe_pages(unreadable),
            )

        source.title = extraction.title[:500]
        if extraction.checksum:
            source.checksum = extraction.checksum

        await _advance(db, source, "CHUNKING")
        chunks = _chunk_extraction(extraction, source_id=str(job.source_id))
        if not chunks:
            return await _fail(db, source, _NO_CHUNKS, job=job, diagnostics=diagnostics)

        for chunk in chunks:
            chunk.setdefault("metadata", {}).update(extraction.chunk_metadata)

        # Before embedding, so a source that would overflow the plan's storage costs nothing.
        size = _stored_size(extraction)
        refusal = await storage_room_refusal(
            db, job.user_id, adding=size, replacing=source.size_bytes or 0,
        )
        if refusal:
            return await _fail(db, source, refusal, job=job, diagnostics=diagnostics)

        _adopt_plan(source, _embedding_plan(chunks))

        await _advance(db, source, "EMBEDDING")
        try:
            embeddings = await _embed_with_resume(db, source, chunks)
        except Exception as exc:
            kind = _embed_failure_kind(exc)
            if kind in (_QUOTA, _UNAVAILABLE):
                attempt = await _record_refused_attempt(source.id)
                if attempt is not None and attempt >= MAX_EMBED_ATTEMPTS:
                    logger.info(
                        "Embedding for source %s %s on automatic attempt %d of %d; "
                        "failed rather than retried.",
                        source.id, _describe_failure(exc), attempt, MAX_EMBED_ATTEMPTS,
                    )
                    return await _fail(
                        db, source, _EMBED_QUOTA if kind == _QUOTA else _EMBED_UNAVAILABLE,
                        job=job, diagnostics=diagnostics,
                    )
                paused = EmbeddingRateLimited if kind == _QUOTA else EmbeddingUnavailable
                raise paused(
                    f"embed {_describe_failure(exc)} at chunk "
                    f"{source.embed_cursor or 0} of {len(chunks)}"
                    + (f" (attempt {attempt} of {MAX_EMBED_ATTEMPTS})" if attempt else "")
                ) from exc
            if kind == _REJECTED:
                logger.info(
                    "Embedding for source %s refused with HTTP %s; failed without a retry.",
                    source.id, getattr(exc, "status_code", None),
                )
                return await _fail(db, source, _EMBED_REFUSED, job=job, diagnostics=diagnostics)
            logger.exception("Embedding failed for source %s.", source.id)
            return await _fail(db, source, _EMBED_FAILED, job=job, diagnostics=diagnostics)

        if len(embeddings) != len(chunks):
            logger.error(
                "Embedder returned %d vectors for %d chunks on source %s.",
                len(embeddings), len(chunks), source.id,
            )
            return await _fail(db, source, _EMBED_FAILED, job=job, diagnostics=diagnostics)

        await _advance(db, source, "INDEXING")
        try:
            replaced = await _replace_chunks(
                db, job=job, chunks=chunks, embeddings=embeddings,
                title=source.title, source_url=extraction.source_url,
            )
            await finish_source(
                db, source, chunk_count=len(chunks),
                page_count=len(extraction.pages), page_diagnostics=diagnostics, size_bytes=size,
            )
            # Charged in the commit that makes the source ready, so a failed or stuck run is never charged.
            await meter_knowledge(db, KnowledgeWork(
                user_id=job.user_id, source_id=str(job.source_id), run=job.reindex_run or "first",
                pages_crawled=_crawled_pages(job, extraction), chunks_indexed=len(chunks),
                content=source.embed_plan or "", label=_charge_label(job, source),
            ))
            await db.commit()
        except Exception:
            logger.exception("Indexing failed for source %s.", source.id)
            return await _fail(db, source, _INDEX_FAILED, job=job, diagnostics=diagnostics)

        # After the commit: clearing earlier lets a concurrent search re-cache the old chunks.
        # Best-effort: a failure here must not fail a finished ingestion.
        await invalidate_agent_knowledge(source.agent_id)

        await reset_refused_attempts(source.id)

        logger.info(
            "Ingested source %s (%s) into %d chunks%s.",
            source.id, job.source_type, len(chunks),
            f", replacing {replaced}" if replaced else "",
            extra={"user_id": job.user_id},
        )
        return "READY"

    except _Unreadable as exc:
        logger.info("Source %s could not be read: %s", source.id, exc)
        return await _fail(db, source, str(exc), job=job, diagnostics=diagnostics)

    except StorageUnavailable:
        # Re-raised past the catch-all: the file is safe in storage, so the source can be retried.
        logger.warning(
            "Object storage is unavailable for source %s; leaving it to be retried.",
            source.id,
        )
        raise

    except EmbeddingUnavailable:
        # Same for a provider outage: the row stays at EMBEDDING with its cursor; nothing to roll back.
        raise

    except _SourceGone:
        logger.info("Source %s was deleted during its crawl; nothing to write.", source.id)
        return "deleted"

    except Exception as exc:
        logger.exception("Unexpected ingestion failure for source %s.", source.id)
        return await _fail(
            db, source, f"Processing failed unexpectedly: {exc}",
            job=job, diagnostics=diagnostics,
        )


def _crawled_pages(job: IngestionJob, extraction: _Extraction) -> int:
    """Web pages fetched with content, the unit a crawl is priced by; files, text and Shopify crawl nothing."""
    if job.source_type != "url":
        return 0
    if job.crawl_scope != "site":
        return 1
    indexed = (extraction.crawl_stats or {}).get("pages_indexed")
    return int(indexed) if isinstance(indexed, int) else len(readable_pages(extraction.pages))


def _charge_label(job: IngestionJob, source: KnowledgeSource) -> str:
    return (job.url if job.source_type == "url" else job.title) or source.title or "a knowledge source"
