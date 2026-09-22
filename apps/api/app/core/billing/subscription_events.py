from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.billing import model_access
from app.core.billing.account_plan import ENTITLED_STATUSES
from app.core.billing.credits import CreditLedger
from app.core.billing.limits import plan_slug_for
from app.core.billing.polar_time import _parse_dt
from app.core.billing.subscription_plans import _plan_for_event
from app.core.billing.topups import product_ids_in
from app.core.billing.usage import UsageService
from app.core.time import utc_now
from app.db.models import BillingCustomer, BillingSubscription

logger = logging.getLogger(__name__)


KNOWN_SUBSCRIPTION_STATUSES = frozenset(
    {"incomplete", "incomplete_expired", "trialing", "active", "past_due", "canceled", "unpaid", "paused"}
)


async def apply_subscription_event(
    db: AsyncSession,
    event_type: str,
    payload: dict,
    user_id: str | None,
) -> bool:
    if not user_id:
        logger.error(
            "Polar event '%s' has no user_id metadata — cannot attribute it.", event_type
        )
        return False

    data = payload.get("data") or {}
    status = _map_status(event_type, data)
    incoming_id = str(data.get("id") or "")
    event_at = _event_time(payload)

    # Locked so two deliveries for one account apply in turn and the staleness check sees the other's write.
    result = await db.execute(
        select(BillingSubscription)
        .where(BillingSubscription.user_id == user_id)
        .with_for_update()
    )
    subscription = result.scalar_one_or_none()

    if subscription is None:
        subscription = BillingSubscription(user_id=user_id)
        db.add(subscription)
    else:
        stale = _why_stale(subscription, status=status, incoming_id=incoming_id, event_at=event_at)
        if stale:
            # Stale by Polar's timestamps, not arrival order: a late active must not revive a revoked account.
            logger.warning(
                "Polar %s for user %s not applied: %s.", event_type, user_id, stale,
            )
            return False

    subscription.polar_subscription_id = incoming_id or subscription.polar_subscription_id or ""
    subscription.status = status
    subscription.plan_slug = await _plan_for_event(db, data, subscription, user_id)
    product_ids = product_ids_in(data)
    if product_ids:
        subscription.polar_product_id = product_ids[0]
    subscription.cancel_at_period_end = bool(data.get("cancel_at_period_end"))
    subscription.current_period_start = _parse_dt(data.get("current_period_start"))
    subscription.current_period_end = _parse_dt(data.get("current_period_end"))
    if event_at is not None and (
        subscription.polar_modified_at is None or event_at > subscription.polar_modified_at
    ):
        subscription.polar_modified_at = event_at
    subscription.updated_at = utc_now()

    await _upsert_customer(db, user_id, data)

    await db.flush()
    logger.info(
        "Subscription mirrored: user=%s plan=%s status=%s",
        user_id, subscription.plan_slug, subscription.status,
    )

    await _grant_plan_allocation(db, user_id)
    await _reset_models_off_plan(db, user_id)
    return True


def _event_time(payload: dict) -> datetime | None:
    data = payload.get("data") or {}
    return (
        _parse_dt(data.get("modified_at"))
        or _parse_dt(data.get("created_at"))
        or _parse_dt(payload.get("timestamp"))
    )


def _why_stale(
    subscription: BillingSubscription,
    *,
    status: str,
    incoming_id: str,
    event_at: datetime | None,
) -> str | None:
    if (
        incoming_id
        and subscription.polar_subscription_id
        and incoming_id != subscription.polar_subscription_id
        and status not in ENTITLED_STATUSES
        and subscription.status in ENTITLED_STATUSES
    ):
        return (
            f"it ends subscription {incoming_id}, and the account is on "
            f"{subscription.polar_subscription_id}"
        )

    applied_at = subscription.polar_modified_at
    if applied_at is None or event_at is None:
        return None
    if event_at < applied_at:
        return (
            f"it describes the subscription as of {event_at.isoformat()}, "
            f"before the state already applied ({applied_at.isoformat()})"
        )
    if event_at == applied_at and subscription.status == "canceled" and status != "canceled":
        return "it is stamped the same instant as the revocation already applied"
    return None


async def _grant_plan_allocation(db: AsyncSession, user_id: str) -> None:
    try:
        plan = await UsageService(db).get_plan(user_id)
        result = await CreditLedger(db).ensure_period_allocation(user_id, plan)
    except Exception:
        logger.exception(
            "Could not grant the plan allocation for user %s after a subscription "
            "change; it will be granted on the next read.", user_id,
        )
        return

    if result is not None and not result.already_applied:
        logger.info(
            "Plan allocation granted on upgrade: user=%s plan=%s credits=%+d",
            user_id, plan.slug, result.entry.amount,
        )


async def _reset_models_off_plan(db: AsyncSession, user_id: str) -> None:
    """A cancelled or changed plan moves its agents off models the new plan may not use, before their next message."""
    try:
        async with db.begin_nested():
            slug = await plan_slug_for(db, user_id)
            moved = 0 if slug is None else await model_access.reset_agents_off_plan(
                db, user_id=user_id, plan_slug=slug,
            )
    except Exception:
        logger.exception(
            "Could not move user %s's agents off models their plan does not include; "
            "each moves on its next message.", user_id,
        )
        return
    if moved:
        logger.info("Plan change moved %d agent(s) of user %s to their plan's default model.", moved, user_id)


async def _upsert_customer(db: AsyncSession, user_id: str, data: dict) -> None:
    """Refuses to link a customer owned by another account: the portal would show its invoices and cards."""
    customer_data = data.get("customer") or {}
    polar_customer_id = str(data.get("customer_id") or customer_data.get("id") or "")
    if not polar_customer_id:
        return

    external_id = customer_data.get("external_id")
    if external_id and str(external_id) != user_id:
        logger.error(
            "Polar customer %s belongs to account %s, not %s — not linked; the "
            "billing portal stays closed for %s.",
            polar_customer_id, external_id, user_id, user_id,
        )
        return

    linked_elsewhere = (
        await db.execute(
            select(BillingCustomer.user_id).where(
                BillingCustomer.polar_customer_id == polar_customer_id,
                BillingCustomer.user_id != user_id,
            )
        )
    ).first()
    if linked_elsewhere is not None:
        logger.error(
            "Polar customer %s is already linked to account %s — not linked to %s.",
            polar_customer_id, linked_elsewhere[0], user_id,
        )
        return

    result = await db.execute(
        select(BillingCustomer).where(BillingCustomer.user_id == user_id)
    )
    customer = result.scalar_one_or_none()

    if customer is None:
        db.add(
            BillingCustomer(
                user_id=user_id,
                polar_customer_id=polar_customer_id,
                email=customer_data.get("email"),
            )
        )
    else:
        customer.polar_customer_id = polar_customer_id
        if customer_data.get("email"):
            customer.email = customer_data["email"]


def _map_status(event_type: str, data: dict) -> str:
    if event_type == "subscription.revoked":
        return "canceled"

    # Only revoked is terminal; canceled just schedules the end, so the payload status is kept.
    # Fails closed: a status Polar adds later is treated as not entitled until it is listed.
    status = str(data.get("status") or "").strip().lower()
    if status in KNOWN_SUBSCRIPTION_STATUSES:
        return status
    logger.warning(
        "Polar subscription status %r is not one this service knows; treated as not entitled.",
        data.get("status"),
    )
    return "incomplete"
