from __future__ import annotations

from datetime import datetime

from sqlalchemy import text

from app.core.billing.credit_entries import (
    _ENTRY_COLUMNS,
    CREDIT_ENTRY_TYPES,
    LedgerEntry,
    _to_entry,
)

MAX_HISTORY_ROWS = 200


class LedgerHistory:
    async def period_totals(self, user_id: str, period: str) -> dict[str, int]:
        rows = (
            await self._db.execute(
                text(
                    "SELECT entry_type, COALESCE(SUM(amount), 0) AS total "
                    "FROM credit_ledger "
                    "WHERE user_id = :user_id AND period = :period "
                    "GROUP BY entry_type"
                ),
                {"user_id": user_id, "period": period},
            )
        ).all()

        totals = {entry_type: 0 for entry_type in CREDIT_ENTRY_TYPES}
        for row in rows:
            totals[row.entry_type] = int(row.total or 0)
        return totals

    async def history(
        self,
        user_id: str,
        *,
        limit: int = 50,
        offset: int = 0,
        entry_type: str | None = None,
    ) -> list[LedgerEntry]:
        rows = (
            await self._db.execute(
                text(
                    f"SELECT {_ENTRY_COLUMNS} FROM credit_ledger "
                    "WHERE user_id = :user_id "
                    "  AND (CAST(:entry_type AS text) IS NULL OR entry_type = :entry_type) "
                    "ORDER BY seq DESC "
                    "LIMIT :limit OFFSET :offset"
                ),
                {
                    "user_id": user_id,
                    "entry_type": entry_type,
                    "limit": min(max(1, limit), MAX_HISTORY_ROWS),
                    "offset": max(0, offset),
                },
            )
        ).all()
        return [_to_entry(row) for row in rows]

    async def daily_consumption(
        self,
        user_id: str,
        *,
        since: datetime,
        timezone: str = "UTC",
        agent_id: str | None = None,
    ) -> list[dict]:
        """One row per local day from the day of `since` to today; pass a local midnight for whole days."""
        params: dict = {"user_id": user_id, "since": since, "tz": timezone or "UTC"}
        if agent_id is None:
            run_join, agent_filter = "LEFT JOIN", ""
        else:
            # A charge names its agent only via its run: a deleted run's charge leaves the agent's series only.
            # What the agent's answers owed drops that run too, so the two agree.
            run_join, agent_filter = "JOIN", "AND r.agent_id = :agent_id"
            params["agent_id"] = agent_id

        rows = (
            await self._db.execute(
                text(
                    f"""
                    WITH days AS (
                        SELECT generate_series(
                            date_trunc('day', CAST(:since AS timestamptz) AT TIME ZONE :tz),
                            date_trunc('day', now() AT TIME ZONE :tz),
                            interval '1 day'
                        ) AS day
                    ),
                    charges AS (
                        -- The day before `since` is read too: a run that
                        -- started inside the range can be billed a moment
                        -- after it, never a day before it.
                        SELECT
                            COALESCE(r.created_at, l.created_at) AS at,
                            -l.amount                            AS credits,
                            l.cost_usd                           AS cost_usd,
                            l.reference_type                     AS kind
                        FROM credit_ledger l
                        {run_join} agent_runs r
                          ON l.reference_type = 'agent_run'
                         AND r.id::text = l.reference_id
                         AND r.user_id = l.user_id
                         AND r.created_at >= CAST(:since AS timestamptz) - interval '1 day'
                         {agent_filter}
                        WHERE l.user_id = :user_id
                          AND l.entry_type = 'consumption'
                          AND l.created_at >= CAST(:since AS timestamptz) - interval '1 day'
                    ),
                    spend AS (
                        SELECT
                            date_trunc('day', c.at AT TIME ZONE :tz) AS day,
                            COALESCE(SUM(c.credits), 0)              AS credits,
                            -- Answers alone, to set against what the day's answers owed; knowledge
                            -- charges would otherwise hide an answer left unbilled.
                            COALESCE(SUM(c.credits) FILTER (WHERE c.kind = 'agent_run'), 0)
                                                                     AS message_credits,
                            COALESCE(SUM(c.cost_usd), 0)             AS cost_usd
                        FROM charges c
                        WHERE c.at >= CAST(:since AS timestamptz)
                        GROUP BY 1
                    )
                    SELECT
                        to_char(d.day, 'YYYY-MM-DD')  AS date,
                        COALESCE(s.credits, 0)        AS credits,
                        COALESCE(s.message_credits, 0) AS message_credits,
                        COALESCE(s.cost_usd, 0)       AS cost_usd
                    FROM days d
                    LEFT JOIN spend s ON s.day = d.day
                    ORDER BY d.day
                    """
                ),
                params,
            )
        ).all()

        return [
            {
                "date": row.date,
                "credits": int(row.credits or 0),
                "message_credits": int(row.message_credits or 0),
                "cost_usd": round(float(row.cost_usd or 0.0), 6),
            }
            for row in rows
        ]

    async def verify_integrity(self, user_id: str) -> dict:
        derived = await self.derived_balance(user_id)
        latest = (
            await self._db.execute(
                text(
                    "SELECT balance_after FROM credit_ledger "
                    "WHERE user_id = :user_id "
                    "ORDER BY seq DESC LIMIT 1"
                ),
                {"user_id": user_id},
            )
        ).scalar()

        receipt = int(latest) if latest is not None else 0
        return {
            "derived_balance": derived,
            "latest_balance_after": receipt,
            "consistent": derived == receipt,
        }
