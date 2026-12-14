from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from pydantic import ValidationError

from app.api.routes.agents import AgentUpdateRequest
from app.core.inbox.email_alert_limits import (
    HANDOFF_RATE_LIMITED_MESSAGE,
    alert_client_scope,
    current_alert_client,
    current_alert_client_ip_hash,
    hash_alert_client_ip,
    resolve_daily_limit,
)
from app.core.inbox.email_alerts import (
    EscalationEmailRetryableError,
    build_escalation_email_payload,
    resolve_escalation_recipient,
    send_escalation_email,
)
from app.workers.notification_jobs import notify_escalation_job


class _FakeRedis:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}
        self.expiries: dict[str, int] = {}

    async def get(self, key: str) -> str | None:
        return self.data.get(key)

    async def incr(self, key: str) -> int:
        nxt = int(self.data.get(key, "0")) + 1
        self.data[key] = str(nxt)
        return nxt

    async def expire(self, key: str, seconds: int, nx: bool = False) -> bool:
        if nx and key in self.expiries:
            return False
        self.expiries[key] = seconds
        return True

    async def set(self, key: str, value: str, ex: int | None = None, nx: bool = False) -> bool:
        if nx and key in self.data:
            return False
        self.data[key] = str(value)
        if ex is not None:
            self.expiries[key] = ex
        return True


def _settings(**overrides) -> SimpleNamespace:
    base = {
        "ESCALATION_EMAIL_ALERTS_ENABLED": True,
        "RESEND_API_KEY": "re_test_123",
        "ALERT_FROM_EMAIL": "Questo <alerts@questo.app>",
        "DASHBOARD_BASE_URL": "https://app.questo.app",
        "ESCALATION_ALERTS_IP_LIMIT": 2,
        "ESCALATION_ALERTS_IP_WINDOW_SECONDS": 3600,
        "escalation_alert_daily_limits": {"free": 10, "starter": 25, "growth": 50, "pro": 100},
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def _agent(*, enabled: bool = True, email: str | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        id="agent_123",
        user_id="user_1",
        name="Acme Support",
        escalation_alerts_enabled=enabled,
        escalation_email=email,
    )


def _user(*, email: str | None = "owner@acme.com", verified: bool = True) -> SimpleNamespace:
    return SimpleNamespace(id="user_1", email=email, email_verified=verified)


def _escalation(ticket_id: str = "ESC-ABC123", contact: str | None = None) -> SimpleNamespace:
    ctx: dict = {"query": "Do you ship to <Canada>?"}
    if contact:
        ctx["classification"] = {"category": "human_requested", "contact": contact}
    return SimpleNamespace(
        ticket_id=ticket_id,
        priority="high",
        reason="No shipping policy found.",
        reason_code="knowledge_gap",
        context=ctx,
    )


def _mock_db(row) -> AsyncMock:
    result = MagicMock()
    result.first.return_value = row
    db = AsyncMock()
    db.execute.return_value = result
    return db


def _patch_alert_env(monkeypatch, *, plan: str | None = "free", **setting_overrides) -> None:
    cfg = _settings(**setting_overrides)
    monkeypatch.setattr("app.core.inbox.email_alerts.get_settings", lambda: cfg)
    monkeypatch.setattr("app.core.inbox.email_alert_limits.get_settings", lambda: cfg)
    monkeypatch.setattr(
        "app.core.inbox.email_alerts.plan_slug_for",
        AsyncMock(return_value=plan),
    )


def test_resolve_recipient_prefers_custom_email():
    assert resolve_escalation_recipient(_agent(email=" support@acme.com "), _user()) == "support@acme.com"


def test_resolve_recipient_falls_back_to_signup_email():
    assert resolve_escalation_recipient(_agent(email=None), _user(email="owner@acme.com", verified=True)) == "owner@acme.com"
    assert resolve_escalation_recipient(_agent(email="   "), _user(email="owner@acme.com", verified=False)) == "owner@acme.com"


def test_resolve_recipient_skips_internal_placeholder_email():
    assert resolve_escalation_recipient(_agent(email=None), _user(email="user_1@user.internal", verified=False)) is None


def test_resolve_recipient_respects_disabled_toggle():
    assert resolve_escalation_recipient(_agent(enabled=False, email="support@acme.com"), _user()) is None


def test_hash_alert_client_ip_and_scope():
    assert hash_alert_client_ip("agent_1", None) is None
    assert hash_alert_client_ip("agent_1", "unknown") is None
    h1 = hash_alert_client_ip("agent_1", "203.0.113.10")
    h2 = hash_alert_client_ip("agent_1", " 203.0.113.10 ")
    h_other_agent = hash_alert_client_ip("agent_2", "203.0.113.10")
    assert h1 is not None and h1 == h2 and h1 != h_other_agent

    assert current_alert_client_ip_hash() is None
    with alert_client_scope("agent_1", " 203.0.113.10 "):
        assert current_alert_client_ip_hash() == h1
        assert current_alert_client().raw_ip == "203.0.113.10"
    assert current_alert_client_ip_hash() is None
    assert current_alert_client() is None


def test_resolve_daily_limit_by_plan():
    limits = {"free": 10, "starter": 25, "growth": 50, "pro": 100}
    assert resolve_daily_limit("free", limits) == 10
    assert resolve_daily_limit("starter", limits) == 25
    assert resolve_daily_limit("growth", limits) == 50
    assert resolve_daily_limit("pro", limits) == 100
    assert resolve_daily_limit("unknown_slug", limits) == 10
    assert resolve_daily_limit("internal", limits) is None
    assert resolve_daily_limit(None, limits) is None


def test_build_payload_escapes_html_and_includes_ticket_link():
    payload = build_escalation_email_payload(
        ticket_id="ESC-1",
        agent_id="agent_1",
        agent_name="Acme <Store>",
        priority="high",
        reason="Missing <policy>",
        reason_code="knowledge_gap",
        query="Ship to <Canada>?",
        recipient="support@acme.com",
        from_email="Questo <alerts@questo.app>",
        dashboard_base_url="https://app.questo.app/",
        reply_to="customer@example.com",
    )
    assert payload["to"] == ["support@acme.com"]
    assert payload["from"] == "Questo <alerts@questo.app>"
    assert payload["reply_to"] == "customer@example.com"
    assert "ESC-1" in payload["subject"]
    assert "<Store>" not in payload["html"]
    assert "&lt;Store&gt;" in payload["html"]
    assert "&lt;Canada&gt;" in payload["html"]
    assert "https://app.questo.app/agents/agent_1/activity?ticket=ESC-1" in payload["html"]
    assert "https://app.questo.app/agents/agent_1/activity?ticket=ESC-1" in payload["text"]
    assert "https://app.questo.app/agents/agent_1/settings" in payload["html"]
    assert "src='cid:questo-banner'" in payload["html"]
    assert "src='cid:questo-logo'" in payload["html"]
    cids = {att["content_id"]: att["filename"] for att in payload["attachments"]}
    assert cids == {
        "questo-banner": "questo-banner-orange.jpg",
        "questo-logo": "questo-logo-light.png",
    }


@pytest.mark.asyncio
async def test_send_escalation_email_noop_when_unconfigured(monkeypatch):
    _patch_alert_env(monkeypatch, RESEND_API_KEY="", ALERT_FROM_EMAIL="", DASHBOARD_BASE_URL="")
    db = _mock_db((_escalation(), _agent(), _user()))
    sent = await send_escalation_email(db, "ESC-ABC123", redis=_FakeRedis())
    assert sent is False
    db.execute.assert_not_called()


@pytest.mark.asyncio
async def test_send_escalation_email_posts_to_resend_and_records_daily(monkeypatch):
    _patch_alert_env(monkeypatch, plan="starter")
    redis = _FakeRedis()
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("authorization")
        captured["idem"] = request.headers.get("idempotency-key")
        captured["body"] = json.loads(request.content.decode())
        return httpx.Response(200, json={"id": "email_1"})

    db = _mock_db((_escalation(contact="visitor@example.com"), _agent(), _user()))
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        sent = await send_escalation_email(
            db, "ESC-ABC123", client_ip_hash="iphash1", client=client, redis=redis
        )

    assert sent is True
    assert captured["url"] == "https://api.resend.com/emails"
    assert captured["auth"] == "Bearer re_test_123"
    assert captured["idem"] == "notify_escalation:ESC-ABC123"
    assert captured["body"]["to"] == ["owner@acme.com"]
    assert captured["body"]["reply_to"] == "visitor@example.com"
    daily_keys = [k for k in redis.data if ":alert_daily:" in k]
    assert len(daily_keys) == 1 and redis.data[daily_keys[0]] == "1"


@pytest.mark.asyncio
async def test_ip_cooldown_blocks_third_alert_without_consuming_daily_quota(monkeypatch):
    _patch_alert_env(monkeypatch, plan="free", ESCALATION_ALERTS_IP_LIMIT=2)
    redis = _FakeRedis()
    ip_hash = hash_alert_client_ip("agent_123", "198.51.100.7")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"id": "ok"}))
    ) as client:
        assert await send_escalation_email(db=_mock_db((_escalation("ESC-1"), _agent(), _user())), ticket_id="ESC-1", client_ip_hash=ip_hash, client=client, redis=redis) is True
        assert await send_escalation_email(db=_mock_db((_escalation("ESC-2"), _agent(), _user())), ticket_id="ESC-2", client_ip_hash=ip_hash, client=client, redis=redis) is True
        # 3rd incognito tab from the same IP is blocked:
        assert await send_escalation_email(db=_mock_db((_escalation("ESC-3"), _agent(), _user())), ticket_id="ESC-3", client_ip_hash=ip_hash, client=client, redis=redis) is False

        # A different IP still succeeds and daily counter stayed at 2 before this send (now 3):
        other_ip_hash = hash_alert_client_ip("agent_123", "198.51.100.99")
        assert await send_escalation_email(db=_mock_db((_escalation("ESC-4"), _agent(), _user())), ticket_id="ESC-4", client_ip_hash=other_ip_hash, client=client, redis=redis) is True

    daily_keys = [k for k in redis.data if ":alert_daily:" in k]
    assert redis.data[daily_keys[0]] == "3"


@pytest.mark.asyncio
async def test_ip_cooldown_is_idempotent_on_worker_retry(monkeypatch):
    _patch_alert_env(monkeypatch, plan="free", ESCALATION_ALERTS_IP_LIMIT=2)
    redis = _FakeRedis()
    ip_hash = hash_alert_client_ip("agent_123", "198.51.100.7")

    # Attempt 1 fails transiently with 503 after reserving IP slot for ESC-1:
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(503))
    ) as client_503:
        with pytest.raises(EscalationEmailRetryableError):
            await send_escalation_email(
                _mock_db((_escalation("ESC-1"), _agent(), _user())),
                "ESC-1",
                client_ip_hash=ip_hash,
                client=client_503,
                redis=redis,
            )
    # Failed Resend call did NOT consume daily quota:
    assert not any(":alert_daily:" in k for k in redis.data)

    # Attempt 2 for ESC-1 succeeds and does NOT double-count the IP limit (still leaves room for ESC-2):
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"id": "ok"}))
    ) as client_ok:
        assert await send_escalation_email(_mock_db((_escalation("ESC-1"), _agent(), _user())), "ESC-1", client_ip_hash=ip_hash, client=client_ok, redis=redis) is True
        assert await send_escalation_email(_mock_db((_escalation("ESC-2"), _agent(), _user())), "ESC-2", client_ip_hash=ip_hash, client=client_ok, redis=redis) is True
        assert await send_escalation_email(_mock_db((_escalation("ESC-3"), _agent(), _user())), "ESC-3", client_ip_hash=ip_hash, client=client_ok, redis=redis) is False


@pytest.mark.asyncio
async def test_daily_cap_enforced_by_plan(monkeypatch):
    _patch_alert_env(monkeypatch, plan="free")
    redis = _FakeRedis()

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"id": "ok"}))
    ) as client:
        for idx in range(10):
            ip_hash = hash_alert_client_ip("agent_123", f"203.0.113.{idx + 1}")
            assert await send_escalation_email(
                _mock_db((_escalation(f"ESC-{idx}"), _agent(), _user())),
                f"ESC-{idx}",
                client_ip_hash=ip_hash,
                client=client,
                redis=redis,
            ) is True

        # 11th alert on Free plan is skipped even from a brand-new IP:
        ip_11 = hash_alert_client_ip("agent_123", "203.0.113.200")
        assert await send_escalation_email(
            _mock_db((_escalation("ESC-11"), _agent(), _user())),
            "ESC-11",
            client_ip_hash=ip_11,
            client=client,
            redis=redis,
        ) is False


@pytest.mark.asyncio
@pytest.mark.parametrize("status_code", [429, 500, 503])
async def test_send_escalation_email_retries_on_transient_status(monkeypatch, status_code):
    _patch_alert_env(monkeypatch, DASHBOARD_BASE_URL="")
    redis = _FakeRedis()
    db = _mock_db((_escalation(), _agent(), _user()))
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(status_code))
    ) as client:
        with pytest.raises(EscalationEmailRetryableError):
            await send_escalation_email(db, "ESC-ABC123", client=client, redis=redis)
    assert not any(":alert_daily:" in k for k in redis.data)


@pytest.mark.asyncio
async def test_send_escalation_email_does_not_retry_400(monkeypatch):
    _patch_alert_env(monkeypatch, DASHBOARD_BASE_URL="")
    redis = _FakeRedis()
    db = _mock_db((_escalation(), _agent(), _user()))
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(400))
    ) as client:
        assert await send_escalation_email(db, "ESC-ABC123", client=client, redis=redis) is False
    assert not any(":alert_daily:" in k for k in redis.data)


def test_agent_update_request_normalises_blank_escalation_email():
    req = AgentUpdateRequest(escalation_email="   ")
    assert req.escalation_email is None
    assert "escalation_email" in req.model_fields_set

    with pytest.raises(ValidationError):
        AgentUpdateRequest(escalation_email="not-an-email")


@pytest.mark.asyncio
async def test_notify_escalation_job_calls_session_factory_and_sends(monkeypatch):
    fake_db = MagicMock()
    cm = AsyncMock()
    cm.__aenter__.return_value = fake_db
    cm.__aexit__.return_value = None
    factory = MagicMock(return_value=cm)

    monkeypatch.setattr("app.workers.notification_jobs._session_factory", lambda: factory)
    send_mock = AsyncMock(return_value=True)
    monkeypatch.setattr("app.workers.notification_jobs.send_escalation_email", send_mock)

    async def fake_guarded(ctx, *, name, kind, ref, work):
        return await work()

    monkeypatch.setattr("app.workers.notification_jobs._guarded", fake_guarded)

    result = await notify_escalation_job(
        {"job_id": "notify_escalation:ESC-1"}, "ESC-1", client_ip_hash="iphash1"
    )
    assert result == "sent"
    factory.assert_called_once_with()
    send_mock.assert_awaited_once_with(fake_db, "ESC-1", client_ip_hash="iphash1")


@pytest.mark.asyncio
async def test_offline_empty_handoff_skips_alert_until_contact_submitted(monkeypatch):
    import uuid
    from app.api.routes.live_actions import HandoffBody, request_a_person

    conv_id = str(uuid.uuid4())
    session_obj = SimpleNamespace(agent_id="agent_123")
    decision_obj = SimpleNamespace(allowed=True)
    monkeypatch.setattr(
        "app.api.routes.live_actions._authorise",
        AsyncMock(return_value=(session_obj, decision_obj)),
    )
    monkeypatch.setattr("app.api.routes.live_actions.rate_limit.client_ip", lambda _: "203.0.113.5")

    created_calls: list[dict] = []

    class FakeHandler:
        def __init__(self, db):
            self.db = db

        async def create(self, **kwargs):
            created_calls.append(kwargs)
            return {"ticket_id": "ESC-NEW1"}

    monkeypatch.setattr("app.tools.escalation.EscalationHandler", FakeHandler)

    def make_db(existing_row, last_msg):
        res_avail = MagicMock()
        res_avail.scalar.return_value = False  # offline
        res_existing = MagicMock()
        res_existing.scalars.return_value.first.return_value = existing_row
        res_last = MagicMock()
        res_last.scalar_one_or_none.return_value = last_msg
        db = AsyncMock()
        db.info = {}
        db.execute.side_effect = [res_avail, res_existing, res_last, MagicMock()]
        cm = AsyncMock()
        cm.__aenter__.return_value = db
        cm.__aexit__.return_value = None
        return db, MagicMock(return_value=cm)

    # 1. Empty offline handoff (no email, no note, no prior message) -> notify=False
    db1, sf1 = make_db(None, "")
    req = SimpleNamespace(headers={}, client=SimpleNamespace(host="203.0.113.5"))
    res1 = await request_a_person(
        conv_id, HandoffBody(email="", note=""), req, session_factory=sf1
    )
    assert res1["ticket_id"] == "ESC-NEW1"
    assert created_calls[-1]["notify"] is False

    # 2. Follow-up contact email on existing ticket -> schedules enqueue_escalation_alert
    existing = SimpleNamespace(
        ticket_id="ESC-NEW1",
        context={"query": ""},
        reason="The customer asked to speak to a person from the chat widget.",
    )
    res_avail2 = MagicMock()
    res_avail2.scalar.return_value = False
    res_existing2 = MagicMock()
    res_existing2.scalars.return_value.first.return_value = existing
    db2 = AsyncMock()
    db2.info = {}
    db2.execute.side_effect = [res_avail2, res_existing2]
    cm2 = AsyncMock()
    cm2.__aenter__.return_value = db2
    cm2.__aexit__.return_value = None
    sf2 = MagicMock(return_value=cm2)

    res2 = await request_a_person(
        conv_id, HandoffBody(email="buyer@example.com", note=""), req, session_factory=sf2
    )
    assert res2["already_open"] is True
    assert len(db2.info.get("after_commit", [])) == 1 or any(
        isinstance(v, list) and len(v) == 1 for v in db2.info.values()
    )


def test_handoff_rate_limit_ceilings_match_3_per_hour_and_5_per_day():
    from app.core.security import rate_limit

    ceilings = {c.dimension: c for c in rate_limit.ceilings("handoff")}
    assert set(ceilings) == {"ip_hour", "ip_day"}
    assert ceilings["ip_hour"].burst == 3
    assert ceilings["ip_hour"].per_minute == pytest.approx(3 / 60.0)
    assert ceilings["ip_day"].burst == 5
    assert ceilings["ip_day"].per_minute == pytest.approx(5 / 1440.0)


@pytest.mark.asyncio
async def test_request_a_person_and_chat_handoff_block_fourth_new_ticket_per_hour(monkeypatch):
    import json as pyjson
    import uuid
    from fastapi.responses import JSONResponse
    from app.api.routes.live_actions import HandoffBody, request_a_person
    from app.core.agent.handoff_ticket import finalise_handoff
    from app.tools.base import ToolContext
    from app.tools.escalation import EscalateInput, EscalateToHumanTool

    agent_id = f"agent_{uuid.uuid4().hex[:8]}"
    spammer_ip = f"198.51.100.{int(uuid.uuid4().hex[:2], 16)}"
    other_ip = f"203.0.113.{int(uuid.uuid4().hex[:2], 16)}"

    # Force local token-bucket evaluation isolated from any local Redis instance.
    class _DownRedis:
        async def eval(self, *args, **kwargs):
            raise RuntimeError("offline for unit test")

    monkeypatch.setattr("app.core.security.rate_limit._get_redis", lambda: _DownRedis())
    monkeypatch.setattr("app.tools.escalation.transitions.record_creation", lambda *a, **kw: None)
    monkeypatch.setattr(
        "app.api.routes.live_actions._authorise",
        AsyncMock(
            return_value=(
                SimpleNamespace(agent_id=agent_id),
                SimpleNamespace(allowed=True),
            )
        ),
    )

    def make_tool_db(existing_row=None):
        res_existing = MagicMock()
        res_existing.scalars.return_value.first.return_value = existing_row
        db = AsyncMock()
        db.info = {}
        db.add = MagicMock()
        nested = AsyncMock()
        nested.__aenter__.return_value = None
        nested.__aexit__.return_value = False
        db.begin_nested = MagicMock(return_value=nested)
        db.execute.side_effect = [res_existing, MagicMock()]
        return db

    def make_live_sf(existing_row=None):
        res_avail = MagicMock()
        res_avail.scalar.return_value = True
        res_existing_route = MagicMock()
        res_existing_route.scalars.return_value.first.return_value = existing_row
        res_last = MagicMock()
        res_last.scalar_one_or_none.return_value = "help please"
        res_existing_handler = MagicMock()
        res_existing_handler.scalars.return_value.first.return_value = None
        db = AsyncMock()
        db.info = {}
        db.add = MagicMock()
        db.execute.side_effect = [
            res_avail,
            res_existing_route,
            res_last,
            res_existing_handler,
            MagicMock(),
            MagicMock(),
        ]
        cm = AsyncMock()
        cm.__aenter__.return_value = db
        cm.__aexit__.return_value = None
        return MagicMock(return_value=cm)

    tool = EscalateToHumanTool()
    inp = EscalateInput(reason="Customer explicitly asked for a human agent.", customer_query="talk to human")

    # 1. Chat message escalation #1 from spammer_ip succeeds:
    with alert_client_scope(agent_id, spammer_ip):
        r1 = await tool.execute(
            inp,
            ToolContext(user_id="user_1", conversation_id=str(uuid.uuid4()), agent_id=agent_id, db=make_tool_db()),
        )
    assert r1.success is True and r1.data["ticket_id"].startswith("ESC-")

    # 2. Widget button handoff #2 from same spammer_ip succeeds:
    monkeypatch.setattr("app.api.routes.live_actions.rate_limit.client_ip", lambda _: spammer_ip)
    req = SimpleNamespace(headers={}, client=SimpleNamespace(host=spammer_ip))
    r2 = await request_a_person(
        str(uuid.uuid4()), HandoffBody(email="", note="help"), req, session_factory=make_live_sf()
    )
    assert isinstance(r2, dict) and r2["ticket_id"].startswith("ESC-")

    # 3. Chat message escalation #3 from same spammer_ip succeeds (hourly limit is 3):
    with alert_client_scope(agent_id, spammer_ip):
        r2b = await tool.execute(
            inp,
            ToolContext(user_id="user_1", conversation_id=str(uuid.uuid4()), agent_id=agent_id, db=make_tool_db()),
        )
    assert r2b.success is True and r2b.data["ticket_id"].startswith("ESC-")

    # 4a. Chat message escalation #4 from the same IP in the same hour is blocked (no ticket, rate_limited=True):
    with alert_client_scope(agent_id, spammer_ip):
        r3 = await tool.execute(
            inp,
            ToolContext(user_id="user_1", conversation_id=str(uuid.uuid4()), agent_id=agent_id, db=make_tool_db()),
        )
    assert r3.success is False
    assert r3.data["rate_limited"] is True
    assert r3.data["message"] == HANDOFF_RATE_LIMITED_MESSAGE

    # And finalise_handoff preserves the rate-limited message without offering or filing a ticket:
    state = {
        "source": "widget",
        "response_type": "escalate",
        "conversation_id": str(uuid.uuid4()),
        "user_id": "user_1",
        "agent_id": agent_id,
        "escalation": {"rate_limited": True, "reason": r3.data["reason"], "reason_code": "agent_requested"},
    }
    await finalise_handoff(AsyncMock(), state)
    assert state["answer"] == HANDOFF_RATE_LIMITED_MESSAGE
    assert state["escalation"]["ticket_id"] is None
    assert "offer" not in state["escalation"]

    # 3b. Widget button handoff #3 from same IP also returns 429 + Retry-After:
    blocked = await request_a_person(
        str(uuid.uuid4()), HandoffBody(email="", note="help"), req, session_factory=make_live_sf()
    )
    assert isinstance(blocked, JSONResponse)
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1
    body = pyjson.loads(blocked.body.decode())
    assert body["error"]["code"] == "rate_limited"
    assert "support requests" in body["error"]["message"].lower()

    # Follow-up contact email on an already-open conversation is NOT blocked:
    open_ticket = SimpleNamespace(
        ticket_id="ESC-OPEN1",
        context={"query": "help"},
        reason="Asked for a person",
    )
    followup = await request_a_person(
        str(uuid.uuid4()),
        HandoffBody(email="real@example.com", note=""),
        req,
        session_factory=make_live_sf(existing_row=open_ticket),
    )
    assert isinstance(followup, dict) and followup["already_open"] is True

    # A different IP can still create a ticket:
    monkeypatch.setattr("app.api.routes.live_actions.rate_limit.client_ip", lambda _: other_ip)
    req_other = SimpleNamespace(headers={}, client=SimpleNamespace(host=other_ip))
    other_res = await request_a_person(
        str(uuid.uuid4()), HandoffBody(email="", note="help"), req_other, session_factory=make_live_sf()
    )
    assert isinstance(other_res, dict) and other_res["ticket_id"].startswith("ESC-")
