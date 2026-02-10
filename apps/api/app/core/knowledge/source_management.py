"""Every by-id operation goes through _owned_source, which scopes it to the account."""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import timedelta

from fastapi import BackgroundTasks, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.knowledge.diagnostics import pages_with_status, pages_with_tables, summarise
from app.core.knowledge.ingest_embed import reset_refused_attempts
from app.core.knowledge.ingest_job import reindex_job
from app.core.knowledge.ingestion_service import _accept
from app.core.knowledge.intake_checks import _enforce_knowledge_credits
from app.core.knowledge.sources import discard_original, list_sources
from app.core.storage import is_stored_original
from app.core.time import utc_now
from app.db.models import KnowledgeSource
from app.db.tables.knowledge import SYSTEM_SOURCE_TYPES
from app.workers.jobs import worker_is_alive
from app.workers.stranded_jobs import STRANDED_AFTER_MINUTES, WORKING_STATUSES


async def retry_source(
    db: AsyncSession,
    background: BackgroundTasks,
    *,
    document_id: str,
    user_id: str,
) -> dict:
    source = await _owned_source(db, document_id=document_id, user_id=user_id)

    if source.status in WORKING_STATUSES and not is_stalled(source):
        raise HTTPException(
            status_code=409,
            detail=(
                f"This document is already being processed ({source.status.lower()}). "
                "Wait for it to finish, then try again."
            ),
        )

    job = reindex_job(source)
    if job is None:
        raise HTTPException(status_code=409, detail=_NO_ORIGINAL)
    # A re-index crawls and embeds again, so it is held to what the balance can pay for.
    crawling = job.source_type == "url"
    pages = (job.crawl_max_pages or 1) if crawling else 0
    affordable = await _enforce_knowledge_credits(db, user_id, pages=pages)
    if crawling and job.crawl_scope == "site" and affordable < pages:
        job = replace(job, crawl_max_pages=affordable)

    was_failed = source.status == "FAILED"
    source.status = "EXTRACTING"
    source.failure_reason = None

    await reset_refused_attempts(source.id)

    return await _accept(
        db, background, source,
        job=job,
        message=(
            f"Retrying {source.title}. We kept the file you uploaded, so there is "
            "nothing to upload again — this re-reads it from the start."
            if was_failed else
            f"Re-indexing {source.title}. The current version stays searchable "
            "until the new one is ready."
        ),
    )


_NO_ORIGINAL = (
    "This document was added before we started keeping a copy of the original "
    "file, so there is nothing to re-read. Delete it and upload the file again."
)


def is_stalled(source: KnowledgeSource) -> bool:
    if source.status not in WORKING_STATUSES:
        return False
    if source.updated_at is None:
        return False
    return source.updated_at < utc_now() - timedelta(minutes=STRANDED_AFTER_MINUTES)


def can_retry(source: KnowledgeSource) -> bool:
    if source.status in WORKING_STATUSES and not is_stalled(source):
        return False
    return source.source_type in ("url", "shopify") or is_stored_original(
        source.original_uri
    )


async def source_detail(
    db: AsyncSession, *, document_id: str, user_id: str
) -> dict:
    source = await _owned_source(db, document_id=document_id, user_id=user_id)
    diagnostics = source.page_diagnostics or None

    return {
        "source_id": str(source.id),
        "status": source.status,
        "chunk_count": source.chunk_count,
        "size_bytes": source.size_bytes or 0,
        "page_count": source.page_count,
        "failure_reason": source.failure_reason,
        "title": source.title,
        "source_type": source.source_type,
        "created_at": source.created_at.isoformat(),
        "indexed_at": source.indexed_at.isoformat() if source.indexed_at else None,
        "embedded_chunks": source.embed_cursor or 0,
        "can_retry": can_retry(source),
        "stalled": is_stalled(source),
        "worker_alive": await _worker_alive_or_none(),
        "pages": _page_report(diagnostics),
        "crawl_scope": getattr(source, "crawl_scope", None) or "page",
        "crawl": getattr(source, "crawl_stats", None),
    }


async def _worker_alive_or_none() -> bool | None:
    try:
        return await worker_is_alive()
    except Exception:  # noqa: BLE001
        return None


def _page_report(diagnostics: dict | None) -> dict | None:
    if not diagnostics:
        return None

    from app.rag.parser import describe_pages

    bands = {
        "read_pages": pages_with_status(diagnostics, "ok"),
        "ocr_pages": pages_with_status(diagnostics, "ocr"),
        "blank_pages": pages_with_status(diagnostics, "blank"),
        "unreadable_pages": pages_with_status(diagnostics, "unreadable"),
        "pages_with_tables": pages_with_tables(diagnostics),
    }
    counts = diagnostics.get("counts") or {}

    return {
        "total_pages": int(diagnostics.get("total_pages") or 0),
        **bands,
        "table_count": int(diagnostics.get("table_count") or 0),
        "counts": {key: int(value) for key, value in counts.items()},
        "labels": {name: describe_pages(numbers) for name, numbers in bands.items()},
        "summary": summarise(diagnostics),
    }


async def list_source_summaries(
    db: AsyncSession, *, user_id: str, agent_id: str | None, limit: int = 500
) -> list[dict]:
    sources = (await list_sources(db, user_id=user_id, agent_id=agent_id))[:limit]

    return [
        {
            "id": str(s.id),
            "title": s.title,
            "source_type": s.source_type,
            "chunk_count": s.chunk_count,
            "size_bytes": s.size_bytes or 0,
            "created_at": s.created_at.isoformat(),
            "status": s.status,
            "failure_reason": s.failure_reason,
            "page_count": s.page_count,
            "can_retry": can_retry(s),
            "stalled": is_stalled(s),
            "unreadable_page_count": _unreadable_count(s.page_diagnostics),
            "original_uri": s.original_uri if s.source_type == "url" else None,
            "crawl_scope": getattr(s, "crawl_scope", None) or "page",
            "crawl": getattr(s, "crawl_stats", None),
            "system": s.source_type in SYSTEM_SOURCE_TYPES,
        }
        for s in sources
    ]


def _unreadable_count(diagnostics: dict | None) -> int:
    if not diagnostics:
        return 0
    return int((diagnostics.get("counts") or {}).get("unreadable") or 0)


async def delete_source(db: AsyncSession, *, document_id: str, user_id: str) -> dict:
    source = await _owned_source(db, document_id=document_id, user_id=user_id)

    if source.source_type == "qa":
        # The Approved Q&A row: the cascade would drop every approved pair's chunk while the pairs stay approved.
        raise HTTPException(
            status_code=409,
            detail=(
                "This is the Approved Q&A index, not a document. It holds the "
                "searchable copy of every approved pair, so deleting it would "
                "remove them all from the agent while still listing them as "
                "approved. To remove pairs, reject them from the Q&A page."
            ),
        )
    if source.source_type == "note":
        raise HTTPException(
            status_code=409,
            detail=(
                "This is the searchable copy of your agent's notes. To remove a "
                "note, delete it from the Notes tab on the Memory page."
            ),
        )

    source_uuid = source.id
    original_uri = source.original_uri

    await db.execute(
        delete(KnowledgeSource).where(
            KnowledgeSource.id == source_uuid,
            KnowledgeSource.user_id == user_id,
        )
    )
    await db.commit()

    await discard_original(original_uri, ref=document_id)

    return {"message": "Deleted source and its chunks", "document_id": document_id}


async def _owned_source(
    db: AsyncSession, *, document_id: str, user_id: str
) -> KnowledgeSource:
    """The one tenant-scoped lookup: user_id sits in the WHERE, so another merchant's id is a plain 404."""
    try:
        source_uuid = uuid.UUID(document_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid document ID")

    result = await db.execute(
        select(KnowledgeSource).where(
            KnowledgeSource.id == source_uuid,
            KnowledgeSource.user_id == user_id,
        )
    )
    source = result.scalars().first()
    if source is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return source
