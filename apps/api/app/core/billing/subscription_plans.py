from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.billing.plans import DEFAULT_PLANS, FREE_PLAN_SLUG, INTERNAL_PLAN_SLUG
from app.core.billing.topups import product_ids_in
from app.db.models import BillingSubscription
from app.db.models import Plan as PlanModel

logger = logging.getLogger(__name__)


async def _plan_for_event(
    db: AsyncSession, data: dict, subscription: BillingSubscription, user_id: str
) -> str:
    resolved = await _resolve_plan_slug(db, data)
    if resolved:
        return resolved

    product_ids = product_ids_in(data)
    if not product_ids:
        return subscription.plan_slug or FREE_PLAN_SLUG

    if subscription.polar_product_id and subscription.polar_product_id in product_ids:
        logger.warning(
            "Polar product %s of user %s no longer maps to a plan; keeping '%s', "
            "the plan it was mapped to.",
            subscription.polar_product_id, user_id, subscription.plan_slug,
        )
        return subscription.plan_slug or FREE_PLAN_SLUG

    logger.error(
        "Polar subscription of user %s is on product(s) %s, which this deployment "
        "does not sell — the account is on Free until a plan is mapped to it.",
        user_id, product_ids,
    )
    return FREE_PLAN_SLUG


async def _resolve_plan_slug(db: AsyncSession, data: dict) -> str | None:
    """Only sellable plans resolve: a payload slug of internal would otherwise make an account unmetered."""
    sellable = await _sellable_slugs(db)

    for product_id in product_ids_in(data):
        row = (
            await db.execute(
                select(PlanModel.slug, PlanModel.kind).where(
                    PlanModel.polar_product_id == product_id
                )
            )
        ).first()
        if row is not None and row.kind == "plan" and row.slug in sellable:
            return row.slug

    metadata = data.get("metadata")
    if isinstance(metadata, dict) and metadata.get("plan_slug"):
        claimed = str(metadata["plan_slug"]).strip().casefold()
        if claimed in sellable:
            return claimed
        logger.warning(
            "Webhook metadata claimed plan_slug=%r, which this deployment does "
            "not sell — ignored.", metadata["plan_slug"],
        )

    product = data.get("product") or {}
    name = str(product.get("name", "")).strip().lower()
    if name in sellable:
        return name

    return None


async def _sellable_slugs(db: AsyncSession) -> set[str]:
    slugs = {p.slug for p in DEFAULT_PLANS}
    try:
        rows = (
            await db.execute(
                select(PlanModel.slug).where(
                    PlanModel.kind == "plan", PlanModel.is_active.is_(True)
                )
            )
        ).scalars().all()
        slugs |= {str(slug) for slug in rows}
    except Exception:  # noqa: BLE001 — a catalogue read must not drop a payment
        logger.warning("Could not read the plan catalogue; using the built-in tiers.", exc_info=True)
    slugs.discard(INTERNAL_PLAN_SLUG)
    return slugs
