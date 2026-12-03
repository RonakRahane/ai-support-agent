from __future__ import annotations

import logging

import httpx

from app.config import get_settings
from app.rag.page_reader import collapse_doubled_glyphs, read_page
from app.core.security.url_guard import UrlGuardError, resolve_and_pin
from app.core.security.guarded_fetch import FetchedPage, fetch_guarded

logger = logging.getLogger(__name__)

FIRECRAWL_ENDPOINT = "https://api.firecrawl.dev/v2/scrape"
FIRECRAWL_TIMEOUT_SECONDS = 25.0

FIRECRAWL_SETTLE_MS = 2000

MIN_USEFUL_CHARS = 30


class CrawlRefused(Exception):
    """A crawl that is refused or fails; the text is merchant-facing, never the internal guard reason."""


async def crawl_website_url(url: str, *, resolver=None, transport=None) -> dict:
    settings = get_settings()

    # resolve_and_pin guards both providers: a Firecrawl failure falls through to the native fetch.
    try:
        target = await resolve_and_pin(url, resolver=resolver)
    except UrlGuardError as exc:
        logger.warning("Refusing to crawl %r: %s", url, exc.reason)
        raise CrawlRefused(exc.merchant_message) from exc

    logger.info("Crawling %r (pinned %s)", target.url, target.ip)

    if settings.FIRECRAWL_API_KEY:
        markdown = await _try_firecrawl(target.url, settings.FIRECRAWL_API_KEY)
        if markdown is not None:
            return markdown

    logger.info("Crawling %r via native fallback...", target.url)
    try:
        page = await fetch_guarded(target.url, resolver=resolver, transport=transport)
    except UrlGuardError as exc:
        logger.warning("Native crawl of %r failed: %s", url, exc.reason)
        raise CrawlRefused(exc.merchant_message) from exc

    extracted_text, title = native_page_text(page)

    if not extracted_text or len(extracted_text) < MIN_USEFUL_CHARS:
        raise CrawlRefused("Could not extract readable text content from the URL")

    return {
        "content": extracted_text,
        "title": title,
        "provider": "native_fallback",
        "success": True,
    }


def native_page_text(page: FetchedPage) -> tuple[str, str]:
    content_type = (page.content_type or "").lower()
    if "html" not in content_type and "xml" not in content_type:
        return collapse_doubled_glyphs(page.text.strip()), page.final_url
    reader = read_page(page.text)
    return reader.text, reader.title or page.final_url


async def _try_firecrawl(url: str, api_key: str) -> dict | None:
    try:
        logger.info("Crawling %r via Firecrawl API...", url)
        async with httpx.AsyncClient(timeout=FIRECRAWL_TIMEOUT_SECONDS) as client:
            resp = await client.post(
                FIRECRAWL_ENDPOINT,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "url": url,
                    "formats": ["markdown"],
                    "onlyMainContent": True,
                    "waitFor": FIRECRAWL_SETTLE_MS,
                    "excludeTags": ["script", "style", "noscript", "svg", "canvas", "template"],
                },
            )

            if resp.status_code == 200:
                res_json = resp.json()
                if res_json.get("success"):
                    data = res_json.get("data", {})
                    markdown_text = (data.get("markdown") or "").strip()
                    metadata = data.get("metadata", {})
                    page_title = metadata.get("title") or url

                    markdown_text = collapse_doubled_glyphs(markdown_text)
                    if markdown_text and len(markdown_text) > MIN_USEFUL_CHARS:
                        logger.info(
                            "✓ Firecrawl crawl succeeded for %r (%d chars)",
                            url, len(markdown_text),
                        )
                        return {
                            "content": markdown_text,
                            "title": page_title,
                            "provider": "firecrawl",
                            "success": True,
                        }
            logger.warning(
                "Firecrawl API returned status %d: %s. Falling back to native HTTP...",
                resp.status_code, resp.text[:150],
            )
    except Exception as exc:
        logger.warning("Firecrawl API failed (%s). Falling back to native HTTP...", exc)

    return None
