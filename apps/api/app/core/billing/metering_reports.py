from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.analytics.scope import resolve_scope
from app.core.analytics.service import daily_series
from app.core.billing.credit_entries import ENTRY_CONSUMPTION
from app.core.billing.metering import (
    _BILLABLE_SQL,
    DASHBOARD_BILLED_SINCE,
    FREE_CHECK,
    OPERATION_MESSAGE,
    RUN_CHARGE_KEY_PREFIX,
    credits_for,
    is_metered,
)
from app.core.billing.usage import UsageService

# A run charge is posted only after reading its run, so one whose run is gone was deleted by the owner.
# Any other run charge with no run behind it is drift.
_DELETED_RUN = "r.id IS NULL AND l.idempotency_key = :run_key_prefix || l.reference_id"


async def messages_per_day(
    db: AsyncSession,
    user_id: str,
    *,
    days: int = 30,
    agent_id: str | None = None,
) -> list[dict]:
    scope = await resolve_scope(
        db, user_id=user_id, agent_id=agent_id, days=days,
        include_tests=True, tests_since=DASHBOARD_BILLED_SINCE,
    )
    series = await daily_series(db, scope)
    return [
        {
            "date": point["date"], "messages": point["answered"], "credits_owed": point["credits_owed"],
            "cost_usd": point["cost_usd"],
        }
        for point in series
    ]


async def reconcile_period(db: AsyncSession, user_id: str, period: str) -> dict:
    """Message charges only; charges for runs the owner deleted are counted apart, the rest must match the runs."""
    ledger_row = (
        await db.execute(
            text(
                "SELECT COALESCE(SUM(-l.amount), 0) AS credits, "
                "       COALESCE(SUM(l.cost_usd), 0) AS cost_usd, "
                "       count(*) AS entries, "
                f"       COALESCE(SUM(-l.amount) FILTER (WHERE {_DELETED_RUN}), 0) AS deleted_credits, "
                f"       COALESCE(SUM(l.cost_usd) FILTER (WHERE {_DELETED_RUN}), 0) AS deleted_cost_usd, "
                f"       count(*) FILTER (WHERE {_DELETED_RUN}) AS deleted_entries "
                "FROM credit_ledger l "
                "LEFT JOIN agent_runs r ON r.id::text = l.reference_id AND r.user_id = l.user_id "
                "WHERE l.user_id = :user_id AND l.period = :period "
                "  AND l.entry_type = :entry_type AND l.reference_type = 'agent_run'"
            ),
            {"user_id": user_id, "period": period, "entry_type": ENTRY_CONSUMPTION,
             "run_key_prefix": RUN_CHARGE_KEY_PREFIX},
        )
    ).one()

    # Each run is owed the price stamped on it; a run priced at zero is owed nothing and has no entry.
    runs_row = (
        await db.execute(
            text(
                "SELECT count(*) AS runs, "
                "       COALESCE(SUM(COALESCE(credit_cost, :legacy)), 0) AS credits, "
                "       COALESCE(SUM(total_cost_usd), 0) AS cost_usd "
                "FROM agent_runs "
                "WHERE user_id = :user_id "
                "  AND to_char(created_at AT TIME ZONE 'UTC', 'YYYY-MM') = :period "
                "  AND status = 'completed' "
                "  AND runtime_type <> :free_check "
                "  AND (source IS NULL OR source <> 'dashboard' "
                "       OR created_at >= :dashboard_billed_since) "
                f"  AND outcome IN ({_BILLABLE_SQL}) "
                "  AND COALESCE(credit_cost, :legacy) > 0"
            ),
            {
                "user_id": user_id,
                "period": period,
                "dashboard_billed_since": DASHBOARD_BILLED_SINCE,
                "free_check": FREE_CHECK,
                "legacy": credits_for(OPERATION_MESSAGE),
            },
        )
    ).one()

    ledger_entries = int(ledger_row.entries or 0)
    ledger_credits = int(ledger_row.credits or 0)
    ledger_cost = float(ledger_row.cost_usd or 0.0)
    deleted_entries = int(ledger_row.deleted_entries or 0)
    deleted_credits = int(ledger_row.deleted_credits or 0)
    deleted_cost = float(ledger_row.deleted_cost_usd or 0.0)
    billable_runs = int(runs_row.runs or 0)
    owed_credits = int(runs_row.credits or 0)
    runs_cost = float(runs_row.cost_usd or 0.0)

    kept_entries = ledger_entries - deleted_entries
    cost_drift = round(ledger_cost - deleted_cost - runs_cost, 6)
    metered = is_metered(await UsageService(db).get_plan(user_id))

    return {
        "period": period,
        "ledger_entries": ledger_entries,
        "ledger_credits": ledger_credits,
        "ledger_cost_usd": round(ledger_cost, 6),
        "billable_runs": billable_runs,
        "owed_credits": owed_credits,
        "runs_cost_usd": round(runs_cost, 6),
        "deleted_runs": deleted_entries,
        "deleted_credits": deleted_credits,
        "deleted_cost_usd": round(deleted_cost, 6),
        "unmetered_runs": billable_runs - kept_entries,
        "cost_drift_usd": cost_drift,
        # An unlimited plan writes no message charges, so there is nothing for its runs to balance against.
        "metered": metered,
        "balanced": not metered or (
            ledger_credits - deleted_credits == owed_credits
            and kept_entries == billable_runs
            and abs(cost_drift) < 0.001
        ),
    }
