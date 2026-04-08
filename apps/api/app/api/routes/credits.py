"""A top-up only starts a Polar checkout; the billing webhook posts the credits."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, require_workspace_admin, verify_token
from app.api.merchant_costs import without_costs
from app.config import get_settings
from app.core.analytics.scope import resolve_scope
from app.core.billing.credits import CreditLedger
from app.core.billing.credit_history import MAX_HISTORY_ROWS
from app.core.billing.credit_summary import unmetered_summary
from app.core.billing.credit_entries import CREDIT_ENTRY_TYPES, current_period
from app.core.billing import pricing
from app.core.billing.metering_reports import messages_per_day, reconcile_period
from app.core.billing.polar import PolarClient, PolarError, PolarNotConfiguredError, checkout_email
from app.core.billing.statement import line_of, projection
from app.core.billing.topups import load_packs, pack_for_slug_in
from app.core.billing.usage import UsageService
from app.db.base import get_db
from app.db.models import Plan as PlanModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/credits", tags=["credits"])


class TopUpRequest(BaseModel):
    pack_slug: str = Field(..., min_length=1, max_length=50)
    # Accepted and ignored: the checkout uses the account's own verified address.
    email: str | None = Field(default=None, max_length=320)


class TopUpResponse(BaseModel):
    checkout_url: str
    checkout_id: str
    credits: int


@router.get("/balance")
async def get_balance(
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    if not settings.BILLING_ENABLED:
        return {
            "billing_enabled": False,
            **unmetered_summary(user.id).to_dict(),
            "projection": await projection(db, user.id, balance=0, unlimited=True),
            "top_up_packs": [
                {"slug": pack.slug, "name": pack.name, "credits": pack.credits, "price_usd": pack.price_usd}
                for pack in await load_packs(db)
            ],
        }

    plan = await UsageService(db).get_plan(user.id)
    summary = await CreditLedger(db).summary(user.id, plan)

    return {
        "billing_enabled": True,
        **summary.to_dict(),
        "projection": await projection(db, user.id, balance=summary.balance, unlimited=summary.unlimited),
        "knowledge_prices": pricing.prices_view(await pricing.operation_prices(db)),
        "top_up_packs": [
            {"slug": pack.slug, "name": pack.name, "credits": pack.credits, "price_usd": pack.price_usd}
            for pack in await load_packs(db)
        ],
    }


@router.get("/ledger")
async def get_ledger(
    limit: int = Query(default=50, ge=1, le=MAX_HISTORY_ROWS),
    offset: int = Query(default=0, ge=0),
    entry_type: str | None = Query(default=None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    if entry_type is not None and entry_type not in CREDIT_ENTRY_TYPES:
        raise HTTPException(status_code=400, detail=f"Unknown entry type '{entry_type}'.")

    entries = await CreditLedger(db).history(
        user.id, limit=limit, offset=offset, entry_type=entry_type
    )
    return without_costs({
        "entries": [
            {**entry.to_dict(), "line": line_of(entry.entry_type, entry.reference_type)}
            for entry in entries
        ],
        "limit": limit,
        "offset": offset,
    })


@router.get("/usage")
async def get_usage_graph(
    days: int = Query(default=30, ge=1, le=365),
    agent_id: str | None = Query(default=None),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    scope = await resolve_scope(db, user_id=user.id, agent_id=agent_id, days=days)

    messages = await messages_per_day(db, user.id, days=days, agent_id=agent_id)
    credits = await CreditLedger(db).daily_consumption(
        user.id, since=scope.since, timezone=scope.timezone, agent_id=agent_id,
    )

    return without_costs({
        "days": days,
        "timezone": scope.timezone,
        "messages_per_day": messages,
        "credits_per_day": credits,
    })


@router.get("/reconciliation")
async def get_reconciliation(
    period: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    return without_costs(await reconcile_period(db, user.id, period or current_period()))


@router.post("/top-up", response_model=TopUpResponse)
async def create_top_up_checkout(
    body: TopUpRequest,
    user: User = Depends(require_workspace_admin),
    db: AsyncSession = Depends(get_db),
):
    """Grants nothing: the webhook posts the credits, keyed on the event id so a retry cannot grant twice."""
    settings = get_settings()
    if not settings.billing_configured:
        raise HTTPException(status_code=503, detail="Billing is not configured on this server.")

    pack = await pack_for_slug_in(db, body.pack_slug)
    if pack is None:
        raise HTTPException(status_code=404, detail=f"Unknown credit pack '{body.pack_slug}'.")

    row = (
        await db.execute(
            select(PlanModel).where(
                PlanModel.slug == pack.slug, PlanModel.is_active.is_(True)
            )
        )
    ).scalar_one_or_none()

    if row is None or not row.polar_product_id:
        logger.error("Credit pack '%s' has no Polar product configured.", pack.slug)
        raise HTTPException(
            status_code=503,
            detail=f"Credit pack '{pack.slug}' is not available for purchase.",
        )

    try:
        checkout = await PolarClient().create_checkout(
            product_id=row.polar_product_id,
            user_id=user.id,
            customer_email=await checkout_email(db, user.id),
        )
    except PolarNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except PolarError as exc:
        logger.error("Top-up checkout failed for user %s: %s", user.id, exc)
        raise HTTPException(status_code=502, detail="Could not start checkout.") from exc

    logger.info("Top-up checkout created: user=%s pack=%s", user.id, pack.slug)
    return TopUpResponse(
        checkout_url=checkout["url"],
        checkout_id=checkout["checkout_id"],
        credits=pack.credits,
    )
