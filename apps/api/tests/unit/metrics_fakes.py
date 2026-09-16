from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from app.core.observability.run_stats import ELIGIBLE, STAGES


def stage_row(**overrides) -> SimpleNamespace:
    row = {name: 100 for name in ELIGIBLE}
    for spec in STAGES:
        row[f"{spec.key}__fired"] = 100
        if spec.productive_sql:
            row[f"{spec.key}__productive"] = 90
        if spec.degraded_sql:
            row[f"{spec.key}__degraded"] = 0
    row.update(overrides)
    return SimpleNamespace(**row)


def silent_stages(eligible: int) -> SimpleNamespace:
    row = stage_row(**{name: eligible for name in ELIGIBLE})
    for spec in STAGES:
        setattr(row, f"{spec.key}__fired", 0)
        if spec.productive_sql:
            setattr(row, f"{spec.key}__productive", 0)
    return row


def run_row(**overrides) -> SimpleNamespace:
    row = {
        "runs": 100, "customer_runs": 90, "conversations": 80, "answered": 70, "escalated": 20,
        "refused": 2, "unmapped": 0, "verifiable": 90, "verified": 89,
        "cost_usd": 3.2, "max_wall_time_ms": 41_000,
        "p50": 30_000, "p95": 60_000, "p99": 78_000,
    }
    row.update(overrides)
    return SimpleNamespace(**row)


def _result(*, one=None, all_=None) -> MagicMock:
    res = MagicMock()
    res.one.return_value = one
    res.all.return_value = all_ or []
    return res


def fake_db(*, runs=None, stages=None, idle=120.0, tools=None, db_up=True, recent_runs=500,
            failing: tuple[str, ...] = ()) -> AsyncMock:
    """`failing` names query shapes that raise, as a statement timeout would."""
    runs = runs if runs is not None else run_row()
    stages = stages if stages is not None else stage_row()

    async def _route(statement, params=None):
        sql = str(statement)
        if not db_up:
            raise ConnectionError("database unreachable")
        if "SELECT 1" in sql:
            return _result()
        if "percentile_cont" in sql:
            if "runs" in failing:
                raise TimeoutError("statement timeout")
            return _result(one=runs)
        if "clock_timestamp" in sql:
            return _result(one=SimpleNamespace(idle=idle, recent=recent_runs))
        if "WITH s AS" in sql:
            if "stages" in failing:
                raise TimeoutError("statement timeout")
            return _result(one=stages)
        if "FROM tool_calls" in sql:
            return _result(all_=tools or [])
        raise AssertionError(f"unrecognised query in the health snapshot:\n{sql}")

    db = AsyncMock()
    db.execute = AsyncMock(side_effect=_route)
    return db


def healthy_queue() -> dict:
    return {
        "ready": 0, "scheduled": 2, "oldest_ready_seconds": None, "in_progress": 1, "failed_for_good": 0,
        "worker": {"age_seconds": 4.0, "completed": 10, "failed": 0, "retried": 1, "running": 1},
        "check_in_every_seconds": 30,
    }
