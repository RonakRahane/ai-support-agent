from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import pytest
from sqlalchemy import text

from app.config import get_settings
from app.core.billing import pricing
from app.core.billing.plans import plan_names_on_sale, seed_default_plans

pytestmark = pytest.mark.asyncio


async def _register_model(
    db, *, enabled: bool, allowed_plans: list[str] | None = None, default: bool = False, credits: int = 2,
) -> str:
    model_id = f"vendor/test-{uuid.uuid4().hex[:10]}"
    if default:
        # Inside the test's transaction, rolled back with it.
        await db.execute(text("UPDATE llm_models SET is_default = false WHERE is_default"))
    await db.execute(
        text(
            """
            INSERT INTO llm_models
                (id, model_id, display_name, provider, input_cost_per_1m,
                 output_cost_per_1m, is_enabled, is_default, sort_order,
                 tier, credits_per_message, allowed_plans, created_at, updated_at)
            VALUES (gen_random_uuid(), :model_id, :name, 'openrouter',
                    1.0, 2.0, :enabled, :default, 99,
                    'basic', :credits, CAST(:plans AS jsonb), now(), now())
            """
        ),
        {
            "model_id": model_id, "name": f"Test {model_id}", "enabled": enabled, "default": default,
            "credits": credits, "plans": None if allowed_plans is None else json.dumps(allowed_plans),
        },
    )
    pricing.forget()
    return model_id


async def _stored_model(db, agent_id: str) -> str:
    return await db.scalar(
        text("SELECT model FROM agents WHERE id = :a"), {"a": agent_id}
    )


class TestADisabledModelCannotBeSelected:
    async def test_put_agent_refuses_a_disabled_model(self, client, db, tenant, authenticate):
        authenticate(tenant["user_id"])
        withdrawn = await _register_model(db, enabled=False)
        before = await _stored_model(db, tenant["agent_id"])

        response = await client.put(
            f"/api/v1/agents/{tenant['agent_id']}", json={"model": withdrawn}
        )

        assert response.status_code == 400
        assert await _stored_model(db, tenant["agent_id"]) == before, (
            "the request was refused but the model had already been written"
        )

    async def test_put_agent_refuses_a_model_that_does_not_exist(
        self, client, db, tenant, authenticate
    ):
        authenticate(tenant["user_id"])
        before = await _stored_model(db, tenant["agent_id"])

        response = await client.put(
            f"/api/v1/agents/{tenant['agent_id']}",
            json={"model": f"vendor/never-existed-{uuid.uuid4().hex[:8]}"},
        )

        assert response.status_code == 400
        assert await _stored_model(db, tenant["agent_id"]) == before

    async def test_post_agent_refuses_a_disabled_model(self, client, db, tenant, authenticate):
        authenticate(tenant["user_id"])
        withdrawn = await _register_model(db, enabled=False)

        response = await client.post(
            "/api/v1/agents", json={"name": "New", "model": withdrawn}
        )

        assert response.status_code == 400

    async def test_an_enabled_model_still_goes_through(self, client, db, tenant, authenticate):
        authenticate(tenant["user_id"])
        offered = await _register_model(db, enabled=True)

        response = await client.put(
            f"/api/v1/agents/{tenant['agent_id']}", json={"model": offered}
        )

        assert response.status_code == 200
        assert await _stored_model(db, tenant["agent_id"]) == offered

    async def test_disabling_a_model_takes_effect_on_the_next_write(
        self, client, db, tenant, authenticate
    ):
        """The agent moves off the model first: re-sending its current model is not a selection."""
        authenticate(tenant["user_id"])
        model_id = await _register_model(db, enabled=True)
        elsewhere = await _register_model(db, enabled=True)

        assert (
            await client.put(f"/api/v1/agents/{tenant['agent_id']}", json={"model": model_id})
        ).status_code == 200
        assert (
            await client.put(f"/api/v1/agents/{tenant['agent_id']}", json={"model": elsewhere})
        ).status_code == 200

        await db.execute(
            text("UPDATE llm_models SET is_enabled = false WHERE model_id = :m"),
            {"m": model_id},
        )

        assert (
            await client.put(f"/api/v1/agents/{tenant['agent_id']}", json={"model": model_id})
        ).status_code == 400
        assert await _stored_model(db, tenant["agent_id"]) == elsewhere

    async def test_an_agent_already_on_a_withdrawn_model_keeps_working(
        self, client, db, tenant, authenticate
    ):
        authenticate(tenant["user_id"])
        model_id = await _register_model(db, enabled=True)
        await client.put(f"/api/v1/agents/{tenant['agent_id']}", json={"model": model_id})
        await db.execute(
            text("UPDATE llm_models SET is_enabled = false WHERE model_id = :m"),
            {"m": model_id},
        )

        response = await client.put(
            f"/api/v1/agents/{tenant['agent_id']}", json={"name": "Renamed"}
        )

        assert response.status_code == 200
        assert response.json()["name"] == "Renamed"
        assert await _stored_model(db, tenant["agent_id"]) == model_id

    async def test_re_sending_the_current_model_is_not_a_selection(
        self, client, db, tenant, authenticate
    ):
        authenticate(tenant["user_id"])
        model_id = await _register_model(db, enabled=True)
        await client.put(f"/api/v1/agents/{tenant['agent_id']}", json={"model": model_id})
        await db.execute(
            text("UPDATE llm_models SET is_enabled = false WHERE model_id = :m"),
            {"m": model_id},
        )

        response = await client.put(
            f"/api/v1/agents/{tenant['agent_id']}",
            json={"model": model_id, "system_prompt": "Be brief."},
        )

        assert response.status_code == 200
        assert await _stored_model(db, tenant["agent_id"]) == model_id
        assert await db.scalar(
            text("SELECT system_prompt FROM agents WHERE id = :a"), {"a": tenant["agent_id"]}
        ) == "Be brief."

class TestEveryWritePathIsCovered:
    @pytest.mark.filterwarnings("ignore::pytest.PytestWarning")
    def test_no_other_route_assigns_a_model(self):
        import ast
        import pathlib

        routes = pathlib.Path(__file__).resolve().parents[2] / "app" / "api" / "routes"

        unchecked: list[str] = []
        # agents.py creates and updates agents; agent_provisioning.py creates the default one.
        for name in ("agents.py", "agent_provisioning.py"):
            source = (routes / name).read_text(encoding="utf-8")
            tree = ast.parse(source)
            for node in ast.walk(tree):
                # Two shapes put a string on the column: `agent.model = expr` and `model=expr` inside Agent(...).
                if isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Attribute) and target.attr == "model":
                            segment = ast.get_source_segment(source, node) or ""
                            if "_selectable_model" not in segment and "_default_model" not in segment:
                                unchecked.append(f"{name}:{node.lineno} {segment.strip()}")
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == "Agent"
                ):
                    for keyword in node.keywords:
                        if keyword.arg == "model":
                            segment = ast.get_source_segment(source, keyword.value) or ""
                            if "_selectable_model" not in segment and "_default_model" not in segment and "model" != segment.strip():
                                unchecked.append(f"{name}:{node.lineno} Agent(model={segment.strip()})")

        assert not unchecked, (
            "a model reaches the column without passing the registry check:\n  "
            + "\n  ".join(unchecked)
        )


@pytest.fixture
def billing_on(monkeypatch):
    monkeypatch.setattr(get_settings(), "BILLING_ENABLED", True)
    monkeypatch.setattr(get_settings(), "BILLING_ALLOCATE_IN_OWN_TRANSACTION", False)


async def _on_plan(db, user_id: str, plan_slug: str) -> None:
    from app.db.models import BillingSubscription

    await seed_default_plans(db)
    db.add(BillingSubscription(user_id=user_id, plan_slug=plan_slug, status="active"))
    await db.flush()


async def _set_model(db, agent_id: str, model_id: str) -> None:
    await db.execute(text("UPDATE agents SET model = :m WHERE id = :a"), {"m": model_id, "a": agent_id})


@pytest.mark.usefixtures("billing_on")
class TestAPlanPicksOnlyTheModelsTickedForIt:
    async def test_a_plan_without_the_model_is_refused_and_nothing_is_written(self, client, db, tenant, authenticate):
        authenticate(tenant["user_id"])
        await seed_default_plans(db)
        sonnet = await _register_model(db, enabled=True, allowed_plans=["growth", "pro"])
        before = await _stored_model(db, tenant["agent_id"])

        put = await client.put(f"/api/v1/agents/{tenant['agent_id']}", json={"model": sonnet})
        post = await client.post("/api/v1/agents", json={"name": "New", "model": sonnet})

        names = await plan_names_on_sale(db)
        assert put.status_code == 402 and post.status_code == 402
        assert put.json()["error"]["message"] == (
            f"Test {sonnet} is available on the {names['growth']} and {names['pro']} plans. Upgrade to use it."
        )
        assert await _stored_model(db, tenant["agent_id"]) == before

    async def test_a_ticked_plan_can_pick_it(self, client, db, tenant, authenticate):
        authenticate(tenant["user_id"])
        await _on_plan(db, tenant["user_id"], "growth")
        sonnet = await _register_model(db, enabled=True, allowed_plans=["growth", "pro"])
        opus = await _register_model(db, enabled=True, allowed_plans=["pro"])

        assert (await client.put(f"/api/v1/agents/{tenant['agent_id']}", json={"model": sonnet})).status_code == 200
        assert (await client.put(f"/api/v1/agents/{tenant['agent_id']}", json={"model": opus})).status_code == 402
        assert await _stored_model(db, tenant["agent_id"]) == sonnet

    async def test_the_list_shows_locked_models_and_the_plans_that_unlock_them(self, client, db, tenant, authenticate):
        authenticate(tenant["user_id"])
        await seed_default_plans(db)
        opus = await _register_model(db, enabled=True, allowed_plans=["pro"])
        open_to_all = await _register_model(db, enabled=True)

        listed = {m["model_id"]: m for m in (await client.get("/api/v1/agents/available-models")).json()}

        names = await plan_names_on_sale(db)
        assert listed[opus]["locked"] is True and listed[opus]["available_on"] == [names["pro"]]
        assert listed[open_to_all]["locked"] is False and listed[open_to_all]["available_on"] == list(names.values())

    async def test_a_new_agent_without_a_model_starts_on_one_its_plan_may_use(self, client, db, tenant, authenticate):
        authenticate(tenant["user_id"])
        # Growth: Free allows one agent, which the tenant already has.
        await _on_plan(db, tenant["user_id"], "growth")
        await _register_model(db, enabled=True, allowed_plans=["pro"], default=True)
        flash = await _register_model(db, enabled=True)
        await db.execute(text("UPDATE llm_models SET sort_order = -1 WHERE model_id = :m"), {"m": flash})
        pricing.forget()

        created = await client.post("/api/v1/agents", json={"name": "New"})

        assert created.status_code == 201
        assert created.json()["model"] == flash

    async def test_platform_staff_may_pick_any_model(self, client, db, tenant, authenticate):
        await db.execute(text("UPDATE users SET role = 'super_admin' WHERE id = :u"), {"u": tenant["user_id"]})
        authenticate(tenant["user_id"])
        opus = await _register_model(db, enabled=True, allowed_plans=["pro"])

        assert (await client.put(f"/api/v1/agents/{tenant['agent_id']}", json={"model": opus})).status_code == 200


class TestWithBillingOffNoPlanGatesAModel:
    async def test_any_enabled_model_goes_through(self, client, db, tenant, authenticate):
        authenticate(tenant["user_id"])
        opus = await _register_model(db, enabled=True, allowed_plans=["pro"])

        assert (await client.put(f"/api/v1/agents/{tenant['agent_id']}", json={"model": opus})).status_code == 200


@pytest.mark.usefixtures("billing_on")
class TestAPlanThatLosesAModelMovesItsAgents:
    async def test_the_next_message_answers_on_the_plans_default_and_stores_it(self, db, tenant):
        from app.core.agent.graph_preflight import _model_off_plan
        from app.core.billing.pricing import message_price
        from app.core.billing.spend_reads import read_spend_state
        from app.core.billing.usage import UsageService

        await seed_default_plans(db)
        flash = await _register_model(db, enabled=True, default=True, credits=2)
        opus = await _register_model(db, enabled=True, allowed_plans=["pro"], credits=30)
        await _set_model(db, tenant["agent_id"], opus)
        state = {"user_id": tenant["user_id"], "agent_id": tenant["agent_id"]}
        runtime = SimpleNamespace(_db=db, _usage=UsageService(db), replay=False)
        account = await read_spend_state(db, user_id=tenant["user_id"], agent_id=tenant["agent_id"], account=True)

        off_plan = await _model_off_plan(runtime, state, account, opus)

        assert account.plan.slug == "free"
        assert off_plan["model"] == flash
        assert off_plan["entry"]["action"] == "model_reset"
        assert await _stored_model(db, tenant["agent_id"]) == flash
        assert (await message_price(db, off_plan["model"])).credits == 2, "charged for the model that answered"
        assert await _model_off_plan(runtime, state, account, flash) is None

    async def test_a_newer_pick_is_not_overwritten(self, db, tenant):
        from app.core.billing import model_access

        flash = await _register_model(db, enabled=True, default=True)
        opus = await _register_model(db, enabled=True, allowed_plans=["pro"])
        sonnet = await _register_model(db, enabled=True)
        await _set_model(db, tenant["agent_id"], sonnet)

        await model_access.reset_agent_model(
            db, user_id=tenant["user_id"], agent_id=tenant["agent_id"], disallowed=opus, replacement=flash,
        )

        assert await _stored_model(db, tenant["agent_id"]) == sonnet

    async def test_a_cancelled_plan_moves_every_agent_at_once(self, db, tenant, make_agent):
        from app.core.billing.subscription_events import apply_subscription_event

        await seed_default_plans(db)
        flash = await _register_model(db, enabled=True, default=True)
        sonnet = await _register_model(db, enabled=True, allowed_plans=["growth", "pro"])
        second = await make_agent(user_id=tenant["user_id"])
        subscription = {"data": {"id": f"sub_{uuid.uuid4().hex[:12]}", "status": "active",
                                 "metadata": {"plan_slug": "growth"}}}
        assert await apply_subscription_event(db, "subscription.created", subscription, tenant["user_id"])
        for agent_id in (tenant["agent_id"], second):
            await _set_model(db, agent_id, sonnet)

        assert await apply_subscription_event(db, "subscription.revoked", subscription, tenant["user_id"])

        assert await _stored_model(db, tenant["agent_id"]) == flash
        assert await _stored_model(db, second) == flash


class TestOnlyThePlatformAdminAssignsModelsToPlans:
    @pytest.fixture
    async def admin(self, db, other_tenant):
        await db.execute(text("UPDATE users SET role = 'super_admin' WHERE id = :u"), {"u": other_tenant["user_id"]})
        await seed_default_plans(db)
        return other_tenant

    async def _row(self, db, model_id: str):
        return (await db.execute(
            text("SELECT id, allowed_plans FROM llm_models WHERE model_id = :m"), {"m": model_id},
        )).one()

    async def test_the_checklist_is_stored_and_null_opens_it_to_every_plan(self, client, db, admin, authenticate):
        authenticate(admin["user_id"])
        model = await self._row(db, await _register_model(db, enabled=True))

        ticked = await client.put(f"/api/v1/admin/models/{model.id}", json={"allowed_plans": ["growth", "pro", "growth"]})
        assert ticked.status_code == 200 and ticked.json()["allowed_plans"] == ["growth", "pro"]

        reopened = await client.put(f"/api/v1/admin/models/{model.id}", json={"allowed_plans": None})
        assert reopened.status_code == 200
        assert await db.scalar(
            text("SELECT allowed_plans IS NULL FROM llm_models WHERE id = :i"), {"i": model.id},
        ), "null is SQL NULL, every plan, not a JSON null"

    async def test_an_empty_or_unknown_checklist_is_refused(self, client, db, admin, authenticate):
        authenticate(admin["user_id"])
        model_id = await _register_model(db, enabled=True, allowed_plans=["pro"])
        model = await self._row(db, model_id)

        assert (await client.put(f"/api/v1/admin/models/{model.id}", json={"allowed_plans": []})).status_code == 422
        assert (await client.put(f"/api/v1/admin/models/{model.id}", json={"allowed_plans": ["platinum"]})).status_code == 422
        assert (await self._row(db, model_id)).allowed_plans == ["pro"]

    async def test_a_new_model_takes_its_checklist(self, client, db, admin, authenticate):
        authenticate(admin["user_id"])
        model_id = f"vendor/new-{uuid.uuid4().hex[:8]}"

        created = await client.post("/api/v1/admin/models", json={
            "model_id": model_id, "display_name": "New", "provider": "openrouter", "allowed_plans": ["pro"],
        })

        assert created.status_code == 201
        assert (await self._row(db, model_id)).allowed_plans == ["pro"]

    async def test_a_merchant_cannot_change_who_may_use_a_model(self, client, db, tenant, authenticate):
        authenticate(tenant["user_id"])
        model_id = await _register_model(db, enabled=True, allowed_plans=["pro"])
        model = await self._row(db, model_id)

        response = await client.put(f"/api/v1/admin/models/{model.id}", json={"allowed_plans": None})

        assert response.status_code == 403
        assert (await self._row(db, model_id)).allowed_plans == ["pro"]
