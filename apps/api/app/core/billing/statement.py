from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.billing.credit_entries import (
    CREDIT_ENTRY_TYPES,
    ENTRY_ADJUSTMENT,
    ENTRY_ALLOCATION,
    ENTRY_CONSUMPTION,
    ENTRY_EXPIRY,
    ENTRY_REFUND,
    ENTRY_TOPUP,
)
from app.core.time import utc_now

REFERENCE_RUN = "agent_run"
REFERENCE_KNOWLEDGE = "knowledge_source"

LINE_CARRIED_OVER = "carried_over"
LINE_PLAN_CHANGE = "plan_change"
LINE_REFUND_WITHDRAWAL = "refund_withdrawal"
LINE_MANUAL_ADJUSTMENT = "manual_adjustment"
LINE_MESSAGES = "messages"
LINE_KNOWLEDGE = "knowledge"
LINE_OTHER_CHARGES = "other_charges"

STATEMENT_ORDER = (
    LINE_CARRIED_OVER,
    ENTRY_ALLOCATION,
    LINE_PLAN_CHANGE,
    ENTRY_TOPUP,
    ENTRY_REFUND,
    LINE_REFUND_WITHDRAWAL,
    LINE_MANUAL_ADJUSTMENT,
    LINE_MESSAGES,
    LINE_KNOWLEDGE,
    LINE_OTHER_CHARGES,
    ENTRY_EXPIRY,
)

# The code posts adjustments only for plan changes and refunded purchases, so any other one was written by hand.
_CONSUMPTION_LINES = {REFERENCE_RUN: LINE_MESSAGES, REFERENCE_KNOWLEDGE: LINE_KNOWLEDGE}
_ADJUSTMENT_LINES = {"plan": LINE_PLAN_CHANGE, "polar_refund": LINE_REFUND_WITHDRAWAL}

PROJECTION_DAYS = 7


def line_of(entry_type: str, reference_type: str | None) -> str:
    """The statement line a ledger entry belongs to: spending by what it paid for, adjustments by their cause."""
    if entry_type == ENTRY_CONSUMPTION:
        return _CONSUMPTION_LINES.get(reference_type or "", LINE_OTHER_CHARGES)
    if entry_type == ENTRY_ADJUSTMENT:
        return _ADJUSTMENT_LINES.get(reference_type or "", LINE_MANUAL_ADJUSTMENT)
    return entry_type


@dataclass(frozen=True)
class Statement:
    balance: int
    # This period's sums by entry type, every type present.
    totals: dict[str, int]
    # Non-zero (line, amount) pairs in STATEMENT_ORDER; they add up to balance.
    lines: tuple[tuple[str, int], ...]


async def read_statement(db: AsyncSession, user_id: str, period: str) -> Statement:
    """One statement, so the newest receipt and the period's sums are the same snapshot."""
    rows = (
        await db.execute(
            text(
                "SELECT b.balance, t.entry_type, t.reference_type, t.total "
                "FROM (SELECT COALESCE(("
                "        SELECT balance_after FROM credit_ledger "
                "        WHERE user_id = :user_id ORDER BY seq DESC LIMIT 1"
                "      ), 0) AS balance) AS b "
                "LEFT JOIN ("
                "    SELECT entry_type, reference_type, SUM(amount) AS total "
                "    FROM credit_ledger "
                "    WHERE user_id = :user_id AND period = :period "
                "    GROUP BY entry_type, reference_type"
                ") AS t ON true"
            ),
            {"user_id": user_id, "period": period},
        )
    ).all()

    balance = 0
    totals = {entry_type: 0 for entry_type in CREDIT_ENTRY_TYPES}
    by_line: dict[str, int] = {}
    for row in rows:
        balance = int(row.balance or 0)
        if row.entry_type is None:
            continue
        amount = int(row.total or 0)
        totals[row.entry_type] = totals.get(row.entry_type, 0) + amount
        line = line_of(row.entry_type, row.reference_type)
        by_line[line] = by_line.get(line, 0) + amount

    # Carried over = balance minus this period's movements, so a poll never reads the account's whole history.
    by_line[LINE_CARRIED_OVER] = balance - sum(by_line.values())
    lines = tuple((line, by_line[line]) for line in STATEMENT_ORDER if by_line.get(line))
    return Statement(balance=balance, totals=totals, lines=lines)


def project_exhaustion_days(balance: int, spent: int, window_days: int) -> int | None:
    """Whole days the balance lasts at `spent` credits per `window_days`; None when nothing was spent to project."""
    if balance <= 0:
        return 0
    if spent <= 0 or window_days <= 0:
        return None
    return balance * window_days // spent


async def message_credits_since(db: AsyncSession, user_id: str, since: datetime) -> int:
    row = await db.execute(
        text(
            "SELECT COALESCE(SUM(-amount), 0) FROM credit_ledger "
            "WHERE user_id = :user_id AND entry_type = :consumption "
            "  AND reference_type = :run AND created_at >= :since"
        ),
        {"user_id": user_id, "consumption": ENTRY_CONSUMPTION, "run": REFERENCE_RUN, "since": since},
    )
    return int(row.scalar() or 0)


async def projection(db: AsyncSession, user_id: str, *, balance: int, unlimited: bool) -> dict:
    """Days left at the last 7 days' answer spending; one-off crawls are left out so they do not skew the rate."""
    if unlimited:
        return {"window_days": PROJECTION_DAYS, "days_remaining": None, "message_credits": None}
    spent = await message_credits_since(db, user_id, utc_now() - timedelta(days=PROJECTION_DAYS))
    return {
        "window_days": PROJECTION_DAYS,
        "days_remaining": project_exhaustion_days(balance, spent, PROJECTION_DAYS),
        "message_credits": spent,
    }
