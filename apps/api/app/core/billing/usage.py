from __future__ import annotations

import logging
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.billing.account_plan import AccountPlanLookup
from app.core.billing.credits import CreditLedger
from app.core.billing.credit_summary import unmetered_summary
from app.core.billing.credit_entries import CREDITS_PER_MESSAGE
from app.core.billing.credit_entries import current_period as credits_period
from app.core.billing.plans import (
    FREE_PLAN_SLUG,
    UNLIMITED,
    PlanDefinition,
    get_default_plan,
    get_plan,
    is_within_limit,
)
from app.core.billing.spend_reads import AccountCredits
from app.core.account.roles import SUPER_ADMIN, at_least, platform_admin_emails
from app.db.models import KnowledgeSource, UsageCounter

logger = logging.getLogger(__name__)

# Shown to shoppers: never mention credits, the plan or an unpaid store. The merchant learns why
# from MERCHANT_QUOTA_MESSAGE on the authenticated door only.
SHOPPER_QUOTA_MESSAGE = (
    "Live chat isn't available for this store right now. "
    "Please contact the store directly and they'll be happy to help."
)
MERCHANT_QUOTA_MESSAGE = (
    "The account has fewer credits left than an answer on this agent's model "
    "costs, so customer questions are being declined. Buy a top-up or upgrade "
    "on the Billing page and it answers again immediately."
)

FEATURE_CONVERSATIONS = "conversations"
FEATURE_DOCUMENTS = "documents"
FEATURE_STORAGE = "storage"

STOCK_FEATURES = frozenset({FEATURE_DOCUMENTS, FEATURE_STORAGE})

BYTES_PER_MB = 1024 * 1024


@dataclass(frozen=True)
class QuotaDecision:
    allowed: bool
    plan_slug: str
    used: int
    limit: int
    reason: str = ""
    message: str = ""

    @property
    def remaining(self) -> int:
        if self.limit == UNLIMITED:
            return UNLIMITED
        return max(0, self.limit - self.used)

    def to_dict(self) -> dict:
        return {
            "allowed": self.allowed,
            "plan": self.plan_slug,
            "used": self.used,
            "limit": self.limit,
            "remaining": self.remaining,
            "reason": self.reason,
        }


current_period = credits_period


class UsageService(AccountPlanLookup):
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    @staticmethod
    def is_platform_staff(
        role: str | None, email: str | None, email_verified: bool = False
    ) -> bool:
        """Staff get the unlimited internal plan: a super_admin row or an allow-listed VERIFIED address."""
        if at_least(role, SUPER_ADMIN):
            return True
        if not email_verified:
            return False
        allow = platform_admin_emails(get_settings().PLATFORM_ADMIN_EMAILS)
        return bool(email) and email.strip().casefold() in allow

    async def get_usage(self, user_id: str, feature: str, period: str | None = None) -> int:
        if feature == FEATURE_DOCUMENTS:
            return await self.count_documents(user_id)
        if feature == FEATURE_STORAGE:
            return await self.count_storage_bytes(user_id)

        resolved_period = period or current_period()

        result = await self._db.execute(
            select(UsageCounter.count).where(
                UsageCounter.user_id == user_id,
                UsageCounter.period == resolved_period,
                UsageCounter.feature == feature,
            )
        )
        return result.scalar() or 0

    async def count_documents(self, user_id: str) -> int:
        """Every source on the account, any agent, type or status (Q&A index, failed ones): what the limit counts."""
        result = await self._db.execute(
            select(func.count()).select_from(KnowledgeSource).where(
                KnowledgeSource.user_id == user_id
            )
        )
        return result.scalar() or 0

    async def count_storage_bytes(self, user_id: str) -> int:
        """Bytes every source on the account takes, the Q&A and notes indexes included."""
        return (await self.count_stock(user_id))[1]

    async def count_stock(self, user_id: str) -> tuple[int, int]:
        """Sources and their stored bytes in one round trip."""
        row = (
            await self._db.execute(
                select(
                    func.count(), func.coalesce(func.sum(KnowledgeSource.size_bytes), 0)
                ).where(KnowledgeSource.user_id == user_id)
            )
        ).one()
        return int(row[0] or 0), int(row[1] or 0)

    async def check_stock(self, user_id: str) -> tuple[QuotaDecision, QuotaDecision]:
        """The source and storage limits from one plan read and one count, as the intake checks need both."""
        if not get_settings().BILLING_ENABLED:
            unmetered = QuotaDecision(
                allowed=True, plan_slug="unmetered", used=0, limit=UNLIMITED,
                reason="Billing is disabled.",
            )
            return unmetered, unmetered
        try:
            plan = await get_plan(self._db, await self.get_plan_slug(user_id))
            sources, stored = await self.count_stock(user_id)
        except Exception:
            logger.exception("Stock quota check failed for user %s — allowing request.", user_id)
            unknown = QuotaDecision(
                allowed=True, plan_slug="unknown", used=0, limit=UNLIMITED,
                reason="Quota check unavailable; failing open.",
            )
            return unknown, unknown
        return (
            _stock_decision(user_id, plan, FEATURE_DOCUMENTS, sources),
            _stock_decision(user_id, plan, FEATURE_STORAGE, stored),
        )

    async def check_quota(
        self,
        user_id: str,
        feature: str = FEATURE_CONVERSATIONS,
        *,
        credits: int = CREDITS_PER_MESSAGE,
        account: AccountCredits | None = None,
    ) -> QuotaDecision:
        """For conversations `credits` is the next answer's price; `account` is preflight's read, not repeated."""
        settings = get_settings()

        if not settings.BILLING_ENABLED:
            return QuotaDecision(
                allowed=True,
                plan_slug="unmetered",
                used=0,
                limit=UNLIMITED,
                reason="Billing is disabled.",
            )

        try:
            if account is not None and feature == FEATURE_CONVERSATIONS:
                return await self._conversation_decision(user_id, account.plan, credits, account=account)

            plan_slug = await self.get_plan_slug(user_id)
            plan = await get_plan(self._db, plan_slug)

            if feature == FEATURE_CONVERSATIONS:
                return await self._conversation_decision(user_id, plan, credits)

            used = await self.get_usage(user_id, feature)
        except Exception:
            logger.exception("Quota check failed for user %s — allowing request.", user_id)
            return QuotaDecision(
                allowed=True,
                plan_slug="unknown",
                used=0,
                limit=UNLIMITED,
                reason="Quota check unavailable; failing open.",
            )

        return _stock_decision(user_id, plan, feature, used)

    async def _open_period(self, user_id: str, plan: PlanDefinition, period: str) -> None:
        """Grants credits on a side session so the account advisory lock is not held for the whole request."""
        if isinstance(self._db, AsyncSession) and get_settings().BILLING_ALLOCATE_IN_OWN_TRANSACTION:
            from app.db.base import open_session_without_waiting

            side = await open_session_without_waiting()
            if side is not None:
                async with side:
                    await CreditLedger(side).ensure_period_allocation(user_id, plan, period=period)
                    await side.commit()
                return
        await CreditLedger(self._db).ensure_period_allocation(user_id, plan, period=period)

    async def _conversation_decision(
        self, user_id: str, plan: PlanDefinition, credits: int = CREDITS_PER_MESSAGE,
        account: AccountCredits | None = None,
    ) -> QuotaDecision:
        ledger = CreditLedger(self._db)
        period = credits_period()
        needed = max(0, int(credits))

        if account is not None and account.period == period:
            balance, consumed = account.balance, account.consumed
        else:
            balance, consumed = await ledger.quota_state(user_id, period)

        if balance < needed:
            await self._open_period(user_id, plan, period)
            balance, consumed = await ledger.quota_state(user_id, period)

        if plan.max_conversations_month == UNLIMITED:
            return QuotaDecision(
                allowed=True, plan_slug=plan.slug, used=consumed, limit=UNLIMITED
            )

        limit = consumed + balance

        if balance >= needed:
            return QuotaDecision(
                allowed=True, plan_slug=plan.slug, used=consumed, limit=limit
            )

        logger.info(
            "Credits exhausted: user=%s plan=%s consumed=%d balance=%d needed=%d",
            user_id, plan.slug, consumed, balance, needed,
        )
        return QuotaDecision(
            allowed=False,
            plan_slug=plan.slug,
            used=consumed,
            limit=limit,
            reason=(
                f"Not enough credits for an answer on this agent's model: it takes {needed} and "
                f"{balance} remain ({consumed} used this period) on the {plan.name} plan."
            ),
            message=SHOPPER_QUOTA_MESSAGE,
        )

    async def get_usage_summary(self, user_id: str) -> dict:
        if not get_settings().BILLING_ENABLED:
            summary = unmetered_usage_summary(user_id)
            # Nothing is enforced, but stored knowledge is real, so the meter still shows it.
            summary["usage"]["storage"] = _usage_block(await self.count_storage_bytes(user_id), UNLIMITED)
            return summary

        plan_slug = await self.get_plan_slug(user_id)
        plan = await get_plan(self._db, plan_slug)

        credits = await CreditLedger(self._db).summary(user_id, plan)
        documents, stored = await self.count_stock(user_id)  # read as check_stock enforces them

        conversations = (
            _usage_block(credits.consumed, UNLIMITED)
            if credits.unlimited
            else _usage_block(credits.consumed, credits.consumed + credits.balance)
        )

        return {
            "plan": plan.to_dict(),
            "period": credits.period,
            "usage": {
                "conversations": conversations,
                "documents": _usage_block(documents, _limit_for_feature(plan, FEATURE_DOCUMENTS)),
                "storage": _usage_block(stored, _limit_for_feature(plan, FEATURE_STORAGE)),
            },
            "credits": credits.to_dict(),
        }


def unmetered_usage_summary(user_id: str) -> dict:
    plan = get_default_plan(FREE_PLAN_SLUG)
    credits = unmetered_summary(user_id)
    return {
        "plan": plan.to_dict(),
        "period": credits.period,
        "usage": {
            "conversations": _usage_block(0, UNLIMITED),
            "documents": _usage_block(0, UNLIMITED),
            "storage": _usage_block(0, UNLIMITED),
        },
        "credits": credits.to_dict(),
    }


def _limit_for_feature(plan: PlanDefinition, feature: str) -> int:
    if feature == FEATURE_CONVERSATIONS:
        return plan.max_conversations_month
    if feature == FEATURE_DOCUMENTS:
        return plan.max_documents
    if feature == FEATURE_STORAGE:
        return plan.max_storage_mb if plan.max_storage_mb == UNLIMITED else plan.max_storage_mb * BYTES_PER_MB
    logger.warning("No limit configured for feature '%s' — treating as unlimited.", feature)
    return UNLIMITED


def _stock_decision(user_id: str, plan: PlanDefinition, feature: str, used: int) -> QuotaDecision:
    limit = _limit_for_feature(plan, feature)
    if is_within_limit(used, limit):
        return QuotaDecision(allowed=True, plan_slug=plan.slug, used=used, limit=limit)

    logger.info(
        "Quota exceeded: user=%s plan=%s feature=%s used=%d limit=%d",
        user_id, plan.slug, feature, used, limit,
    )
    return QuotaDecision(
        allowed=False,
        plan_slug=plan.slug,
        used=used,
        limit=limit,
        reason=f"{'The' if feature in STOCK_FEATURES else 'Monthly'} {feature} limit reached ({used}/{limit}) "
        f"on the {plan.name} plan.",
        message=SHOPPER_QUOTA_MESSAGE,
    )


def _usage_block(used: int, limit: int) -> dict:
    unlimited = limit == UNLIMITED
    return {
        "used": used,
        "limit": limit,
        "unlimited": unlimited,
        "remaining": UNLIMITED if unlimited else max(0, limit - used),
        "percent_used": 0.0 if unlimited or limit <= 0 else round(min(used / limit, 1.0) * 100, 1),
    }
