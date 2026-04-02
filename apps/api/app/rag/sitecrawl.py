"""Every fetch goes through the URL guard."""

from __future__ import annotations

import asyncio
import html
import logging
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from urllib.parse import urlsplit, urlunsplit

from app.core.security.url_guard import UrlGuardError
from app.core.security.guarded_fetch import FetchedPage, fetch_guarded
from app.rag.page_reader import read_page
from app.rag.crawl_urls import looks_like_content, normalise_url, same_site

logger = logging.getLogger(__name__)

DEFAULT_MAX_PAGES = 300
DEFAULT_MAX_DEPTH = 4
DEFAULT_CONCURRENCY = 4
MIN_PAGE_CHARS = 120
MAX_SITEMAPS = 20
MAX_SITEMAP_URLS = 5000


@dataclass(frozen=True)
class RobotsRules:
    disallow: tuple[str, ...] = ()
    sitemaps: tuple[str, ...] = ()

    def allows(self, url: str) -> bool:
        path = urlsplit(url).path or "/"
        return not any(rule and path.startswith(rule) for rule in self.disallow)


def parse_robots(text: str) -> RobotsRules:
    disallow: list[str] = []
    sitemaps: list[str] = []
    applies = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            applies = value == "*"
        elif key == "sitemap" and value:
            sitemaps.append(value)
        elif key == "disallow" and applies and value:
            disallow.append(value.split("*", 1)[0].rstrip("$"))
    return RobotsRules(tuple(disallow), tuple(sitemaps))


_SITEMAP_LOC = re.compile(
    r"<loc>\s*(?:<!\[CDATA\[\s*([^<\]\s]+)\s*\]\]>|([^<\s]+))\s*</loc>",
    flags=re.IGNORECASE,
)


def parse_sitemap(xml: str) -> tuple[list[str], list[str]]:
    """(page_urls, child_sitemap_urls) from a sitemap; decodes entities because Shopify writes &amp;."""
    pages: list[str] = []
    children: list[str] = []
    is_index = "<sitemapindex" in xml[:2000].lower()
    for match in _SITEMAP_LOC.finditer(xml):
        cdata, escaped = match.group(1), match.group(2)
        loc = cdata.strip() if cdata is not None else html.unescape(escaped).strip()
        if not loc:
            continue
        (children if is_index else pages).append(loc)
        if len(pages) >= MAX_SITEMAP_URLS:
            break
    return pages, children


Fetcher = Callable[[str], Awaitable[FetchedPage]]
Progress = Callable[["CrawlStats"], Awaitable[None]]


@dataclass(frozen=True)
class CrawledPage:
    url: str
    title: str
    text: str
    depth: int


@dataclass
class CrawlStats:
    start_url: str
    max_pages: int
    found: int = 0
    fetched: int = 0
    indexed: int = 0
    skipped_empty: int = 0
    failed: int = 0
    from_sitemap: int = 0
    stopped: str = "exhausted"
    failures: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "scope": "site",
            "start_url": self.start_url,
            "max_pages": self.max_pages,
            "pages_found": self.found,
            "pages_fetched": self.fetched,
            "pages_indexed": self.indexed,
            "pages_empty": self.skipped_empty,
            "pages_failed": self.failed,
            "from_sitemap": self.from_sitemap,
            "stopped": self.stopped,
            "failures": self.failures[:20],
        }


async def _default_fetch(url: str) -> FetchedPage:
    return await fetch_guarded(url)


async def discover_sitemap_urls(start_url: str, fetch: Fetcher) -> tuple[list[str], RobotsRules]:
    origin = urlunsplit((urlsplit(start_url).scheme, urlsplit(start_url).netloc, "", "", ""))
    rules = RobotsRules()
    try:
        robots = await fetch(f"{origin}/robots.txt")
        rules = parse_robots(robots.text)
    except Exception as exc:  # noqa: BLE001 — a site without robots.txt is ordinary
        logger.info("No robots.txt for %s (%s)", origin, exc)

    queue = [*rules.sitemaps] or [f"{origin}/sitemap.xml"]
    seen_maps: set[str] = set()
    pages: list[str] = []
    while queue and len(seen_maps) < MAX_SITEMAPS:
        sitemap_url = queue.pop(0)
        if sitemap_url in seen_maps:
            continue
        seen_maps.add(sitemap_url)
        try:
            doc = await fetch(sitemap_url)
        except Exception as exc:  # noqa: BLE001
            logger.info("Sitemap %s unreadable (%s)", sitemap_url, exc)
            continue
        found, children = parse_sitemap(doc.text)
        pages.extend(found)
        queue.extend(child for child in children if same_site(child, start_url))
        if len(pages) >= MAX_SITEMAP_URLS:
            break
    return pages, rules


async def crawl_site(
    start_url: str,
    *,
    max_pages: int = DEFAULT_MAX_PAGES,
    max_depth: int = DEFAULT_MAX_DEPTH,
    concurrency: int = DEFAULT_CONCURRENCY,
    fetch: Fetcher | None = None,
    progress: Progress | None = None,
    use_sitemap: bool = True,
) -> tuple[list[CrawledPage], CrawlStats]:
    fetch = fetch or _default_fetch
    start = normalise_url(start_url)
    if not start:
        raise ValueError("The start address is not an http(s) URL.")
    max_pages = max(1, int(max_pages))
    stats = CrawlStats(start_url=start, max_pages=max_pages)

    rules = RobotsRules()
    seeds: list[str] = []
    if use_sitemap and max_pages > 1:
        seeds, rules = await discover_sitemap_urls(start, fetch)

    frontier: dict[str, int] = {start: 0}
    for raw in seeds:
        url = normalise_url(raw, start)
        if url and url not in frontier and same_site(url, start) and looks_like_content(url) and rules.allows(url):
            frontier[url] = 1
            stats.from_sitemap += 1
    stats.found = len(frontier)

    pages: list[CrawledPage] = []
    visited: set[str] = set()
    semaphore = asyncio.Semaphore(max(1, concurrency))
    order = list(frontier.items())
    cursor = 0

    async def fetch_one(url: str, depth: int) -> tuple[str, int, FetchedPage | None, str | None]:
        async with semaphore:
            try:
                return url, depth, await fetch(url), None
            except UrlGuardError as exc:
                # exc.reason can name a private address; the merchant only ever sees merchant_message.
                logger.warning("Site crawl could not fetch %r: %s", url, exc.reason)
                return url, depth, None, exc.merchant_message
            except Exception as exc:  # noqa: BLE001 — one bad page must not end the crawl
                return url, depth, None, f"{type(exc).__name__}: {str(exc)[:160]}"

    while cursor < len(order) and stats.fetched < max_pages:
        batch: list[tuple[str, int]] = []
        while cursor < len(order) and len(batch) < concurrency and stats.fetched + len(batch) < max_pages:
            url, depth = order[cursor]
            cursor += 1
            if url in visited:
                continue
            visited.add(url)
            batch.append((url, depth))
        if not batch:
            break

        results = await asyncio.gather(*(fetch_one(url, depth) for url, depth in batch))
        for url, depth, page, error in results:
            stats.fetched += 1
            if page is None:
                stats.failed += 1
                stats.failures.append({"url": url, "reason": error})
                continue
            if "html" not in (page.content_type or "").lower() and "xml" not in (page.content_type or "").lower():
                reader_text, reader_title, hrefs, base = page.text.strip(), url, [], None
                noindex = False
            else:
                reader = read_page(page.text)
                reader_text, reader_title, hrefs, base = reader.text, reader.title or url, reader.hrefs, reader.base_href
                noindex = reader.noindex

            if depth < max_depth:
                resolve_against = base or page.final_url or url
                for href in hrefs:
                    link = normalise_url(href, resolve_against)
                    if (
                        link and link not in frontier and same_site(link, start)
                        and looks_like_content(link) and rules.allows(link)
                    ):
                        frontier[link] = depth + 1
                        order.append((link, depth + 1))
            stats.found = len(frontier)

            if noindex or len(reader_text) < MIN_PAGE_CHARS:
                stats.skipped_empty += 1
            else:
                pages.append(CrawledPage(url=url, title=reader_title, text=reader_text, depth=depth))
                stats.indexed += 1

        if progress is not None:
            await progress(stats)

    if cursor < len(order) and any(url not in visited for url, _ in order[cursor:]) and stats.fetched >= max_pages:
        stats.stopped = "max_pages"
    return pages, stats
