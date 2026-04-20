"""No credentials are sent, every pass is linear-time, and the client shows it in a sandboxed iframe."""

from __future__ import annotations

import asyncio
import logging
import re
from html import escape as _escape_attribute

from app.core.security.url_guard import UNREACHABLE_MESSAGE, UrlGuardError
from app.core.security.guarded_fetch import fetch_guarded

logger = logging.getLogger(__name__)

__all__ = ["preview_page", "sanitize_html", "PreviewRefused"]


class PreviewRefused(Exception):
    """One refusal type for the route; the message is merchant-readable."""


PREVIEW_DEADLINE_SECONDS = 20.0

MAX_PREVIEW_CHARS = 2 * 1024 * 1024

_SCRIPT_OPEN = re.compile(r"<(script)\b", re.IGNORECASE)
_OBJECT_OPEN = re.compile(r"<(?:(object)|(embed)|(applet))\b", re.IGNORECASE)
_END_TAG = {
    name: re.compile(rf"</{name}\s*>", re.IGNORECASE)
    for name in ("script", "object", "embed", "applet")
}
_EVENT_HANDLER = re.compile(r"\son[a-z]+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", re.IGNORECASE)
# Possessive quantifier after '=' on purpose: a plain one backtracks (14 s on 62 KiB of spaces).
# This runs on the event loop, so every pass here must stay linear.
_JS_URL = re.compile(r"(\s(?:href|src|action|formaction)\s*=\s*+[\"']?)\s*javascript:[^\"'>\s]*", re.IGNORECASE)
_BASE_TAG = re.compile(r"<base\b[^>]*>", re.IGNORECASE)
_HEAD_OPEN = re.compile(r"<head", re.IGNORECASE)

_CSP_META = (
    '<meta http-equiv="Content-Security-Policy" '
    'content="default-src \'none\'; img-src https: data:; '
    "style-src https: 'unsafe-inline'; font-src https: data:; "
    "script-src 'none'; frame-src 'none'; form-action 'none'\">"
)


def sanitize_html(html: str, base_url: str) -> str:
    cleaned = _strip_elements(html, _SCRIPT_OPEN, ("script",), unclosed_to_end=True)
    cleaned = _strip_elements(
        cleaned, _OBJECT_OPEN, ("object", "embed", "applet"), unclosed_to_end=False,
    )
    cleaned = _EVENT_HANDLER.sub("", cleaned)
    cleaned = _JS_URL.sub(r"\1#blocked", cleaned)
    cleaned = _strip_base_tags(cleaned)

    # Injected after stripping so these tags survive; base_url is untrusted, so it is escaped.
    base = _escape_attribute(base_url, quote=True)
    return _after_head_tag(cleaned, f'<base href="{base}">{_CSP_META}')


def _strip_elements(
    html: str, opener: re.Pattern[str], names: tuple[str, ...], *, unclosed_to_end: bool,
) -> str:
    seen: dict[str, tuple[int, int] | None] = {}

    def next_close(kind: str, at: int) -> tuple[int, int] | None:
        if kind in seen:
            found = seen[kind]
            if found is None or found[0] >= at:
                return found
        if kind == "/>":
            start = html.find("/>", at)
            found = (start, start + 2) if start >= 0 else None
        else:
            match = _END_TAG[kind].search(html, at)
            found = match.span() if match else None
        seen[kind] = found
        return found

    kept: list[str] = []
    copied = 0
    scan = 0
    while (tag := opener.search(html, scan)) is not None:
        body = tag.end()
        closes = [
            span for span in (next_close("/>", body), next_close(names[tag.lastindex - 1], body))
            if span
        ]
        if closes:
            kept.append(html[copied:tag.start()])
            copied = scan = min(closes)[1]
        elif unclosed_to_end:
            kept.append(html[copied:tag.start()])
            copied = len(html)
            break
        else:
            scan = tag.start() + 1
    kept.append(html[copied:])
    return "".join(kept)


def _strip_base_tags(html: str) -> str:
    last = html.rfind(">")
    return _BASE_TAG.sub("", html[: last + 1]) + html[last + 1:]


def _after_head_tag(html: str, injection: str) -> str:
    head = _HEAD_OPEN.search(html)
    close = html.find(">", head.end()) if head else -1
    if close < 0:
        return injection + html
    return html[: close + 1] + injection + html[close + 1:]


async def preview_page(url: str) -> dict:
    try:
        async with asyncio.timeout(PREVIEW_DEADLINE_SECONDS):
            page = await fetch_guarded(url)
    except TimeoutError:
        logger.warning(
            "Preview fetch of %s abandoned at the %.0fs deadline.", url, PREVIEW_DEADLINE_SECONDS,
        )
        raise PreviewRefused(UNREACHABLE_MESSAGE) from None
    except UrlGuardError as exc:
        # merchant_message, not str(exc): the guard's diagnostic would turn this route into a private-network probe.
        raise PreviewRefused(exc.merchant_message) from exc

    if "html" not in (page.content_type or "").lower():
        raise PreviewRefused(
            f"That URL returned {page.content_type or 'no content type'}, not a web page."
        )

    text = page.text
    if len(text) > MAX_PREVIEW_CHARS:
        logger.info(
            "Preview of %s cut from %d to %d characters.", page.final_url, len(text), MAX_PREVIEW_CHARS,
        )
        text = text[:MAX_PREVIEW_CHARS]

    return {
        "html": sanitize_html(text, base_url=page.final_url),
        "final_url": page.final_url,
    }
