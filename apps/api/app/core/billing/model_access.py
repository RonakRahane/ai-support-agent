from __future__ import annotations

import logging

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.billing import pricing
from app.core.billing.pricing import RegisteredModel
from app.core.billing.plans import INTERNAL_PLAN_SLUG
from app.db.models import Agent

logger = logging.getLogger(__name__)


def plan_may_use(allowed_plans: frozenset[str] | list[str] | None, plan_slug: str | None) -> bool:
    if allowed_plans is None or plan_slug == INTERNAL_PLAN_SLUG:
        return True
    return plan_slug in allowed_plans


def _entry(models: tuple[RegisteredModel, ...], model: str | None) -> RegisteredModel | None:
    """An unlisted model is governed by the default model, as its price is (pricing.message_price)."""
    model_id = (model or "").strip() or get_settings().LLM_MODEL
    for entry in models:
        if entry.model_id == model_id:
            return entry
    return next((entry for entry in models if entry.is_default), None)


def first_model_for_plan(models: tuple[RegisteredModel, ...], plan_slug: str | None) -> str | None:
    """The default model when the plan may use it, else the first enabled model it may, in picker order."""
    enabled = [m for m in models if m.enabled]
    allowed = [m for m in enabled if plan_may_use(m.allowed_plans, plan_slug)]
    if enabled and not allowed:
        # Misconfigured: no model is open to this plan. Answering on the default beats refusing every customer.
        logger.error("No enabled model is open to the %s plan; using the default model instead.", plan_slug)
    pool = allowed or enabled
    chosen = next((m for m in pool if m.is_default), None) or (pool[0] if pool else None)
    return chosen.model_id if chosen else None


async def replacement_model(db: AsyncSession, model: str | None, plan_slug: str | None) -> str | None:
    """None when `model` may answer on this plan; otherwise the model to answer with instead."""
    try:
        models = await pricing.registered_models(db)
    except Exception:
        logger.exception("Could not read the model registry — not checking %s against the plan.", model)
        return None
    entry = _entry(models, model)
    if entry is None or plan_may_use(entry.allowed_plans, plan_slug):
        return None
    replacement = first_model_for_plan(models, plan_slug)
    return None if replacement == entry.model_id else replacement


async def reset_agent_model(
    db: AsyncSession, *, user_id: str, agent_id: str, disallowed: str | None, replacement: str,
) -> None:
    """Stores the replacement only while the agent is still on the disallowed model, so a newer pick wins."""
    stored = (disallowed or "").strip()
    await db.execute(
        update(Agent)
        .where(Agent.id == agent_id, Agent.user_id == user_id, _on_model(stored))
        .values(model=replacement)
    )
    logger.info(
        "Agent %s moved from %s to %s: its model is not on the account's plan.",
        agent_id, stored or "the deployment model", replacement,
    )


def _on_model(stored: str):
    # An agent with no model answers on the deployment model, stored as NULL or an empty string.
    return Agent.model == stored if stored else (Agent.model.is_(None) | (Agent.model == ""))


async def reset_agents_off_plan(db: AsyncSession, *, user_id: str, plan_slug: str) -> int:
    """After a plan change: every agent of the account on a model the new plan may not use goes to its default."""
    agents = (
        await db.execute(select(Agent.id, Agent.model).where(Agent.user_id == user_id))
    ).all()
    moved = 0
    for agent_id, model in agents:
        replacement = await replacement_model(db, model, plan_slug)
        if replacement is None:
            continue
        await reset_agent_model(
            db, user_id=user_id, agent_id=agent_id, disallowed=model, replacement=replacement,
        )
        moved += 1
    return moved


def available_on(allowed_plans: frozenset[str] | list[str] | None, plan_names: dict[str, str]) -> list[str]:
    """The names of the plans on sale that may use a model, in price order (plans.plan_names_on_sale)."""
    return [name for slug, name in plan_names.items() if plan_may_use(allowed_plans, slug)]


def upgrade_message(display_name: str, plans: list[str]) -> str:
    if not plans:
        return f"{display_name} is not available on your plan."
    listed = plans[0] if len(plans) == 1 else f"{', '.join(plans[:-1])} and {plans[-1]}"
    return f"{display_name} is available on the {listed} plan{'' if len(plans) == 1 else 's'}. Upgrade to use it."
