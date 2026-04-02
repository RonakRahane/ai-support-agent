from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select

from app.core.billing.plans import (
    FREE_PLAN_SLUG,
    INTERNAL_PLAN_SLUG,
    PlanDefinition,
    get_plan,
)
from app.core.time import as_utc, utc_now
from app.db.models import BillingSubscription, User

logger = logging.getLogger(__name__)


# past_due stays entitled: cutting off support during dunning punishes the merchant's customers.
ENTITLED_STATUSES = {"active", "trialing", "past_due"}


class AccountPlanLookup:
    async def get_plan_slug(self, user_id: str) -> str:
        row = (
            await self._db.execute(
                select(User.role, User.email, User.email_verified, BillingSubscription)
                .select_from(User)
                .outerjoin(BillingSubscription, BillingSubscription.user_id == User.id)
                .where(User.id == user_id)
            )
        ).one_or_none()
        return self.plan_slug_of(user_id, row)

    def plan_slug_of(self, user_id: str, row: Any | None) -> str:
        """`row` is (role, email, email_verified, subscription); the subscription needs only its attributes."""
        if row is None:
            return FREE_PLAN_SLUG
        role, email, email_verified, subscription = row
        if self.is_platform_staff(role, email, bool(email_verified)):
            return INTERNAL_PLAN_SLUG

        if subscription is None:
            return FREE_PLAN_SLUG

        if subscription.status not in ENTITLED_STATUSES:
            logger.info(
                "User %s subscription status '%s' is not entitled — using Free limits.",
                user_id, subscription.status,
            )
            return FREE_PLAN_SLUG

        period_end = as_utc(subscription.current_period_end)
        if period_end and period_end < utc_now():
            logger.info(
                "User %s subscription period ended %s without renewal — using Free limits.",
                user_id, subscription.current_period_end,
            )
            return FREE_PLAN_SLUG

        return subscription.plan_slug or FREE_PLAN_SLUG

    async def get_plan(self, user_id: str) -> PlanDefinition:
        return await get_plan(self._db, await self.get_plan_slug(user_id))
