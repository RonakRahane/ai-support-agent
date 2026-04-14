"""The caller passes the access token in plaintext; it is never logged or attached to an exception."""

from __future__ import annotations

import logging

import httpx
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config import get_settings
from app.core.resilience import get_breaker
from app.integrations.shopify.schemas import (
    ShopifyCataloguePage,
    ShopifyCustomer,
    ShopifyOrder,
    ShopifyPolicy,
    ShopifyProduct,
    ShopifyShopInfo,
)
from app.integrations.shopify.queries import (
    CATALOGUE_QUERY,
    CUSTOMERS_QUERY,
    MAX_PAGE_SIZE,
    ONLINE_STORE_PROBE_QUERY,
    ORDERS_QUERY,
    POLICIES_QUERY,
    POLICY_TYPES,
    PRODUCTS_QUERY,
    SHOP_QUERY,
)
from app.integrations.shopify.parsing import _as_int, _nodes, _parse_catalogue_entry, _parse_order, _parse_product
from app.integrations.shopify.errors import (
    ShopifyAuthError,
    ShopifyError,
    ShopifyPolicyScopeMissing,
    ShopifyScopeDenied,
    ShopifyTransientError,
    _classify_graphql_errors,
)

logger = logging.getLogger(__name__)


class ShopifyGraphQLClient:
    def __init__(
        self,
        shop_domain: str,
        access_token: str,
        timeout_seconds: float | None = None,
    ) -> None:
        if not shop_domain:
            raise ValueError("shop_domain is required")
        if not access_token:
            raise ValueError("access_token is required")

        settings = get_settings()
        self._shop_domain = normalize_shop_domain(shop_domain)
        self._access_token = access_token
        self._api_version = settings.SHOPIFY_API_VERSION
        self._timeout = timeout_seconds or settings.SHOPIFY_TIMEOUT_SECONDS
        self._breaker = get_breaker(f"shopify:{self._shop_domain}")

    @property
    def shop_domain(self) -> str:
        return self._shop_domain

    @property
    def endpoint(self) -> str:
        return f"https://{self._shop_domain}/admin/api/{self._api_version}/graphql.json"

    async def get_shop_info(self) -> ShopifyShopInfo:
        data = await self._execute(SHOP_QUERY, {})
        shop = data.get("shop") or {}
        return ShopifyShopInfo(
            id=shop.get("id", ""),
            name=shop.get("name", ""),
            my_shopify_domain=shop.get("myshopifyDomain", ""),
            currency_code=shop.get("currencyCode", ""),
        )

    async def get_orders_by_email(self, email: str, limit: int = 100) -> list[ShopifyOrder]:
        return await self._search_orders(f"email:{_quote_term(email)}", limit)

    async def get_order_by_name(self, order_name: str, limit: int = 100) -> list[ShopifyOrder]:
        cleaned = order_name.strip().lstrip("#")
        return await self._search_orders(f"name:{_quote_term(cleaned)}", limit)

    async def get_customer_by_email(self, email: str) -> ShopifyCustomer | None:
        data = await self._execute(
            CUSTOMERS_QUERY, {"search": f"email:{_quote_term(email)}", "first": 1}
        )
        nodes = _nodes(data.get("customers"))
        if not nodes:
            return None

        node = nodes[0]
        return ShopifyCustomer(
            id=node.get("id", ""),
            display_name=node.get("displayName"),
            email=node.get("email"),
            number_of_orders=_as_int(node.get("numberOfOrders"), default=0),
            created_at=node.get("createdAt"),
        )

    async def search_products(self, query: str, limit: int = 1000) -> list[ShopifyProduct]:
        data = await self._execute(
            PRODUCTS_QUERY,
            {
                "search": _quote(query),
                "first": limit,
                "variants": get_settings().SHOPIFY_VARIANTS_PER_PRODUCT,
                "descriptionChars": get_settings().SHOPIFY_PRODUCT_DESCRIPTION_CHARS,
            },
        )
        return [_parse_product(node) for node in _nodes(data.get("products"))]

    async def sells_on_online_store(self) -> bool:
        data = await self._execute(ONLINE_STORE_PROBE_QUERY, {})
        return bool(_nodes(data.get("products")))

    async def get_store_policies(self) -> list[ShopifyPolicy]:
        try:
            data = await self._execute(POLICIES_QUERY, {})
        except ShopifyScopeDenied as exc:
            raise ShopifyPolicyScopeMissing(str(exc)) from exc
        shop = data.get("shop") or {}

        by_type: dict[str, dict] = {}
        for node in shop.get("shopPolicies") or []:
            if isinstance(node, dict) and node.get("type"):
                by_type.setdefault(str(node["type"]), node)

        policies: list[ShopifyPolicy] = []
        for kind, policy_type, label in POLICY_TYPES:
            node = by_type.get(policy_type) or {}
            policy = ShopifyPolicy(
                kind=kind,
                label=label,
                body=str(node.get("body") or ""),
                url=node.get("url"),
            )
            if policy.has_content():
                policies.append(policy)
        return policies

    async def list_catalogue(
        self, *, page_size: int = MAX_PAGE_SIZE, cursor: str | None = None
    ) -> ShopifyCataloguePage:
        data = await self._execute(
            CATALOGUE_QUERY,
            {"first": min(page_size, MAX_PAGE_SIZE), "after": cursor},
        )
        connection = data.get("products") or {}
        page_info = connection.get("pageInfo") or {}

        return ShopifyCataloguePage(
            products=[_parse_catalogue_entry(n) for n in _nodes(connection)],
            has_next_page=bool(page_info.get("hasNextPage")),
            end_cursor=page_info.get("endCursor"),
        )

    async def _search_orders(self, search: str, limit: int) -> list[ShopifyOrder]:
        settings = get_settings()
        data = await self._execute(ORDERS_QUERY, {
            "search": search,
            "first": min(limit, settings.SHOPIFY_ORDER_RESULTS_MAX),
            "lineItems": settings.SHOPIFY_LINE_ITEMS_PER_ORDER,
            "fulfillments": settings.SHOPIFY_FULFILLMENTS_PER_ORDER,
            "tracking": settings.SHOPIFY_TRACKING_PER_FULFILLMENT,
        })
        return [_parse_order(node) for node in _nodes(data.get("orders"))]

    async def _execute(self, query: str, variables: dict) -> dict:
        return await self._breaker.call(lambda: self._execute_with_retry(query, variables))

    async def _execute_with_retry(self, query: str, variables: dict) -> dict:
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=0.5, min=0.5, max=2),
            retry=retry_if_exception_type(
                (ShopifyTransientError, httpx.TimeoutException, httpx.NetworkError)
            ),
            reraise=True,
        ):
            with attempt:
                return await self._post(query, variables)

        raise ShopifyError("Shopify request exhausted all retries.")

    async def _post(self, query: str, variables: dict) -> dict:
        headers = {
            "X-Shopify-Access-Token": self._access_token,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(
                self.endpoint,
                json={"query": query, "variables": variables},
                headers=headers,
            )

        if response.status_code in (401, 403):
            raise ShopifyAuthError(
                "Shopify rejected the access token (revoked or missing scope)."
            )
        if response.status_code == 404:
            raise ShopifyError(f"Shop '{self._shop_domain}' was not found.")
        if response.status_code == 429:
            raise ShopifyTransientError("Shopify rate limit reached.")
        if response.status_code >= 500:
            raise ShopifyTransientError(
                f"Shopify returned {response.status_code} (upstream error)."
            )
        if response.status_code != 200:
            raise ShopifyError(f"Shopify returned unexpected status {response.status_code}.")

        try:
            payload = response.json()
        except ValueError as exc:
            raise ShopifyError("Shopify returned a non-JSON response.") from exc

        errors = payload.get("errors")
        if errors:
            raise _classify_graphql_errors(errors)

        self._log_throttle_status(payload)

        data = payload.get("data")
        if data is None:
            raise ShopifyError("Shopify response contained no data.")
        return data

    def _log_throttle_status(self, payload: dict) -> None:
        throttle = (
            payload.get("extensions", {}).get("cost", {}).get("throttleStatus", {})
        )
        available = throttle.get("currentlyAvailable")
        maximum = throttle.get("maximumAvailable")
        if available is not None and maximum:
            if available < maximum * 0.2:
                logger.warning(
                    "Shopify API budget low for %s: %s/%s points remaining.",
                    self._shop_domain, available, maximum,
                )


def _quote(value: str) -> str:
    return value.strip().replace("\\", "").replace('"', "").replace("'", "")


def _quote_term(value: str) -> str:
    """Quotes a filter value as one phrase; stripping quotes alone still lets 'a OR email:b' add a clause."""
    return '"' + value.strip().replace("\\", "").replace('"', "") + '"'


def normalize_shop_domain(domain: str) -> str:
    """Only <shop>.myshopify.com hosts are accepted, so the bearer token cannot be redirected elsewhere."""
    cleaned = (domain or "").strip().lower()
    cleaned = cleaned.removeprefix("https://").removeprefix("http://")
    cleaned = cleaned.split("/")[0].strip()

    if not cleaned:
        raise ValueError("Shop domain is required.")

    if "." not in cleaned:
        cleaned = f"{cleaned}.myshopify.com"

    if not cleaned.endswith(".myshopify.com"):
        raise ValueError(
            f"'{domain}' is not a valid Shopify store domain. "
            "Expected something like 'your-store.myshopify.com'."
        )

    label = cleaned.removesuffix(".myshopify.com")
    if not label or not all(c.isalnum() or c == "-" for c in label):
        raise ValueError(f"'{domain}' is not a valid Shopify store domain.")

    return cleaned
