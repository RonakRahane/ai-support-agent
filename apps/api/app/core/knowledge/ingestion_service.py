from __future__ import annotations

import logging
import uuid

from fastapi import BackgroundTasks, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.knowledge.ingest import run_ingestion
from app.core.knowledge.ingest_job import IngestionJob
from app.core.knowledge.sources import checksum_of, open_source, resolve_owner_agent, store_original
from app.core.knowledge.upload_rules import (
    MAX_TEXT_CHARS,
    read_within_limit,
    validate_upload_content,
)
from app.core.security.url_guard import (
    MalformedURLError,
    UrlGuardError,
    check_url_shape,
)
from app.core.storage import StorageError
from app.db.models import KnowledgeSource
from app.workers import enqueue_ingestion

from app.core.knowledge.intake_checks import (
    _crawl_page_ceiling,
    _enforce_stock_quotas,
    refuse_if_it_does_not_fit,
    _enforce_knowledge_credits,
    _refuse_duplicate,
)

logger = logging.getLogger(__name__)

# Markdown is plain text the chunker splits by its headings.
TEXT_UPLOAD_EXTENSIONS = (".txt", ".md", ".markdown")
ALLOWED_UPLOAD_EXTENSIONS = (".pdf", *TEXT_UPLOAD_EXTENSIONS)


async def accept_upload(
    db: AsyncSession,
    background: BackgroundTasks,
    *,
    file: UploadFile,
    agent_id: str | None,
    user_id: str,
) -> dict:
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")

    file_ext = (
        "." + file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    )
    if file_ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file type: {file_ext}. "
                f"Allowed: {list(ALLOWED_UPLOAD_EXTENSIONS)}"
            ),
        )

    storage = await _enforce_stock_quotas(db, user_id)
    await _enforce_knowledge_credits(db, user_id, pages=0)

    file_bytes = await read_within_limit(file)
    refuse_if_it_does_not_fit(storage, len(file_bytes), what=file.filename)

    await validate_upload_content(file_ext, file_bytes)

    source_type = "pdf" if file_ext == ".pdf" else "text"
    agent = await resolve_owner_agent(db, agent_id, user_id)

    checksum = checksum_of(file_bytes)
    await _refuse_duplicate(db, agent, checksum=checksum)

    # Store the original before the row that records it, so no row points at nothing.
    # The key comes from source_id, so re-index and retry can rebuild it from the row.
    source_id = uuid.uuid4()
    original_uri = await _store_original(
        user_id=user_id, source_id=source_id, source_type=source_type,
        data=file_bytes, what=file.filename,
    )

    source = await open_source(
        db,
        agent=agent,
        title=file.filename,
        source_type=source_type,
        source_id=source_id,
        original_uri=original_uri,
        checksum=checksum,
        size_bytes=len(file_bytes),
    )

    # No usage increment: the document limit is counted live, so deleting a document frees a slot.
    return await _accept(
        db, background, source,
        job=IngestionJob(
            source_id=source.id,
            user_id=user_id,
            agent_id=agent.id,
            source_type=source_type,
            title=file.filename,
            original_key=original_uri,
        ),
        message=f"{file.filename} accepted. Processing has started.",
    )


async def accept_text(
    db: AsyncSession,
    background: BackgroundTasks,
    *,
    text: str,
    title: str,
    agent_id: str | None,
    user_id: str,
) -> dict:
    if not text.strip():
        raise HTTPException(status_code=400, detail="Text content is empty")

    if len(text) > MAX_TEXT_CHARS:
        raise HTTPException(
            status_code=413,
            detail=f"Text exceeds the {MAX_TEXT_CHARS:,} character limit.",
        )

    encoded = text.encode("utf-8")
    storage = await _enforce_stock_quotas(db, user_id)
    refuse_if_it_does_not_fit(storage, len(encoded), what="This text")
    await _enforce_knowledge_credits(db, user_id, pages=0)
    agent = await resolve_owner_agent(db, agent_id, user_id)

    checksum = checksum_of(text)
    await _refuse_duplicate(db, agent, checksum=checksum)

    source_id = uuid.uuid4()
    original_uri = await _store_original(
        user_id=user_id, source_id=source_id, source_type="text",
        data=encoded, what=title,
    )

    source = await open_source(
        db,
        agent=agent,
        title=title,
        source_type="text",
        source_id=source_id,
        original_uri=original_uri,
        checksum=checksum,
        size_bytes=len(encoded),
    )

    return await _accept(
        db, background, source,
        job=IngestionJob(
            source_id=source.id,
            user_id=user_id,
            agent_id=agent.id,
            source_type="text",
            title=title,
            original_key=original_uri,
        ),
        message=f"{title} accepted. Processing has started.",
    )


async def accept_url(
    db: AsyncSession,
    background: BackgroundTasks,
    *,
    url: str,
    agent_id: str | None,
    user_id: str,
    crawl_scope: str = "page",
    max_pages: int | None = None,
    max_depth: int | None = None,
) -> dict:
    """Shape check only: url_guard.resolve_and_pin vets the resolved address at fetch (DNS can change)."""
    url = url.strip()
    try:
        check_url_shape(url)
    except MalformedURLError as exc:
        logger.info("Rejected URL %r: %s", url, exc.reason)
        raise HTTPException(status_code=400, detail=exc.merchant_message)
    except UrlGuardError as exc:
        # One message whatever the address was: distinct messages would make the form a network scanner.
        logger.warning(
            "Blocked SSRF-shaped URL submission: %s", exc.reason,
            extra={"user_id": user_id},
        )
        raise HTTPException(status_code=400, detail=exc.merchant_message)

    await _enforce_stock_quotas(db, user_id)
    agent = await resolve_owner_agent(db, agent_id, user_id)
    scope = "site" if crawl_scope == "site" else "page"
    await _refuse_duplicate(db, agent, url=url, crawl_scope=scope)
    pages: int | None = None
    depth: int | None = None
    if scope == "site":
        ceiling = await _crawl_page_ceiling(db, user_id)
        pages = min(max(1, int(max_pages or ceiling)), ceiling)
        if max_depth is not None:
            depth = min(max(1, int(max_depth)), 10)
    # A site crawl is held to the pages the balance can pay for; a single page needs one page's worth.
    affordable = await _enforce_knowledge_credits(db, user_id, pages=pages or 1)
    if pages is not None:
        pages = affordable

    source = await open_source(
        db, agent=agent, title=url, source_type="url", original_uri=url
    )
    source.crawl_scope = scope
    source.crawl_max_pages = pages
    source.crawl_max_depth = depth

    return await _accept(
        db, background, source,
        job=IngestionJob(
            source_id=source.id,
            user_id=user_id,
            agent_id=agent.id,
            source_type="url",
            title=url,
            url=url,
            crawl_scope=scope,
            crawl_max_pages=pages,
            crawl_max_depth=depth,
        ),
        message=(
            f"{url} accepted. Crawling up to {pages} pages of the site and indexing have started."
            if scope == "site"
            else f"{url} accepted. Crawling and indexing have started."
        ),
    )


async def _accept(
    db: AsyncSession,
    background: BackgroundTasks,
    source: KnowledgeSource,
    *,
    job: IngestionJob,
    message: str,
) -> dict:
    """Commits before scheduling: the job opens its own session and must find the row visible to it."""
    await db.commit()

    if await enqueue_ingestion(job) is None:
        logger.warning(
            "Source %s was not queued (no live worker, or Redis unreachable); "
            "ingesting on the request instead.", source.id
        )
        background.add_task(run_ingestion, job)

    return {
        "source_id": str(source.id),
        "status": source.status,
        "title": source.title,
        "message": message,
    }


async def _store_original(
    *, user_id: str, source_id: uuid.UUID, source_type: str, data: bytes, what: str
) -> str:
    try:
        return await store_original(
            user_id=user_id, source_id=source_id, source_type=source_type, data=data
        )
    except StorageError:
        logger.exception(
            "Could not store the original for %s; the upload was refused.", what,
            extra={"user_id": user_id},
        )
        raise HTTPException(
            status_code=503,
            detail=(
                "Storage is temporarily unavailable, so the file was not accepted. "
                "Nothing was saved — please try again in a moment."
            ),
        )
