"""A read that fails is listed in the snapshot's `missing`, so its signals are absent rather than zero."""

from __future__ import annotations

import logging
import time
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.observability import process_signals as process
from app.core.observability import window_signals as window
from app.core.observability.probes import pool_snapshot, probe_database, probe_redis, process_identity
from app.core.observability.run_stats import last_customer_run, run_window, stage_window, tool_window
from app.core.observability.runs import fit_to_column
from app.core.observability.signals import CRITICAL, WARNING, overall_status
from app.core.observability.worker_signals import worker_signals
from app.core.time import utc_now
from app.db.models import InteractionMetric

logger = logging.getLogger(__name__)

DEFAULT_WINDOW_MINUTES = 60
MIN_WINDOW_MINUTES = 5
MAX_WINDOW_MINUTES = 1440


class MetricsCollector:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def record_interaction(
        self,
        user_id: str,
        agent_id: str,
        conversation_id: str,
        outcome: str,
        confidence_score: float,
        resolution_time_ms: int,
        tokens_used: int = 0,
        cost_usd: float = 0.0,
        query_category: str | None = None,
        query_intent: str | None = None,
        flush: bool = True,
    ) -> None:
        metric = InteractionMetric(
            user_id=user_id,
            conversation_id=conversation_id,
            agent_id=agent_id,
            outcome=outcome,
            confidence_score=confidence_score,
            resolution_time_ms=resolution_time_ms,
            tokens_used=tokens_used,
            cost_usd=cost_usd,
            query_category=fit_to_column(query_category, InteractionMetric.__table__.c.query_category),
            query_intent=fit_to_column(query_intent, InteractionMetric.__table__.c.query_intent),
        )
        self.db.add(metric)
        if flush:
            await self.db.flush()


async def _read_database(db: AsyncSession, since) -> dict:
    """Each read runs on its own; one that fails or times out is named in `missing`, never shown as zero."""
    out: dict = {"up": False, "probe_ms": None, "runs": {}, "stages": {}, "tools": [],
                 "idle_seconds": None, "recent_customer_runs": 0, "missing": []}
    out["up"], out["probe_ms"] = await probe_database(db)
    if not out["up"]:
        return out
    reads = (
        ("runs", lambda: run_window(db, since)),
        ("last_run", lambda: last_customer_run(db)),
        ("stages", lambda: stage_window(db, since)),
        ("tools", lambda: tool_window(db, since)),
    )
    for name, read in reads:
        try:
            value = await read()
        except Exception:
            logger.exception("Health snapshot: the %s read failed; it is left out.", name)
            out["missing"].append(name)
            await db.rollback()
            continue
        if name == "last_run":
            out["idle_seconds"], out["recent_customer_runs"] = value
        else:
            out[name] = value
    return out


async def collect(db: AsyncSession, *, window_minutes: int = DEFAULT_WINDOW_MINUTES) -> dict:
    from app.workers.queue_health import queue_health

    started = time.perf_counter()
    window_minutes = max(MIN_WINDOW_MINUTES, min(MAX_WINDOW_MINUTES, window_minutes))
    since = utc_now() - timedelta(minutes=window_minutes)

    database = await _read_database(db, since)
    redis_up, redis_ms = await probe_redis()
    pool = pool_snapshot()

    signals: list[dict] = []
    signals += process.dependency_signals(database["up"], database["probe_ms"], redis_up, redis_ms)
    signals += process.pool_signals(pool)
    signals += process.load_signals()
    signals += process.breaker_signals()
    signals += process.retrieval_signals()
    signals += process.cache_signals()
    signals += process.rate_limit_signals()
    signals += worker_signals(await queue_health() if redis_up else None)
    signals += window.traffic_signals(database["runs"], window_minutes)
    if database["up"] and "last_run" not in database["missing"]:
        signals.append(window.last_run_signal(database["idle_seconds"], database["recent_customer_runs"]))
    signals += window.quality_signals(database["runs"])
    signals += window.tool_signals(database["tools"])
    signals += window.stage_signals(database["stages"])

    return {
        "generated_at": utc_now().isoformat(),
        "window_minutes": window_minutes,
        "collection_ms": round((time.perf_counter() - started) * 1000, 1),
        "status": overall_status(s["status"] for s in signals),
        "alerts": [s for s in signals if s["status"] in (WARNING, CRITICAL)],
        "signals": signals,
        "missing": database["missing"] if database["up"] else ["database"],
        "process": process_identity(),
        "detail": {
            "runs": database["runs"],
            "rag_pipeline": database["stages"],
            "tools": database["tools"],
            "circuits": process.breaker_states(),
            "pool": pool,
        },
    }
