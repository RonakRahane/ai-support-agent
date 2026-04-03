"""Append-only; post() is the only writer, ignores a repeated key and runs one at a time per account under a lock."""

from __future__ import annotations

import logging

from sqlalchemy import column, func, select, table, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.billing.credit_allocation import LedgerAllocation
from app.core.billing.credit_entries import (
    CREDIT_ENTRY_TYPES,
    ENTRY_CONSUMPTION,
    InsufficientCredits,
    LedgerEntry,
    NEGATIVE_ONLY,
    NothingLeftToWithdraw,
    POSITIVE_ONLY,
    PostResult,
    _ENTRY_COLUMNS,
    _to_entry,
    current_period,
)
from app.core.billing.credit_expiry import LedgerExpiry, _WRITTEN_THIS_SESSION
from app.core.billing.credit_history import LedgerHistory
from app.core.billing.credit_purchases import LedgerPurchases
from app.core.billing.credit_summary import LedgerSummaries

logger = logging.getLogger(__name__)

_LEDGER = table(
    "credit_ledger",
    column("user_id"), column("balance_after"), column("seq"), column("amount"), column("period"), column("entry_type"),
)


def quota_columns(user_id: str, period: str) -> tuple:
    """The balance (newest receipt by seq) and this period's consumption, as two columns any statement can carry."""
    balance = (
        select(_LEDGER.c.balance_after).where(_LEDGER.c.user_id == user_id)
        .order_by(_LEDGER.c.seq.desc()).limit(1).scalar_subquery()
    )
    consumed = select(-func.sum(_LEDGER.c.amount)).where(
        _LEDGER.c.user_id == user_id, _LEDGER.c.period == period, _LEDGER.c.entry_type == ENTRY_CONSUMPTION,
    ).scalar_subquery()
    return func.coalesce(balance, 0).label("balance"), func.coalesce(consumed, 0).label("consumed")


class CreditLedger(LedgerAllocation, LedgerExpiry, LedgerPurchases, LedgerHistory, LedgerSummaries):
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def balance(self, user_id: str) -> int:
        """Newest receipt by seq, never created_at (stamped before the lock wait); equals the entry sum."""
        row = await self._db.execute(
            text(
                "SELECT balance_after FROM credit_ledger "
                "WHERE user_id = :user_id ORDER BY seq DESC LIMIT 1"
            ),
            {"user_id": user_id},
        )
        value = row.scalar()
        return int(value) if value is not None else 0

    async def derived_balance(self, user_id: str) -> int:
        row = await self._db.execute(
            text(
                "SELECT COALESCE(SUM(amount), 0) AS balance "
                "FROM credit_ledger WHERE user_id = :user_id"
            ),
            {"user_id": user_id},
        )
        return int(row.scalar() or 0)

    async def quota_state(self, user_id: str, period: str) -> tuple[int, int]:
        row = (await self._db.execute(select(*quota_columns(user_id, period)))).one()
        return int(row.balance or 0), int(row.consumed or 0)

    async def find_by_key(
        self, idempotency_key: str, *, user_id: str | None = None
    ) -> LedgerEntry | None:
        where = "WHERE idempotency_key = :key"
        params: dict = {"key": idempotency_key}
        if user_id is not None:
            where += " AND user_id = :user_id"
            params["user_id"] = user_id

        row = (
            await self._db.execute(
                text(f"SELECT {_ENTRY_COLUMNS} FROM credit_ledger {where}"),
                params,
            )
        ).first()
        return _to_entry(row) if row is not None else None

    async def post(
        self,
        user_id: str,
        *,
        entry_type: str,
        amount: int,
        idempotency_key: str,
        reason: str,
        reference_type: str | None = None,
        reference_id: str | None = None,
        cost_usd: float = 0.0,
        period: str | None = None,
        floor_at_balance: bool = False,
    ) -> PostResult:
        if entry_type not in CREDIT_ENTRY_TYPES:
            raise ValueError(f"Unknown credit entry type '{entry_type}'.")
        if amount == 0:
            raise ValueError("A ledger entry of zero credits records nothing; refusing.")
        if entry_type in POSITIVE_ONLY and amount < 0:
            raise ValueError(f"'{entry_type}' entries add credits; amount must be positive.")
        if entry_type in NEGATIVE_ONLY and amount > 0:
            raise ValueError(f"'{entry_type}' entries remove credits; amount must be negative.")
        if not reason:
            raise ValueError("Every movement carries its reason; refusing an empty one.")

        # Scoped to the account: an unscoped key hit could return another tenant's entry and skip this movement.
        existing = await self.find_by_key(idempotency_key, user_id=user_id)
        if existing is not None:
            logger.info(
                "Credit movement '%s' already applied for user %s — returning the original entry.",
                idempotency_key, user_id,
            )
            return PostResult(entry=existing, already_applied=True)

        if amount < 0 and not floor_at_balance:
            await self._refuse_early(user_id, amount)

        await self._lock(user_id)

        # Read under the lock: before it, two requests could each see a balance of 1.
        # The pre-lock _refuse_early only refuses, so a depleted account never queues on the lock.
        current = await self.balance(user_id)
        if floor_at_balance and amount < 0:
            # Floored withdrawals are sized under the lock: a balance the caller read earlier can be stale.
            amount = max(amount, -max(current, 0))
            if amount == 0:
                raise NothingLeftToWithdraw(user_id)
        new_balance = current + amount
        if new_balance < 0:
            raise InsufficientCredits(user_id, amount, current)

        params = {
            "user_id": user_id,
            "entry_type": entry_type,
            "amount": int(amount),
            "balance_after": int(new_balance),
            "reason": reason[:255],
            "reference_type": reference_type,
            "reference_id": reference_id,
            "period": period or current_period(),
            "cost_usd": float(cost_usd or 0.0),
            "key": idempotency_key,
        }

        try:
            # SAVEPOINT so a lost INSERT race rolls back alone instead of poisoning the caller's transaction.
            async with self._db.begin_nested():
                row = (
                    await self._db.execute(
                        text(
                            "INSERT INTO credit_ledger "
                            "(user_id, entry_type, amount, balance_after, reason, "
                            " reference_type, reference_id, period, cost_usd, idempotency_key) "
                            "VALUES (:user_id, :entry_type, :amount, :balance_after, :reason, "
                            " :reference_type, :reference_id, :period, :cost_usd, :key) "
                            f"RETURNING {_ENTRY_COLUMNS}"
                        ),
                        params,
                    )
                ).first()
        except IntegrityError as exc:
            detail = str(getattr(exc, "orig", exc))

            if _IDEMPOTENCY_CONSTRAINT in detail:
                original = await self.find_by_key(idempotency_key, user_id=user_id)
                if original is not None:
                    logger.info(
                        "Credit movement '%s' lost an idempotency race for user %s — "
                        "returning the winning entry.",
                        idempotency_key, user_id,
                    )
                    return PostResult(entry=original, already_applied=True)
                raise

            if _BALANCE_CONSTRAINT in detail:
                raise InsufficientCredits(user_id, amount, current) from exc

            raise

        if row is None:  # pragma: no cover - RETURNING always yields a row
            raise RuntimeError("credit_ledger INSERT returned no row.")

        entry = _to_entry(row)
        written = getattr(self._db, "info", None)
        if isinstance(written, dict):
            written.setdefault(_WRITTEN_THIS_SESSION, set()).add((user_id, entry.period))
        logger.info(
            "Credit %s: user=%s amount=%+d balance=%d reason=%s",
            entry_type, user_id, entry.amount, entry.balance_after, entry.reason,
        )
        return PostResult(entry=entry, already_applied=False)

    async def _refuse_early(self, user_id: str, amount: int) -> None:
        unlocked = await self.balance(user_id)
        if unlocked + amount < 0:
            raise InsufficientCredits(user_id, amount, unlocked)

    async def _lock(self, user_id: str) -> None:
        await self._db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:user_id, 0))"),
            {"user_id": user_id},
        )

# Matched by constraint name in the driver's error text: one is a harmless retry, the other an overdraft.
_IDEMPOTENCY_CONSTRAINT = "uq_credit_ledger_idempotency_key"
_BALANCE_CONSTRAINT = "chk_credit_ledger_balance_non_negative"
