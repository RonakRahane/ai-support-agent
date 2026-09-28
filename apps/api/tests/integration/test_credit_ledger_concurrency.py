from __future__ import annotations

import asyncio
import time
import uuid

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import get_settings
from app.core.billing.credits import CreditLedger
from app.core.billing.credit_entries import ENTRY_CONSUMPTION, ENTRY_TOPUP, InsufficientCredits
from app.db.base import build_connection_config

pytestmark = pytest.mark.asyncio

CONCURRENT_CONSUMPTIONS = 100
STARTING_BALANCE = 50

RETRY_ATTEMPTS = 20

# Must not divide STARTING_BALANCE (whole waves would charge exactly 50 unlocked); under CI's 100 connections.
WORKER_POOL = 30
POOL_TIMEOUT_S = 600


@pytest_asyncio.fixture
async def worker_engine(engine):
    url, connect_args = build_connection_config(get_settings().DATABASE_URL)
    wide = create_async_engine(
        url,
        pool_pre_ping=True,
        connect_args=connect_args,
        pool_size=WORKER_POOL,
        max_overflow=0,
        pool_timeout=POOL_TIMEOUT_S,
    )
    try:
        yield wide
    finally:
        await wide.dispose()


@pytest_asyncio.fixture
async def merchant(worker_engine):
    user_id = f"user_ledger_{uuid.uuid4().hex[:12]}"
    factory = async_sessionmaker(bind=worker_engine, expire_on_commit=False)

    async with factory() as session:
        await session.execute(
            text("INSERT INTO users (id, email, created_at) VALUES (:i, :e, now())"),
            {"i": user_id, "e": f"{user_id}@example.test"},
        )
        await CreditLedger(session).post(
            user_id,
            entry_type=ENTRY_TOPUP,
            amount=STARTING_BALANCE,
            idempotency_key=f"seed:{user_id}",
            reason="Opening balance for the concurrency test",
        )
        await session.commit()

    try:
        yield {"user_id": user_id, "factory": factory}
    finally:
        async with factory() as session:
            await session.execute(text("DELETE FROM users WHERE id = :i"), {"i": user_id})
            await session.commit()


class _Flight:
    def __init__(self) -> None:
        self.now = 0
        self.peak = 0

    def enter(self) -> None:
        self.now += 1
        self.peak = max(self.peak, self.now)

    def leave(self) -> None:
        self.now -= 1


async def _ledger_state(factory, user_id: str) -> dict:
    async with factory() as session:
        rows = (
            await session.execute(
                text(
                    "SELECT entry_type, amount, balance_after, idempotency_key "
                    "FROM credit_ledger WHERE user_id = :u ORDER BY seq"
                ),
                {"u": user_id},
            )
        ).all()
        derived = (
            await session.execute(
                text(
                    "SELECT COALESCE(SUM(amount), 0) FROM credit_ledger WHERE user_id = :u"
                ),
                {"u": user_id},
            )
        ).scalar()
        integrity = await CreditLedger(session).verify_integrity(user_id)

    return {"rows": rows, "derived": int(derived), "integrity": integrity}


async def test_a_hundred_parallel_consumptions_spend_fifty_credits_exactly(merchant):
    user_id = merchant["user_id"]
    factory = merchant["factory"]
    flight = _Flight()

    async def consume(index: int) -> tuple[str, object]:
        async with factory() as session:
            ledger = CreditLedger(session)
            flight.enter()
            try:
                result = await ledger.post(
                    user_id,
                    entry_type=ENTRY_CONSUMPTION,
                    amount=-1,
                    idempotency_key=f"run:{user_id}:{index}",
                    reason="Customer message answered",
                    reference_type="agent_run",
                    reference_id=f"{user_id}-{index}",
                )
                await session.commit()
                return ("charged", result.entry.balance_after)
            except InsufficientCredits as exc:
                await session.rollback()
                return ("refused", exc)
            except Exception as exc:  # noqa: BLE001 - the type is the finding
                await session.rollback()
                return ("error", exc)
            finally:
                flight.leave()

    started = time.perf_counter()
    outcomes = await asyncio.gather(
        *[consume(i) for i in range(CONCURRENT_CONSUMPTIONS)]
    )
    elapsed = time.perf_counter() - started

    charged = [o for o in outcomes if o[0] == "charged"]
    refused = [o for o in outcomes if o[0] == "refused"]
    errors = [o for o in outcomes if o[0] == "error"]

    state = await _ledger_state(factory, user_id)
    rows = state["rows"]
    consumptions = [r for r in rows if r.entry_type == ENTRY_CONSUMPTION]

    print(
        f"\n08.5 concurrency: {CONCURRENT_CONSUMPTIONS} parallel consumptions against "
        f"a balance of {STARTING_BALANCE} in {elapsed:.1f}s · charged {len(charged)} · "
        f"refused {len(refused)} · errors {len(errors)} · peak in flight {flight.peak} · "
        f"derived balance {state['derived']} · integrity {state['integrity']}"
    )

    assert not errors, (
        "a consumption failed with something that is neither a charge nor a refusal: "
        + "; ".join(f"{type(e).__name__}: {e}" for _, e in errors[:5])
    )

    assert flight.peak >= CONCURRENT_CONSUMPTIONS - 5, (
        f"only {flight.peak} consumptions were ever in flight at once out of "
        f"{CONCURRENT_CONSUMPTIONS}. They are not racing, so whatever this test "
        "reports about the lock is an accident of scheduling"
    )

    assert len(charged) == STARTING_BALANCE, (
        f"{len(charged)} of {CONCURRENT_CONSUMPTIONS} consumptions were charged against "
        f"a balance of {STARTING_BALANCE}. "
        + (
            "The merchant was served more messages than they had credits for — two "
            "requests read the same balance and both decided they fitted."
            if len(charged) > STARTING_BALANCE
            else "Credits were left in the account and the customer was refused anyway."
        )
    )
    assert len(refused) == CONCURRENT_CONSUMPTIONS - STARTING_BALANCE

    assert all(isinstance(exc, InsufficientCredits) for _, exc in refused)
    assert all(exc.balance == 0 for _, exc in refused)

    assert state["derived"] == 0, (
        f"the derived balance is {state['derived']}, not 0. A negative balance means "
        "credits were spent that did not exist; a positive one means a charge was lost"
    )
    assert len(consumptions) == STARTING_BALANCE
    assert all(r.balance_after >= 0 for r in rows), (
        "a ledger row records a negative balance — the CHECK that is supposed to make "
        "an overdraft unrepresentable did not fire"
    )

    keys = [r.idempotency_key for r in consumptions]
    assert len(set(keys)) == len(keys)

    receipts = sorted((r.balance_after for r in consumptions), reverse=True)
    assert receipts == list(range(STARTING_BALANCE - 1, -1, -1)), (
        "the balance_after receipts are not a clean countdown: "
        f"{receipts[:12]}… — a repeated value is two charges written against one balance"
    )

    integrity = state["integrity"]
    assert integrity["derived_balance"] == 0
    assert integrity["latest_balance_after"] == 0, (
        f"the last receipt reads {integrity['latest_balance_after']} against a derived "
        "balance of 0, so the entries are not being read in the order they were "
        "appended. Measured before the `c7d8e9f0a1b2` migration, where created_at "
        "defaulted to `now()` — the transaction's start time, taken before it queued "
        "for the lock — and the newest-looking row was one appended in the middle"
    )
    assert integrity["consistent"] is True, (
        f"the ledger disagrees with its own receipts: {integrity}"
    )


async def test_a_retry_storm_on_one_run_is_charged_once(merchant):
    user_id = merchant["user_id"]
    factory = merchant["factory"]
    key = f"run:{uuid.uuid4()}"

    async def settle() -> tuple[str, object]:
        async with factory() as session:
            try:
                result = await CreditLedger(session).post(
                    user_id,
                    entry_type=ENTRY_CONSUMPTION,
                    amount=-1,
                    idempotency_key=key,
                    reason="Customer message answered",
                    reference_type="agent_run",
                    reference_id=key.split(":", 1)[1],
                )
                await session.commit()
                return ("applied" if not result.already_applied else "deduplicated",
                        result.entry.id)
            except Exception as exc:  # noqa: BLE001 - the type is the finding
                await session.rollback()
                return ("error", exc)

    outcomes = await asyncio.gather(*[settle() for _ in range(RETRY_ATTEMPTS)])

    applied = [o for o in outcomes if o[0] == "applied"]
    deduplicated = [o for o in outcomes if o[0] == "deduplicated"]
    errors = [o for o in outcomes if o[0] == "error"]

    print(
        f"\n08.5 idempotency: {RETRY_ATTEMPTS} parallel settlements of one run · "
        f"applied {len(applied)} · deduplicated {len(deduplicated)} · errors {len(errors)}"
    )

    assert not errors, (
        "a retry failed instead of deduplicating: "
        + "; ".join(f"{type(e).__name__}: {e}" for _, e in errors[:5])
    )
    assert len(applied) == 1, (
        f"{len(applied)} of {RETRY_ATTEMPTS} retries moved the balance. Anything but "
        "one is the same conversation billed more than once"
    )

    assert len({entry_id for outcome, entry_id in outcomes if outcome != "error"}) == 1

    async with factory() as session:
        rows = (
            await session.execute(
                text(
                    "SELECT count(*) FROM credit_ledger "
                    "WHERE user_id = :u AND idempotency_key = :k"
                ),
                {"u": user_id, "k": key},
            )
        ).scalar()
        balance = await CreditLedger(session).balance(user_id)

    assert rows == 1
    assert balance == STARTING_BALANCE - 1


async def test_the_database_refuses_a_negative_receipt(db, tenant):
    with pytest.raises(IntegrityError, match="chk_credit_ledger_balance_non_negative"):
        await db.execute(
            text(
                "INSERT INTO credit_ledger "
                "(user_id, entry_type, amount, balance_after, reason, period, idempotency_key) "
                "VALUES (:u, 'consumption', -1, -1, 'overdraft', :p, :k)"
            ),
            {"u": tenant["user_id"], "p": "2026-08", "k": f"neg:{uuid.uuid4()}"},
        )
        await db.flush()
    await db.rollback()


async def test_the_database_refuses_a_second_entry_with_the_same_key(db, tenant):
    key = f"run:{uuid.uuid4()}"
    insert = (
        "INSERT INTO credit_ledger "
        "(user_id, entry_type, amount, balance_after, reason, period, idempotency_key) "
        "VALUES (:u, 'consumption', -1, :b, 'message', :p, :k)"
    )
    await db.execute(
        text(insert),
        {"u": tenant["user_id"], "b": 9, "p": "2026-08", "k": key},
    )
    await db.flush()

    with pytest.raises(IntegrityError, match="uq_credit_ledger_idempotency_key"):
        await db.execute(
            text(insert),
            {"u": tenant["user_id"], "b": 8, "p": "2026-08", "k": key},
        )
        await db.flush()
    await db.rollback()


async def test_a_refused_entry_does_not_take_the_surrounding_work_with_it(db, tenant, monkeypatch):
    ledger = CreditLedger(db)
    key = f"run:{uuid.uuid4()}"

    first = await ledger.post(
        tenant["user_id"],
        entry_type=ENTRY_TOPUP,
        amount=5,
        idempotency_key=key,
        reason="Opening balance",
    )

    await db.execute(
        text(
            "INSERT INTO conversations (id, user_id, agent_id, created_at, last_activity) "
            "VALUES (gen_random_uuid(), :u, :a, now(), now())"
        ),
        {"u": tenant["user_id"], "a": tenant["agent_id"]},
    )

    real_find_by_key = CreditLedger.find_by_key
    lookups = {"count": 0}

    # Forwards user_id: post scopes its idempotency lookup to the account, so a key cannot hit another tenant.
    async def blind_the_first_lookup(self, idempotency_key: str, *, user_id: str | None = None):
        lookups["count"] += 1
        if lookups["count"] == 1:
            return None
        return await real_find_by_key(self, idempotency_key, user_id=user_id)

    monkeypatch.setattr(CreditLedger, "find_by_key", blind_the_first_lookup)

    replay = await ledger.post(
        tenant["user_id"],
        entry_type=ENTRY_TOPUP,
        amount=5,
        idempotency_key=key,
        reason="Opening balance",
    )

    assert lookups["count"] == 2
    assert replay.already_applied is True
    assert replay.entry.id == first.entry.id

    survivors = (
        await db.execute(
            text("SELECT count(*) FROM conversations WHERE user_id = :u"),
            {"u": tenant["user_id"]},
        )
    ).scalar()
    assert survivors == 1
    assert await ledger.balance(tenant["user_id"]) == 5


async def test_two_plans_opening_the_month_at_once_grant_the_larger_once(merchant):
    from app.core.billing.plans import get_default_plan

    free, pro = get_default_plan("free"), get_default_plan("pro")
    user_id, factory = merchant["user_id"], merchant["factory"]

    async with factory() as first, factory() as second:
        await CreditLedger(first).ensure_period_allocation(user_id, free)
        racing = asyncio.create_task(CreditLedger(second).ensure_period_allocation(user_id, pro))
        await asyncio.sleep(0.5)  # second task is blocked on the account lock by now
        await first.commit()
        await asyncio.wait_for(racing, timeout=15)
        await second.commit()

    async with factory() as session:
        balance = await CreditLedger(session).balance(user_id)
    assert balance == STARTING_BALANCE + pro.max_conversations_month, (
        "both plans' allocations were granted for the same month"
    )
