from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import bindparam, event, text
from sqlalchemy.orm import Session

from app.core.billing.credit_allocation import _DOWNGRADES_DECIDED
from app.core.billing.credit_entries import (
    ENTRY_ALLOCATION,
    ENTRY_CONSUMPTION,
    ENTRY_EXPIRY,
    UNLIMITED_ALLOCATION,
    NothingLeftToWithdraw,
    previous_periods,
)
from app.core.time import utc_now

MAX_PERIODS_PER_ROLLOVER = 12

# Per-process memo of settled periods; a skip on an empty balance is not recorded, as a top-up can change it.
_SETTLED_PERIODS: set[tuple[str, str]] = set()
_SETTLED_PERIODS_MAX = 100_000


def _remember_settled(user_id: str, period: str) -> None:
    if len(_SETTLED_PERIODS) >= _SETTLED_PERIODS_MAX:
        _SETTLED_PERIODS.clear()
    _SETTLED_PERIODS.add((user_id, period))


def reset_settlement_memo() -> None:
    _SETTLED_PERIODS.clear()
    _DOWNGRADES_DECIDED.clear()


# A run started before midnight is metered after it; the grace keeps its month open so it is not charged twice.
SETTLEMENT_GRACE = timedelta(minutes=15)

# (user, period) pairs written but not committed; settlements decided from them are not memoised.
# Cleared on after_transaction_end: after_commit also fires on every SAVEPOINT release.
_WRITTEN_THIS_SESSION = "credit_ledger.written"

@event.listens_for(Session, "after_transaction_end")
def _forget_written_at_transaction_end(session: Session, transaction) -> None:
    if transaction.parent is None:
        session.info.pop(_WRITTEN_THIS_SESSION, None)


def _period_start(period: str) -> datetime:
    year, month = (int(part) for part in period.split("-"))
    return datetime(year, month, 1, tzinfo=timezone.utc)


class LedgerExpiry:
    async def _settle_lapsed_periods(self, user_id: str, *, before: str) -> None:
        candidates = [
            period for period in previous_periods(before, MAX_PERIODS_PER_ROLLOVER)
            if (user_id, period) not in _SETTLED_PERIODS
        ]
        if candidates and utc_now() < _period_start(before) + SETTLEMENT_GRACE:
            just_ended = previous_periods(before, 1)[0]
            candidates = [period for period in candidates if period != just_ended]
        if not candidates:
            return

        info = getattr(self._db, "info", None)
        written = info.get(_WRITTEN_THIS_SESSION, set()) if isinstance(info, dict) else set()

        def remember(period: str) -> None:
            if (user_id, period) not in written:
                _remember_settled(user_id, period)

        markers = await self._period_markers(user_id, candidates)
        open_periods: list[str] = []
        for period in candidates:
            granted, expired = markers[period]
            if expired < 0:
                remember(period)
            elif granted > 0:
                open_periods.append(period)
        if not open_periods:
            return

        consumed_by_period = await self._consumption_many(user_id, open_periods)

        balance: int | None = None

        for period in open_periods:
            granted, _ = markers[period]
            if granted >= UNLIMITED_ALLOCATION:
                granted = await self._allocated_in(user_id, period)
            unconsumed = granted + consumed_by_period[period]
            if unconsumed <= 0:
                remember(period)
                continue

            if balance is None:
                balance = await self.balance(user_id)
            expiring = min(unconsumed, balance)
            if expiring <= 0:
                continue

            # Floored: the balance was read without the lock, and a charge settling meanwhile would overdraw.
            try:
                result = await self.post(
                    user_id,
                    entry_type=ENTRY_EXPIRY,
                    amount=-expiring,
                    idempotency_key=f"expire:{user_id}:{period}",
                    reason=f"Unused plan credits from {period} expired",
                    reference_type="plan_period",
                    reference_id=period,
                    period=period,
                    floor_at_balance=True,
                )
            except NothingLeftToWithdraw:
                return
            # A replayed key returns the original receipt, whose balance is not today's: read it again.
            balance = None if result.already_applied else result.entry.balance_after

    async def _period_markers(
        self, user_id: str, periods: list[str]
    ) -> dict[str, tuple[int, int]]:
        rows = (
            await self._db.execute(
                text(
                    "SELECT period, entry_type, COALESCE(SUM(amount), 0) AS total "
                    "FROM credit_ledger "
                    "WHERE user_id = :user_id AND period IN :periods "
                    "  AND (entry_type IN (:allocation, :expiry) "
                    "       OR (entry_type = 'adjustment' AND reference_type = 'plan')) "
                    "GROUP BY period, entry_type"
                ).bindparams(bindparam("periods", expanding=True)),
                {
                    "user_id": user_id,
                    "periods": list(periods),
                    "allocation": ENTRY_ALLOCATION,
                    "expiry": ENTRY_EXPIRY,
                },
            )
        ).all()

        markers = {period: [0, 0] for period in periods}
        for row in rows:
            slot = 1 if row.entry_type == ENTRY_EXPIRY else 0
            markers[row.period][slot] += int(row.total or 0)
        return {period: (granted, expired) for period, (granted, expired) in markers.items()}

    async def _consumption_many(self, user_id: str, periods: list[str]) -> dict[str, int]:
        rows = (
            await self._db.execute(
                text(
                    "SELECT period, COALESCE(SUM(amount), 0) AS total "
                    "FROM credit_ledger "
                    "WHERE user_id = :user_id AND period IN :periods "
                    "  AND entry_type = :consumption "
                    "GROUP BY period"
                ).bindparams(bindparam("periods", expanding=True)),
                {"user_id": user_id, "periods": list(periods), "consumption": ENTRY_CONSUMPTION},
            )
        ).all()
        consumed = {period: 0 for period in periods}
        for row in rows:
            consumed[row.period] = int(row.total or 0)
        return consumed
