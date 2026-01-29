"""guarded_fetch follows redirects itself and re-checks every hop; blocked fetches share one message."""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from dataclasses import dataclass
from typing import Awaitable, Callable
from urllib.parse import urlsplit

from app.core.security.blocked_networks import blocked_reason


ALLOWED_SCHEMES = ("http", "https")

ALLOWED_PORTS = frozenset({80, 443, 8080, 8443})


MAX_RESPONSE_BYTES = 10 * 1024 * 1024


BLOCKED_HOSTNAMES = frozenset({
    "localhost",
    "localhost.localdomain",
    "ip6-localhost",
    "ip6-loopback",
    "metadata",
    "metadata.google.internal",
    "instance-data",
    "instance-data.ec2.internal",
})
BLOCKED_HOST_SUFFIXES = (
    ".localhost",
    ".local",
    ".internal",
    ".intranet",
    ".home.arpa",
    ".onion",
)

USER_AGENT = (
    "Mozilla/5.0 (compatible; AI-Support-Crawler/1.0; +knowledge-base ingestion)"
)


UNREACHABLE_MESSAGE = (
    "We could not reach that page. Check that the URL is a public web page "
    "that anyone can open in a browser."
)


class UrlGuardError(Exception):
    merchant_message = UNREACHABLE_MESSAGE

    def __init__(self, reason: str, merchant_message: str | None = None):
        super().__init__(reason)
        self.reason = reason
        if merchant_message is not None:
            self.merchant_message = merchant_message


class MalformedURLError(UrlGuardError):
    merchant_message = (
        "That does not look like a web address. Enter a full URL starting with "
        "http:// or https://."
    )


class BlockedURLError(UrlGuardError):
    """Blocked and unreachable look identical to merchants, or the crawler becomes a port scanner."""


class ResponseTooLargeError(UrlGuardError):
    merchant_message = (
        f"That page is too large to index (limit "
        f"{MAX_RESPONSE_BYTES // (1024 * 1024)} MB)."
    )


class UnsupportedContentTypeError(UrlGuardError):
    merchant_message = (
        "That URL is not a web page. Only HTML and plain-text pages can be "
        "indexed — upload a file instead."
    )


class UpstreamStatusError(UrlGuardError):
    """The page answered, with an error status."""


Resolver = Callable[[str, int], Awaitable[list[str]]]


@dataclass(frozen=True)
class UrlShape:
    url: str
    scheme: str
    host: str
    port: int
    is_ip_literal: bool


@dataclass(frozen=True)
class PinnedTarget:
    url: str
    connect_url: str
    host: str
    port: int
    ip: str
    scheme: str

    @property
    def request_headers(self) -> dict[str, str]:
        return {"Host": self._host_header, "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9"}

    @property
    def _host_header(self) -> str:
        default = 443 if self.scheme == "https" else 80
        return self.host if self.port == default else f"{self.host}:{self.port}"


def check_url_shape(raw_url: str) -> UrlShape:
    url = (raw_url or "").strip()
    if not url:
        raise MalformedURLError("empty URL")

    if any(c in url for c in ("\n", "\r", "\t", " ")) or any(
        ord(c) < 0x20 or ord(c) == 0x7F for c in url
    ):
        raise MalformedURLError("URL contains whitespace or control characters")

    try:
        parts = urlsplit(url)
    except ValueError:
        raise MalformedURLError("URL could not be parsed") from None
    scheme = parts.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        raise MalformedURLError(f"scheme {scheme!r} is not http or https")

    if parts.username or parts.password:
        # http://expected.example@127.0.0.1/ reads as one host but connects to another; pages need no credentials.
        raise MalformedURLError("URL carries embedded credentials")

    hostname = parts.hostname
    if not hostname:
        raise MalformedURLError("URL has no host")

    host = _idna(hostname)

    try:
        port = parts.port
    except ValueError:
        raise MalformedURLError("URL has an invalid port")
    port = port or (443 if scheme == "https" else 80)
    if port not in ALLOWED_PORTS:
        raise MalformedURLError(
            f"port {port} is not one of {sorted(ALLOWED_PORTS)}"
        )

    if host in BLOCKED_HOSTNAMES or host.endswith(BLOCKED_HOST_SUFFIXES):
        raise BlockedURLError(f"hostname {host!r} names a local or internal network")

    is_literal = False
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    if literal is not None:
        is_literal = True
        reason = blocked_reason(literal)
        if reason:
            raise BlockedURLError(reason)

    return UrlShape(url=url, scheme=scheme, host=host, port=port, is_ip_literal=is_literal)


def _idna(hostname: str) -> str:
    host = hostname.strip(".").lower()
    if not host:
        raise MalformedURLError("URL has no host")
    if host.isascii():
        return host
    try:
        return host.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise MalformedURLError(f"hostname is not encodable as IDNA: {exc}") from exc


async def _system_resolver(host: str, port: int) -> list[str]:
    loop = asyncio.get_running_loop()
    infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return [info[4][0] for info in infos]


async def resolve_and_pin(raw_url: str, *, resolver: Resolver | None = None) -> PinnedTarget:
    """Refuses unless every resolved address is public, and returns the one IP callers must connect to."""
    shape = check_url_shape(raw_url)
    resolve = resolver or _system_resolver

    if shape.is_ip_literal:
        addresses = [shape.host]
    else:
        try:
            addresses = await resolve(shape.host, shape.port)
        except UrlGuardError:
            raise
        except Exception as exc:
            raise BlockedURLError(f"could not resolve {shape.host!r}: {exc!r}") from exc

        if not addresses:
            raise BlockedURLError(f"{shape.host!r} resolved to no addresses")

    for address in addresses:
        reason = blocked_reason(address)
        if reason:
            raise BlockedURLError(
                f"{shape.host!r} resolved to {len(addresses)} address(es), "
                f"refused on {reason}"
            )

    # Pinning drops httpx's happy-eyeballs, so prefer IPv4: an AAAA answer without IPv6 egress would pin a dead address.
    pinned = str(_prefer_v4(addresses)).split("%", 1)[0]
    literal = ipaddress.ip_address(pinned)
    authority = f"[{pinned}]" if literal.version == 6 else pinned

    parts = urlsplit(shape.url)
    path = parts.path or "/"
    if parts.query:
        path = f"{path}?{parts.query}"

    return PinnedTarget(
        url=shape.url,
        connect_url=f"{shape.scheme}://{authority}:{shape.port}{path}",
        host=shape.host,
        port=shape.port,
        ip=pinned,
        scheme=shape.scheme,
    )


def _prefer_v4(addresses: list[str]) -> str:
    for address in addresses:
        try:
            if ipaddress.ip_address(str(address).split("%", 1)[0]).version == 4:
                return address
        except ValueError:
            continue
    return addresses[0]
