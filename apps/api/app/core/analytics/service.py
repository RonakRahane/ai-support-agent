from __future__ import annotations

from collections.abc import Mapping
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.analytics.query import Query, run_bundle, run_query
from app.core.analytics.scope import CHECKED_ANSWER, MAX_LIST_ROWS, PASSED_ANSWER, _WHERE, Scope, percent
from app.core.billing.credit_entries import CREDITS_PER_MESSAGE


def summary_query(scope: Scope) -> Query:
    return Query(
        f"""
                SELECT
                  count(*)                                              AS runs,
                  count(*) FILTER (WHERE r.outcome = 'answered')        AS answered,
                  count(*) FILTER (WHERE r.outcome = 'escalated')       AS escalated,
                  count(*) FILTER (WHERE r.outcome = 'clarified')       AS clarified,
                  count(DISTINCT r.conversation_id)                     AS conversations,
                  -- Answered runs only: every hand-off stores a confidence of 0.0.
                  avg(r.confidence_score) FILTER (WHERE r.outcome = 'answered') AS avg_confidence,
                  avg(r.wall_time_ms)                                   AS avg_wall_time_ms,
                  sum(r.total_cost_usd)                                 AS total_cost_usd,
                  sum(r.prompt_tokens + r.completion_tokens)            AS total_tokens,
                  sum(r.tool_call_count)                                AS tool_calls,
                  count(*) FILTER (WHERE {PASSED_ANSWER})                 AS verified,
                  count(*) FILTER (WHERE {CHECKED_ANSWER})                AS checked,
                  count(*) FILTER (WHERE r.verification_passed IS FALSE) AS blocked,
                  COALESCE(sum(
                      (r.verification->>'cross_tenant_citation_attempts')::int
                  ), 0) AS cross_tenant_citation_attempts
                FROM agent_runs r
                WHERE {_WHERE}
        """,
        scope.params(),
    )


def shape_summary(rows: list[Mapping]) -> dict:
    row = rows[0] if rows else {}
    runs = int(row.get("runs") or 0)
    cost = float(row.get("total_cost_usd") or 0.0)
    avg_confidence = row.get("avg_confidence")
    avg_wall_time_ms = row.get("avg_wall_time_ms")

    checked = int(row.get("checked") or 0)

    # A figure with nothing behind it is None (shown as a dash), never 0.
    return {
        "runs": runs,
        "conversations": int(row.get("conversations") or 0),
        "answered": int(row.get("answered") or 0),
        "escalated": int(row.get("escalated") or 0),
        "clarified": int(row.get("clarified") or 0),
        "answer_rate": percent(row.get("answered"), runs),
        "escalation_rate": percent(row.get("escalated"), runs),
        "verification_rate": percent(row.get("verified"), checked),
        "checked_answers": checked,
        "avg_confidence": round(float(avg_confidence), 3) if avg_confidence is not None else None,
        "avg_response_time_sec": (
            round(float(avg_wall_time_ms) / 1000.0, 1) if avg_wall_time_ms is not None else None
        ),
        "avg_resolution_ms": int(float(avg_wall_time_ms)) if avg_wall_time_ms is not None else None,
        "total_cost_usd": round(cost, 4),
        # Six places: four would round a real fraction of a cent to zero.
        "cost_per_run": round(cost / runs, 6) if runs else None,
        "total_tokens": int(row.get("total_tokens") or 0),
        "tool_calls": int(row.get("tool_calls") or 0),
        "blocked_before_display": int(row.get("blocked") or 0),
        "blocked_rate": percent(row.get("blocked"), checked),
        # Security: must stay zero; anything else means a citation named another tenant's chunk.
        "cross_tenant_citation_attempts": int(row.get("cross_tenant_citation_attempts") or 0),
    }


async def summary(db: AsyncSession, scope: Scope) -> dict:
    return shape_summary(await run_query(db, summary_query(scope)))


async def verification_breakdown(db: AsyncSession, scope: Scope) -> dict:
    reasons = await run_query(db, verification_reasons_query(scope))
    totals = await run_query(db, verification_totals_query(scope))
    return shape_verification(reasons, totals)


def verification_reasons_query(scope: Scope) -> Query:
    return Query(
        f"""
                SELECT
                    COALESCE(r.verification->>'failure_reason', 'unknown') AS reason,
                    count(*)                                               AS count
                FROM agent_runs r
                WHERE {_WHERE}
                  AND r.verification_passed IS FALSE
                GROUP BY 1
                ORDER BY count DESC
                LIMIT :limit
        """,
        {**scope.params(), "limit": MAX_LIST_ROWS},
    )


def verification_totals_query(scope: Scope) -> Query:
    return Query(
        f"""
                SELECT
                  count(*) FILTER (WHERE {CHECKED_ANSWER}) AS checked,
                  count(*) FILTER (WHERE r.verification_passed IS FALSE) AS blocked,
                  COALESCE(sum(
                      (r.verification->>'cross_tenant_citation_attempts')::int
                  ), 0) AS cross_tenant_citation_attempts,
                  count(*) FILTER (
                      WHERE (r.verification->>'cross_tenant_citation_attempts')::int > 0
                  ) AS runs_with_cross_tenant_attempts
                FROM agent_runs r
                WHERE {_WHERE}
        """,
        scope.params(),
    )


def shape_verification(reasons: list[Mapping], totals_rows: list[Mapping]) -> dict:
    totals = totals_rows[0] if totals_rows else {}
    checked = int(totals.get("checked") or 0)
    return {
        "checked": checked,
        "blocked": int(totals.get("blocked") or 0),
        "blocked_rate": percent(totals.get("blocked"), checked),
        "top_failure_reason": reasons[0]["reason"] if reasons else None,
        "failure_reasons": [{"reason": r["reason"], "count": int(r["count"])} for r in reasons],
        "cross_tenant_citation_attempts": int(totals.get("cross_tenant_citation_attempts") or 0),
        "runs_with_cross_tenant_attempts": int(totals.get("runs_with_cross_tenant_attempts") or 0),
    }


async def daily_series(db: AsyncSession, scope: Scope) -> list[dict]:
    return shape_daily(await run_query(db, daily_query(scope)))


def daily_query(scope: Scope) -> Query:
    """One point per local day of the range; all time starts at the first run in scope."""
    return Query(
        f"""
                WITH bounds AS (
                    SELECT COALESCE(
                        CAST(:since AS timestamptz),
                        (SELECT min(r.created_at) FROM agent_runs r WHERE {_WHERE}),
                        CAST(:until AS timestamptz)
                    ) AS start
                ),
                days AS (
                    SELECT generate_series(
                        date_trunc('day', (SELECT start FROM bounds) AT TIME ZONE :tz),
                        date_trunc('day', CAST(:until AS timestamptz) AT TIME ZONE :tz),
                        interval '1 day'
                    ) AS day
                ),
                runs AS (
                    SELECT
                        date_trunc('day', r.created_at AT TIME ZONE :tz) AS day,
                        count(*)                                        AS runs,
                        count(*) FILTER (WHERE r.outcome = 'answered')  AS answered,
                        count(*) FILTER (WHERE r.outcome = 'escalated') AS escalated,
                        sum(r.total_cost_usd)                           AS cost_usd,
                        -- What the day's answers owe: each at the price stamped on its run.
                        sum(COALESCE(r.credit_cost, :legacy_credits))
                            FILTER (WHERE r.outcome = 'answered')       AS credits_owed
                    FROM agent_runs r
                    WHERE {_WHERE}
                    GROUP BY 1
                )
                SELECT
                    to_char(d.day, 'YYYY-MM-DD')     AS date,
                    COALESCE(x.runs, 0)              AS runs,
                    COALESCE(x.answered, 0)          AS answered,
                    COALESCE(x.escalated, 0)         AS escalated,
                    COALESCE(x.cost_usd, 0)          AS cost_usd,
                    COALESCE(x.credits_owed, 0)      AS credits_owed
                FROM days d
                LEFT JOIN runs x ON x.day = d.day
                ORDER BY d.day
        """,
        {**scope.params(), "legacy_credits": CREDITS_PER_MESSAGE},
    )


def shape_daily(rows: list[Mapping]) -> list[dict]:
    return [
        {
            "date": r["date"],
            "runs": int(r["runs"] or 0),
            "answered": int(r["answered"] or 0),
            "escalated": int(r["escalated"] or 0),
            "cost_usd": round(float(r["cost_usd"] or 0), 4),
            "credits_owed": int(r.get("credits_owed") or 0),
        }
        for r in rows
    ]


async def outcome_breakdown(db: AsyncSession, scope: Scope) -> list[dict]:
    return shape_outcomes(await run_query(db, outcome_query(scope)))


def outcome_query(scope: Scope) -> Query:
    return Query(
        f"""
                SELECT COALESCE(r.outcome, 'unknown') AS outcome, count(*) AS count
                FROM agent_runs r
                WHERE {_WHERE}
                GROUP BY 1
                ORDER BY count DESC
        """,
        scope.params(),
    )


def shape_outcomes(rows: list[Mapping]) -> list[dict]:
    return [{"outcome": r["outcome"], "count": int(r["count"])} for r in rows]


async def per_agent_breakdown(db: AsyncSession, scope: Scope) -> list[dict]:
    """Ignores scope.agent_id by design (account view) and reuses the shared predicate so totals agree."""
    return shape_per_agent(await run_query(db, per_agent_query(scope)))


def per_agent_query(scope: Scope) -> Query:
    return Query(
        f"""
                SELECT
                    r.agent_id,
                    max(a.name)                                    AS agent_name,
                    count(*)                                       AS runs,
                    count(*) FILTER (WHERE r.outcome = 'answered') AS answered,
                    sum(r.total_cost_usd)                          AS cost_usd
                FROM agent_runs r
                LEFT JOIN agents a ON a.id = r.agent_id
                WHERE {_WHERE}
                GROUP BY r.agent_id
                ORDER BY runs DESC
                LIMIT :limit
        """,
        {**scope.params(), "agent_id": None, "limit": MAX_LIST_ROWS},
    )


def shape_per_agent(rows: list[Mapping]) -> list[dict]:
    return [
        {
            "agent_id": r["agent_id"],
            "agent_name": r["agent_name"],
            "runs": int(r["runs"] or 0),
            "answered": int(r["answered"] or 0),
            "answer_rate": percent(r["answered"], int(r["runs"] or 0)),
            "cost_usd": round(float(r["cost_usd"] or 0), 4),
        }
        for r in rows
    ]


async def dashboard_bundle(db: AsyncSession, scope: Scope) -> dict:
    from app.core.analytics.lists import (
        escalation_reasons_query, shape_escalation_reasons, shape_top_queries, top_queries_query,
    )

    rows = await run_bundle(db, {
        "summary": summary_query(scope),
        "daily": daily_query(scope),
        "top_queries": top_queries_query(scope),
        "outcomes": outcome_query(scope),
        "reasons": escalation_reasons_query(scope),
        "verification_reasons": verification_reasons_query(scope),
        "verification_totals": verification_totals_query(scope),
        "per_agent": per_agent_query(scope),
    })
    return {
        "summary": shape_summary(rows["summary"]),
        "daily": shape_daily(rows["daily"]),
        "top_queries": shape_top_queries(rows["top_queries"]),
        "outcomes": shape_outcomes(rows["outcomes"]),
        "reasons": shape_escalation_reasons(rows["reasons"]),
        "verification": shape_verification(rows["verification_reasons"], rows["verification_totals"]),
        "per_agent": shape_per_agent(rows["per_agent"]),
    }
