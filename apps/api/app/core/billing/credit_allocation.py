from __future__ import annotations

from sqlalchemy import text

from app.core.billing.credit_entries import (
    ENTRY_ADJUSTMENT,
    ENTRY_ALLOCATION,
    UNLIMITED_ALLOCATION,
    NothingLeftToWithdraw,
    PostResult,
    current_period,
    plan_allocation,
)
from app.core.billing.plans import UNLIMITED, PlanDefinition

_DOWNGRADES_DECIDED: set[tuple[str, str, str, int]] = set()


class LedgerAllocation:
    async def ensure_period_allocation(
        self, user_id: str, plan: PlanDefinition, *, period: str | None = None
    ) -> PostResult | None:
        target = period or current_period()

        await self._settle_lapsed_periods(user_id, before=target)

        unlimited = plan.max_conversations_month == UNLIMITED
        allocation = 0 if unlimited else plan_allocation(plan)
        if not unlimited and allocation <= 0:
            return None

        already = await self._allocated_in(user_id, target)
        if already >= UNLIMITED_ALLOCATION:
            withdrawal = already - allocation
            if withdrawal <= 0:
                return None
            try:
                return await self.post(
                    user_id,
                    entry_type=ENTRY_ADJUSTMENT,
                    amount=-withdrawal,
                    idempotency_key=f"alloc-withdraw:{user_id}:{target}:{plan.slug}",
                    reason=f"Unlimited allocation withdrawn — account is on {plan.name} for {target}",
                    reference_type="plan",
                    reference_id=plan.slug,
                    period=target,
                    floor_at_balance=True,
                )
            except NothingLeftToWithdraw:
                return None
        if unlimited:
            return None

        if already == allocation:
            return None
        if allocation < already and (user_id, target, plan.slug, already) in _DOWNGRADES_DECIDED:
            return None

        await self._lock(user_id)
        already, moves = await self._plan_movements(user_id, target)

        if allocation > already:
            return await self.post(
                user_id,
                entry_type=ENTRY_ALLOCATION,
                amount=allocation - already,
                # Later moves are keyed by count, or Starter-Pro-Starter-Pro would replay the first upgrade.
                idempotency_key=(
                    f"alloc:{user_id}:{target}:{plan.slug}" if moves == 0
                    else f"alloc:{user_id}:{target}:{plan.slug}:move-{moves}"
                ),
                reason=f"{plan.name} plan allocation for {target}",
                reference_type="plan",
                reference_id=plan.slug,
                period=target,
            )
        if allocation < already:
            return await self._claw_back_downgrade(
                user_id, plan, target, allocation=allocation, already=already, moves=moves,
            )
        return None

    async def _claw_back_downgrade(
        self,
        user_id: str,
        plan: PlanDefinition,
        period: str,
        *,
        allocation: int,
        already: int,
        moves: int,
    ) -> PostResult | None:
        consumed = -(await self._consumption_many(user_id, [period]))[period]
        left_now = max(0, already - consumed)
        left_after = max(0, allocation - consumed)
        claw = left_now - left_after
        if claw <= 0:
            _DOWNGRADES_DECIDED.add((user_id, period, plan.slug, already))
            return None
        try:
            return await self.post(
                user_id,
                entry_type=ENTRY_ADJUSTMENT,
                amount=-claw,
                idempotency_key=f"alloc-down:{user_id}:{period}:{plan.slug}:move-{moves}",
                reason=f"Moved to {plan.name}: unused credits above its {allocation} for {period} returned",
                reference_type="plan",
                reference_id=plan.slug,
                period=period,
                floor_at_balance=True,
            )
        except NothingLeftToWithdraw:
            return None

    async def _allocated_in(self, user_id: str, period: str) -> int:
        row = await self._db.execute(
            text(
                "SELECT COALESCE(SUM(amount), 0) AS total FROM credit_ledger "
                "WHERE user_id = :user_id AND period = :period "
                "  AND (entry_type = 'allocation' "
                "       OR (entry_type = 'adjustment' AND reference_type = 'plan'))"
            ),
            {"user_id": user_id, "period": period},
        )
        return int(row.scalar() or 0)

    async def _plan_movements(self, user_id: str, period: str) -> tuple[int, int]:
        row = (
            await self._db.execute(
                text(
                    "SELECT COALESCE(SUM(amount), 0) AS total, count(*) AS moves "
                    "FROM credit_ledger "
                    "WHERE user_id = :user_id AND period = :period "
                    "  AND (entry_type = 'allocation' "
                    "       OR (entry_type = 'adjustment' AND reference_type = 'plan'))"
                ),
                {"user_id": user_id, "period": period},
            )
        ).one()
        return int(row.total or 0), int(row.moves or 0)
