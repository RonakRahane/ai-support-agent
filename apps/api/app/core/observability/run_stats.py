"""Cross-tenant totals only, for admins and the scraper; stage keys are constants, never request input."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.analytics.scope import CHECKED_ANSWER, PASSED_ANSWER

MIN_SAMPLE = 20
TOOL_ROWS = 20

KNOWN_OUTCOMES = ("answered", "clarified", "escalated", "blocked", "quota_exceeded", "greeted")

# Leaves out the merchant's own Testing tab and re-checks; NULL (old rows) is a customer.
CUSTOMER_RUN = "r.source IS DISTINCT FROM 'dashboard'"


async def run_window(db: AsyncSession, since) -> dict:
    known = ", ".join(f"'{o}'" for o in KNOWN_OUTCOMES)
    row = (
        await db.execute(
            text(
                f"""
                SELECT
                  count(*)                                                AS runs,
                  count(*) FILTER (WHERE {CUSTOMER_RUN})                  AS customer_runs,
                  count(DISTINCT r.conversation_id)                       AS conversations,
                  count(*) FILTER (WHERE r.outcome = 'answered')          AS answered,
                  count(*) FILTER (WHERE r.outcome = 'escalated')         AS escalated,
                  count(*) FILTER (WHERE r.outcome IN ('blocked', 'quota_exceeded')) AS refused,
                  count(*) FILTER (WHERE COALESCE(r.outcome, 'unknown') NOT IN ({known})) AS unmapped,
                  count(*) FILTER (WHERE {CHECKED_ANSWER})                AS verifiable,
                  count(*) FILTER (WHERE {PASSED_ANSWER})                 AS verified,
                  COALESCE(sum(r.total_cost_usd), 0)                      AS cost_usd,
                  max(r.wall_time_ms)                                     AS max_wall_time_ms,
                  percentile_cont(0.50) WITHIN GROUP (ORDER BY r.wall_time_ms) AS p50,
                  percentile_cont(0.95) WITHIN GROUP (ORDER BY r.wall_time_ms) AS p95,
                  percentile_cont(0.99) WITHIN GROUP (ORDER BY r.wall_time_ms) AS p99
                FROM agent_runs r
                WHERE r.created_at >= :since
                """
            ),
            {"since": since},
        )
    ).one()

    runs = int(row.runs or 0)
    customer_runs = int(row.customer_runs or 0)
    # No runs means no latency at all, not a latency of zero.
    return {
        "runs": runs,
        "customer_runs": customer_runs,
        "test_runs": runs - customer_runs,
        "conversations": int(row.conversations or 0),
        "answered": int(row.answered or 0),
        "escalated": int(row.escalated or 0),
        "refused": int(row.refused or 0),
        "unmapped": int(row.unmapped or 0),
        "verifiable": int(row.verifiable or 0),
        "verified": int(row.verified or 0),
        "cost_usd": float(row.cost_usd or 0.0),
        "max_wall_time_ms": _ms(row.max_wall_time_ms),
        "p50_ms": _ms(row.p50),
        "p95_ms": _ms(row.p95),
        "p99_ms": _ms(row.p99),
    }


def _ms(value) -> int | None:
    return int(value) if value is not None else None


async def last_customer_run(db: AsyncSession, *, hours: int = 24) -> tuple[float | None, int]:
    """Customer runs only: a merchant testing from the dashboard must not hide a storefront gone quiet."""
    row = (
        await db.execute(
            text(
                f"""
                SELECT
                  GREATEST(0, extract(epoch FROM clock_timestamp() - max(r.created_at))) AS idle,
                  count(*) FILTER (WHERE r.created_at > clock_timestamp() - make_interval(hours => :hours))
                    AS recent
                FROM agent_runs r
                WHERE {CUSTOMER_RUN}
                """
            ),
            {"hours": hours},
        )
    ).one()
    idle = round(float(row.idle), 1) if row.idle is not None else None
    return idle, int(row.recent or 0)


async def tool_window(db: AsyncSession, since) -> list[dict]:
    rows = (
        await db.execute(
            text(
                """
                SELECT t.tool_name,
                       count(*)                                   AS calls,
                       count(*) FILTER (WHERE t.success IS FALSE) AS failed
                FROM tool_calls t
                WHERE t.created_at >= :since
                GROUP BY t.tool_name
                ORDER BY count(*) DESC
                LIMIT :rows
                """
            ),
            {"since": since, "rows": TOOL_ROWS},
        )
    ).all()
    return [
        {"tool": r.tool_name, "calls": int(r.calls or 0), "failed": int(r.failed or 0)}
        for r in rows
    ]


@dataclass(frozen=True)
class StageSpec:
    key: str
    label: str
    eligible: str
    productive_sql: str | None
    degraded_sql: str | None
    gate: str | None
    conditional: bool
    why: str


def _j(key: str, field: str) -> str:
    return f"(st -> '{key}' ->> '{field}')"


# Which runs a stage should fire on: the ones that searched, found candidates, or drafted a checked answer.
ELIGIBLE = {
    "searches": "COALESCE((st ->> 'search_count')::int, 0) > 0",
    "with_candidates": (
        "COALESCE((st ->> 'search_count')::int, 0) > 0 "
        f"AND COALESCE({_j('s1_hybrid_search', 'candidates')}::int, 0) > 0"
    ),
    "verifiable": "checked",
}

STAGES: tuple[StageSpec, ...] = (
    StageSpec(
        key="s1_hybrid_search", label="hybrid search", eligible="searches",
        productive_sql=f"{_j('s1_hybrid_search', 'candidates')}::int > 0",
        degraded_sql=None, gate=None, conditional=False,
        why="Every knowledge search starts here; silent while searches run means retrieval is not running.",
    ),
    StageSpec(
        key="s3_rerank", label="cross-encoder rerank", eligible="with_candidates",
        productive_sql=f"{_j('s3_rerank', 'graded')}::int > 0",
        degraded_sql=f"{_j('s3_rerank', 'degraded')} = 'true'", gate=None, conditional=False,
        why="Orders candidates by relevance. Degraded means it returned ungraded documents, "
            "which the relevance gate then drops.",
    ),
    StageSpec(
        key="s2_relevance_gate", label="relevance gate", eligible="with_candidates",
        productive_sql=f"{_j('s2_relevance_gate', 'passed')}::int > 0",
        degraded_sql=None, gate=None, conditional=False,
        why="Drops candidates below the relevance floor; silent means nothing enforces the floor.",
    ),
    StageSpec(
        key="s2b_category_probe", label="category probe (absence questions)", eligible="with_candidates",
        productive_sql=f"{_j('s2b_category_probe', 'passed')}::int > 0",
        degraded_sql=f"{_j('s2b_category_probe', 'degraded')} = 'true'", gate=None, conditional=True,
        why="Runs only for questions about whether something exists ('do you ship to Japan?'), "
            "so it fires on some searches only.",
    ),
    StageSpec(
        key="s4_compression", label="contextual compression", eligible="with_candidates",
        productive_sql=f"{_j('s4_compression', 'chunks_out')}::int > 0",
        degraded_sql=None, gate="RAG_COMPRESSION_ENABLED", conditional=False,
        why="Runs only when RAG_COMPRESSION_ENABLED is on.",
    ),
    StageSpec(
        key="s7_conflict", label="conflict detection", eligible="verifiable",
        productive_sql=None, degraded_sql=None, gate=None, conditional=False,
        why="Checks the sources behind a drafted answer for contradictions; finding none is the good "
            "outcome, so only firing is measured.",
    ),
    StageSpec(
        key="s5_citations", label="citation verification", eligible="verifiable",
        productive_sql=f"{_j('s5_citations', 'passed')} = 'true'",
        degraded_sql=None, gate=None, conditional=False,
        why="Checks that a drafted answer's citations point at sources it actually retrieved.",
    ),
    StageSpec(
        key="s6_faithfulness", label="groundedness verification", eligible="verifiable",
        productive_sql=f"{_j('s6_faithfulness', 'passed')} = 'true'",
        degraded_sql=None, gate=None, conditional=False,
        why="The last check before a customer sees an answer: does it follow from its sources.",
    ),
)


async def stage_window(db: AsyncSession, since) -> dict:
    parts = [f"count(*) FILTER (WHERE {sql}) AS {name}" for name, sql in ELIGIBLE.items()]
    for spec in STAGES:
        base = f"({ELIGIBLE[spec.eligible]}) AND {_j(spec.key, 'fired')} = 'true'"
        parts.append(f"count(*) FILTER (WHERE {base}) AS {spec.key}__fired")
        if spec.productive_sql:
            parts.append(f"count(*) FILTER (WHERE {base} AND {spec.productive_sql}) AS {spec.key}__productive")
        if spec.degraded_sql:
            parts.append(f"count(*) FILTER (WHERE {base} AND {spec.degraded_sql}) AS {spec.key}__degraded")

    sql = f"""
        WITH s AS (
            SELECT r.rag_stages AS st, {CHECKED_ANSWER} AS checked
            FROM agent_runs r
            WHERE r.created_at >= :since AND jsonb_typeof(r.rag_stages) = 'object'
        )
        SELECT {", ".join(parts)} FROM s
    """
    row = (await db.execute(text(sql), {"since": since})).one()

    from app.config import get_settings

    settings = get_settings()
    eligible = {name: int(getattr(row, name) or 0) for name in ELIGIBLE}
    stages = []
    for spec in STAGES:
        fired = int(getattr(row, f"{spec.key}__fired") or 0)
        productive = int(getattr(row, f"{spec.key}__productive") or 0) if spec.productive_sql else None
        degraded = int(getattr(row, f"{spec.key}__degraded") or 0) if spec.degraded_sql else None
        stages.append({
            "stage": spec.key,
            "label": spec.label,
            "eligible_runs": eligible[spec.eligible],
            "eligible_population": spec.eligible,
            "fired": fired,
            "productive": productive,
            "degraded": degraded,
            "gated_off": bool(spec.gate) and not getattr(settings, spec.gate, True),
            "conditional": spec.conditional,
            "why_it_matters": spec.why,
        })
    return {**eligible, "stages": stages}
