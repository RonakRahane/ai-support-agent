from __future__ import annotations

import base64
import hashlib
import hmac
import json
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import func, select

from app.config import get_settings
from app.core.time import utc_now
from app.db.models import ShopifyConnection, ShopifyWebhookEvent
from app.integrations.shopify.oauth import verify_callback_hmac, verify_webhook_hmac

pytestmark = pytest.mark.asyncio

APP_SECRET = "shpss_contract_test_secret_2026_10_02"
WEBHOOKS = "/api/v1/shopify/webhooks"


@pytest.fixture(autouse=True)
def _app_secret(monkeypatch):
    monkeypatch.setattr(get_settings(), "SHOPIFY_API_SECRET", APP_SECRET)


def _shop(label: str) -> str:
    return f"{label}-{uuid.uuid4().hex[:8]}.myshopify.com"


async def _connect(db, owner: dict, shop: str) -> ShopifyConnection:
    connection = ShopifyConnection(
        id=uuid.uuid4(),
        user_id=owner["user_id"],
        agent_id=owner["agent_id"],
        shop_domain=shop,
        access_token_encrypted="ciphertext-the-webhook-never-reads",
        scopes="read_orders",
        status="active",
        shop_name="Store",
        last_verified_at=utc_now(),
    )
    db.add(connection)
    await db.flush()
    return connection


def _signed(payload) -> tuple[bytes, str]:
    body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    digest = hmac.new(APP_SECRET.encode(), body, hashlib.sha256).digest()
    return body, base64.b64encode(digest).decode()


def _headers(signature: str, topic: str, shop: str, webhook_id: str | None = None) -> dict:
    return {
        "X-Shopify-Hmac-SHA256": signature,
        "X-Shopify-Topic": topic,
        "X-Shopify-Shop-Domain": shop,
        "X-Shopify-Webhook-Id": webhook_id or str(uuid.uuid4()),
        "Content-Type": "application/json",
    }


def _shop_resource(myshopify_domain: str) -> dict:
    return {
        "id": 548380009,
        "name": "Store",
        "email": "owner@store.example",
        # Live stores often use a custom primary domain, so the route keys on myshopify_domain, not this field.
        "domain": "shop.store.example",
        "myshopify_domain": myshopify_domain,
        "plan_name": "basic",
        "currency": "USD",
    }


async def _event_count(db, webhook_id: str) -> int:
    result = await db.execute(
        select(func.count())
        .select_from(ShopifyWebhookEvent)
        .where(ShopifyWebhookEvent.event_id == webhook_id)
    )
    return result.scalar_one()


async def _assert_untouched(db, *connections: ShopifyConnection) -> None:
    for connection in connections:
        await db.refresh(connection)
        assert connection.status == "active", (
            f"{connection.shop_domain} for {connection.user_id} was revoked by a refused webhook"
        )
        assert connection.access_token_encrypted == "ciphertext-the-webhook-never-reads"


def _callback_signed_by_shopify(shop: str) -> dict[str, str]:
    params = {
        "code": "authorization-code-for-the-attackers-own-store",
        "host": base64.b64encode(f"{shop}/admin".encode()).decode(),
        "shop": shop,
        "state": "whatever-the-attacker-put-in-their-own-authorize-url",
        "timestamp": "1759363200",
    }
    message = "&".join(f"{key}={value}" for key, value in sorted(params.items()))
    params["hmac"] = hmac.new(APP_SECRET.encode(), message.encode(), hashlib.sha256).hexdigest()
    return params


async def test_a_callback_signature_replayed_as_an_uninstall_is_refused(
    client, db, tenant, other_tenant
):
    """Two merchants share the shop: mark_uninstalled is shop-wide, so one forgery would revoke both."""
    victim_shop = _shop("victim")
    victim = await _connect(db, tenant, victim_shop)
    second_merchant = await _connect(db, other_tenant, victim_shop)

    callback = _callback_signed_by_shopify(_shop("attacker-dev"))
    assert verify_callback_hmac(callback), "the fixture is not a callback the server accepts"

    # The forged body is the callback's query string without hmac, its digest re-encoded from hex to base64.
    body = "&".join(f"{k}={v}" for k, v in sorted(callback.items()) if k != "hmac").encode()
    signature = base64.b64encode(bytes.fromhex(callback["hmac"])).decode()
    # One app secret signs both, so the HMAC primitive alone cannot tell a callback from a webhook.
    assert verify_webhook_hmac(body, signature)

    webhook_id = str(uuid.uuid4())
    response = await client.post(
        WEBHOOKS,
        content=body,
        headers=_headers(signature, "app/uninstalled", victim_shop, webhook_id),
    )

    assert response.status_code == 400, response.text
    await _assert_untouched(db, victim, second_merchant)
    assert await _event_count(db, webhook_id) == 0, "a refused webhook was recorded as processed"


@pytest.mark.parametrize(
    "body",
    [
        b"shop=victim.myshopify.com&timestamp=1",
        b"[]",
        b'"app/uninstalled"',
        b"null",
        b"",
        b"\x80\x81 not utf-8",
    ],
    ids=["query-string", "array", "string", "null", "empty", "undecodable"],
)
@pytest.mark.parametrize("topic", ["app/uninstalled", "products/update"])
async def test_a_signed_body_that_is_not_a_json_object_is_refused(client, db, tenant, body, topic):
    shop = _shop("victim")
    connection = await _connect(db, tenant, shop)
    body, signature = _signed(body)

    webhook_id = str(uuid.uuid4())
    with patch("app.api.routes.shopify_webhooks.enqueue_shopify_knowledge_sync", AsyncMock()) as enqueue:
        response = await client.post(
            WEBHOOKS, content=body, headers=_headers(signature, topic, shop, webhook_id)
        )

    assert response.status_code == 400, response.text
    await _assert_untouched(db, connection)
    assert await _event_count(db, webhook_id) == 0
    enqueue.assert_not_awaited()


async def test_an_uninstall_whose_payload_names_a_different_shop_is_refused(client, db, tenant):
    victim_shop = _shop("victim")
    victim = await _connect(db, tenant, victim_shop)
    body, signature = _signed(_shop_resource(_shop("attacker-dev")))

    webhook_id = str(uuid.uuid4())
    response = await client.post(
        WEBHOOKS, content=body, headers=_headers(signature, "app/uninstalled", victim_shop, webhook_id)
    )

    assert response.status_code == 400, response.text
    await _assert_untouched(db, victim)
    assert await _event_count(db, webhook_id) == 0


async def test_an_uninstall_with_no_shop_in_its_payload_is_refused(client, db, tenant):
    shop = _shop("victim")
    connection = await _connect(db, tenant, shop)
    body, signature = _signed({**_shop_resource(shop), "myshopify_domain": None, "domain": None})

    response = await client.post(
        WEBHOOKS, content=body, headers=_headers(signature, "app/uninstalled", shop)
    )

    assert response.status_code == 400, response.text
    await _assert_untouched(db, connection)


@pytest.mark.parametrize("topic", ["shop/redact", "customers/redact", "customers/data_request"])
async def test_a_compliance_webhook_naming_a_different_shop_is_refused(client, db, tenant, topic):
    victim_shop = _shop("victim")
    victim = await _connect(db, tenant, victim_shop)
    body, signature = _signed({"shop_id": 954889, "shop_domain": _shop("attacker-dev")})

    webhook_id = str(uuid.uuid4())
    response = await client.post(
        WEBHOOKS, content=body, headers=_headers(signature, topic, victim_shop, webhook_id)
    )

    assert response.status_code == 400, response.text
    await _assert_untouched(db, victim)
    assert await _event_count(db, webhook_id) == 0


async def test_a_genuine_uninstall_revokes_every_connection_and_is_idempotent(
    client, db, tenant, other_tenant
):
    shop = _shop("store")
    first = await _connect(db, tenant, shop)
    second = await _connect(db, other_tenant, shop)
    body, signature = _signed(_shop_resource(shop))
    webhook_id = str(uuid.uuid4())

    response = await client.post(
        WEBHOOKS, content=body, headers=_headers(signature, "app/uninstalled", shop.upper(), webhook_id)
    )

    assert response.status_code == 200, response.text
    assert response.json()["handled"] is True
    for connection in (first, second):
        await db.refresh(connection)
        assert connection.status == "revoked"
        assert connection.access_token_encrypted == ""

    event = (
        await db.execute(select(ShopifyWebhookEvent).where(ShopifyWebhookEvent.event_id == webhook_id))
    ).scalar_one()
    assert event.processed_at is not None
    assert event.shop_domain == shop, "the event should record the verified, normalised shop"

    replay = await client.post(
        WEBHOOKS, content=body, headers=_headers(signature, "app/uninstalled", shop, webhook_id)
    )
    assert replay.status_code == 200
    assert replay.json() == {"status": "duplicate"}
    assert await _event_count(db, webhook_id) == 1


async def test_a_genuine_shop_redact_erases_the_shop(client, db, tenant):
    shop = _shop("store")
    connection = await _connect(db, tenant, shop)
    body, signature = _signed({"shop_id": 954889, "shop_domain": shop})

    response = await client.post(WEBHOOKS, content=body, headers=_headers(signature, "shop/redact", shop))

    assert response.status_code == 200, response.text
    await db.refresh(connection)
    assert connection.status == "revoked"


async def test_a_product_webhook_names_no_shop_and_still_schedules_a_sync(client, db, tenant):
    """Product topics name no shop and only queue an idempotent re-sync; trusting the header is tolerable."""
    shop = _shop("store")
    connection = await _connect(db, tenant, shop)
    body, signature = _signed({"id": 632910392, "title": "IPod Nano - 8GB", "vendor": "Apple"})

    with patch(
        "app.api.routes.shopify_webhooks.enqueue_shopify_knowledge_sync", AsyncMock(return_value="job")
    ) as enqueue:
        response = await client.post(
            WEBHOOKS, content=body, headers=_headers(signature, "products/update", shop)
        )

    assert response.status_code == 200, response.text
    assert response.json()["handled"] is True
    enqueue.assert_awaited_once_with(connection_id=str(connection.id))
