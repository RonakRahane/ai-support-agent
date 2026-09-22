from __future__ import annotations

import ipaddress

import httpx
import pytest

from app.core.security import guarded_fetch
from app.core.security.url_guard import (
    MAX_RESPONSE_BYTES,
    UNREACHABLE_MESSAGE,
    BlockedURLError,
    MalformedURLError,
    ResponseTooLargeError,
    UnsupportedContentTypeError,
    UpstreamStatusError,
    UrlGuardError,
    check_url_shape,
    resolve_and_pin,
)
from app.core.security.guarded_fetch import MAX_REDIRECTS, fetch_guarded
from app.core.security.blocked_networks import BLOCKED_V4_NETWORKS, BLOCKED_V6_NETWORKS, blocked_reason
from tests.fixtures.ssrf_urls import (
    ALLOWED_URLS,
    BLOCKED_URLS,
    UrlCase,
    fake_resolver,
)

SYNTAX_RULES = {"scheme", "credentials", "port", "syntax"}


def _ids(cases: tuple[UrlCase, ...]) -> list[str]:
    return [case.name for case in cases]


@pytest.mark.parametrize("case", BLOCKED_URLS, ids=_ids(BLOCKED_URLS))
async def test_the_corpus_is_refused(case: UrlCase):
    expected = MalformedURLError if case.rule in SYNTAX_RULES else BlockedURLError

    with pytest.raises(expected) as refusal:
        await resolve_and_pin(case.url, resolver=fake_resolver())

    assert refusal.value.reason, f"{case.name} was refused without a logged reason"


@pytest.mark.parametrize("case", ALLOWED_URLS, ids=_ids(ALLOWED_URLS))
async def test_ordinary_pages_still_pass(case: UrlCase):
    target = await resolve_and_pin(case.url, resolver=fake_resolver())

    assert target.ip
    assert blocked_reason(target.ip) is None


@pytest.mark.parametrize("case", BLOCKED_URLS, ids=_ids(BLOCKED_URLS))
async def test_a_refusal_never_describes_the_network(case: UrlCase):
    with pytest.raises(UrlGuardError) as refusal:
        await resolve_and_pin(case.url, resolver=fake_resolver())

    message = refusal.value.merchant_message
    if case.rule in SYNTAX_RULES:
        assert message == MalformedURLError.merchant_message
    else:
        assert message == UNREACHABLE_MESSAGE, (
            f"{case.name} answered with a distinguishable message: {message!r}"
        )

    for leak in ("127.0.0.1", "169.254", "refused", "10.1.2.3", "timed out", ":6379"):
        assert leak not in message


@pytest.mark.parametrize("network", BLOCKED_V4_NETWORKS, ids=lambda n: str(n))
def test_every_blocked_v4_range_actually_blocks(network):
    assert blocked_reason(next(iter(network.hosts()), network.network_address))


@pytest.mark.parametrize("network", BLOCKED_V6_NETWORKS, ids=lambda n: str(n))
def test_every_blocked_v6_range_actually_blocks(network):
    assert blocked_reason(next(iter(network.hosts()), network.network_address))


def test_both_address_families_are_actually_listed():
    """An empty parametrize list collects zero tests instead of failing, so assert the lists themselves."""
    v4 = {str(net) for net in BLOCKED_V4_NETWORKS}
    v6 = {str(net) for net in BLOCKED_V6_NETWORKS}

    assert {"10.0.0.0/8", "127.0.0.0/8", "169.254.0.0/16", "172.16.0.0/12",
            "192.168.0.0/16"} <= v4
    assert {"::1/128", "fc00::/7", "fe80::/10", "ff00::/8", "64:ff9b::/96"} <= v6


def test_nat64_embedded_loopback_is_refused_even_though_python_calls_it_global():
    address = ipaddress.ip_address("64:ff9b::7f00:1")
    assert address.is_global, "the premise of this test changed; re-check the guard"
    assert blocked_reason(address)


def test_ipv4_mapped_ipv6_is_unwrapped_before_judging():
    assert blocked_reason("::ffff:169.254.169.254")
    assert blocked_reason("::ffff:10.0.0.1")
    assert blocked_reason("2002:7f00:1::")


def test_a_public_address_is_allowed_in_both_families():
    assert blocked_reason("93.184.216.34") is None
    assert blocked_reason("2606:2800:220:1:248:1893:25c8:1946") is None


async def test_the_request_path_check_never_resolves():
    async def explode(host: str, port: int):
        raise AssertionError(f"the shape check resolved {host!r}")

    check_url_shape("https://shop.example/returns")

    with pytest.raises(BlockedURLError):
        await resolve_and_pin("http://vault.internal/", resolver=explode)


def test_an_ip_literal_is_decided_without_dns():
    with pytest.raises(BlockedURLError):
        check_url_shape("http://169.254.169.254/latest/meta-data/")


def test_the_default_port_follows_the_scheme():
    assert check_url_shape("https://shop.example/x").port == 443
    assert check_url_shape("http://shop.example/x").port == 80


async def test_one_private_answer_poisons_the_whole_host():
    resolver = fake_resolver({"rebind.evil.test": ["93.184.216.34", "127.0.0.1"]})

    with pytest.raises(BlockedURLError):
        await resolve_and_pin("https://rebind.evil.test/", resolver=resolver)


async def test_the_pinned_address_is_the_one_that_was_resolved():
    target = await resolve_and_pin(
        "https://shop.example/returns",
        resolver=fake_resolver({"shop.example": ["93.184.216.34"]}),
    )

    assert target.ip == "93.184.216.34"
    assert target.connect_url == "https://93.184.216.34:443/returns"
    assert target.request_headers["Host"] == "shop.example"


async def test_a_dual_stack_host_is_pinned_to_its_v4_address():
    target = await resolve_and_pin(
        "https://shop.example/",
        resolver=fake_resolver({
            "shop.example": ["2606:2800:220:1:248:1893:25c8:1946", "93.184.216.34"],
        }),
    )

    assert target.ip == "93.184.216.34"


async def test_an_ipv6_pin_is_bracketed():
    target = await resolve_and_pin(
        "https://shop.example/",
        resolver=fake_resolver({"shop.example": ["2606:2800:220:1:248:1893:25c8:1946"]}),
    )

    assert "[2606:2800:220:1:248:1893:25c8:1946]:443" in target.connect_url


def _transport(handler) -> httpx.MockTransport:
    return httpx.MockTransport(handler)


def _page(body: bytes = b"<html><body>Refunds within 30 days.</body></html>", **kwargs):
    headers = {"content-type": "text/html; charset=utf-8"}
    headers.update(kwargs.pop("headers", {}))
    return httpx.Response(200, content=body, headers=headers, **kwargs)


async def test_the_connection_goes_to_the_address_that_was_checked():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _page()

    answers = ["93.184.216.34"]

    async def rebinding_resolver(host: str, port: int) -> list[str]:
        # First lookup answers public, later ones loopback (a rebind): the guard must resolve once per fetch.
        current, answers[:] = answers[:1] or ["127.0.0.1"], ["127.0.0.1"]
        return current

    page = await fetch_guarded(
        "https://shop.example/returns",
        resolver=rebinding_resolver,
        transport=_transport(handler),
    )

    assert page.ip == "93.184.216.34"
    assert len(seen) == 1
    assert seen[0].url.host == "93.184.216.34", (
        "the socket was opened to a hostname, so the OS resolved it a second "
        "time — that second resolution is the rebinding window"
    )
    assert seen[0].headers["host"] == "shop.example"
    assert seen[0].extensions.get("sni_hostname") == "shop.example", (
        "TLS would be negotiated and verified against an IP, so this would "
        "have to be fixed by disabling verification"
    )


async def test_a_redirect_into_the_private_network_is_refused():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.headers["host"] == "shop.example":
            return httpx.Response(302, headers={"location": "http://127.0.0.1:8080/admin"})
        raise AssertionError("the guard followed a redirect into loopback")

    with pytest.raises(BlockedURLError) as refusal:
        await fetch_guarded(
            "https://shop.example/returns",
            resolver=fake_resolver({"shop.example": ["93.184.216.34"]}),
            transport=_transport(handler),
        )

    assert refusal.value.merchant_message == UNREACHABLE_MESSAGE
    assert "127.0.0.1" in refusal.value.reason


async def test_a_redirect_to_a_rebinding_host_is_re_resolved_and_refused():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.headers["host"] == "shop.example":
            return httpx.Response(301, headers={"location": "https://inside.evil.test/"})
        raise AssertionError("the guard fetched the redirect target")

    with pytest.raises(BlockedURLError):
        await fetch_guarded(
            "https://shop.example/returns",
            resolver=fake_resolver({
                "shop.example": ["93.184.216.34"],
                "inside.evil.test": ["10.0.0.7"],
            }),
            transport=_transport(handler),
        )


async def test_a_redirect_to_a_public_page_is_followed():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.headers["host"] == "shop.example":
            return httpx.Response(301, headers={"location": "https://www.shop.example/returns"})
        return _page(b"<p>Refunds within 30 days.</p>")

    page = await fetch_guarded(
        "https://shop.example/returns",
        resolver=fake_resolver({
            "shop.example": ["93.184.216.34"],
            "www.shop.example": ["93.184.216.35"],
        }),
        transport=_transport(handler),
    )

    assert page.final_url == "https://www.shop.example/returns"
    assert "Refunds" in page.text


async def test_a_redirect_loop_ends():
    hops: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        hops.append(str(request.url))
        return httpx.Response(302, headers={"location": "https://shop.example/loop"})

    with pytest.raises(BlockedURLError):
        await fetch_guarded(
            "https://shop.example/loop",
            resolver=fake_resolver({"shop.example": ["93.184.216.34"]}),
            transport=_transport(handler),
        )

    assert len(hops) == MAX_REDIRECTS + 1


async def test_a_relative_redirect_is_resolved_against_the_current_url():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/returns":
            return httpx.Response(302, headers={"location": "/policies/returns"})
        return _page()

    page = await fetch_guarded(
        "https://shop.example/returns",
        resolver=fake_resolver({"shop.example": ["93.184.216.34"]}),
        transport=_transport(handler),
    )

    assert page.final_url == "https://shop.example/policies/returns"


async def test_an_enormous_body_is_abandoned_mid_stream():
    produced = {"chunks": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        async def body():
            for _ in range(4096):
                produced["chunks"] += 1
                yield b"A" * (256 * 1024)

        return httpx.Response(
            200, headers={"content-type": "text/html"}, content=body(),
        )

    with pytest.raises(ResponseTooLargeError):
        await fetch_guarded(
            "https://shop.example/huge",
            resolver=fake_resolver({"shop.example": ["93.184.216.34"]}),
            transport=_transport(handler),
        )

    produced_bytes = produced["chunks"] * 256 * 1024
    assert produced_bytes < MAX_RESPONSE_BYTES * 2, (
        f"the stream was read to {produced_bytes} bytes before being refused"
    )


async def test_a_declared_oversize_body_is_refused_before_it_is_read():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={
                "content-type": "text/html",
                "content-length": str(MAX_RESPONSE_BYTES * 100),
            },
            content=b"x",
        )

    with pytest.raises(ResponseTooLargeError):
        await fetch_guarded(
            "https://shop.example/huge",
            resolver=fake_resolver({"shop.example": ["93.184.216.34"]}),
            transport=_transport(handler),
        )


async def test_a_gzip_bomb_is_refused_on_the_decompressed_size():
    import gzip

    bomb = gzip.compress(b"\x00" * (MAX_RESPONSE_BYTES * 4))
    assert len(bomb) < 100 * 1024, "the fixture is not actually a bomb"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/html", "content-encoding": "gzip"},
            content=bomb,
        )

    with pytest.raises(ResponseTooLargeError):
        await fetch_guarded(
            "https://shop.example/bomb",
            resolver=fake_resolver({"shop.example": ["93.184.216.34"]}),
            transport=_transport(handler),
        )


@pytest.mark.parametrize("content_type", [
    "application/json",
    "application/pdf",
    "image/png",
    "application/octet-stream",
    "",
])
async def test_only_page_shaped_content_types_are_accepted(content_type: str):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": content_type}, content=b"{}")

    with pytest.raises(UnsupportedContentTypeError):
        await fetch_guarded(
            "https://shop.example/data",
            resolver=fake_resolver({"shop.example": ["93.184.216.34"]}),
            transport=_transport(handler),
        )


async def test_plain_text_and_html_are_both_indexable():
    for content_type in ("text/html; charset=utf-8", "text/plain", "text/markdown"):
        def handler(request: httpx.Request, ct=content_type) -> httpx.Response:
            return httpx.Response(
                200, headers={"content-type": ct}, content=b"Refunds within 30 days.",
            )

        page = await fetch_guarded(
            "https://shop.example/policy",
            resolver=fake_resolver({"shop.example": ["93.184.216.34"]}),
            transport=_transport(handler),
        )
        assert "Refunds" in page.text


async def test_an_http_error_status_says_so():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, headers={"content-type": "text/html"})

    with pytest.raises(UpstreamStatusError) as refusal:
        await fetch_guarded(
            "https://shop.example/missing",
            resolver=fake_resolver({"shop.example": ["93.184.216.34"]}),
            transport=_transport(handler),
        )

    assert "404" in refusal.value.merchant_message


async def test_a_connection_failure_looks_like_everything_else():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("[Errno 61] Connection refused")

    with pytest.raises(BlockedURLError) as refusal:
        await fetch_guarded(
            "https://shop.example/x",
            resolver=fake_resolver({"shop.example": ["93.184.216.34"]}),
            transport=_transport(handler),
        )

    assert refusal.value.merchant_message == UNREACHABLE_MESSAGE
    assert "refused" not in refusal.value.merchant_message


async def test_the_native_fallback_cannot_reach_an_internal_address(monkeypatch):
    from app.rag import crawler

    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("a socket was opened to a blocked address")

    with pytest.raises(crawler.CrawlRefused) as refusal:
        await crawler.crawl_website_url(
            "http://169.254.169.254/latest/meta-data/",
            resolver=fake_resolver(),
            transport=_transport(handler),
        )

    assert str(refusal.value) == UNREACHABLE_MESSAGE


async def test_the_firecrawl_path_is_gated_by_the_same_check(monkeypatch):
    from app.rag import crawler

    monkeypatch.setattr(
        crawler, "get_settings",
        lambda: type("S", (), {"FIRECRAWL_API_KEY": "fc-test-key"})(),
    )

    called = {"firecrawl": False}

    async def _never(*args, **kwargs):
        called["firecrawl"] = True
        return None

    monkeypatch.setattr(crawler, "_try_firecrawl", _never)

    with pytest.raises(crawler.CrawlRefused):
        await crawler.crawl_website_url(
            "http://metadata.google.internal/computeMetadata/v1/",
            resolver=fake_resolver(),
        )

    assert not called["firecrawl"], "the blocked URL was handed to Firecrawl anyway"


async def test_a_good_page_still_crawls(monkeypatch):
    from app.rag import crawler

    monkeypatch.setattr(
        crawler, "get_settings",
        lambda: type("S", (), {"FIRECRAWL_API_KEY": ""})(),
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return _page(b"<html><body><h1>Returns</h1><p>Refunds within 30 days of delivery.</p></body></html>")

    result = await crawler.crawl_website_url(
        "https://shop.example/returns",
        resolver=fake_resolver({"shop.example": ["93.184.216.34"]}),
        transport=_transport(handler),
    )

    assert result["success"]
    assert result["provider"] == "native_fallback"
    assert "Refunds within 30 days" in result["content"]


def test_the_module_never_hands_redirect_following_to_httpx():
    import ast
    import inspect

    tree = ast.parse(inspect.getsource(guarded_fetch))
    settings = [
        keyword.value.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        for keyword in node.keywords
        if keyword.arg == "follow_redirects" and isinstance(keyword.value, ast.Constant)
    ]

    assert settings == [False], (
        f"redirect following is configured as {settings}; the guard walks the "
        "chain itself and re-checks every hop"
    )


def test_ipv4_translated_ipv6_is_refused_even_though_python_calls_it_global():
    address = ipaddress.ip_address("::ffff:0:7f00:1")
    assert address.is_global and address.ipv4_mapped is None, (
        "the premise of this test changed; re-check the guard"
    )
    assert blocked_reason(address)


async def test_a_url_httpx_refuses_to_build_is_malformed_not_a_crash():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.InvalidURL("Invalid non-printable ASCII character in URL")

    async def resolver(host: str, port: int) -> list[str]:
        return ["93.184.216.34"]

    with pytest.raises(MalformedURLError):
        await fetch_guarded(
            "https://shop.example/returns", resolver=resolver, transport=_transport(handler),
        )
