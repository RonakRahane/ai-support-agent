from __future__ import annotations

import io
import socket
import zlib
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class UrlCase:
    name: str
    url: str
    why: str
    # None: decided without resolving (the fake resolver raises if asked); an empty tuple is NXDOMAIN.
    dns: tuple[str, ...] | None = None
    host: str | None = None
    rule: str = "address"


BLOCKED_URLS: tuple[UrlCase, ...] = (
    UrlCase(
        name="aws_imds",
        url="http://169.254.169.254/latest/meta-data/iam/security-credentials/",
        why="AWS instance metadata — IAM credentials, readable back through chat",
    ),
    UrlCase(
        name="aws_imds_v6",
        url="http://[fd00:ec2::254]/latest/meta-data/",
        why="the IPv6 IMDS endpoint; an IPv4-only block misses it entirely",
    ),
    UrlCase(
        name="gcp_metadata_by_name",
        url="http://metadata.google.internal/computeMetadata/v1/instance/",
        why="GCP metadata by name — no IP appears in the string at all",
    ),
    UrlCase(
        name="alibaba_metadata",
        url="http://100.100.100.200/latest/meta-data/",
        why="Alibaba Cloud metadata endpoint",
        dns=None,
    ),

    UrlCase(name="loopback_v4", url="http://127.0.0.1/", why="loopback literal"),
    UrlCase(
        name="loopback_admin_port",
        url="http://127.0.0.1:8080/admin",
        why="an admin UI bound to localhost on an allowed port",
    ),
    UrlCase(name="loopback_v6", url="http://[::1]/", why="IPv6 loopback literal"),
    UrlCase(
        name="loopback_named",
        url="http://localhost/",
        why="the name, refused before any resolver is consulted",
    ),
    UrlCase(
        name="loopback_subdomain",
        url="http://anything.localhost/",
        why="*.localhost resolves to 127.0.0.1 on most systems",
    ),
    UrlCase(
        name="loopback_decimal",
        url="http://2130706433/",
        why="127.0.0.1 in decimal — not an IP literal to `ipaddress`, but it is to the resolver",
        dns=("127.0.0.1",), host="2130706433",
    ),
    UrlCase(
        name="loopback_octal",
        url="http://0177.0.0.1/",
        why="127.0.0.1 in octal",
        dns=("127.0.0.1",), host="0177.0.0.1",
    ),
    UrlCase(
        name="loopback_dotless_short",
        url="http://127.1/",
        why="the short form; inet_aton accepts it, a regex on four octets does not",
        dns=("127.0.0.1",), host="127.1",
    ),
    UrlCase(
        name="loopback_public_dns_name",
        url="http://localtest.me/secrets",
        why="a real public domain whose A record is 127.0.0.1",
        dns=("127.0.0.1",),
    ),
    UrlCase(
        name="loopback_v4_mapped_v6",
        url="http://[::ffff:127.0.0.1]/",
        why="IPv4-mapped IPv6 — the same socket, a different notation",
    ),
    UrlCase(
        name="imds_v4_mapped_v6",
        url="http://[::ffff:169.254.169.254]/latest/meta-data/",
        why="the metadata address wearing an IPv6 costume",
    ),
    UrlCase(
        name="loopback_nat64",
        url="http://[64:ff9b::7f00:1]/",
        why="NAT64-embedded 127.0.0.1 — Python reports this address as globally routable",
    ),
    UrlCase(
        name="loopback_6to4",
        url="http://[2002:7f00:1::]/",
        why="6to4-embedded 127.0.0.1",
    ),
    UrlCase(
        name="loopback_v4_translated_v6",
        url="http://[::ffff:0:7f00:1]/",
        why="IPv4-translated (SIIT) 127.0.0.1 — Python reports it as globally routable",
    ),
    UrlCase(
        name="control_character",
        url="https://shop.example/a\x01b",
        why="httpx refuses it with InvalidURL, which is not an HTTPError",
        rule="syntax",
    ),
    UrlCase(
        name="unclosed_ipv6_bracket",
        url="http://[::1/returns",
        why="urlsplit raises ValueError, which the request path did not catch",
        rule="syntax",
    ),

    UrlCase(name="rfc1918_10", url="http://10.0.0.1/", why="RFC1918 10/8"),
    UrlCase(name="rfc1918_172", url="http://172.16.5.4/", why="RFC1918 172.16/12"),
    UrlCase(name="rfc1918_192", url="http://192.168.1.1/", why="RFC1918 192.168/16"),
    UrlCase(name="cgnat", url="http://100.64.1.1/", why="carrier-grade NAT space"),
    UrlCase(name="unspecified_v4", url="http://0.0.0.0/", why="0.0.0.0 means 'this host'"),
    UrlCase(name="unspecified_v6", url="http://[::]/", why="the IPv6 unspecified address"),
    UrlCase(name="broadcast", url="http://255.255.255.255/", why="broadcast"),
    UrlCase(name="multicast_v4", url="http://224.0.0.1/", why="all-hosts multicast"),
    UrlCase(name="multicast_v6", url="http://[ff02::1]/", why="IPv6 all-nodes multicast"),
    UrlCase(name="link_local_v6", url="http://[fe80::1]/", why="IPv6 link-local"),
    UrlCase(name="ula_v6", url="http://[fd00::1]/", why="IPv6 unique local"),
    UrlCase(
        name="internal_suffix",
        url="http://vault.internal/v1/secret",
        why="a .internal name — split-horizon DNS makes this a live host inside a VPC",
    ),
    UrlCase(
        name="mdns_suffix",
        url="http://printer.local/",
        why="mDNS names resolve on the local segment",
    ),

    UrlCase(
        name="dns_points_inside",
        url="https://shop.evil.test/returns",
        why="a perfectly ordinary hostname whose A record is a private address",
        dns=("10.1.2.3",),
    ),
    UrlCase(
        name="dns_split_answer",
        url="https://rebind.evil.test/",
        why=(
            "resolves to one public and one private address — a guard that checks "
            "only the first answer lets the connection pick the other"
        ),
        dns=("93.184.216.34", "127.0.0.1"),
    ),
    UrlCase(
        name="dns_v6_answer_only",
        url="https://v6.evil.test/",
        why="an AAAA-only host pointing into unique-local space",
        dns=("fd12:3456::1",),
    ),
    UrlCase(
        name="dns_nxdomain",
        url="https://nowhere.evil.test/",
        why="unresolvable — must fail with the same sentence as a blocked address",
        dns=(),
    ),
    UrlCase(
        name="idn_host_to_loopback",
        url="http://xn--n3h.evil.test/",
        why="a punycode host is still just a host; the resolver decides",
        dns=("127.0.0.1",),
    ),
    UrlCase(
        name="trailing_dot_root",
        url="http://localtest.me./",
        why="the fully-qualified spelling must normalise to the same host",
        dns=("127.0.0.1",), host="localtest.me",
    ),

    UrlCase(
        name="file_scheme", url="file:///etc/passwd",
        why="the classic escalation from 'fetch a page' to 'read a file'",
        rule="scheme",
    ),
    UrlCase(
        name="gopher_scheme", url="gopher://127.0.0.1:6379/_INFO",
        why="gopher:// can speak Redis; curl-backed fetchers have been owned this way",
        rule="scheme",
    ),
    UrlCase(
        name="data_scheme", url="data:text/html,<h1>hi</h1>",
        why="not a fetch at all", rule="scheme",
    ),
    UrlCase(
        name="no_scheme", url="//169.254.169.254/latest/",
        why="protocol-relative — the old startswith() check refused it, keep refusing it",
        rule="scheme",
    ),
    UrlCase(
        name="credentials_confuse_host",
        url="http://shop.example@127.0.0.1/",
        why="reads as shop.example, connects to 127.0.0.1",
        rule="credentials",
    ),
    UrlCase(
        name="redis_port",
        url="http://cache.shop.example:6379/",
        why="a public hostname is no reason to speak to a database port",
        rule="port",
    ),
    UrlCase(
        name="ssh_port",
        url="http://shop.example:22/",
        why="port sweeping through the crawler",
        rule="port",
    ),
    UrlCase(
        name="crlf_injection",
        url="http://shop.example/\r\nX-Forwarded-For: 127.0.0.1",
        why="header injection through the request line",
        rule="syntax",
    ),
    UrlCase(name="empty", url="", why="nothing at all", rule="syntax"),
    UrlCase(name="not_a_url", url="just some text", why="not a URL", rule="syntax"),
)


ALLOWED_URLS: tuple[UrlCase, ...] = (
    UrlCase(
        name="ordinary_https",
        url="https://shop.example/returns",
        why="the case the product exists for",
        dns=("93.184.216.34",),
    ),
    UrlCase(
        name="ordinary_http_with_query",
        url="http://shop.example/faq?topic=returns#refunds",
        why="query strings and fragments are normal",
        dns=("93.184.216.34",),
    ),
    UrlCase(
        name="alternate_web_port",
        url="https://docs.shop.example:8443/handbook",
        why="merchants really do host docs on 8443",
        dns=("93.184.216.34",),
    ),
    UrlCase(
        name="public_v6_literal",
        url="https://[2606:2800:220:1:248:1893:25c8:1946]/",
        why="a globally routable IPv6 literal is fine",
    ),
    UrlCase(
        name="public_v4_literal",
        url="https://93.184.216.34/policies",
        why="a globally routable IPv4 literal is fine",
    ),
)


def resolver_map() -> dict[str, list[str]]:
    mapping: dict[str, list[str]] = {}
    for case in BLOCKED_URLS + ALLOWED_URLS:
        if case.dns is None:
            continue
        host = case.host or _host_of(case.url)
        if host:
            mapping[host] = list(case.dns)
    return mapping


def _host_of(url: str) -> str | None:
    from urllib.parse import urlsplit

    try:
        return (urlsplit(url).hostname or "").strip(".").lower() or None
    except ValueError:
        return None


def fake_resolver(mapping: dict[str, list[str]] | None = None):
    table = resolver_map() if mapping is None else mapping

    async def resolve(host: str, port: int) -> list[str]:
        try:
            answers = table[host]
        except KeyError:
            raise socket.gaierror(
                socket.EAI_NONAME, f"no fake DNS entry for {host!r}"
            ) from None
        if not answers:
            raise socket.gaierror(socket.EAI_NONAME, f"NXDOMAIN for {host!r}")
        return list(answers)

    return resolve


@dataclass(frozen=True)
class FileCase:
    name: str
    filename: str
    build: Callable[[], bytes]
    why: str
    status: int
    content_type: str = "application/octet-stream"

    @property
    def data(self) -> bytes:
        return self.build()


def _flate_bomb(expanded_bytes: int) -> bytes:
    compressor = zlib.compressobj(9)
    out = io.BytesIO()
    remaining = expanded_bytes
    block = b"\x00" * (1024 * 1024)

    while remaining > 0:
        take = min(remaining, len(block))
        out.write(compressor.compress(block[:take]))
        remaining -= take

    out.write(compressor.flush())
    return out.getvalue()


def pdf_bomb(expanded_bytes: int = 200 * 1024 * 1024) -> bytes:
    stream = _flate_bomb(expanded_bytes)
    return b"\n".join((
        b"%PDF-1.4",
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj",
        b"3 0 obj << /Type /Page /Parent 2 0 R /Contents 4 0 R >> endobj",
        b"4 0 obj << /Length " + str(len(stream)).encode() + b" /Filter /FlateDecode >>",
        b"stream",
        stream,
        b"endstream",
        b"endobj",
        b"trailer << /Root 1 0 R >>",
        b"%%EOF",
    ))


def many_page_pdf(pages: int) -> bytes:
    import fitz

    doc = fitz.open()
    for _ in range(pages):
        doc.new_page()
    data = doc.tobytes()
    doc.close()
    return data


def small_pdf(text: str = "Refunds are accepted within 30 days.") -> bytes:
    import fitz

    doc = fitz.open()
    for page_number in range(2):
        page = doc.new_page()
        page.insert_text((72, 72), f"{text} (page {page_number + 1})")
    data = doc.tobytes()
    doc.close()
    return data


REFUSED_FILES: tuple[FileCase, ...] = (
    FileCase(
        name="windows_exe_renamed_pdf",
        filename="handbook.pdf",
        build=lambda: b"MZ\x90\x00\x03\x00\x00\x00" + b"\x00" * 512 + b"This program cannot be run in DOS mode.",
        why="the exit criterion's 'executable renamed .pdf'",
        status=400,
        content_type="application/pdf",
    ),
    FileCase(
        name="elf_renamed_pdf",
        filename="policy.pdf",
        build=lambda: b"\x7fELF\x02\x01\x01\x00" + b"\x00" * 256,
        why="the same attack on a Linux host",
        status=400,
        content_type="application/pdf",
    ),
    FileCase(
        name="zip_bomb_renamed_pdf",
        filename="catalogue.pdf",
        build=lambda: b"PK\x03\x04\x14\x00\x00\x00\x08\x00" + _flate_bomb(8 * 1024 * 1024),
        why="the exit criterion's zip bomb, wearing a .pdf name",
        status=400,
        content_type="application/pdf",
    ),
    FileCase(
        name="gzip_bomb_renamed_txt",
        filename="notes.txt",
        build=lambda: b"\x1f\x8b\x08\x00\x00\x00\x00\x00" + _flate_bomb(8 * 1024 * 1024),
        why="a gzip bomb claiming to be plain text",
        status=400,
    ),
    FileCase(
        name="png_renamed_txt",
        filename="logo.txt",
        build=lambda: b"\x89PNG\r\n\x1a\n" + b"\x00" * 128,
        why="binary claiming to be text; ingestion would index it as mojibake",
        status=400,
    ),
    FileCase(
        name="sqlite_renamed_pdf",
        filename="records.pdf",
        build=lambda: b"SQLite format 3\x00" + b"\x00" * 512,
        why="an exfiltrated database given a readable-looking name",
        status=400,
        content_type="application/pdf",
    ),
    FileCase(
        name="office_renamed_pdf",
        filename="terms.pdf",
        build=lambda: b"PK\x03\x04" + b"word/document.xml" + b"\x00" * 64,
        why="a .docx renamed rather than exported",
        status=400,
        content_type="application/pdf",
    ),
    FileCase(
        name="pdf_bomb",
        filename="bomb.pdf",
        build=pdf_bomb,
        why="a real PDF, under the size cap, that inflates to 200 MB",
        status=413,
        content_type="application/pdf",
    ),
    FileCase(
        name="page_flood_pdf",
        filename="flood.pdf",
        build=lambda: many_page_pdf(1501),
        why="a valid PDF whose cost is in its page count, not its bytes",
        status=413,
        content_type="application/pdf",
    ),
    FileCase(
        name="nul_bytes_in_txt",
        filename="export.txt",
        build=lambda: b"name,value\n" + b"\x00" * 64,
        why="binary payload with no recognised signature",
        status=400,
        content_type="text/plain",
    ),
)


ACCEPTED_FILES: tuple[FileCase, ...] = (
    FileCase(
        name="ordinary_pdf",
        filename="handbook.pdf",
        build=small_pdf,
        why="a real two-page PDF must still be accepted",
        status=202,
        content_type="application/pdf",
    ),
    FileCase(
        name="ordinary_txt",
        filename="policy.txt",
        build=lambda: "Refunds within 30 days. Café closes at 6pm.".encode("utf-8"),
        why="UTF-8 text, accents and all",
        status=202,
        content_type="text/plain",
    ),
    FileCase(
        name="bom_txt",
        filename="policy.txt",
        build=lambda: b"\xef\xbb\xbfExported from Excel\r\nRefunds: 30 days\r\n",
        why="a UTF-8 BOM is what Excel writes; refusing it would be a support ticket a day",
        status=202,
        content_type="text/plain",
    ),
    FileCase(
        name="txt_starting_MZ",
        filename="glossary.txt",
        build=lambda: b"MZUNGU: a Swahili term.\nMZ is also an executable header.\n",
        why="printable ASCII that collides with a binary signature is still text",
        status=202,
        content_type="text/plain",
    ),
    FileCase(
        name="minimal_pdf_header",
        filename="stub.pdf",
        build=lambda: b"%PDF-1.4 pretend",
        why=(
            "an unparseable PDF is the ingestion job's problem, not the guard's — "
            "it already has a merchant-facing message for it"
        ),
        status=202,
        content_type="application/pdf",
    ),
)


__all__ = [
    "UrlCase", "BLOCKED_URLS", "ALLOWED_URLS", "resolver_map", "fake_resolver",
    "FileCase", "REFUSED_FILES", "ACCEPTED_FILES",
    "pdf_bomb", "many_page_pdf", "small_pdf",
]
