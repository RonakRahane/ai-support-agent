from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient

from app.api.errors import register_error_handlers
from app.api.routes import chat_public
from app.config import Settings
from app.core.chat.request_reads import AgentAndConversation
from app.core.chat.service import ChatOutcome
from app.core.resilience.circuit_breaker import reset_all_breakers
from app.core.security import origins, public_auth, rate_limit, rate_limit_plans
from app.db.base import get_db
from tests.patching import set_everywhere

MERCHANT_ORIGIN = "https://shop.example.com"
ATTACKER_ORIGIN = "https://stolen-snippet.example.net"

TEST_SECRET = "unit-test-application-secret"


def _settings(**overrides) -> Settings:
    overrides.setdefault("ENCRYPTION_KEY", TEST_SECRET)
    return Settings(LLM_PROVIDER="ollama", LLM_MODEL="t", **overrides)


@pytest.fixture(autouse=True)
def deterministic_secret(monkeypatch):
    monkeypatch.setattr(public_auth, "get_settings", lambda: _settings(APP_ENV="development"))
    for key in public_auth.rejection_stats():
        public_auth._rejections[key] = 0
    yield


@pytest.fixture(autouse=True)
def limiter_settings(monkeypatch):
    fixed = _settings(APP_ENV="development", BILLING_ENABLED=False)
    set_everywhere(monkeypatch, rate_limit, "get_settings", lambda: fixed)
    rate_limit_plans.reset_plan_cache()
    yield


@pytest.fixture
def agent():
    return SimpleNamespace(
        id="agent_merchant_1",
        user_id="user_merchant_1",
        config={"allowed_origins": [MERCHANT_ORIGIN]},
    )


class SharedBuckets:
    def __init__(self) -> None:
        self.state: dict[str, tuple[float, float]] = {}
        self.now = 1_000.0
        self.keys_touched: list[str] = []

    async def eval(self, _script, _numkeys, key, capacity, refill_per_second, cost, _ttl):
        self.keys_touched.append(key)
        tokens, last = self.state.get(key, (float(capacity), self.now))
        tokens = min(float(capacity), tokens + max(0.0, self.now - last) * float(refill_per_second))

        allowed, retry_after = 0, 0
        if tokens >= cost:
            allowed, tokens = 1, tokens - cost
        else:
            retry_after = int(-(-(cost - tokens) // float(refill_per_second)))

        self.state[key] = (tokens, self.now)
        return [allowed, str(tokens), retry_after]


@pytest.fixture
def redis(monkeypatch):
    buckets = SharedBuckets()
    client = AsyncMock()
    client.eval = AsyncMock(side_effect=buckets.eval)
    client.buckets = buckets

    monkeypatch.setattr(rate_limit, "_get_redis", lambda: client)
    reset_all_breakers()
    for key in rate_limit.stats():
        rate_limit._stats[key] = 0
    monkeypatch.setattr(rate_limit, "_last_alarm", None)
    return client


@pytest.fixture
def answered():
    return AsyncMock(
        return_value=ChatOutcome(conversation_id="conv_1", message="Here is your answer.")
    )


@pytest.fixture
async def client(monkeypatch, agent, answered, redis):
    app = FastAPI()
    app.include_router(chat_public.router)
    register_error_handlers(app)

    async def _db():
        yield AsyncMock()

    app.dependency_overrides[get_db] = _db
    set_everywhere(monkeypatch, chat_public, "read_agent_and_conversation", AsyncMock(return_value=AgentAndConversation(agent, None)))
    monkeypatch.setattr(chat_public, "resolve_public_agent", AsyncMock(return_value=agent))
    set_everywhere(monkeypatch, chat_public, "answer_question", answered)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as http:
        yield http


async def _session_token(client, origin: str = MERCHANT_ORIGIN, agent_id: str = "agent_merchant_1") -> str:
    response = await client.post(
        "/api/v1/public/session", json={"agent_id": agent_id}, headers={"Origin": origin}
    )
    assert response.status_code == 200, response.text
    return response.json()["token"]


def _chat(client, token: str | None, origin: str | None = MERCHANT_ORIGIN, **body):
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if origin:
        headers["Origin"] = origin
    return client.post("/api/v1/public/chat", json={"message": "hello", **body}, headers=headers)


async def test_session_is_refused_from_an_unregistered_origin(client):
    response = await client.post(
        "/api/v1/public/session",
        json={"agent_id": "agent_merchant_1"},
        headers={"Origin": ATTACKER_ORIGIN},
    )

    assert response.status_code == 403
    assert public_auth.rejection_stats()["unregistered_origin"] == 1


async def test_session_is_refused_when_no_origin_is_sent(client):
    response = await client.post("/api/v1/public/session", json={"agent_id": "agent_merchant_1"})

    assert response.status_code == 403
    assert public_auth.rejection_stats()["missing_origin"] == 1


async def test_an_agent_with_no_registered_domains_serves_nobody(client, agent):
    agent.config = {}

    response = await client.post(
        "/api/v1/public/session",
        json={"agent_id": agent.id},
        headers={"Origin": MERCHANT_ORIGIN},
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    "registered,origin,allowed",
    [
        ("https://shop.example.com", "https://shop.example.com", True),
        ("shop.example.com", "https://shop.example.com", True),
        ("https://*.example.com", "https://checkout.example.com", True),
        ("https://*.example.com", "https://evilexample.com", False),
        ("https://*.example.com", "https://example.com.attacker.net", False),
        ("https://shop.example.com", "http://shop.example.com", False),
        ("https://shop.example.com", "https://shop.example.com:8443", False),
    ],
)
def test_allowlist_matching_does_not_admit_lookalike_domains(agent, registered, origin, allowed):
    agent.config = {"allowed_origins": [registered]}

    assert public_auth.origin_is_allowed(agent, origins.normalise_origin(origin)) is allowed


async def test_the_dashboard_origin_is_admitted_in_development_only(monkeypatch, agent):
    monkeypatch.setattr(public_auth, "get_settings", lambda: _settings(APP_ENV="development"))
    assert public_auth.origin_is_allowed(agent, "http://localhost:3000") is True
    assert public_auth.origin_is_allowed(agent, "http://localhost:3001") is False

    monkeypatch.setattr(public_auth, "get_settings", lambda: _settings(APP_ENV="production"))
    assert public_auth.origin_is_allowed(agent, "http://localhost:3000") is False


async def test_public_chat_without_a_session_is_refused(client):
    response = await _chat(client, token=None, agent_id="agent_merchant_1")

    assert response.status_code == 401


async def test_public_chat_ignores_the_agent_id_in_the_body(client, agent, answered):
    token = await _session_token(client)

    response = await _chat(client, token, agent_id="agent_of_another_merchant")

    assert response.status_code == 200
    assert chat_public.read_agent_and_conversation.await_args.kwargs["agent_id"] == agent.id


async def test_a_tampered_session_token_is_rejected(client):
    token = await _session_token(client)
    version, payload, signature = token.split(".")

    forged_claims = json.loads(public_auth._unb64(payload))
    forged_claims["aid"] = "agent_of_another_merchant"
    forged_payload = public_auth._b64(json.dumps(forged_claims, separators=(",", ":"), sort_keys=True).encode())

    response = await _chat(client, f"{version}.{forged_payload}.{signature}")

    assert response.status_code == 401


async def test_an_expired_session_is_rejected(client, monkeypatch):
    # Issued already expired: patching time.time globally would break the HTTP client and the event loop.
    monkeypatch.setattr(public_auth, "session_ttl_seconds", lambda: -1)
    token = await _session_token(client)

    response = await _chat(client, token)

    assert response.status_code == 401
    assert public_auth.rejection_stats()["expired_token"] == 1


async def test_a_session_cannot_be_replayed_from_another_origin(client):
    token = await _session_token(client)

    response = await _chat(client, token, origin=ATTACKER_ORIGIN)

    assert response.status_code == 403


async def test_removing_a_domain_revokes_live_sessions_immediately(client, agent):
    token = await _session_token(client)
    agent.config = {"allowed_origins": ["https://a-different-domain.example.com"]}

    response = await _chat(client, token)

    assert response.status_code == 403

def _chat_ceiling(dimension: str) -> rate_limit.Ceiling:
    return next(c for c in rate_limit.ceilings("chat") if c.dimension == dimension)


async def test_over_limit_chat_is_refused_with_retry_after(client, redis):
    token = await _session_token(client)
    burst = rate_limit.ceilings("chat")[0].burst

    for _ in range(burst):
        assert (await _chat(client, token)).status_code == 200

    refused = await _chat(client, token)

    assert refused.status_code == 429
    assert int(refused.headers["Retry-After"]) >= 1
    assert refused.json()["error"]["code"] == "rate_limited"


async def test_the_ceiling_is_shared_across_processes(client, redis):
    token = await _session_token(client)
    burst = rate_limit.ceilings("chat")[0].burst

    for _ in range(burst):
        rate_limit._stats.update(allowed=0, limited=0, degraded=0)
        reset_all_breakers()
        assert (await _chat(client, token)).status_code == 200

    rate_limit._stats.update(allowed=0, limited=0, degraded=0)
    reset_all_breakers()

    assert (await _chat(client, token)).status_code == 429
    assert redis.eval.await_count > burst


async def test_a_flood_does_not_drain_the_merchants_shared_bucket(client, redis):
    token = await _session_token(client)
    agent_key = rate_limit.bucket_key(
        "chat",
        rate_limit.Bucket(
            "agent",
            "agent_merchant_1",
            rate_limit.scaled(_chat_ceiling("agent"), 1.0),
        ),
    )

    for _ in range(rate_limit.ceilings("chat")[0].burst):
        await _chat(client, token)

    tokens_before = redis.buckets.state[agent_key][0]
    assert (await _chat(client, token)).status_code == 429

    assert redis.buckets.state[agent_key][0] == tokens_before


async def test_buckets_refill_so_a_limited_visitor_is_not_locked_out(client, redis):
    token = await _session_token(client)

    for _ in range(rate_limit.ceilings("chat")[0].burst):
        await _chat(client, token)
    assert (await _chat(client, token)).status_code == 429

    redis.buckets.now += 60

    assert (await _chat(client, token)).status_code == 200


@pytest.fixture
def three_a_day(monkeypatch):
    fixed = _settings(APP_ENV="development", BILLING_ENABLED=False, RATE_LIMIT_CHAT_IP_PER_DAY=3)
    set_everywhere(monkeypatch, rate_limit, "get_settings", lambda: fixed)


async def test_one_address_cannot_spend_an_agents_day_by_pacing_under_the_minute_ceilings(client, redis, three_a_day):
    token = await _session_token(client)

    for _ in range(3):
        assert (await _chat(client, token)).status_code == 200
        redis.buckets.now += 60
    refused = await _chat(client, token)

    assert refused.status_code == 429
    assert int(refused.headers["Retry-After"]) > 3600, "a paced flood is told to come back in a minute"
    assert any(key.endswith(":rl:chat:ip_day:agent_merchant_1:127.0.0.1") for key in redis.buckets.keys_touched), (
        "the daily allowance must be per agent, so one shop's visitor cannot spend another shop's"
    )

    redis.buckets.now += 24 * 3600
    assert (await _chat(client, token)).status_code == 200, "the allowance never came back"


async def test_an_address_over_its_day_does_not_drain_the_merchants_shared_bucket(client, redis, three_a_day):
    token = await _session_token(client)
    agent_key = rate_limit.bucket_key("chat", rate_limit.Bucket("agent", "agent_merchant_1", (0, 0.0)))
    for _ in range(3):
        redis.buckets.now += 60
        await _chat(client, token)

    # Same instant as the last answer, so no refill can hide a token the refused request took.
    tokens_before = redis.buckets.state[agent_key][0]
    refused = await _chat(client, token)

    assert refused.status_code == 429 and int(refused.headers["Retry-After"]) > 3600, "not the daily refusal"
    assert redis.buckets.state[agent_key][0] == tokens_before


async def test_a_slow_bucket_outlives_the_default_expiry_so_it_never_resets_to_full_early(client, redis):
    token = await _session_token(client)
    await _chat(client, token)

    ttls = {call.args[2].split(":rl:")[1].split(":")[1]: call.args[6] for call in redis.eval.await_args_list}

    assert ttls["ip_day"] >= 24 * 3600
    assert ttls["session"] == ttls["ip"] == rate_limit.BUCKET_TTL_SECONDS


async def test_the_limiter_fails_open_and_alarms_when_redis_is_down(client, redis, caplog):
    token = await _session_token(client)
    redis.eval.side_effect = ConnectionError("redis is unreachable")

    with caplog.at_level("ERROR"):
        response = await _chat(client, token)

    assert response.status_code == 200
    assert rate_limit.stats()["degraded"] >= 1
    assert any("UNMETERED" in record.message for record in caplog.records)


async def test_forwarded_for_is_ignored_unless_a_proxy_is_configured(monkeypatch):
    request = SimpleNamespace(
        headers={"x-forwarded-for": "9.9.9.9, 203.0.113.7"},
        client=SimpleNamespace(host="203.0.113.7"),
    )

    monkeypatch.setattr(
        rate_limit, "get_settings", lambda: _settings(RATE_LIMIT_TRUSTED_PROXY_HOPS=0)
    )
    assert rate_limit.client_ip(request) == "203.0.113.7"

    # Behind one trusted proxy, trust the rightmost entry it appended, never the client-supplied head.
    monkeypatch.setattr(
        rate_limit, "get_settings", lambda: _settings(RATE_LIMIT_TRUSTED_PROXY_HOPS=1)
    )
    assert rate_limit.client_ip(request) == "203.0.113.7"


async def test_the_handshake_is_limited_before_the_database_is_touched(client, redis):
    burst = rate_limit.ceilings("session")[0].burst

    for _ in range(burst):
        response = await client.post(
            "/api/v1/public/session",
            json={"agent_id": "agent_merchant_1"},
            headers={"Origin": MERCHANT_ORIGIN},
        )
        assert response.status_code == 200

    refused = await client.post(
        "/api/v1/public/session",
        json={"agent_id": "agent_merchant_1"},
        headers={"Origin": MERCHANT_ORIGIN},
    )

    assert refused.status_code == 429


async def test_production_refuses_to_sign_sessions_without_a_secret(monkeypatch, agent):
    monkeypatch.setattr(
        public_auth, "get_settings", lambda: _settings(APP_ENV="production", ENCRYPTION_KEY="")
    )

    with pytest.raises(HTTPException) as refused:
        public_auth.issue_session(agent, MERCHANT_ORIGIN)

    assert refused.value.status_code == 503


def _plan_lookup_db(owner_id: str, plan_slug: str, status: str = "active"):
    owner = SimpleNamespace(scalar_one_or_none=lambda: owner_id)
    # Row is (role, email, email_verified, subscription); an unverified admin is not staff, so the plan is not unlimited.
    subscription = SimpleNamespace(
        one_or_none=lambda: (
            "admin", "merchant@example.test", False,
            SimpleNamespace(plan_slug=plan_slug, status=status, current_period_end=None),
        )
    )
    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[owner, subscription])
    return db


def _capacity_for(redis, key_fragment: str) -> float:
    for call in redis.eval.await_args_list:
        if key_fragment in call.args[2]:
            return call.args[3]
    raise AssertionError(f"no bucket matching {key_fragment!r} was evaluated")


async def test_a_paid_merchants_widget_gets_a_higher_agent_ceiling(
    monkeypatch, agent, answered, redis
):
    set_everywhere(
        monkeypatch,
        rate_limit,
        "get_settings",
        lambda: _settings(APP_ENV="development", BILLING_ENABLED=True),
    )
    rate_limit_plans.reset_plan_cache()

    app = FastAPI()
    app.include_router(chat_public.router)
    register_error_handlers(app)
    app.dependency_overrides[get_db] = lambda: _plan_lookup_db("user_merchant_1", "pro")
    set_everywhere(monkeypatch, chat_public, "read_agent_and_conversation", AsyncMock(return_value=AgentAndConversation(agent, None)))
    monkeypatch.setattr(chat_public, "resolve_public_agent", AsyncMock(return_value=agent))
    set_everywhere(monkeypatch, chat_public, "answer_question", answered)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as http:
        token = await _session_token(http)
        assert (await _chat(http, token)).status_code == 200

    multiplier = _settings().rate_limit_chat_plan_multipliers["pro"]

    assert _capacity_for(redis, ":rl:chat:agent:agent_merchant_1") == _chat_ceiling("agent").burst * multiplier
    assert _capacity_for(redis, ":rl:chat:session:") == _chat_ceiling("session").burst
    assert _capacity_for(redis, ":rl:chat:ip:") == _chat_ceiling("ip").burst
    assert _capacity_for(redis, ":rl:chat:ip_day:") == _chat_ceiling("ip_day").burst, "a plan raised a stranger's allowance"


async def test_the_handshake_is_priced_without_touching_the_database(
    monkeypatch, agent, answered, redis
):
    set_everywhere(
        monkeypatch,
        rate_limit,
        "get_settings",
        lambda: _settings(APP_ENV="development", BILLING_ENABLED=True),
    )
    rate_limit_plans.reset_plan_cache()

    db = AsyncMock()
    db.execute = AsyncMock(side_effect=AssertionError("the handshake must not query"))

    app = FastAPI()
    app.include_router(chat_public.router)
    register_error_handlers(app)
    app.dependency_overrides[get_db] = lambda: db
    set_everywhere(monkeypatch, chat_public, "read_agent_and_conversation", AsyncMock(return_value=AgentAndConversation(agent, None)))
    monkeypatch.setattr(chat_public, "resolve_public_agent", AsyncMock(return_value=agent))

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as http:
        response = await http.post(
            "/api/v1/public/session",
            json={"agent_id": "agent_merchant_1"},
            headers={"Origin": MERCHANT_ORIGIN},
        )

    assert response.status_code == 200
    db.execute.assert_not_awaited()
    base = rate_limit.ceilings("session")
    assert _capacity_for(redis, ":rl:session:agent:agent_merchant_1") == base[1].burst


@pytest.fixture
def stampable_agent(agent):
    agent.widget_first_seen_at = None
    agent.widget_last_seen_at = None
    agent.widget_last_origin = None
    return agent


class TestTheInstallLampLightsOnlyOnAVerifiedHandshake:
    async def test_a_verified_handshake_stamps_install_and_liveness(
        self, client, stampable_agent
    ):
        response = await client.post(
            "/api/v1/public/session",
            json={"agent_id": stampable_agent.id},
            headers={"Origin": MERCHANT_ORIGIN},
        )
        assert response.status_code == 200

        assert stampable_agent.widget_first_seen_at is not None, (
            "a verified handshake did not set first_seen — the deploy page "
            "will say this widget has never been installed while it is live"
        )
        assert stampable_agent.widget_last_seen_at == stampable_agent.widget_first_seen_at
        assert stampable_agent.widget_last_origin == MERCHANT_ORIGIN

    async def test_a_refused_origin_lights_nothing(self, client, stampable_agent):
        response = await client.post(
            "/api/v1/public/session",
            json={"agent_id": stampable_agent.id},
            headers={"Origin": "https://attacker.example"},
        )
        assert response.status_code == 403

        assert stampable_agent.widget_first_seen_at is None, (
            "a refused origin lit the install lamp — 'connected' now means "
            "'someone tried', and the merchant debugs their site instead of "
            "their allowlist"
        )
        assert stampable_agent.widget_last_origin is None

    async def test_first_seen_is_set_once_and_last_seen_moves(
        self, client, stampable_agent
    ):
        first = await client.post(
            "/api/v1/public/session",
            json={"agent_id": stampable_agent.id},
            headers={"Origin": MERCHANT_ORIGIN},
        )
        assert first.status_code == 200
        installed_at = stampable_agent.widget_first_seen_at

        second = await client.post(
            "/api/v1/public/session",
            json={"agent_id": stampable_agent.id},
            headers={"Origin": MERCHANT_ORIGIN},
        )
        assert second.status_code == 200

        assert stampable_agent.widget_first_seen_at == installed_at, (
            "first_seen moved on the second handshake; the install date now "
            "means 'most recent visitor' and dates nothing"
        )
        assert stampable_agent.widget_last_seen_at >= installed_at


def test_the_visitor_id_is_signed_into_the_session_and_read_back(agent):
    token, _ = public_auth.issue_session(
        agent, "https://shop.example.com", visitor_id="b1f9a4c2-7d3e-4c1a-9f0e-1234567890ab",
    )
    session = public_auth.verify_session(f"Bearer {token}", "https://shop.example.com")
    assert session.visitor_id == "b1f9a4c2-7d3e-4c1a-9f0e-1234567890ab"

    token, _ = public_auth.issue_session(agent, "https://shop.example.com")
    assert public_auth.verify_session(f"Bearer {token}", "https://shop.example.com").visitor_id is None


def test_a_visitor_id_is_bounded_and_character_restricted():
    assert public_auth.clean_visitor_id("  abcdefgh-1234_XYZ  ") == "abcdefgh-1234_XYZ"
    for bad in ("short", "has space in it", "x" * 101, "semi;colon", "", None):
        assert public_auth.clean_visitor_id(bad) is None, repr(bad)


async def test_the_live_channel_refuses_a_conversation_of_another_visitor():
    import inspect

    from app.api.routes import live
    from app.core.chat import request_reads

    source = inspect.getsource(live)
    assert "visitor_id=session.visitor_id" in source
    assert "if read.conversation is None:" in source
    reads = inspect.getsource(request_reads.read_agent_and_conversation)
    assert "_visitor_clause(visitor_id)" in reads
    assert "if wanted is None or not visitor_id:" in reads, "a session with no visitor must own nothing"


async def test_resuming_a_conversation_requires_the_same_visitor():
    import inspect

    from app.core.chat import request_reads, service

    source = inspect.getsource(service._load_conversation)
    assert "Conversation.visitor_id == visitor_id" in source
    assert "if conversation_id and visitor_id:" in source, "no visitor → no resume, a fresh conversation"
    reads = inspect.getsource(request_reads.read_agent_and_conversation)
    assert "Conversation.user_id == Agent.user_id" in reads and "_visitor_clause(visitor_id)" in reads


async def test_the_history_and_profile_readers_are_visitor_scoped():
    import inspect

    from app.core.memory import hydrator, long_term
    from app.tools import customer, history

    assert "_visitor_clause(context.visitor_id)" in inspect.getsource(history)
    assert "visitor_id=context.visitor_id" in inspect.getsource(customer)
    assert inspect.getsource(long_term).count("_visitor_clause(visitor_id)") >= 4
    assert "_visitor_clause(visitor_id)" in inspect.getsource(
        hydrator.MemoryHydrator._load_open_escalations
    )


def test_a_session_with_no_visitor_matches_no_conversation_at_all():
    from app.core.memory.long_term import _visitor_clause

    for nothing in (None, ""):
        assert str(_visitor_clause(nothing)) == "false", (
            f"a session with visitor {nothing!r} must match no rows; "
            f"got {str(_visitor_clause(nothing))!r}"
        )

    assert "IS NULL" not in str(_visitor_clause(None))
    assert str(_visitor_clause("visitor_abc")) == "conversations.visitor_id = :visitor_id_1"


def test_the_public_door_answers_with_the_public_shape():
    from app.api.routes.chat import PublicChatResponse, _to_public_response
    from app.core.chat.service import ChatOutcome

    outcome = ChatOutcome(
        conversation_id="c1", message="Hello", confidence_score=0.9, confidence_action="answer",
        confidence_factors={"citation_count": 2}, confidence_reasoning="<thought>secret</thought>",
        citations=[{"chunk_id": "x", "title": "Policy", "excerpt": "…", "score": 0.8, "internal": "no"}],
        classification={"category": "billing"},
        escalation={"ticket_id": "ESC-1", "priority": "low", "reason": "operator-facing detail"},
        trace_id="t", response_type="escalate",
        tool_calls=[{"tool_name": "get_past_conversations", "result": {"conversations": ["other visitor"]}}],
    )
    public = _to_public_response(outcome)
    assert isinstance(public, PublicChatResponse)
    body = public.model_dump()
    for forbidden in ("tool_calls", "confidence_reasoning", "confidence_factors", "classification", "trace_id", "faithfulness_verdict"):
        assert forbidden not in body, forbidden
    assert body["escalation"] == {"ticket_id": "ESC-1", "priority": "low"}
    assert body["citations"] == [{"chunk_id": "x", "title": "Policy", "excerpt": "…", "score": 0.8, "kind": "kb"}]
    assert body["message"] == "Hello" and body["conversation_id"] == "c1"


def _offer_outcome(*, human_available: bool) -> ChatOutcome:
    return ChatOutcome(
        conversation_id="c1", message="Would you like that?", confidence_score=0.0,
        confidence_action="escalate", confidence_factors={}, confidence_reasoning="",
        citations=[], classification={},
        escalation={
            "offer": True, "human_available": human_available, "ticket_id": None,
            "priority": "medium", "reason_code": "knowledge_gap", "reason": "operator-facing detail",
        },
        trace_id="t", response_type="escalate", tool_calls=[],
    )


@pytest.mark.parametrize("human_available", [False, True])
def test_an_offer_reaches_the_widget_as_an_offer(human_available):
    from app.api.routes.chat import _to_public_response

    body = _to_public_response(_offer_outcome(human_available=human_available)).model_dump()
    assert body["escalation"] == {
        "ticket_id": None, "priority": "medium", "offer": True, "human_available": human_available,
    }


def test_every_escalation_field_the_widget_reads_survives_the_public_shape():
    import re
    from pathlib import Path

    from app.api.routes.chat import _to_public_response

    transcript = (
        Path(__file__).resolve().parents[4] / "packages/widget-core/src/chat/transcript.ts"
    ).read_text()
    declared = re.search(r"\(response\.escalation \|\| null\) as\s*\{([^}]*)\}", transcript)
    assert declared, "could not find the widget's escalation type in transcript.ts"
    fields = set(re.findall(r"(\w+)\?:", declared.group(1)))
    assert {"ticket_id", "offer", "human_available"} <= fields, fields

    sent = _to_public_response(_offer_outcome(human_available=False)).model_dump()["escalation"]
    missing = fields - set(sent)
    assert not missing, f"the widget reads {sorted(missing)}, which the public door never sends"


def _sse_frames(text: str) -> list[tuple[str, dict]]:
    frames = []
    for block in text.split("\n\n"):
        event = next((line[7:].strip() for line in block.splitlines() if line.startswith("event: ")), "")
        data = next((line[6:] for line in block.splitlines() if line.startswith("data: ")), "")
        if event and data:
            frames.append((event, json.loads(data)))
    return frames


@pytest.mark.parametrize("door", ["stream", "json"])
async def test_both_public_doors_carry_the_offer(client, answered, door):
    answered.return_value = _offer_outcome(human_available=False)
    token = await _session_token(client)
    headers = {"Authorization": f"Bearer {token}", "Origin": MERCHANT_ORIGIN}
    if door == "stream":
        headers["Accept"] = "text/event-stream"

    response = await client.post("/api/v1/public/chat", json={"message": "hello"}, headers=headers)

    assert response.status_code == 200, response.text
    if door == "stream":
        assert "text/event-stream" in response.headers["content-type"]
        body = next(data for event, data in _sse_frames(response.text) if event == "metadata")
    else:
        body = response.json()
    assert body["escalation"] == {
        "ticket_id": None, "priority": "medium", "offer": True, "human_available": False,
    }
    assert "reason" not in body["escalation"] and "reason_code" not in body["escalation"]


def test_a_greeting_offers_nothing_to_rate():
    from app.api.routes.chat import _to_public_response

    def outcome(response_type):
        return ChatOutcome(conversation_id="c1", message="Hi! How can I help you today?",
                           trace_id="t", response_type=response_type)

    assert _to_public_response(outcome("greeting")).run_ref is None
    assert _to_public_response(outcome("answer")).run_ref == "t"
