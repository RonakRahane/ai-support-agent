"""Redis never fails readiness, and Cohere is judged from real calls, never probed, to save quota."""

from __future__ import annotations

import asyncio
import logging
import time

from fastapi import APIRouter, Request, Response
from sqlalchemy import text as sa_text

from app.db.base import get_session_factory

from app.core.memory.short_term import _get_redis

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


# 8 s lets a sleeping serverless database wake; a tighter limit fails readiness exactly when it is asleep.
READY_PROBE_TIMEOUT = 8.0

STARTUP_PROBE_TIMEOUT = 15.0

REDIS_PROBE_TIMEOUT = 1.0

PROBE_CACHE_SECONDS = 5.0


_last_db_success: float | None = None

_startup_complete = False


def reset_probe_state() -> None:
    global _last_db_success, _startup_complete
    _last_db_success = None
    _startup_complete = False


async def _select_one() -> None:
    session_factory = get_session_factory()
    async with session_factory() as session:
        await session.execute(sa_text("SELECT 1"))


async def _probe_database(timeout: float) -> dict:
    global _last_db_success, _startup_complete

    now = time.monotonic()
    if _last_db_success is not None and now - _last_db_success < PROBE_CACHE_SECONDS:
        return {"status": "ok", "cached": True}

    started = time.monotonic()
    try:
        await asyncio.wait_for(_select_one(), timeout=timeout)
    except asyncio.TimeoutError:
        logger.warning("Database probe timed out after %.1fs.", timeout)
        return {"status": "unreachable", "error": f"timed out after {timeout:.1f}s"}
    except Exception as exc:
        logger.warning("Database probe failed: %s", exc)
        # A fixed word, not the exception: /readyz is public and driver errors carry the SQL, role, host and port.
        return {"status": "unreachable", "error": "unreachable"}

    elapsed = time.monotonic() - started
    _last_db_success = time.monotonic()
    _startup_complete = True
    return {"status": "ok", "cached": False, "latency_ms": round(elapsed * 1000, 1)}


async def _probe_redis() -> dict:
    try:
        await asyncio.wait_for(_get_redis().ping(), timeout=REDIS_PROBE_TIMEOUT)
    except asyncio.TimeoutError:
        return {"status": "degraded", "error": f"timed out after {REDIS_PROBE_TIMEOUT:.1f}s"}
    except Exception as exc:
        logger.warning("Redis probe failed: %s", exc)
        return {"status": "degraded", "error": "unreachable"}
    return {"status": "ok"}


@router.get("/livez")
async def liveness() -> dict:
    return {"status": "alive"}


@router.get("/readyz")
@router.get("/ready", include_in_schema=False)
async def readiness(request: Request, response: Response) -> dict:
    database = await _probe_database(READY_PROBE_TIMEOUT)
    redis = await _probe_redis()

    ready = database["status"] == "ok"
    if not ready:
        response.status_code = 503

    return {
        "status": "ready" if ready else "not_ready",
        "checks": {"database": database, "redis": redis},
        "db_revision": getattr(request.app.state, "db_revision", None),
    }


@router.get("/startupz")
async def startup(response: Response) -> dict:
    if not _startup_complete:
        await _probe_database(STARTUP_PROBE_TIMEOUT)

    if not _startup_complete:
        response.status_code = 503
        return {"status": "starting"}

    return {"status": "started"}


@router.get("/health")
async def health(request: Request, response: Response) -> dict:
    """Unauthenticated: per-service summaries only, never a shop, a tenant or a count of one."""
    from app.config import get_settings
    from app.core.inbox.delivery import stats as delivery_stats
    from app.core.observability.probes import process_identity
    from app.core.resilience.circuit_breaker import all_breaker_states
    from app.rag.embeddings import embedding_health

    settings = get_settings()
    database = await _probe_database(READY_PROBE_TIMEOUT)
    redis = await _probe_redis()
    if database["status"] != "ok":
        response.status_code = 503
        status = "unavailable"
    else:
        status = "ok" if redis["status"] == "ok" else "degraded"

    return {
        "status": status,
        "service": "ai-support-agent-api",
        "db_revision": getattr(request.app.state, "db_revision", None),
        "checks": {"database": database, "redis": redis},
        "features": {
            "memory": settings.AGENT_ENABLE_MEMORY,
            "commerce_tools": settings.AGENT_ENABLE_COMMERCE_TOOLS,
            "citations_required": settings.AGENT_REQUIRE_CITATIONS,
            "billing": settings.BILLING_ENABLED,
            "shopify_configured": settings.shopify_configured,
        },
        # Kept in the answering process's memory and reset on restart.
        "this_process": {
            "uptime_seconds": process_identity()["uptime_seconds"],
            "circuits": all_breaker_states(),
            "embeddings": embedding_health(),
            "live_channels": delivery_stats(),
        },
    }
