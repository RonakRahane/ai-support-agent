"""Only the webhook writes subscription state, and each delivery is claimed once in the database."""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, require_workspace_admin, verify_token
from app.config import get_settings
from app.core.billing.account_plan import ENTITLED_STATUSES
from app.core.billing.events import (
    APPLIED,
    apply_event,
    attribute_event,
    claim_event,
    mark_processed,
    pending_count,
    reconcile_pending,
)
from app.core.billing.plans import FREE_PLAN_SLUG, get_plan, plan_slugs_on_sale
from app.core.billing.subscription_events import apply_subscription_event
from app.core.billing.topups import load_packs
from app.core.billing.polar import (
    PolarCustomerMismatch,
    PolarForbidden,
    PolarRefused,
    PolarClient,
    PolarError,
    PolarNotConfiguredError,
    checkout_email,
    verify_webhook_signature,
)
from app.core.billing.usage import UsageService
from app.db.base import get_db
from app.db.models import BillingCustomer, BillingSubscription
from app.db.models import Plan as PlanModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/billing", tags=["billing"])


class CheckoutRequest(BaseModel):
    plan_slug: str = Field(..., min_length=1, max_length=50)
    # Accepted and ignored: the checkout uses the account's own verified address.
    email: str | None = Field(default=None, max_length=320)


class CheckoutResponse(BaseModel):
    checkout_url: str = ""
    checkout_id: str = ""
    changed: bool = False
    plan_slug: str | None = None


@router.get("/plans")
async def list_plans(db: AsyncSession = Depends(get_db)):
    plans = []
    for slug in await plan_slugs_on_sale(db):
        resolved = await get_plan(db, slug)
        plans.append(resolved.to_dict())
    return {"plans": plans, "top_up_packs": [
        {"slug": pack.slug, "name": pack.name, "credits": pack.credits, "price_usd": pack.price_usd}
        for pack in await load_packs(db)
    ]}


@router.get("/subscription")
async def get_subscription(
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    usage_service = UsageService(db)

    summary = await usage_service.get_usage_summary(user.id)

    result = await db.execute(
        select(BillingSubscription).where(BillingSubscription.user_id == user.id)
    )
    subscription = result.scalar_one_or_none()

    return {
        "billing_enabled": settings.BILLING_ENABLED,
        "subscription": {
            "status": subscription.status if subscription else "none",
            "plan_slug": subscription.plan_slug if subscription else FREE_PLAN_SLUG,
            "cancel_at_period_end": bool(subscription.cancel_at_period_end) if subscription else False,
            "current_period_end": (
                subscription.current_period_end.isoformat()
                if subscription and subscription.current_period_end
                else None
            ),
        },
        **summary,
    }


@router.get("/usage")
async def get_usage(
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    return await UsageService(db).get_usage_summary(user.id)


@router.post("/checkout", response_model=CheckoutResponse)
async def create_checkout(
    body: CheckoutRequest,
    user: User = Depends(require_workspace_admin),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    if not settings.billing_configured:
        raise HTTPException(status_code=503, detail="Billing is not configured on this server.")

    if body.plan_slug == FREE_PLAN_SLUG:
        raise HTTPException(status_code=400, detail="The Free plan does not require checkout.")

    result = await db.execute(
        select(PlanModel).where(PlanModel.slug == body.plan_slug, PlanModel.is_active.is_(True))
    )
    plan_row = result.scalar_one_or_none()

    if plan_row is None:
        raise HTTPException(status_code=404, detail=f"Unknown plan '{body.plan_slug}'.")
    if not plan_row.polar_product_id:
        raise HTTPException(
            status_code=503,
            detail=f"Plan '{body.plan_slug}' has no Polar product configured.",
        )

    # Change the existing subscription's plan: a new checkout would add a second Polar subscription and charge twice.
    current = (
        await db.execute(select(BillingSubscription).where(BillingSubscription.user_id == user.id))
    ).scalar_one_or_none()
    if current and current.polar_subscription_id and current.status in ENTITLED_STATUSES and current.plan_slug != FREE_PLAN_SLUG:
        if current.plan_slug == body.plan_slug:
            raise HTTPException(status_code=409, detail=f"This account is already on the {plan_row.name} plan.")
        try:
            changed = await PolarClient().change_subscription_product(
                current.polar_subscription_id, plan_row.polar_product_id,
            )
        except PolarForbidden:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"You are on the {current.plan_slug.title()} plan. Change plan from "
                    "Manage billing (the customer portal) so the current subscription is "
                    "replaced rather than a second one started."
                ),
            ) from None
        except PolarRefused as exc:
            raise HTTPException(
                status_code=409,
                detail=f"{exc} Resume the subscription from Manage billing first, then change plan.",
            ) from exc
        except PolarError as exc:
            logger.error("Plan change failed for user %s: %s", user.id, exc)
            raise HTTPException(status_code=502, detail="Could not change the plan.") from exc
        logger.info("Plan change requested for user=%s %s -> %s", user.id, current.plan_slug, body.plan_slug)
        await _mirror_changed_subscription(db, user.id, changed)
        return CheckoutResponse(changed=True, plan_slug=body.plan_slug)

    try:
        checkout = await PolarClient().create_checkout(
            product_id=plan_row.polar_product_id,
            user_id=user.id,
            customer_email=await checkout_email(db, user.id),
        )
    except PolarNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except PolarError as exc:
        logger.error("Checkout creation failed for user %s: %s", user.id, exc)
        raise HTTPException(status_code=502, detail="Could not start checkout.") from exc

    logger.info("Checkout created for user=%s plan=%s", user.id, body.plan_slug)
    return CheckoutResponse(checkout_url=checkout["url"], checkout_id=checkout["checkout_id"])


async def _mirror_changed_subscription(db: AsyncSession, user_id: str, subscription: dict | None) -> None:
    """Mirrors Polar's changed subscription at once, so the plan shows and a repeat click is refused."""
    if not isinstance(subscription, dict) or not subscription.get("id"):
        return
    try:
        await apply_subscription_event(
            db, "subscription.updated", {"type": "subscription.updated", "data": subscription}, user_id,
        )
        await db.commit()
    except Exception:  # noqa: BLE001 - the change is done at Polar; its webhook will mirror it instead
        await db.rollback()
        logger.exception("Could not mirror the plan change for user %s; waiting for its webhook.", user_id)


@router.post("/portal")
async def create_portal_session(
    user: User = Depends(require_workspace_admin),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    if not settings.billing_configured:
        raise HTTPException(status_code=503, detail="Billing is not configured on this server.")

    result = await db.execute(
        select(BillingCustomer).where(BillingCustomer.user_id == user.id)
    )
    customer = result.scalar_one_or_none()

    if customer is None or not customer.polar_customer_id:
        raise HTTPException(
            status_code=404,
            detail="No billing account yet. Complete a checkout first.",
        )

    try:
        url = await PolarClient().create_customer_portal_session(
            user_id=user.id, polar_customer_id=customer.polar_customer_id,
        )
    except PolarCustomerMismatch as exc:
        logger.error("Portal refused for user %s: %s", user.id, exc)
        raise HTTPException(
            status_code=409,
            detail="This billing account could not be matched to your workspace. Contact support.",
        ) from exc
    except PolarError as exc:
        logger.error("Portal session failed for user %s: %s", user.id, exc)
        raise HTTPException(status_code=502, detail="Could not open the billing portal.") from exc

    return {"portal_url": url}


@router.post("/webhook")
async def polar_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """A parked event returns 200 on purpose: Polar's retry schedule expires, but the parked row stays."""
    raw_body = await request.body()

    if not verify_webhook_signature(raw_body, dict(request.headers)):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    try:
        payload = json.loads(raw_body) if raw_body else {}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Malformed webhook body") from exc

    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Malformed webhook body")

    event_type = payload.get("type", "")
    event_id = str(payload.get("id") or request.headers.get("webhook-id") or "")

    if not event_id:
        raise HTTPException(status_code=400, detail="Missing event id")

    user_id = await attribute_event(db, event_type, payload)

    claim = await claim_event(
        db,
        event_id=event_id,
        event_type=event_type,
        user_id=user_id,
        payload=payload,
    )

    if not claim.should_apply:
        logger.info("Polar event %s already processed — acknowledging.", event_id)
        return {"status": "duplicate", "type": event_type, "handled": False}

    if not claim.first_delivery:
        logger.info(
            "Polar event %s was parked on an earlier delivery — retrying it now.", event_id
        )

    outcome = await apply_event(
        db, event_type=event_type, payload=payload, user_id=user_id
    )

    if outcome.deferred:
        return {
            "status": "parked",
            "type": event_type,
            "handled": False,
            "reason": outcome.detail,
        }

    await mark_processed(db, claim.row_id)

    settled = await reconcile_pending(db, user_id=user_id) if user_id else []

    if user_id:
        still_parked = await pending_count(db, user_id)
        if still_parked:
            logger.warning(
                "User %s still has %d parked Polar event(s) after %s.",
                user_id, still_parked, event_id,
            )

    return {
        "status": "ok",
        "type": event_type,
        "handled": outcome.status == APPLIED,
        "reconciled": len(settled),
    }
