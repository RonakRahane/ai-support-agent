from .tenant_isolation_support import *
from .tenant_isolation_support import (
    _absent_ids,
    _as,
    _send,
    _snapshot,
    _without_request_id,
)


@pytest.mark.parametrize("attempt", ATTEMPTS, ids=lambda a: a.id)
async def test_a_second_tenant_is_refused_and_changes_nothing(
    client, db, victim, other_tenant, authenticate, attempt: Attempt
):
    before = None
    if attempt.watch:
        table, column, key = attempt.watch
        before = await _snapshot(db, table, column, victim[key])
        assert before is not None, f"the fixture did not seed {table}.{column}"

    response = await _send(_as(client, authenticate, other_tenant), attempt, victim)

    assert response.status_code in attempt.expect, (
        f"{attempt.method} {attempt.path} gave {response.status_code}; another "
        f"merchant obtained {attempt.leaks}. Body: {response.text[:400]}"
    )
    assert victim["token"] not in response.text, (
        f"the refusal still echoed tenant A's data back: {response.text[:400]}"
    )

    if attempt.watch:
        table, column, key = attempt.watch
        after = await _snapshot(db, table, column, victim[key])
        assert after == before, (
            f"{attempt.method} {attempt.path} was refused but the row changed — "
            f"another merchant achieved {attempt.leaks} anyway.\n"
            f"  before: {before}\n  after:  {after}"
        )


@pytest.mark.parametrize("attempt", ATTEMPTS, ids=lambda a: a.id)
async def test_a_foreign_resource_looks_exactly_like_a_missing_one(
    client, db, victim, other_tenant, authenticate, attempt: Attempt
):
    signed_in = _as(client, authenticate, other_tenant)

    foreign = await _send(signed_in, attempt, victim)
    missing = await _send(signed_in, attempt, {**victim, **_absent_ids()})

    if attempt.distinguishable_reason:
        assert foreign.status_code in attempt.expect, attempt.distinguishable_reason
        assert missing.status_code >= 400, (
            f"{attempt.method} {attempt.path} succeeded for an id that does not exist"
        )
        return

    assert foreign.status_code == missing.status_code, (
        f"{attempt.method} {attempt.path} answers {foreign.status_code} for another "
        f"merchant's resource and {missing.status_code} for one that does not exist, "
        "which is enough to enumerate their ids"
    )

    try:
        foreign_body, missing_body = foreign.json(), missing.json()
    except ValueError:
        foreign_body, missing_body = foreign.text, missing.text

    assert _without_request_id(foreign_body) == _without_request_id(missing_body), (
        f"{attempt.method} {attempt.path} distinguishes a forbidden resource from a "
        f"missing one by its body:\n  foreign: {foreign_body}\n  missing: {missing_body}"
    )


@pytest.mark.parametrize("collection", COLLECTIONS, ids=lambda c: c.route)
async def test_a_list_route_returns_nothing_belonging_to_another_tenant(
    client, victim, other_tenant, authenticate, collection: Collection
):
    authenticate(other_tenant["user_id"])

    response = await client.get(collection.path.format(**victim))

    assert response.status_code == 200, (
        f"{collection.route} failed for a second tenant: "
        f"{response.status_code} {response.text[:300]}"
    )
    assert victim["token"] not in response.text, (
        f"{collection.route} returned {collection.leaks}: {response.text[:400]}"
    )

    for key in ("conversation", "ticket", "gap", "memory", "source", "trace", "connection"):
        if key in collection.ignore:
            continue
        assert victim[key] not in response.text, (
            f"{collection.route} leaked tenant A's {key} id — {collection.leaks}"
        )


async def test_the_dashboard_numbers_count_only_the_callers_own_traffic(
    client, victim, other_tenant, authenticate
):
    authenticate(other_tenant["user_id"])

    response = await client.get("/api/v1/analytics/summary?days=30")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total_runs"] == 0, "the dashboard counted another merchant's runs"
    assert body["total_conversations"] == 0, (
        "the dashboard counted another merchant's conversations"
    )
    assert "total_cost_usd" not in body, "the dashboard sent a dollar cost, which only the platform admin sees"
    assert body["top_queries"] == [], (
        "the dashboard listed the questions another merchant's customers asked"
    )


async def test_the_support_queue_badge_does_not_count_another_tenants_backlog(
    client, victim, other_tenant, authenticate
):
    authenticate(other_tenant["user_id"])

    response = await client.get("/api/v1/inbox/counts")

    assert response.status_code == 200, response.text
    assert response.json()["open"] == 0, "the badge counted another merchant's tickets"


class _StubRuntime:
    def __init__(self, db):
        self._db = db

    async def run(self, **_kwargs) -> dict:
        return {
            "answer": "stubbed answer",
            "confidence": {"score": 0.9, "action": "answer", "factors": {}},
            "citations": [],
            "faithfulness_verdict": "FAITHFUL",
        }


async def test_chatting_with_another_tenants_conversation_id_does_not_touch_it(
    client, db, victim, other_tenant, authenticate
):
    from unittest.mock import patch

    authenticate(other_tenant["user_id"])

    before = (
        await db.execute(
            text("SELECT count(*) FROM messages WHERE conversation_id = cast(:c as uuid)"),
            {"c": victim["conversation"]},
        )
    ).scalar_one()

    with patch("app.core.chat.service.AgentRuntime", _StubRuntime):
        response = await client.post(
            "/api/v1/chat",
            json={
                "message": "what did the last customer say",
                "agent_id": other_tenant["agent_id"],
                "conversation_id": victim["conversation"],
            },
        )

    assert response.status_code == 200, response.text
    assert response.json()["conversation_id"] != victim["conversation"], (
        "the reply was written into another merchant's conversation"
    )
    assert victim["token"] not in response.text, (
        "another merchant's conversation was hydrated into the answer"
    )

    after = (
        await db.execute(
            text("SELECT count(*) FROM messages WHERE conversation_id = cast(:c as uuid)"),
            {"c": victim["conversation"]},
        )
    ).scalar_one()
    assert after == before, (
        f"another merchant's conversation gained {after - before} message(s)"
    )


async def test_the_public_widget_config_exposes_branding_and_nothing_else(client, victim):
    response = await client.get(f"/api/v1/agents/public/{victim['agent']}/config")

    assert response.status_code == 200, response.text
    body = response.json()

    for private in ("user_id", "system_prompt", "model", "description", "is_active"):
        assert private not in body, (
            f"the unauthenticated widget config exposes '{private}' to any visitor"
        )

    assert body["agent_id"] == victim["agent"]


async def test_the_public_door_refuses_an_agent_id_it_was_simply_told(client, victim):
    response = await client.post(
        "/api/v1/public/chat",
        json={"message": "what is your refund policy", "agent_id": victim["agent"]},
    )

    assert response.status_code in (401, 403), (
        "an anonymous caller drove another merchant's agent using nothing but "
        f"its id: {response.status_code} {response.text[:300]}"
    )
    assert victim["token"] not in response.text


async def test_a_session_for_one_agent_cannot_be_pointed_at_another(
    client, db, victim, other_tenant, authenticate
):
    from unittest.mock import patch

    origin = "https://widget-host.example"

    authenticate(other_tenant["user_id"])
    registered = await client.put(
        f"/api/v1/agents/{other_tenant['agent_id']}/origins",
        json={"origins": [origin]},
    )
    assert registered.status_code == 200, registered.text

    handshake = await client.post(
        "/api/v1/public/session",
        json={"agent_id": other_tenant["agent_id"]},
        headers={"Origin": origin},
    )
    assert handshake.status_code == 200, handshake.text
    token = handshake.json()["token"]

    with patch("app.core.chat.service.AgentRuntime", _StubRuntime):
        answered = await client.post(
            "/api/v1/public/chat",
            json={"message": "what is your refund policy", "agent_id": victim["agent"]},
            headers={"Authorization": f"Bearer {token}", "Origin": origin},
        )

    assert answered.status_code == 200, answered.text
    assert victim["token"] not in answered.text

    owner = (
        await db.execute(
            text(
                "SELECT agent_id FROM conversations WHERE id = cast(:c as uuid)"
            ),
            {"c": answered.json()["conversation_id"]},
        )
    ).scalar_one()
    assert owner == other_tenant["agent_id"], (
        "the body's agent_id overrode the session: the conversation was created "
        f"against {owner}, which is not the agent the token was issued for"
    )


async def test_shopify_install_refuses_another_tenants_agent(
    client, victim, other_tenant, authenticate
):
    from unittest.mock import AsyncMock, patch

    authenticate(other_tenant["user_id"])

    with patch(
        "app.integrations.shopify.oauth._get_redis",
        return_value=AsyncMock(),
    ):
        response = await client.post(
            "/api/v1/shopify/install",
            json={"shop_domain": "attacker.myshopify.com", "agent_id": victim["agent"]},
        )

    assert response.status_code == 404, (
        "a merchant started a Shopify install bound to another merchant's agent: "
        f"{response.status_code} {response.text[:300]}"
    )
    assert victim["agent"] not in response.text

    unknown = await client.post(
        "/api/v1/shopify/install",
        json={"shop_domain": "attacker.myshopify.com", "agent_id": str(uuid.uuid4())},
    )
    assert unknown.status_code == response.status_code
    assert _without_request_id(unknown.json()) == _without_request_id(response.json()), (
        "a foreign agent id and an unknown one produce different answers"
    )


async def test_account_deletion_erases_only_the_callers_own_workspace(
    client, db, victim, other_tenant, authenticate
):
    authenticate(other_tenant["user_id"])

    for _ in range(5):
        response = await client.delete("/api/v1/account")
        assert response.status_code == 200, response.text
        if response.json()["complete"]:
            break
    else:
        pytest.fail("the account purge never reported complete")

    assert victim["token"] not in response.text

    survivors = {
        "agents": ("id", victim["agent"]),
        "conversations": ("id", victim["conversation"]),
        "messages": ("conversation_id", victim["conversation"]),
        "knowledge_sources": ("id", victim["source"]),
        "agent_runs": ("id", victim["run"]),
        "escalations": ("ticket_id", victim["ticket"]),
        "agent_memories": ("id", victim["memory"]),
        "knowledge_gaps": ("id", victim["gap"]),
        "qa_pairs": ("id", victim["qa"]),
        "shopify_connections": ("id", victim["connection"]),
    }
    for table, (column, value) in survivors.items():
        count = await db.execute(
            text(f"SELECT count(*) FROM {table} WHERE {column}::text = :v"),
            {"v": str(value)},
        )
        assert count.scalar() == 1, (
            f"another merchant's account deletion removed tenant A's {table} row — "
            "the tenant predicate on that statement is missing or wrong"
        )

    own = await db.execute(
        text("SELECT count(*) FROM agents WHERE user_id = :u"),
        {"u": other_tenant["user_id"]},
    )
    assert own.scalar() == 0, "the caller's own workspace survived their own deletion"


@pytest_asyncio.fixture
async def platform_admin(db, tenant) -> dict:
    await db.execute(
        text("UPDATE users SET role = 'super_admin' WHERE id = :u"),
        {"u": tenant["user_id"]},
    )
    return tenant


def _admin_routes(app) -> list[tuple[str, str]]:
    return sorted(
        (method, path)
        for method, path in mounted_operations(app)
        if path.startswith("/api/v1/admin")
    )


class TestANonAdminIsRefusedByEveryPlatformRoute:
    async def test_every_admin_route_refuses_an_ordinary_merchant(
        self, app, client, victim, other_tenant, authenticate
    ):
        signed_in = _as(client, authenticate, other_tenant)
        routes = _admin_routes(app)
        assert routes, "no platform routes are mounted — this test is vacuous"

        for method, path in routes:
            concrete = path.replace("{model_uuid}", victim["model"])
            response = await signed_in.request(method, concrete, json={})
            assert response.status_code == 403, (
                f"{method} {path} answered {response.status_code} to an ordinary "
                "merchant — every route under this prefix changes shared state"
            )

    async def test_the_refusal_cannot_be_used_to_probe_the_registry(
        self, client, db, victim, other_tenant, authenticate
    ):
        signed_in = _as(client, authenticate, other_tenant)

        existing = await signed_in.put(
            f"/api/v1/admin/models/{victim['model']}", json={"is_enabled": False}
        )
        invented = await signed_in.put(
            f"/api/v1/admin/models/{uuid.uuid4()}", json={"is_enabled": False}
        )

        assert existing.status_code == invented.status_code == 403
        assert _without_request_id(existing.json()) == _without_request_id(invented.json()), (
            "a non-admin gets a different answer for a model that exists than "
            "for one that does not — the refusal is an oracle over the registry"
        )

        after = await _snapshot(db, "llm_models", "id", victim["model"])
        assert after is not None and after["is_enabled"] is True, (
            "the guard refused the caller but the write had already landed"
        )

    async def test_a_platform_admin_is_admitted(
        self, client, victim, platform_admin, authenticate
    ):
        signed_in = _as(client, authenticate, platform_admin)

        listing = await signed_in.get("/api/v1/admin/models")
        assert listing.status_code == 200
        assert any(m["id"] == str(victim["model"]) for m in listing.json())

    async def test_promotion_is_the_only_difference(
        self, client, db, victim, tenant, authenticate
    ):
        signed_in = _as(client, authenticate, tenant)
        assert (await signed_in.get("/api/v1/admin/models")).status_code == 403

        await db.execute(
            text("UPDATE users SET role = 'super_admin' WHERE id = :u"),
            {"u": tenant["user_id"]},
        )
        assert (await signed_in.get("/api/v1/admin/models")).status_code == 200

        await db.execute(
            text("UPDATE users SET role = 'user' WHERE id = :u"),
            {"u": tenant["user_id"]},
        )
        assert (await signed_in.get("/api/v1/admin/models")).status_code == 403, (
            "demotion did not take effect — the role is being cached somewhere "
            "and revoking an administrator would not revoke anything"
        )


async def test_every_registered_route_is_accounted_for(app):
    # mounted_operations, not app.routes: since FastAPI 0.137 app.routes holds only router wrappers.
    registered = mounted_operations(app)

    covered = {(a.method, a.route) for a in ATTEMPTS}
    covered |= {("GET", c.route) for c in COLLECTIONS}
    covered |= set(EXEMPT)

    missing = sorted(registered - covered)
    assert not missing, (
        "these routes are not exercised by the tenant isolation suite:\n"
        + "\n".join(f"  {method} {path}" for method, path in missing)
        + "\n\nAdd each to ATTEMPTS (it takes a resource identifier), to "
        "COLLECTIONS (it returns a list), or to EXEMPT with a reason."
    )

    stale = sorted(covered - registered)
    assert not stale, (
        "these entries no longer match a registered route — the route was "
        "renamed or removed, so the isolation assertion is testing nothing:\n"
        + "\n".join(f"  {method} {path}" for method, path in stale)
    )
