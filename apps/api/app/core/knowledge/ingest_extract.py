from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.knowledge.ingest_job import IngestionJob
from app.core.knowledge.sources import checksum_of, load_original
from app.core.storage import ObjectNotFound
from app.rag import pdf_thread
from app.rag.chunker import chunk_pages
from app.rag.crawler import CrawlRefused, crawl_website_url
from app.rag.parser import OK as OK_STATUS
from app.rag.parser import describe_pages, parse_pdf, parse_text, unreadable_page_numbers
from app.rag.sitecrawl import DEFAULT_MAX_DEPTH, DEFAULT_MAX_PAGES, CrawlStats, crawl_site

logger = logging.getLogger(__name__)


CHUNK_SIZE = 2000
CHUNK_OVERLAP = 200


CrawlProgress = Callable[[CrawlStats], Awaitable[None]]


@dataclass
class _Extraction:
    pages: list[dict]
    title: str
    source_url: str | None = None
    chunk_metadata: dict = field(default_factory=dict)
    checksum: str | None = None
    chunk_per_page: bool = False
    crawl_stats: dict | None = None
    # Set for an uploaded original (its file size); None means the source is sized by its text.
    size_bytes: int | None = None


_NO_TEXT = {
    "pdf": (
        "No text could be extracted. Scanned PDFs need OCR, which is not enabled yet — "
        "re-upload a text-based PDF or paste the content directly."
    ),
    "url": (
        "The page was fetched but contained no readable text. Pages that render their "
        "content with JavaScript often look empty to a crawler — paste the text instead."
    ),
    "text": "The text was empty once whitespace was removed.",
    "shopify": (
        "Shopify returned this document with no readable content. Check it "
        "still has text in your Shopify admin, then refresh the store."
    ),
}
_SCANNED_PDF = (
    "{pages} {verb} no extractable text. This looks like a scanned document — "
    "OCR is required to read it, and is not enabled on this deployment. "
    "Re-upload a text-based PDF or paste the content directly."
)
_UNREADABLE_PDF = (
    "The PDF could not be read. It may be corrupt or password-protected — "
    "open it locally to confirm, then re-upload."
)
_ORIGINAL_GONE = (
    "The uploaded file is no longer available to re-read, so it could not be "
    "processed. Delete this source and upload the file again."
)


class _Unreadable(Exception):
    """Extraction failed for a reason already phrased for the merchant."""


def _chunk_extraction(extraction: _Extraction, *, source_id: str) -> list[dict]:
    if not extraction.chunk_per_page:
        return chunk_pages(
            extraction.pages, chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP, source_id=source_id,
        )
    chunks: list[dict] = []
    for page in extraction.pages:
        for chunk in chunk_pages([page], chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP, source_id=source_id):
            meta = page.get("metadata") or {}
            chunk.setdefault("metadata", {}).update({
                "url": meta.get("url"),
                "title": meta.get("title"),
                "page": page.get("page"),
                "page_end": page.get("page"),
            })
            chunks.append(chunk)
    return chunks


def _no_text_reason(job: IngestionJob, pages: list[dict]) -> str:
    if job.source_type == "pdf":
        unreadable = unreadable_page_numbers(pages)
        if unreadable:
            described = describe_pages(unreadable)
            single = len(unreadable) == 1
            return _SCANNED_PDF.format(
                pages=f"{'Page' if single else 'Pages'} {described}",
                verb="contains" if single else "contain",
            )

    return _NO_TEXT.get(job.source_type, _NO_TEXT["text"])


async def _extract(
    db: AsyncSession, job: IngestionJob, progress: CrawlProgress | None = None,
) -> _Extraction:
    if job.source_type == "shopify":
        return await _extract_store_knowledge(db, job)

    if job.source_type == "url" and job.crawl_scope == "site":
        return await _extract_site(job, progress)

    if job.source_type == "url":
        try:
            result = await crawl_website_url(job.url or "")
        except CrawlRefused as exc:
            raise _Unreadable(f"Could not fetch {job.url}: {str(exc).rstrip('.')}.") from exc
        except Exception as exc:
            raise _Unreadable(
                f"Could not fetch {job.url}: {str(exc).rstrip('.')}. "
                "Check the page is public and reachable."
            ) from exc

        content = result.get("content") or ""
        title = result.get("title") or job.url or job.title
        provider = result.get("provider", "native_fallback")
        return _Extraction(
            pages=parse_text(content, title=title),
            title=title,
            source_url=job.url,
            chunk_metadata={"provider": provider, "url": job.url},
            checksum=checksum_of(content) if content else None,
        )

    data = await _fetch_original(job)

    if job.source_type == "pdf":
        try:
            # The single PyMuPDF thread, never to_thread: two threads in MuPDF can crash the process.
            pages = await pdf_thread.run(parse_pdf, data, job.title)
        except Exception as exc:
            raise _Unreadable(_UNREADABLE_PDF) from exc
        return _Extraction(pages=pages, title=job.title, size_bytes=len(data))

    raw = data.decode("utf-8", errors="ignore")
    return _Extraction(pages=parse_text(raw, title=job.title), title=job.title, size_bytes=len(data))


async def _extract_site(job: IngestionJob, progress: CrawlProgress | None) -> _Extraction:
    max_pages = job.crawl_max_pages or DEFAULT_MAX_PAGES
    max_depth = job.crawl_max_depth or DEFAULT_MAX_DEPTH
    try:
        crawled, stats = await crawl_site(job.url or "", max_pages=max_pages, max_depth=max_depth, progress=progress)
    except ValueError as exc:
        raise _Unreadable(f"Could not crawl {job.url}: {exc}") from exc

    if not crawled:
        detail = (
            f"{stats.fetched} page(s) were fetched and none had readable text"
            if stats.fetched
            else "nothing could be fetched"
        )
        first = stats.failures[0]["reason"] if stats.failures else None
        raise _Unreadable(
            f"Could not index {job.url}: {detail}"
            + (f" ({first})" if first else "")
            + ". Check the site is public and its pages are not rendered only with JavaScript."
        )

    pages = [
        {
            "page": index + 1,
            "text": page.text,
            "status": OK_STATUS,
            "metadata": {
                "source": "website",
                "title": page.title,
                "url": page.url,
                "page": index + 1,
                "total_pages": len(crawled),
                "status": OK_STATUS,
            },
        }
        for index, page in enumerate(crawled)
    ]
    site_title = crawled[0].title or job.url or job.title
    return _Extraction(
        pages=pages,
        title=site_title,
        source_url=job.url,
        chunk_metadata={"provider": "site_crawl", "start_url": job.url},
        checksum=checksum_of("\n".join(page.text for page in crawled)),
        chunk_per_page=True,
        crawl_stats=stats.to_dict(),
    )


async def _extract_store_knowledge(db: AsyncSession, job: IngestionJob) -> _Extraction:
    from app.integrations.shopify.knowledge import (
        StoreKnowledgeUnavailable,
        fetch_store_document,
    )

    try:
        document = await fetch_store_document(
            db, user_id=job.user_id, locator=job.url or ""
        )
    except StoreKnowledgeUnavailable as exc:
        raise _Unreadable(str(exc)) from exc

    return _Extraction(
        pages=parse_text(document.text, title=document.title),
        title=document.title,
        source_url=document.source_url,
        chunk_metadata=document.metadata,
        checksum=checksum_of(document.text),
    )


async def _fetch_original(job: IngestionJob) -> bytes:
    try:
        return await load_original(job.original_key)
    except ObjectNotFound as exc:
        logger.error(
            "Source %s points at %r, which is not in the object store.",
            job.source_id, job.original_key,
        )
        raise _Unreadable(_ORIGINAL_GONE) from exc
