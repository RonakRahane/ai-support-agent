from __future__ import annotations

import pytest

from app.integrations.shopify.service import ShopifyConnectionService
from app.tools import create_default_registry


def _names(**kwargs) -> set[str]:
    return set(create_default_registry(enable_commerce=True, **kwargs).list_names())


COMMERCE = {"shopify_get_order", "shopify_get_customer", "shopify_search_products"}


def test_a_full_grant_registers_every_commerce_tool():
    assert COMMERCE <= _names(
        granted_scopes={"read_orders", "read_customers", "read_products"}
    )


def test_a_tool_whose_scope_was_not_granted_is_not_offered():
    names = _names(granted_scopes={"read_orders", "read_products"})

    assert "shopify_get_order" in names
    assert "shopify_search_products" in names
    assert "shopify_get_customer" not in names


def test_the_customer_tool_needs_both_of_its_scopes():
    assert "shopify_get_customer" not in _names(granted_scopes={"read_customers"})
    assert "shopify_get_customer" in _names(
        granted_scopes={"read_customers", "read_orders"}
    )


def test_an_unknown_grant_changes_nothing():
    assert COMMERCE <= _names(granted_scopes=None)


def test_an_empty_grant_offers_no_commerce_tools_and_keeps_the_rest():
    names = _names(granted_scopes=set())

    assert not (COMMERCE & names)
    assert {"search_kb", "submit_answer", "escalate_to_human"} <= names


@pytest.mark.asyncio
async def test_the_grant_is_read_from_the_connection_row(db, tenant):
    from app.integrations.shopify.crypto import encrypt_secret
    from app.db.models import ShopifyConnection

    db.add(
        ShopifyConnection(
            user_id=tenant["user_id"],
            shop_domain="scope-check.myshopify.com",
            access_token_encrypted=encrypt_secret("shpat_test"),
            scopes="read_orders,read_products",
            status="active",
        )
    )
    await db.flush()

    granted = await ShopifyConnectionService(db).granted_scopes(tenant["user_id"])

    assert granted == {"read_orders", "read_products"}
    assert "shopify_get_customer" not in _names(granted_scopes=granted)


@pytest.mark.asyncio
async def test_a_connection_that_recorded_no_scopes_reads_as_unknown(db, tenant):
    from app.integrations.shopify.crypto import encrypt_secret
    from app.db.models import ShopifyConnection

    db.add(
        ShopifyConnection(
            user_id=tenant["user_id"],
            shop_domain="legacy.myshopify.com",
            access_token_encrypted=encrypt_secret("shpat_test"),
            scopes="",
            status="active",
        )
    )
    await db.flush()

    assert await ShopifyConnectionService(db).granted_scopes(tenant["user_id"]) is None


@pytest.mark.asyncio
async def test_another_accounts_grant_is_not_read(db, tenant, other_tenant):
    from app.integrations.shopify.crypto import encrypt_secret
    from app.db.models import ShopifyConnection

    db.add(
        ShopifyConnection(
            user_id=other_tenant["user_id"],
            shop_domain="theirs.myshopify.com",
            access_token_encrypted=encrypt_secret("shpat_test"),
            scopes="read_orders,read_customers,read_products",
            status="active",
        )
    )
    await db.flush()

    assert await ShopifyConnectionService(db).granted_scopes(tenant["user_id"]) is None
