"""No original is stored: re-indexing fetches the content from Shopify again."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import ShopifyConnection
from app.integrations.shopify.client import ShopifyGraphQLClient
from app.integrations.shopify.errors import ShopifyAuthError, ShopifyPolicyScopeMissing
from app.integrations.shopify.crypto import TokenDecryptionError, decrypt_secret
from app.integrations.shopify.schemas import ShopifyCatalogueEntry
from app.integrations.shopify.store_text import catalogue_to_text, policy_to_text

logger = logging.getLogger(__name__)

SOURCE_TYPE = "shopify"
LOCATOR_SCHEME = "shopify://"

CATALOGUE_KIND = "catalogue"
CATALOGUE_LABEL = "Product catalogue"


def policy_locator(shop_domain: str, kind: str) -> str:
    return f"{LOCATOR_SCHEME}{shop_domain}/policy/{kind}"


def catalogue_locator(shop_domain: str) -> str:
    return f"{LOCATOR_SCHEME}{shop_domain}/{CATALOGUE_KIND}"


def parse_locator(uri: str | None) -> tuple[str, str] | None:
    if not uri or not uri.startswith(LOCATOR_SCHEME):
        return None

    remainder = uri[len(LOCATOR_SCHEME) :]
    parts = remainder.split("/")
    if len(parts) == 2 and parts[1] == CATALOGUE_KIND:
        return parts[0], CATALOGUE_KIND
    if len(parts) == 3 and parts[1] == "policy" and parts[2]:
        return parts[0], parts[2]
    return None


@dataclass(frozen=True)
class StoreDocument:
    text: str
    title: str
    source_url: str | None = None
    metadata: dict = field(default_factory=dict)


class StoreKnowledgeUnavailable(Exception):
    """This source cannot be read, in words addressed to the merchant."""


_NO_CONNECTION = (
    "The Shopify store this document came from is no longer connected, so it "
    "could not be refreshed. Reconnect the store, or delete this document."
)
_NOT_AUTHORIZED = (
    "Shopify would not let us read this store's content. Reconnect the store "
    "from the Shopify settings page to re-authorise it."
)
_POLICIES_NOT_PERMITTED = (
    "Shopify has not given us permission to read your store policies — the "
    "store was connected before we asked for it. Reconnect the store from the "
    "Shopify settings page to grant it; nothing else about the connection "
    "changes."
)
_POLICY_GONE = (
    "This policy no longer exists in your Shopify store, so there is nothing "
    "left to index. It will be removed on the next store refresh."
)
_CATALOGUE_EMPTY = (
    "No active products with descriptions were found in your Shopify "
    "catalogue, so there was nothing to index."
)
_CATALOGUE_TOO_LARGE = (
    "Your catalogue has more than {cap:,} active products, which is above the "
    "limit for indexing product descriptions. Nothing was indexed rather than "
    "part of it — a partly-indexed catalogue makes the agent answer \"we do "
    "not sell that\" about products you do sell. Your store policies are "
    "indexed as normal, and product prices and stock are still answered live."
)


async def client_for_connection(connection: ShopifyConnection) -> ShopifyGraphQLClient:
    if not connection.access_token_encrypted:
        raise StoreKnowledgeUnavailable(_NO_CONNECTION)
    try:
        token = decrypt_secret(connection.access_token_encrypted)
    except TokenDecryptionError as exc:
        raise StoreKnowledgeUnavailable(_NOT_AUTHORIZED) from exc
    return ShopifyGraphQLClient(
        shop_domain=connection.shop_domain, access_token=token
    )


async def fetch_store_document(
    db: AsyncSession, *, user_id: str, locator: str
) -> StoreDocument:
    """Tenant is part of the lookup: a shop domain alone could resolve another merchant's connection."""
    parsed = parse_locator(locator)
    if parsed is None:
        raise StoreKnowledgeUnavailable(
            "This document does not name a Shopify store it can be refreshed "
            "from. Delete it and re-import the store's knowledge."
        )

    shop_domain, kind = parsed
    connection = await _usable_connection(db, user_id=user_id, shop_domain=shop_domain)
    client = await client_for_connection(connection)

    try:
        if kind == CATALOGUE_KIND:
            return await _catalogue_document(client, shop_domain)
        return await _policy_document(client, shop_domain, kind)
    except ShopifyAuthError as exc:
        logger.warning("Shopify refused store knowledge for %s: %s", shop_domain, exc)
        raise StoreKnowledgeUnavailable(_NOT_AUTHORIZED) from exc


async def _policy_document(
    client: ShopifyGraphQLClient, shop_domain: str, kind: str
) -> StoreDocument:
    try:
        policies = {p.kind: p for p in await client.get_store_policies()}
    except ShopifyPolicyScopeMissing as exc:
        raise StoreKnowledgeUnavailable(_POLICIES_NOT_PERMITTED) from exc
    policy = policies.get(kind)
    if policy is None or not policy.has_content():
        raise StoreKnowledgeUnavailable(_POLICY_GONE)

    body = policy_to_text(policy.body)
    if not body.strip():
        raise StoreKnowledgeUnavailable(_POLICY_GONE)

    return StoreDocument(
        text=_titled(policy.label, body),
        title=policy.label,
        source_url=policy.url,
        metadata={
            "shopify_shop": shop_domain,
            "shopify_kind": kind,
            "url": policy.url,
        },
    )


async def _catalogue_document(
    client: ShopifyGraphQLClient, shop_domain: str
) -> StoreDocument:
    cap = max(1, get_settings().SHOPIFY_CATALOGUE_MAX_PRODUCTS)
    products, overflowed = await fetch_catalogue(client, cap=cap)

    if overflowed:
        raise StoreKnowledgeUnavailable(_CATALOGUE_TOO_LARGE.format(cap=cap))

    body = catalogue_to_text(products)
    if not body.strip():
        raise StoreKnowledgeUnavailable(_CATALOGUE_EMPTY)

    return StoreDocument(
        text=_titled(CATALOGUE_LABEL, body),
        title=CATALOGUE_LABEL,
        source_url=f"https://{shop_domain}/collections/all",
        metadata={
            "shopify_shop": shop_domain,
            "shopify_kind": CATALOGUE_KIND,
            "product_count": len(products),
        },
    )


def _titled(label: str, body: str) -> str:
    return f"# {label}\n\n{body}"


async def fetch_catalogue(
    client: ShopifyGraphQLClient, *, cap: int
) -> tuple[list[ShopifyCatalogueEntry], bool]:
    from app.integrations.shopify.queries import MAX_PAGE_SIZE

    collected: list[ShopifyCatalogueEntry] = []
    cursor: str | None = None

    while len(collected) < cap:
        page = await client.list_catalogue(
            page_size=min(MAX_PAGE_SIZE, cap - len(collected)), cursor=cursor
        )
        collected.extend(page.products)
        if not page.has_next_page:
            return collected[:cap], False
        cursor = page.end_cursor
        if not cursor:
            return collected[:cap], True

    return collected[:cap], True


async def _usable_connection(
    db: AsyncSession, *, user_id: str, shop_domain: str
) -> ShopifyConnection:
    result = await db.execute(
        select(ShopifyConnection).where(
            ShopifyConnection.user_id == user_id,
            ShopifyConnection.shop_domain == shop_domain,
        )
    )
    connection = result.scalar_one_or_none()
    if connection is None or not connection.access_token_encrypted:
        raise StoreKnowledgeUnavailable(_NO_CONNECTION)
    if connection.status == "revoked":
        raise StoreKnowledgeUnavailable(_NO_CONNECTION)
    return connection
