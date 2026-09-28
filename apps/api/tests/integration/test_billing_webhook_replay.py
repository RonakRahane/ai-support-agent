from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import time
import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from starlette.requests import Request
from svix.webhooks import Webhook as SvixWebhook

from app.api.routes.billing import polar_webhook
from app.api.routes.webhooks import clerk_webhook
from app.config import get_settings
from app.core.billing.credits import CreditLedger
from app.core.billing.credit_entries import ENTRY_ALLOCATION, ENTRY_TOPUP, plan_allocation
from app.core.billing.plans import get_default_plan
from app.core.billing.topups import TOP_UP_PACKS
from app.db.base import build_connection_config

pytestmark = pytest.mark.asyncio

PACK = TOP_UP_PACKS[0]
PRO = get_default_plan("pro")

POLAR_SECRET = "whsec_" + base64.b64encode(b"polar-replay-test-secret").decode()
CLERK_SECRET = "whsec_" + base64.b64encode(b"clerk-replay-test-secret").decode()

CONCURRENT_REPLAYS = 8

# Wide enough that every replay holds a connection at once; a narrower pool would serialise the concurrent test.
WORKER_POOL = CONCURRENT_REPLAYS + 2


@pytest_asyncio.fixture
async def worker_engine(engine):
    url, connect_args = build_connection_config(get_settings().DATABASE_URL)
    wide = create_async_engine(
        url,
        pool_pre_ping=True,
        connect_args=connect_args,
        pool_size=WORKER_POOL,
        max_overflow=0,
        pool_timeout=120,
    )
    try:
        yield wide
    finally:
        await wide.dispose()


@pytest.fixture
def sessions(worker_engine):
    return async_sessionmaker(bind=worker_engine, expire_on_commit=False)


@pytest.fixture(autouse=True)
def webhook_secrets(monkeypatch):
    monkeypatch.setattr(get_settings(), "POLAR_WEBHOOK_SECRET", POLAR_SECRET)
    monkeypatch.setattr("app.api.routes.webhooks.CLERK_WEBHOOK_SECRET", CLERK_SECRET)


@pytest_asyncio.fixture
async def merchant(sessions):
    user_id = f"user_whk_{uuid.uuid4().hex[:12]}"
    async with sessions() as session:
        await session.execute(
            text("INSERT INTO users (id, email, created_at) VALUES (:i, :e, now())"),
            {"i": user_id, "e": f"{user_id}@example.test"},
        )
        await session.commit()
    try:
        yield user_id
    finally:
        await _purge(sessions, user_id)


@pytest_asyncio.fixture
async def stranger(sessions):
    user_id = f"user_early_{uuid.uuid4().hex[:12]}"
    try:
        yield user_id
    finally:
        await _purge(sessions, user_id)


async def _purge(sessions, user_id: str) -> None:
    async with sessions() as session:
        await session.execute(
            text("DELETE FROM billing_events WHERE user_id = :u"), {"u": user_id}
        )
        await session.execute(text("DELETE FROM users WHERE id = :u"), {"u": user_id})
        await session.commit()


@pytest_asyncio.fixture
async def pack_product(sessions):
    slug = PACK.slug
    async with sessions() as session:
        before = (
            await session.execute(
                text("SELECT polar_product_id, is_active FROM plans WHERE slug = :s"),
                {"s": slug},
            )
        ).first()

    if before is not None and before[0] and before[1]:
        yield before[0]
        return

    product = f"prod_test_{uuid.uuid4().hex[:16]}"
    async with sessions() as session:
        await session.execute(
            text(
                "INSERT INTO plans (id, slug, name, price_usd_month, polar_product_id, "
                "                   max_conversations_month, is_active, created_at) "
                "VALUES (gen_random_uuid(), :s, :n, 0, :p, 0, true, now()) "
                "ON CONFLICT (slug) DO UPDATE "
                "SET polar_product_id = EXCLUDED.polar_product_id, is_active = true"
            ),
            {"s": slug, "n": PACK.name, "p": product},
        )
        await session.commit()

    try:
        yield product
    finally:
        async with sessions() as session:
            if before is None:
                await session.execute(
                    text("DELETE FROM plans WHERE slug = :s AND polar_product_id = :p"),
                    {"s": slug, "p": product},
                )
            else:
                await session.execute(
                    text(
                        "UPDATE plans SET polar_product_id = :p, is_active = :a "
                        "WHERE slug = :s"
                    ),
                    {"p": before[0], "a": before[1], "s": slug},
                )
            await session.commit()


def _polar_request(payload: dict) -> Request:
    """Built by hand, not via the ASGI client: get_db binds one module-level engine to the first loop."""
    body = json.dumps(payload).encode()
    webhook_id = f"msg_{uuid.uuid4().hex[:16]}"
    timestamp = str(int(time.time()))

    key = base64.b64decode(POLAR_SECRET.removeprefix("whsec_"))
    signed = f"{webhook_id}.{timestamp}.".encode() + body
    signature = "v1," + base64.b64encode(
        hmac.new(key, signed, hashlib.sha256).digest()
    ).decode()

    headers = [
        (b"content-type", b"application/json"),
        (b"webhook-id", webhook_id.encode()),
        (b"webhook-timestamp", timestamp.encode()),
        (b"webhook-signature", signature.encode()),
    ]

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "server": ("testserver", 80),
            "path": "/api/v1/billing/webhook",
            "raw_path": b"/api/v1/billing/webhook",
            "query_string": b"",
            "root_path": "",
            "headers": headers,
            "client": ("127.0.0.1", 50000),
        },
        receive,
    )


def order_payload(*, user_id: str, order_id: str, product_id: str, event_id: str) -> dict:
    return {
        "id": event_id,
        "type": "order.paid",
        "data": {
            "id": order_id,
            "product_id": product_id,
            "metadata": {"user_id": user_id},
            "customer_id": f"cus_{uuid.uuid4().hex[:12]}",
        },
    }


def subscription_payload(*, user_id: str, event_id: str, plan_slug: str = "pro") -> dict:
    return {
        "id": event_id,
        "type": "subscription.created",
        "data": {
            "id": f"sub_{uuid.uuid4().hex[:12]}",
            "status": "active",
            "metadata": {"user_id": user_id, "plan_slug": plan_slug},
            "customer_id": f"cus_{uuid.uuid4().hex[:12]}",
        },
    }


def _clerk_request(user_id: str) -> Request:
    payload = {
        "type": "user.created",
        "data": {
            "id": user_id,
            "primary_email_address_id": "idn_1",
            "email_addresses": [
                {
                    "id": "idn_1",
                    "email_address": f"{user_id}@example.test",
                    "verification": {"status": "verified"},
                }
            ],
        },
    }
    body = json.dumps(payload).encode()
    msg_id = f"msg_{uuid.uuid4().hex[:16]}"
    sent_at = datetime.now(tz=timezone.utc)
    signature = SvixWebhook(CLERK_SECRET).sign(msg_id, sent_at, body.decode())

    headers = [
        (b"content-type", b"application/json"),
        (b"svix-id", msg_id.encode()),
        (b"svix-timestamp", str(int(sent_at.timestamp())).encode()),
        (b"svix-signature", signature.encode()),
    ]

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "server": ("testserver", 80),
            "path": "/api/v1/webhooks/clerk",
            "raw_path": b"/api/v1/webhooks/clerk",
            "query_string": b"",
            "root_path": "",
            "headers": headers,
            "client": ("127.0.0.1", 50000),
        },
        receive,
    )


class _Flight:
    def __init__(self) -> None:
        self.now = 0
        self.peak = 0

    def enter(self) -> None:
        self.now += 1
        self.peak = max(self.peak, self.now)

    def leave(self) -> None:
        self.now -= 1


async def deliver(sessions, payload: dict, flight: _Flight | None = None):
    async with sessions() as session:
        if flight is not None:
            flight.enter()
        try:
            result = await polar_webhook(_polar_request(payload), session)
            await session.commit()
            return result
        except Exception as exc:  # noqa: BLE001 - the type is the finding
            await session.rollback()
            return {"status": "error", "error": exc}
        finally:
            if flight is not None:
                flight.leave()


async def _events(sessions, user_id: str) -> list[tuple]:
    async with sessions() as session:
        return (
            await session.execute(
                text(
                    "SELECT event_id, event_type, processed_at FROM billing_events "
                    "WHERE user_id = :u ORDER BY created_at"
                ),
                {"u": user_id},
            )
        ).all()


async def _ledger(sessions, user_id: str) -> list[tuple]:
    async with sessions() as session:
        return (
            await session.execute(
                text(
                    "SELECT entry_type, amount, balance_after, reference_type, "
                    "       reference_id, idempotency_key "
                    "FROM credit_ledger WHERE user_id = :u ORDER BY seq"
                ),
                {"u": user_id},
            )
        ).all()


async def _balance(sessions, user_id: str) -> int:
    async with sessions() as session:
        return await CreditLedger(session).balance(user_id)


async def test_a_replayed_delivery_changes_nothing(sessions, merchant, pack_product):
    event_id = f"evt_{uuid.uuid4().hex[:16]}"
    order_id = f"ord_{uuid.uuid4().hex[:12]}"
    payload = order_payload(
        user_id=merchant, order_id=order_id, product_id=pack_product, event_id=event_id
    )

    first = await deliver(sessions, payload)
    second = await deliver(sessions, payload)

    assert first == {
        "status": "ok",
        "type": "order.paid",
        "handled": True,
        "reconciled": 0,
    }, f"the first delivery did not apply: {first}"
    assert second["status"] == "duplicate", (
        f"a replayed delivery was not recognised as one: {second}"
    )

    events = await _events(sessions, merchant)
    assert [e[0] for e in events] == [event_id], (
        f"expected exactly one billing_events row for this merchant, got {events}"
    )
    assert events[0][2] is not None, "the applied event was left unstamped"

    entries = await _ledger(sessions, merchant)
    assert len(entries) == 1, (
        f"the merchant paid for one pack and the ledger holds {len(entries)} "
        f"entries: {entries}"
    )
    assert entries[0][0] == ENTRY_TOPUP
    assert entries[0][1] == PACK.credits
    assert entries[0][4] == order_id
    assert await _balance(sessions, merchant) == PACK.credits


async def test_eight_simultaneous_replays_grant_exactly_one_pack(
    sessions, merchant, pack_product
):
    event_id = f"evt_{uuid.uuid4().hex[:16]}"
    order_id = f"ord_{uuid.uuid4().hex[:12]}"
    payload = order_payload(
        user_id=merchant, order_id=order_id, product_id=pack_product, event_id=event_id
    )
    flight = _Flight()

    results = await asyncio.gather(
        *(deliver(sessions, payload, flight) for _ in range(CONCURRENT_REPLAYS))
    )

    assert flight.peak > 1, (
        f"the deliveries did not overlap (peak in-flight {flight.peak}); this run "
        "proved nothing about concurrency"
    )

    errors = [r["error"] for r in results if r["status"] == "error"]
    assert not errors, (
        "a concurrent replay failed instead of being acknowledged — Polar reads "
        f"that as undelivered and retries: {errors!r}"
    )

    statuses = sorted(r["status"] for r in results)
    assert statuses == ["duplicate"] * (CONCURRENT_REPLAYS - 1) + ["ok"], (
        f"expected one winner and {CONCURRENT_REPLAYS - 1} duplicates, got {statuses}"
    )

    events = await _events(sessions, merchant)
    assert [e[0] for e in events] == [event_id], (
        f"the event log holds more than one row for one delivery: {events}"
    )

    entries = await _ledger(sessions, merchant)
    assert len(entries) == 1, (
        f"{CONCURRENT_REPLAYS} simultaneous copies of one payment produced "
        f"{len(entries)} ledger entries — the merchant has been credited "
        f"{len(entries)} times for one purchase: {entries}"
    )
    assert entries[0][0] == ENTRY_TOPUP
    assert entries[0][1] == PACK.credits, (
        f"one pack is {PACK.credits} credits; the ledger says {entries[0][1]}"
    )
    assert entries[0][5] == f"topup:{order_id}"
    assert await _balance(sessions, merchant) == PACK.credits, (
        "credits were not allocated exactly once"
    )


async def test_simultaneous_subscription_replays_allocate_the_plan_once(
    sessions, merchant
):
    event_id = f"evt_{uuid.uuid4().hex[:16]}"
    payload = subscription_payload(user_id=merchant, event_id=event_id)
    flight = _Flight()

    results = await asyncio.gather(
        *(deliver(sessions, payload, flight) for _ in range(CONCURRENT_REPLAYS))
    )

    assert flight.peak > 1
    assert not [r for r in results if r["status"] == "error"], (
        f"a concurrent subscription replay errored: {results}"
    )
    assert sorted(r["status"] for r in results) == (
        ["duplicate"] * (CONCURRENT_REPLAYS - 1) + ["ok"]
    )

    entries = await _ledger(sessions, merchant)
    assert [e[0] for e in entries] == [ENTRY_ALLOCATION], (
        f"expected one allocation entry and nothing else, got {entries}"
    )
    assert entries[0][1] == plan_allocation(PRO)
    assert await _balance(sessions, merchant) == plan_allocation(PRO)


async def test_events_that_arrive_before_the_account_are_parked_then_settled(
    sessions, stranger, pack_product
):
    sub_event = f"evt_{uuid.uuid4().hex[:16]}"
    order_event = f"evt_{uuid.uuid4().hex[:16]}"
    order_id = f"ord_{uuid.uuid4().hex[:12]}"

    first = await deliver(
        sessions, subscription_payload(user_id=stranger, event_id=sub_event)
    )
    second = await deliver(
        sessions,
        order_payload(
            user_id=stranger,
            order_id=order_id,
            product_id=pack_product,
            event_id=order_event,
        ),
    )

    assert first["status"] == "parked", f"the subscription event was not parked: {first}"
    assert second["status"] == "parked", f"the order event was not parked: {second}"

    parked = await _events(sessions, stranger)
    assert [e[0] for e in parked] == [sub_event, order_event], (
        f"a delivery that could not be applied was dropped rather than kept: {parked}"
    )
    assert all(e[2] is None for e in parked), (
        "a parked event was stamped processed — nothing will ever retry it: "
        f"{parked}"
    )
    assert await _ledger(sessions, stranger) == [], (
        "credits were granted for an account that does not exist"
    )

    async with sessions() as session:
        clerk = await clerk_webhook(_clerk_request(stranger), session)
        await session.commit()
    assert clerk == {"success": True}

    settled = await _events(sessions, stranger)
    assert [e[0] for e in settled] == [sub_event, order_event]
    assert all(e[2] is not None for e in settled), (
        f"the account arrived and the parked events were not settled: {settled}"
    )

    entries = await _ledger(sessions, stranger)
    assert [e[0] for e in entries] == [ENTRY_ALLOCATION, ENTRY_TOPUP], (
        "the parked events settled in the wrong order or not at all — the "
        f"subscription arrived first and must be applied first: {entries}"
    )
    assert entries[0][1] == plan_allocation(PRO)
    assert entries[1][1] == PACK.credits
    assert entries[1][4] == order_id
    assert await _balance(sessions, stranger) == plan_allocation(PRO) + PACK.credits


async def test_a_parked_event_is_settled_by_its_own_redelivery(
    sessions, stranger, pack_product
):
    event_id = f"evt_{uuid.uuid4().hex[:16]}"
    order_id = f"ord_{uuid.uuid4().hex[:12]}"
    payload = order_payload(
        user_id=stranger, order_id=order_id, product_id=pack_product, event_id=event_id
    )

    assert (await deliver(sessions, payload))["status"] == "parked"

    async with sessions() as session:
        await session.execute(
            text("INSERT INTO users (id, email, created_at) VALUES (:i, :e, now())"),
            {"i": stranger, "e": f"{stranger}@example.test"},
        )
        await session.commit()

    retry = await deliver(sessions, payload)
    assert retry["status"] == "ok" and retry["handled"] is True, (
        f"the redelivery of a parked event did not settle it: {retry}"
    )

    duplicate = await deliver(sessions, payload)
    assert duplicate["status"] == "duplicate", (
        f"a settled event was applied a second time: {duplicate}"
    )

    events = await _events(sessions, stranger)
    assert [e[0] for e in events] == [event_id]
    assert events[0][2] is not None

    entries = await _ledger(sessions, stranger)
    assert len(entries) == 1, f"three deliveries granted {len(entries)} packs: {entries}"
    assert entries[0][1] == PACK.credits
    assert await _balance(sessions, stranger) == PACK.credits


async def test_an_unattributable_event_is_recorded_and_finished(sessions, merchant):
    event_id = f"evt_{uuid.uuid4().hex[:16]}"
    payload = {
        "id": event_id,
        "type": "subscription.created",
        "data": {"id": f"sub_{uuid.uuid4().hex[:12]}", "status": "active"},
    }

    result = await deliver(sessions, payload)
    assert result["status"] == "ok"
    assert result["handled"] is False

    async with sessions() as session:
        row = (
            await session.execute(
                text(
                    "SELECT user_id, processed_at FROM billing_events WHERE event_id = :e"
                ),
                {"e": event_id},
            )
        ).first()
        await session.execute(
            text("DELETE FROM billing_events WHERE event_id = :e"), {"e": event_id}
        )
        await session.commit()

    assert row is not None, "an unattributable event was not recorded"
    assert row[0] is None
    assert row[1] is not None, (
        "an event that can never be attributed was parked; it would be retried "
        "forever"
    )
