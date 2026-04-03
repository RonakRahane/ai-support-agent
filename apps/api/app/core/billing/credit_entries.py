from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.core.billing.plans import UNLIMITED, PlanDefinition
from app.core.time import utc_now

CREDITS_PER_MESSAGE = 1

# Never posted for unlimited plans; kept so an old 100M grant can be recognised and withdrawn.
UNLIMITED_ALLOCATION = 100_000_000


ENTRY_ALLOCATION = "allocation"
ENTRY_TOPUP = "topup"
ENTRY_REFUND = "refund"
ENTRY_ADJUSTMENT = "adjustment"
ENTRY_CONSUMPTION = "consumption"
ENTRY_EXPIRY = "expiry"

CREDIT_ENTRY_TYPES = frozenset(
    {
        ENTRY_ALLOCATION,
        ENTRY_TOPUP,
        ENTRY_REFUND,
        ENTRY_ADJUSTMENT,
        ENTRY_CONSUMPTION,
        ENTRY_EXPIRY,
    }
)

POSITIVE_ONLY = frozenset({ENTRY_ALLOCATION, ENTRY_TOPUP, ENTRY_REFUND})
NEGATIVE_ONLY = frozenset({ENTRY_CONSUMPTION, ENTRY_EXPIRY})


class NothingLeftToWithdraw(Exception):
    def __init__(self, user_id: str) -> None:
        self.user_id = user_id
        super().__init__(f"Nothing left to withdraw for user {user_id}.")


class InsufficientCredits(Exception):
    def __init__(self, user_id: str, requested: int, balance: int) -> None:
        super().__init__(
            f"Account {user_id} has {balance} credits; movement of {requested} refused."
        )
        self.user_id = user_id
        self.requested = requested
        self.balance = balance


@dataclass(frozen=True)
class LedgerEntry:
    id: str
    user_id: str
    entry_type: str
    amount: int
    balance_after: int
    reason: str
    reference_type: str | None
    reference_id: str | None
    period: str
    cost_usd: float
    idempotency_key: str
    created_at: datetime | None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "entry_type": self.entry_type,
            "amount": self.amount,
            "balance_after": self.balance_after,
            "reason": self.reason,
            "reference_type": self.reference_type,
            "reference_id": self.reference_id,
            "period": self.period,
            "cost_usd": round(float(self.cost_usd or 0.0), 6),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


@dataclass(frozen=True)
class PostResult:
    entry: LedgerEntry
    already_applied: bool


def period_of(moment: datetime) -> str:
    return moment.strftime("%Y-%m")


def current_period() -> str:
    return period_of(utc_now())


def previous_periods(period: str, count: int) -> list[str]:
    year, month = (int(part) for part in period.split("-"))
    out: list[str] = []
    for _ in range(count):
        month -= 1
        if month == 0:
            month, year = 12, year - 1
        out.append(f"{year:04d}-{month:02d}")
    return list(reversed(out))


def plan_allocation(plan: PlanDefinition) -> int:
    if plan.max_conversations_month == UNLIMITED:
        return UNLIMITED_ALLOCATION
    return max(0, int(plan.max_conversations_month))


_ENTRY_COLUMNS = (
    "id, user_id, entry_type, amount, balance_after, reason, "
    "reference_type, reference_id, period, cost_usd, idempotency_key, created_at"
)


def _to_entry(row) -> LedgerEntry:
    return LedgerEntry(
        id=str(row.id),
        user_id=row.user_id,
        entry_type=row.entry_type,
        amount=int(row.amount),
        balance_after=int(row.balance_after),
        reason=row.reason,
        reference_type=row.reference_type,
        reference_id=row.reference_id,
        period=row.period,
        cost_usd=float(row.cost_usd or 0.0),
        idempotency_key=row.idempotency_key,
        created_at=row.created_at,
    )
