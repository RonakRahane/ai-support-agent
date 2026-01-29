from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urljoin

import httpx

from app.core.security.url_guard import (
    MAX_RESPONSE_BYTES,
    BlockedURLError,
    MalformedURLError,
    PinnedTarget,
    Resolver,
    ResponseTooLargeError,
    UnsupportedContentTypeError,
    UpstreamStatusError,
    UrlGuardError,
    resolve_and_pin,
)

MAX_REDIRECTS = 3


MAX_DECOMPRESSION_RATIO = 100

CONNECT_TIMEOUT_SECONDS = 5.0
READ_TIMEOUT_SECONDS = 15.0

# No application/pdf: PDFs fetched by URL would skip the upload route's file-type and page checks.
ALLOWED_CONTENT_TYPES = frozenset({
    "text/html",
    "text/plain",
    "text/markdown",
    "text/xml",
    "application/xhtml+xml",
    "application/xml",
})


@dataclass(frozen=True)
class FetchedPage:
    body: bytes
    text: str
    final_url: str
    content_type: str
    ip: str


async def fetch_guarded(
    raw_url: str,
    *,
    resolver: Resolver | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> FetchedPage:
    """Redirects are followed here, re-checked per hop; follow_redirects=False is load-bearing (tested)."""
    timeout = httpx.Timeout(READ_TIMEOUT_SECONDS, connect=CONNECT_TIMEOUT_SECONDS)
    current = (raw_url or "").strip()
    seen: list[str] = []

    async with httpx.AsyncClient(
        follow_redirects=False, timeout=timeout, transport=transport,
    ) as client:
        for hop in range(MAX_REDIRECTS + 1):
            target = await resolve_and_pin(current, resolver=resolver)
            seen.append(target.url)

            try:
                async with client.stream(
                    "GET",
                    target.connect_url,
                    headers=target.request_headers,
                    extensions={"sni_hostname": target.host},
                ) as response:
                    if response.is_redirect:
                        location = response.headers.get("location", "")
                        if not location:
                            raise BlockedURLError(
                                f"{target.url} answered {response.status_code} "
                                "with no Location"
                            )
                        current = urljoin(target.url, location.strip())
                        if hop == MAX_REDIRECTS:
                            raise BlockedURLError(
                                f"redirect chain exceeded {MAX_REDIRECTS} hops: {seen}"
                            )
                        continue

                    _reject_bad_status(target, response)
                    content_type = _checked_content_type(target, response)
                    body = await _read_within_cap(target, response)

                    return FetchedPage(
                        body=body,
                        text=_decode(body, response),
                        final_url=target.url,
                        content_type=content_type,
                        ip=target.ip,
                    )
            except UrlGuardError:
                raise
            except httpx.InvalidURL as exc:
                raise MalformedURLError(f"httpx refused {target.url!r}: {exc}") from exc
            except httpx.HTTPError as exc:
                raise BlockedURLError(
                    f"fetching {target.url} (pinned {target.ip}) failed: {exc!r}"
                ) from exc

    raise BlockedURLError(f"redirect chain exceeded {MAX_REDIRECTS} hops: {seen}")


def _reject_bad_status(target: PinnedTarget, response: httpx.Response) -> None:
    if response.status_code < 400:
        return
    raise UpstreamStatusError(
        f"{target.url} returned HTTP {response.status_code}",
        merchant_message=(
            f"That page returned HTTP {response.status_code}. Check the URL is "
            "correct and the page is public."
        ),
    )


def _checked_content_type(target: PinnedTarget, response: httpx.Response) -> str:
    raw = response.headers.get("content-type", "")
    media_type = raw.split(";", 1)[0].strip().lower()
    if media_type not in ALLOWED_CONTENT_TYPES:
        raise UnsupportedContentTypeError(
            f"{target.url} served content-type {raw!r}"
        )
    return media_type


async def _read_within_cap(target: PinnedTarget, response: httpx.Response) -> bytes:
    declared = response.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_RESPONSE_BYTES:
        raise ResponseTooLargeError(
            f"{target.url} declared content-length {declared}"
        )

    chunks: list[bytes] = []
    received = 0

    async for chunk in response.aiter_bytes():
        received += len(chunk)
        if received > MAX_RESPONSE_BYTES:
            on_wire = max(response.num_bytes_downloaded, 1)
            raise ResponseTooLargeError(
                f"{target.url} exceeded {MAX_RESPONSE_BYTES} bytes after "
                f"{received} decoded from {on_wire} on the wire "
                f"(ratio {received / on_wire:.0f}:1)"
            )
        chunks.append(chunk)

    on_wire = response.num_bytes_downloaded
    if on_wire and received / on_wire > MAX_DECOMPRESSION_RATIO:
        raise ResponseTooLargeError(
            f"{target.url} inflated {received / on_wire:.0f}:1 "
            f"({on_wire} → {received} bytes), over the "
            f"{MAX_DECOMPRESSION_RATIO}:1 limit"
        )

    return b"".join(chunks)


def _decode(body: bytes, response: httpx.Response) -> str:
    encoding = response.charset_encoding or "utf-8"
    try:
        return body.decode(encoding, errors="replace")
    except LookupError:
        return body.decode("utf-8", errors="replace")
