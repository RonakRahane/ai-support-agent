from __future__ import annotations

import uuid

import httpx
import pytest
import respx
from cryptography.fernet import Fernet
from sqlalchemy import select

from app.config import Settings
from app.core.resilience.circuit_breaker import get_breaker, reset_all_breakers
from app.core.time import utc_now
from app.db.models import Agent, KnowledgeSource, ShopifyConnection
from app.integrations.shopify import crypto
from app.integrations.shopify.health import (
    HEALTH_STALE_MINUTES,
    TOKEN_REJECTED,
    check_connection,
    due_for_check,
)
from app.integrations.shopify.knowledge import policy_locator
from app.integrations.shopify.service import ShopifyConnectionService

SHOP = "acme-lifecycle.myshopify.com"
TOKEN = "shpat_live_token"
NEW_TOKEN = "shpat_reissued_token"
TEST_KEY = Fernet.generate_key().decode()

REVOKED_BODY = {
    "errors": "[API] Invalid API key or access token (unrecognized login or wrong password)"
}
HEALTHY_BODY = {
    "data": {
        "shop": {
            "id": "gid://shopify/Shop/1",
            "name": "Acme Supplies",
            "myshopifyDomain": SHOP,
            "currencyCode": "GBP",
        }
    }
}


@pytest.fixture(autouse=True)
def _stubs(monkeypatch):
    monkeypatch.setattr(
        crypto, "get_settings",
        lambda: Settings(LLM_PROVIDER="ollama", LLM_MODEL="t", ENCRYPTION_KEY=TEST_KEY),
    )
    monkeypatch.setattr(crypto, "_fernet", None)
    monkeypatch.setattr(crypto, "_fernet_key", None)
    reset_all_breakers()
    yield
    reset_all_breakers()


def _route():
    return respx.post(f"https://{SHOP}/admin/api/2025-01/graphql.json")


async def _second_agent(db, tenant) -> Agent:
    agent = Agent(
        id=f"agent_other_{uuid.uuid4().hex[:10]}",
        user_id=tenant["user_id"],
        name="Wholesale Agent",
    )
    db.add(agent)
    await db.flush()
    return agent


async def _connect(db, tenant, *, shop: str = SHOP, agent_id=..., **overrides):
    fields = {
        "id": uuid.uuid4(),
        "user_id": tenant["user_id"],
        "agent_id": tenant["agent_id"] if agent_id is ... else agent_id,
        "shop_domain": shop,
        "access_token_encrypted": crypto.encrypt_secret(TOKEN),
        "scopes": "read_orders,read_products,read_customers",
        "status": "active",
        "shop_name": "Acme",
        "last_verified_at": utc_now(),
    }
    fields.update(overrides)
    connection = ShopifyConnection(**fields)
    db.add(connection)
    await db.flush()
    return connection


@pytest.mark.asyncio
@respx.mock
async def test_revoke_then_reconnect_restores_service_without_losing_configuration(
    db, tenant
):
    connection = await _connect(db, tenant)
    bound_agent = connection.agent_id
    source = KnowledgeSource(
        id=uuid.uuid4(),
        user_id=tenant["user_id"],
        agent_id=bound_agent,
        title="Refund policy",
        source_type="shopify",
        original_uri=policy_locator(SHOP, "refund"),
        status="READY",
        chunk_count=3,
        indexed_at=utc_now(),
    )
    db.add(source)
    await db.flush()

    _route().mock(return_value=httpx.Response(401, json=REVOKED_BODY))

    connection.last_verified_at = utc_now() - __import__("datetime").timedelta(
        minutes=HEALTH_STALE_MINUTES + 1
    )
    await db.flush()

    due = await due_for_check(db)
    assert connection.id in {c.id for c in due}, (
        "a connection whose verification is older than one cycle was not swept"
    )

    await check_connection(db, connection)
    assert connection.status == "error"
    assert connection.last_error == TOKEN_REJECTED

    listed = await ShopifyConnectionService(db).list_for_user(tenant["user_id"])
    row = next(c for c in listed if c["id"] == str(connection.id))
    assert row["status"] == "error"
    assert "Reconnect the store" in row["last_error"]
    assert row["knowledge"]["documents"][0]["title"] == "Refund policy", (
        "the store's indexed knowledge disappeared when its token did"
    )

    other = await _second_agent(db, tenant)
    service = ShopifyConnectionService(db)
    reconnected = await service.upsert(
        user_id=tenant["user_id"],
        shop_domain=SHOP,
        access_token=NEW_TOKEN,
        scopes="read_orders,read_products,read_customers",
        agent_id=other.id,
    )

    assert reconnected.id == connection.id, "reconnect created a second connection row"
    assert reconnected.agent_id == bound_agent, (
        "the reconnect silently re-pointed the store at a different agent — the "
        "merchant's tools now answer for an agent they did not choose"
    )
    assert reconnected.status == "active"
    assert reconnected.last_error is None

    _route().mock(return_value=httpx.Response(200, json=HEALTHY_BODY))
    result = await check_connection(db, reconnected)
    assert result.ok is True
    assert reconnected.status == "active"

    client = await service.get_active_client(tenant["user_id"], agent_id=bound_agent)
    assert client.shop_domain == SHOP

    surviving = (
        await db.execute(
            select(KnowledgeSource).where(KnowledgeSource.id == source.id)
        )
    ).scalar_one_or_none()
    assert surviving is not None and surviving.agent_id == bound_agent, (
        "the store's indexed knowledge did not survive the reconnect"
    )


@pytest.mark.asyncio
@respx.mock
async def test_reconnecting_closes_the_circuit_the_dead_token_opened(db, tenant):
    connection = await _connect(db, tenant)
    _route().mock(return_value=httpx.Response(401, json=REVOKED_BODY))

    breaker = get_breaker(f"shopify:{SHOP}")
    for _ in range(10):
        await check_connection(db, connection)
    assert breaker.state.value == "open", "the failing token did not trip the breaker"

    await ShopifyConnectionService(db).upsert(
        user_id=tenant["user_id"],
        shop_domain=SHOP,
        access_token=NEW_TOKEN,
        scopes="read_orders",
    )

    assert breaker.state.value == "closed", (
        "the reconnect left the circuit open, so tools stay refused"
    )


@pytest.mark.asyncio
async def test_a_reconnect_adopts_a_binding_that_was_never_set(db, tenant):
    await _connect(db, tenant, agent_id=None)

    reconnected = await ShopifyConnectionService(db).upsert(
        user_id=tenant["user_id"],
        shop_domain=SHOP,
        access_token=NEW_TOKEN,
        agent_id=tenant["agent_id"],
    )

    assert reconnected.agent_id == tenant["agent_id"]


@pytest.mark.asyncio
async def test_rebinding_is_a_separate_deliberate_call(db, tenant):
    connection = await _connect(db, tenant)
    other = await _second_agent(db, tenant)
    service = ShopifyConnectionService(db)

    moved = await service.set_agent_binding(
        tenant["user_id"], str(connection.id), other.id
    )

    assert moved is not None and moved.agent_id == other.id


@pytest.mark.asyncio
async def test_a_binding_to_another_merchants_agent_is_refused(db, tenant, other_tenant):
    connection = await _connect(db, tenant)

    with pytest.raises(ValueError):
        await ShopifyConnectionService(db).set_agent_binding(
            tenant["user_id"], str(connection.id), other_tenant["agent_id"]
        )


@pytest.mark.asyncio
async def test_another_merchant_cannot_rebind_this_connection(db, tenant, other_tenant):
    connection = await _connect(db, tenant)

    result = await ShopifyConnectionService(db).set_agent_binding(
        other_tenant["user_id"], str(connection.id), other_tenant["agent_id"]
    )

    assert result is None
    await db.refresh(connection)
    assert connection.agent_id == tenant["agent_id"]


@pytest.mark.asyncio
async def test_an_install_that_would_move_a_bound_store_is_refused(db, tenant):
    from fastapi import HTTPException

    from app.api.routes.shopify import InstallRequest, _refuse_implicit_rebind

    await _connect(db, tenant)
    other = await _second_agent(db, tenant)

    with pytest.raises(HTTPException) as exc:
        await _refuse_implicit_rebind(
            db, tenant["user_id"],
            InstallRequest(shop_domain=SHOP, agent_id=other.id),
        )

    assert exc.value.status_code == 409
    assert "already connected" in exc.value.detail


@pytest.mark.asyncio
async def test_reconnecting_to_the_same_agent_is_not_refused(db, tenant):
    from app.api.routes.shopify import InstallRequest, _refuse_implicit_rebind

    await _connect(db, tenant)

    await _refuse_implicit_rebind(
        db, tenant["user_id"],
        InstallRequest(shop_domain=SHOP, agent_id=tenant["agent_id"]),
    )


@pytest.mark.asyncio
async def test_the_sweep_skips_connections_it_would_learn_nothing_from(db, tenant):
    fresh = await _connect(db, tenant, shop="fresh.myshopify.com")
    errored = await _connect(
        db, tenant, shop="errored.myshopify.com", status="error",
        last_verified_at=None,
    )
    revoked = await _connect(
        db, tenant, shop="revoked.myshopify.com", status="revoked",
        last_verified_at=None,
    )
    revoked.access_token_encrypted = ""
    await db.flush()

    due = {c.id for c in await due_for_check(db)}

    assert fresh.id not in due
    assert errored.id not in due
    assert revoked.id not in due


@pytest.mark.asyncio
async def test_a_stamp_from_a_clock_that_ran_ahead_does_not_hold_the_check_off(db, tenant):
    from datetime import timedelta

    ahead = await _connect(db, tenant, shop="ahead.myshopify.com", last_verified_at=utc_now() + timedelta(days=20))
    slight = await _connect(db, tenant, shop="slight.myshopify.com", last_verified_at=utc_now() + timedelta(minutes=1))

    due = {c.id for c in await due_for_check(db)}

    assert ahead.id in due, "a stamp 20 days ahead kept the store from being checked for 20 days"
    assert slight.id not in due, "a minute of drift between hosts is not a reason to re-check"


@pytest.mark.asyncio
async def test_a_connection_that_has_never_been_verified_is_checked_first(db, tenant):
    never = await _connect(db, tenant, shop="never.myshopify.com", last_verified_at=None)

    due = await due_for_check(db)

    assert due and due[0].id == never.id
