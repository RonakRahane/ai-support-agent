from __future__ import annotations

import asyncio
import time
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.errors import register_error_handlers
from app.api.routes import chat_public
from app.core.resilience import load_shed
from app.db.base import get_db


@pytest.fixture
def threshold(monkeypatch):
    def set_to(value: float) -> None:
        monkeypatch.setattr(load_shed, "_threshold", lambda: value)

    set_to(0.5)
    return set_to


def _feed(lag: float, times: int) -> None:
    for _ in range(times):
        load_shed.observe(lag)


def test_sustained_lag_starts_shedding_and_one_slow_callback_does_not(threshold):
    load_shed.observe(2.0)
    assert not load_shed.overloaded(), "one slow sample is not an overload"

    _feed(2.0, 20)
    assert load_shed.overloaded()


def test_the_share_rises_while_behind_and_falls_while_caught_up(threshold):
    shares = []
    for _ in range(10):
        load_shed.observe(2.0)
        shares.append(load_shed.shed_share())
    assert shares == sorted(shares) and shares[-1] > shares[3], "it climbs while the loop is behind"

    after = []
    for _ in range(80):
        load_shed.observe(0.0)
        after.append(load_shed.shed_share())
    # The moving average takes a few samples to come back under target, so the share peaks first, then only falls.
    peak = after.index(max(after))
    assert peak < 10
    assert after[peak:] == sorted(after[peak:], reverse=True)
    assert after[-1] == 0.0 and not load_shed.overloaded()


def test_it_never_refuses_everyone(threshold):
    _feed(10.0, 500)
    assert 0 < load_shed.shed_share() < 1


async def test_it_refuses_about_its_share(threshold, monkeypatch):
    monkeypatch.setattr(load_shed, "_share", 0.5)
    refused = 0
    for _ in range(2000):
        try:
            await load_shed.refuse_when_overloaded()
        except Exception:
            refused += 1
    assert 850 < refused < 1150


def test_zero_turns_it_off(threshold):
    threshold(0.0)
    _feed(10.0, 50)
    assert not load_shed.overloaded()


async def test_a_refusal_is_a_503_with_a_jittered_retry_after(threshold):
    await load_shed.refuse_when_overloaded()
    assert load_shed.shed_total() == 0

    load_shed._share = 1.0
    waits = set()
    for _ in range(40):
        with pytest.raises(Exception) as refused:
            await load_shed.refuse_when_overloaded()
        assert refused.value.status_code == 503
        waits.add(int(refused.value.headers["Retry-After"]))

    assert waits <= set(range(3, 9)) and len(waits) > 1
    assert load_shed.shed_total() == 40


async def test_the_public_chat_door_refuses_before_opening_a_transaction(threshold, monkeypatch):
    opened = []

    async def _db():
        opened.append(True)
        yield SimpleNamespace()

    app = FastAPI()
    app.include_router(chat_public.router)
    register_error_handlers(app)
    app.dependency_overrides[get_db] = _db
    load_shed._share = 1.0

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as http:
        response = await http.post("/api/v1/public/chat", json={"message": "hi"})

    assert response.status_code == 503, response.text
    assert 3 <= int(response.headers["Retry-After"]) <= 8
    assert opened == [], "a shed turn must not cost a database round trip"


async def test_the_monitor_sees_a_blocked_loop(threshold):
    task = load_shed.start_loop_lag_monitor()
    try:
        await asyncio.sleep(0.15)
        for _ in range(5):
            time.sleep(0.3)  # blocking on purpose: stands in for a callback hogging the loop
            await asyncio.sleep(0.11)
        assert load_shed.current_lag() > 0.05
    finally:
        task.cancel()


async def test_an_http_exception_keeps_its_headers_through_the_error_envelope():
    from fastapi import HTTPException

    app = FastAPI()
    register_error_handlers(app)

    @app.get("/busy")
    async def busy():
        raise HTTPException(status_code=503, detail="busy", headers={"Retry-After": "7"})

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as http:
        response = await http.get("/busy")

    assert response.status_code == 503
    assert response.headers["Retry-After"] == "7"
    assert response.json()["error"]["message"] == "busy"


@pytest.fixture
def pool_limit(monkeypatch):
    def set_to(value: float) -> None:
        monkeypatch.setattr(load_shed, "_pool_limit", lambda: value)

    set_to(0.8)
    return set_to


def test_a_nearly_full_pool_starts_shedding_with_the_loop_on_time(threshold, pool_limit):
    for _ in range(10):
        load_shed.observe(0.0, pool_saturation=0.9)
    assert load_shed.overloaded(), "a full pool makes requests wait 30 s for a connection; it must shed"

    for _ in range(80):
        load_shed.observe(0.0, pool_saturation=0.3)
    assert not load_shed.overloaded(), "it admits every turn again once the pool drains"


def test_a_momentary_pool_spike_refuses_nobody(threshold, pool_limit):
    refusing = []
    for _ in range(3):
        for saturation in (1.0, 1.0, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3):  # a 200 ms burst of checkouts
            load_shed.observe(0.0, pool_saturation=saturation)
            refusing.append(load_shed.overloaded() or load_shed._pool_full)
    assert not any(refusing), "brief bursts are normal; only a pool that stays full is overload"


def test_a_pool_below_its_limit_sheds_nothing(threshold, pool_limit):
    for _ in range(50):
        load_shed.observe(0.0, pool_saturation=0.79)
    assert not load_shed.overloaded()


def test_each_signal_has_its_own_off_switch(threshold, pool_limit):
    pool_limit(0.0)
    for _ in range(20):
        load_shed.observe(0.0, pool_saturation=1.0)
    assert not load_shed.overloaded(), "0 turns the pool signal off"

    threshold(0.0)
    pool_limit(0.8)
    for _ in range(20):
        load_shed.observe(10.0, pool_saturation=0.95)
    assert load_shed.overloaded(), "with the lag signal off, the pool signal still sheds"


def test_the_sampler_reads_the_pool(threshold, pool_limit, monkeypatch):
    from app.db import base

    monkeypatch.setattr(base, "pool_counts", lambda: {"saturation": 0.95})
    assert load_shed._pool_saturation() == 0.95
    monkeypatch.setattr(base, "pool_counts", lambda: None)
    assert load_shed._pool_saturation() == 0.0, "before the engine exists the pool is not full"

    def broken():
        raise RuntimeError("pool unreadable")

    monkeypatch.setattr(base, "pool_counts", broken)
    assert load_shed._pool_saturation() == 0.0, "an unreadable pool is not evidence of overload"


def test_the_health_snapshot_and_shedding_count_the_pool_the_same_way(monkeypatch):
    from app.core.observability import probes
    from app.db import base

    pool = SimpleNamespace(checkedout=lambda: 40, checkedin=lambda: 2, size=lambda: 25, _max_overflow=25)
    monkeypatch.setattr(base, "_engine", SimpleNamespace(pool=pool))

    assert probes.pool_snapshot() == {
        "in_use": 40, "idle": 2, "size": 25, "max_overflow": 25, "capacity": 50, "saturation": 0.8,
    }
    monkeypatch.setattr(base, "_engine", None)
    assert probes.pool_snapshot() is None


async def test_a_lagging_loop_admits_chat_starts_and_a_full_pool_refuses_them(threshold, pool_limit, monkeypatch):
    # The pool samples cap the share at 0.95, so the draw is pinned: a refusal must not depend on chance.
    monkeypatch.setattr(load_shed.random, "random", lambda: 0.0)
    load_shed._share = 1.0
    await load_shed.refuse_start_when_pool_full()  # loop lag alone: the start is let through

    for _ in range(10):
        load_shed.observe(0.0, pool_saturation=0.9)
    with pytest.raises(Exception) as refused:
        await load_shed.refuse_start_when_pool_full()
    assert refused.value.status_code == 503

    load_shed.observe(0.0, pool_saturation=0.2)
    await load_shed.refuse_start_when_pool_full()  # the pool drained: starts are admitted again


async def test_starting_a_chat_is_refused_before_opening_a_transaction(threshold, monkeypatch):
    opened = []

    async def _db():
        opened.append(True)
        yield SimpleNamespace()

    app = FastAPI()
    app.include_router(chat_public.router)
    register_error_handlers(app)
    app.dependency_overrides[get_db] = _db
    load_shed._share = 1.0
    load_shed._pool_full = True

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as http:
        response = await http.post("/api/v1/public/session", json={"key": "wk_any", "visitor": "visitor-12345"})

    assert response.status_code == 503, response.text
    assert 3 <= int(response.headers["Retry-After"]) <= 8
    assert opened == [], "a refused chat start must not cost a database round trip"
