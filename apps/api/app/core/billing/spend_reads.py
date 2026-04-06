from __future__ import annotations

import logging
from dataclasses import dataclass
from types import SimpleNamespace

from sqlalchemy import JSON, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.billing import ceiling, pricing
from app.core.billing.credit_entries import current_period
from app.core.billing.credits import quota_columns
from app.core.billing.plans import FREE_PLAN_SLUG, PlanDefinition, plan_from_row
from app.db.models import BillingSubscription, Plan, User

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AccountCredits:
    plan: PlanDefinition
    balance: int
    consumed: int
    period: str


def _plan_json(slug):
    plan = Plan.__table__.alias()
    return select(func.row_to_json(plan.table_valued(), type_=JSON)).where(
        plan.c.slug == slug, plan.c.is_active.is_(True),
    ).scalar_subquery()


async def read_spend_state(
    db: AsyncSession, *, user_id: str, agent_id: str | None, account: bool,
) -> AccountCredits | None:
    """Primes the ceiling and price caches; on any failure returns None and each check reads for itself."""
    if not isinstance(db, AsyncSession):
        return None
    count = ceiling.count_due(agent_id)
    prices = pricing.registry_is_stale()
    if count is None and not prices and not account:
        return None

    period = current_period()
    columns = []
    if count is not None:
        columns.append(count[1].scalar_subquery().label("answered_today"))
    if prices:
        columns.append(pricing.registry_as_json().label("models"))
    if account:
        columns += [
            User.role, User.email, User.email_verified, BillingSubscription.id.label("subscription_id"),
            BillingSubscription.status, BillingSubscription.current_period_end, BillingSubscription.plan_slug,
            _plan_json(BillingSubscription.plan_slug).label("own_plan"),
            _plan_json(FREE_PLAN_SLUG).label("free_plan"),
            *quota_columns(user_id, period),
        ]
    statement = select(*columns)
    if account:
        statement = (
            statement.select_from(User)
            .outerjoin(BillingSubscription, BillingSubscription.user_id == User.id)
            .where(User.id == user_id)
        )

    try:
        row = (await db.execute(statement)).mappings().first()
    except Exception:
        logger.exception("Preflight's combined read failed; each check reads for itself.")
        return None
    if row is None:
        return None
    if count is not None:
        ceiling.remember(agent_id, count[0], row["answered_today"])
    if prices:
        pricing.remember(row["models"] or [])
    if not account:
        return None
    return AccountCredits(
        plan=_account_plan(user_id, row), balance=int(row["balance"] or 0),
        consumed=int(row["consumed"] or 0), period=period,
    )


def _account_plan(user_id: str, row) -> PlanDefinition:
    from app.core.billing.usage import UsageService

    subscription = None
    if row["subscription_id"] is not None:
        subscription = SimpleNamespace(
            status=row["status"], current_period_end=row["current_period_end"], plan_slug=row["plan_slug"],
        )
    slug = UsageService(None).plan_slug_of(
        user_id, (row["role"], row["email"], row["email_verified"], subscription),
    )
    chosen = row["free_plan"] if slug == FREE_PLAN_SLUG else row["own_plan"] if slug == row["plan_slug"] else None
    return plan_from_row(slug, SimpleNamespace(**chosen) if chosen else None)
