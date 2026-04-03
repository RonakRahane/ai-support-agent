from __future__ import annotations

from dataclasses import dataclass, field

from app.core.billing.credit_entries import (
    CREDIT_ENTRY_TYPES,
    ENTRY_ALLOCATION,
    ENTRY_CONSUMPTION,
    ENTRY_TOPUP,
    current_period,
    plan_allocation,
)
from app.core.billing.plans import UNLIMITED, PlanDefinition

WARN_THRESHOLD = 0.80
CRITICAL_THRESHOLD = 0.95

LEVEL_OK = "ok"
LEVEL_WARNING = "warning"
LEVEL_CRITICAL = "critical"
LEVEL_DEPLETED = "depleted"


@dataclass(frozen=True)
class CreditSummary:
    user_id: str
    plan_slug: str
    period: str
    balance: int
    allocated: int
    consumed: int
    purchased: int
    unlimited: bool
    movements: dict[str, int] = field(default_factory=dict)
    # (line, amount) pairs from statement.read_statement; they add up to balance.
    statement: tuple[tuple[str, int], ...] = ()

    @property
    def percent_used(self) -> float:
        if self.unlimited or self.allocated <= 0:
            return 0.0
        return round(min(self.consumed / self.allocated, 1.0) * 100, 1)

    @property
    def level(self) -> str:
        """Based on the remaining balance, not the share of allocation spent, so buying a top-up never alerts."""
        if self.unlimited:
            return LEVEL_OK
        if self.balance <= 0:
            return LEVEL_DEPLETED
        if self.allocated <= 0:
            return LEVEL_OK
        remaining_pct = self.balance * 100.0 / self.allocated
        if remaining_pct <= round((1.0 - CRITICAL_THRESHOLD) * 100, 6):
            return LEVEL_CRITICAL
        if remaining_pct <= round((1.0 - WARN_THRESHOLD) * 100, 6):
            return LEVEL_WARNING
        return LEVEL_OK

    def to_dict(self) -> dict:
        return {
            "plan": self.plan_slug,
            "period": self.period,
            "balance": self.balance,
            "allocated": self.allocated,
            "consumed": self.consumed,
            "purchased": self.purchased,
            "unlimited": self.unlimited,
            "percent_used": self.percent_used,
            "level": self.level,
            "unit": "credit",
            "movements": {
                entry_type: int(self.movements.get(entry_type, 0))
                for entry_type in sorted(CREDIT_ENTRY_TYPES)
            },
            "statement": [{"line": line, "amount": amount} for line, amount in self.statement],
        }


def unmetered_summary(user_id: str) -> CreditSummary:
    return CreditSummary(
        user_id=user_id,
        plan_slug="unmetered",
        period=current_period(),
        balance=0,
        allocated=0,
        consumed=0,
        purchased=0,
        unlimited=True,
    )


class LedgerSummaries:
    async def summary(self, user_id: str, plan: PlanDefinition) -> CreditSummary:
        from app.core.billing.statement import read_statement  # imports this module's entry types

        period = current_period()
        await self.ensure_period_allocation(user_id, plan, period=period)

        statement = await read_statement(self._db, user_id, period)
        totals = statement.totals
        allocation = plan_allocation(plan)

        granted = totals[ENTRY_ALLOCATION]
        if plan.max_conversations_month != UNLIMITED:
            granted = min(granted, allocation)

        return CreditSummary(
            user_id=user_id,
            plan_slug=plan.slug,
            period=period,
            balance=statement.balance,
            allocated=granted,
            consumed=-totals[ENTRY_CONSUMPTION],
            purchased=totals[ENTRY_TOPUP],
            unlimited=plan.max_conversations_month == UNLIMITED,
            movements=totals,
            statement=statement.lines,
        )
