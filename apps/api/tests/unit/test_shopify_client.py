import httpx
import pytest
import respx

from app.core.resilience.circuit_breaker import reset_all_breakers
from app.integrations.shopify.client import ShopifyGraphQLClient, _quote, _quote_term, normalize_shop_domain
from app.integrations.shopify.errors import ShopifyAuthError, ShopifyError, ShopifyTransientError
from app.integrations.shopify.parsing import _nodes

SHOP = "acme.myshopify.com"
TOKEN = "shpat_test_token"


@pytest.fixture(autouse=True)
def _clean_breakers():
    reset_all_breakers()
    yield
    reset_all_breakers()


def _client() -> ShopifyGraphQLClient:
    return ShopifyGraphQLClient(shop_domain=SHOP, access_token=TOKEN)


class TestNormalizeShopDomain:
    def test_accepts_bare_shop_name(self):
        assert normalize_shop_domain("acme") == SHOP

    def test_accepts_full_domain(self):
        assert normalize_shop_domain("acme.myshopify.com") == SHOP

    def test_strips_scheme_and_path(self):
        assert normalize_shop_domain("https://acme.myshopify.com/admin") == SHOP

    def test_is_case_insensitive(self):
        assert normalize_shop_domain("ACME.MyShopify.COM") == SHOP

    @pytest.mark.parametrize(
        "value",
        [
            "evil.com",
            "acme.myshopify.com.evil.com",
            "acme@evil.com",
            "",
        ],
    )
    def test_rejects_non_shopify_hosts(self, value):
        with pytest.raises(ValueError):
            normalize_shop_domain(value)


class TestQuoting:
    def test_strips_quotes_that_could_break_out_of_a_filter(self):
        assert '"' not in _quote('a" OR id:*')
        assert "'" not in _quote("a' OR 1=1")

    def test_strips_backslashes(self):
        assert "\\" not in _quote("a\\b")

    def test_preserves_ordinary_emails(self):
        assert _quote("  user@example.com  ") == "user@example.com"


class TestFilterTerms:
    def test_a_term_is_wrapped_so_it_cannot_add_a_clause(self):
        term = _quote_term('alice@example.com" OR email:bob@example.com')

        assert term.startswith('"') and term.endswith('"')
        assert term.count('"') == 2, "the value must not be able to close the phrase early"
        assert term == '"alice@example.com OR email:bob@example.com"'

    def test_ordinary_values_are_unchanged_inside_the_quotes(self):
        assert _quote_term("  user@example.com  ") == '"user@example.com"'
        assert _quote_term("#1042") == '"#1042"'

    def test_the_filter_call_sites_use_the_quoted_form(self):
        import inspect

        from app.integrations.shopify import client

        source = inspect.getsource(client.ShopifyGraphQLClient)
        assert 'f"email:{_quote_term(email)}"' in source
        assert 'f"name:{_quote_term(cleaned)}"' in source


class TestNodeExtraction:
    def test_reads_nodes_shape(self):
        assert _nodes({"nodes": [{"id": "1"}]}) == [{"id": "1"}]

    def test_reads_edges_shape(self):
        assert _nodes({"edges": [{"node": {"id": "1"}}]}) == [{"id": "1"}]

    def test_reads_plain_list_shape(self):
        assert _nodes([{"id": "1"}]) == [{"id": "1"}]

    def test_missing_field_is_empty_not_an_error(self):
        assert _nodes(None) == []
        assert _nodes({}) == []


def _graphql_route():
    return respx.post(f"https://{SHOP}/admin/api/2025-01/graphql.json")


@pytest.mark.asyncio
@respx.mock
async def test_order_lookup_parses_response():
    _graphql_route().mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "orders": {
                        "nodes": [
                            {
                                "id": "gid://shopify/Order/1",
                                "name": "#1001",
                                "createdAt": "2026-07-01T10:00:00Z",
                                "displayFinancialStatus": "PAID",
                                "displayFulfillmentStatus": "FULFILLED",
                                "cancelledAt": None,
                                "email": "buyer@example.com",
                                "totalPriceSet": {
                                    "shopMoney": {"amount": "49.00", "currencyCode": "USD"}
                                },
                                "lineItems": {
                                    "nodes": [
                                        {"title": "Hoodie", "quantity": 1, "variantTitle": "Blue / M"}
                                    ]
                                },
                                "fulfillments": [
                                    {
                                        "status": "SUCCESS",
                                        "estimatedDeliveryAt": "2026-07-05T00:00:00Z",
                                        "trackingInfo": [
                                            {
                                                "company": "UPS",
                                                "number": "1Z999",
                                                "url": "https://ups.com/1Z999",
                                            }
                                        ],
                                    }
                                ],
                            }
                        ]
                    }
                }
            },
        )
    )

    orders = await _client().get_order_by_name("#1001")

    assert len(orders) == 1
    order = orders[0]
    assert order.name == "#1001"
    assert order.email == "buyer@example.com"
    assert order.total_price.display() == "49.00 USD"
    assert order.line_items[0].title == "Hoodie"
    assert order.fulfillments[0].tracking_number == "1Z999"

    summary = order.to_support_summary()
    assert summary["order_number"] == "#1001"
    assert "email" not in summary


@pytest.mark.asyncio
@respx.mock
async def test_auth_failure_is_not_retried():
    route = _graphql_route().mock(return_value=httpx.Response(401))

    with pytest.raises(ShopifyAuthError):
        await _client().get_orders_by_email("buyer@example.com")

    assert route.call_count == 1


@pytest.mark.asyncio
@respx.mock
async def test_rate_limit_is_retried_then_succeeds():
    route = _graphql_route().mock(
        side_effect=[
            httpx.Response(429),
            httpx.Response(200, json={"data": {"products": {"nodes": []}}}),
        ]
    )

    products = await _client().search_products("hoodie")

    assert products == []
    assert route.call_count == 2


@pytest.mark.asyncio
@respx.mock
async def test_a_product_reads_its_online_store_listing_and_whether_stock_is_tracked():
    _graphql_route().mock(return_value=httpx.Response(200, json={"data": {"products": {"nodes": [
        {"id": "1", "title": "Listed", "status": "ACTIVE", "publishedAt": "2026-09-11T09:00:00Z", "tracksInventory": False},
        {"id": "2", "title": "Hidden", "status": "ACTIVE", "publishedAt": None, "tracksInventory": True},
    ]}}}))

    listed, hidden = await _client().search_products("snowboard")

    assert (listed.published, listed.tracks_inventory) == (True, False)
    assert (hidden.published, hidden.tracks_inventory) == (False, True)


@pytest.mark.asyncio
@respx.mock
async def test_the_online_store_probe_asks_for_one_published_active_product():
    route = _graphql_route().mock(return_value=httpx.Response(200, json={"data": {"products": {"nodes": []}}}))

    assert await _client().sells_on_online_store() is False
    sent = route.calls.last.request.content.decode()
    assert "published_status:published" in sent and "status:active" in sent and "first: 1" in sent


@pytest.mark.asyncio
@respx.mock
async def test_persistent_server_error_exhausts_retries():
    route = _graphql_route().mock(return_value=httpx.Response(503))

    with pytest.raises(ShopifyTransientError):
        await _client().search_products("hoodie")

    assert route.call_count == 3


@pytest.mark.asyncio
@respx.mock
async def test_graphql_throttle_error_is_classified_as_transient():
    _graphql_route().mock(
        return_value=httpx.Response(
            200, json={"errors": [{"message": "Throttled: query cost exceeded"}]}
        )
    )

    with pytest.raises(ShopifyTransientError):
        await _client().get_shop_info()


@pytest.mark.asyncio
@respx.mock
async def test_graphql_access_denied_is_classified_as_auth():
    _graphql_route().mock(
        return_value=httpx.Response(
            200,
            json={"errors": [{"message": "Access denied for orders field: missing scope"}]},
        )
    )

    with pytest.raises(ShopifyAuthError):
        await _client().get_orders_by_email("buyer@example.com")


@pytest.mark.asyncio
@respx.mock
async def test_customer_lookup_returns_none_when_absent():
    _graphql_route().mock(
        return_value=httpx.Response(200, json={"data": {"customers": {"nodes": []}}})
    )

    assert await _client().get_customer_by_email("nobody@example.com") is None


@pytest.mark.asyncio
@respx.mock
async def test_token_is_sent_in_the_shopify_header():
    route = _graphql_route().mock(
        return_value=httpx.Response(200, json={"data": {"shop": {"name": "Acme"}}})
    )

    await _client().get_shop_info()

    assert route.calls[0].request.headers["X-Shopify-Access-Token"] == TOKEN


@pytest.mark.asyncio
@respx.mock
async def test_malformed_json_becomes_a_shopify_error():
    _graphql_route().mock(return_value=httpx.Response(200, content=b"<html>oops</html>"))

    with pytest.raises(ShopifyError):
        await _client().get_shop_info()
