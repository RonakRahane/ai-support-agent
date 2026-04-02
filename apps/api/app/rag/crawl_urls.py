from __future__ import annotations

import re
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

_SKIP_EXTENSIONS = frozenset({
    ".pdf", ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".ico", ".zip",
    ".gz", ".tar", ".mp3", ".mp4", ".mov", ".avi", ".css", ".js", ".json",
    ".xml", ".rss", ".atom", ".woff", ".woff2", ".ttf", ".eot", ".csv",
    ".xls", ".xlsx", ".doc", ".docx", ".ppt", ".pptx", ".dmg", ".exe",
})
_SKIP_SEGMENTS = frozenset({
    "cart", "checkout", "checkouts", "account", "accounts", "login", "logout",
    "signin", "sign-in", "signup", "sign-up", "register", "password", "admin",
    "wp-admin", "wp-login.php", "search", "tag", "tags", "feed", "api",
})
_TRACKING_PARAMS = re.compile(r"^(utm_|fbclid$|gclid$|mc_cid$|mc_eid$|ref$|_ga$|yclid$|msclkid$)")


def normalise_url(href: str, base: str | None = None) -> str | None:
    if not href:
        return None
    candidate = href.strip()
    lowered = candidate.lower()
    if lowered.startswith(("mailto:", "tel:", "javascript:", "data:", "sms:", "#")):
        return None
    try:
        absolute = urljoin(base, candidate) if base else candidate
        parts = urlsplit(absolute)
        # parts.port parses lazily and raises on ports like :99999; inside the try one bad link cannot stop the crawl.
        port = parts.port
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return None

    host = parts.hostname.lower()
    if port and port != (443 if parts.scheme == "https" else 80):
        netloc = f"{host}:{port}"
    else:
        netloc = host

    path = parts.path or "/"
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/") or "/"

    kept = sorted(
        (key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not _TRACKING_PARAMS.match(key.lower())
    )
    query = urlencode(kept)
    return urlunsplit((parts.scheme.lower(), netloc, path, query, ""))


def registrable_host(url: str) -> str:
    host = (urlsplit(url).hostname or "").lower()
    return host.removeprefix("www.")


def same_site(url: str, start: str) -> bool:
    return registrable_host(url) == registrable_host(start) and bool(registrable_host(url))


def looks_like_content(url: str) -> bool:
    parts = urlsplit(url)
    path = parts.path.lower()
    last = path.rsplit("/", 1)[-1]
    if "." in last and any(last.endswith(ext) for ext in _SKIP_EXTENSIONS):
        return False
    segments = {segment for segment in path.split("/") if segment}
    if segments & _SKIP_SEGMENTS:
        return False
    query_keys = {key.lower() for key, _ in parse_qsl(parts.query)}
    return not query_keys & {"add-to-cart", "variant", "sort_by", "sort", "page", "filter", "q", "s"}
