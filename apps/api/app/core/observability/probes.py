"""Every probe is time-bounded and reports a failure instead of raising."""

from __future__ import annotations

import asyncio
import logging
import os
import socket
import time

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.time import utc_now

logger = logging.getLogger(__name__)

PROBE_TIMEOUT_SECONDS = 2.0

_STARTED_AT = utc_now()
_STARTED_MONOTONIC = time.monotonic()


def process_identity() -> dict:
    """Which API process answered: in-memory figures belong to it alone and restart from zero with it."""
    host = socket.gethostname()
    pid = os.getpid()
    return {
        "id": f"{host}:{pid}",
        "host": host,
        "pid": pid,
        "started_at": _STARTED_AT.isoformat(),
        "uptime_seconds": int(time.monotonic() - _STARTED_MONOTONIC),
    }


async def probe_database(db: AsyncSession) -> tuple[bool, float | None]:
    started = time.perf_counter()
    try:
        await asyncio.wait_for(db.execute(text("SELECT 1")), PROBE_TIMEOUT_SECONDS)
    except Exception as exc:
        logger.warning("Database probe failed: %s", exc)
        return False, None
    return True, round((time.perf_counter() - started) * 1000, 1)


async def probe_redis() -> tuple[bool, float | None]:
    started = time.perf_counter()
    try:
        from app.core.memory.short_term import _get_redis

        await asyncio.wait_for(_get_redis().ping(), PROBE_TIMEOUT_SECONDS)
    except Exception as exc:
        logger.warning("Redis probe failed: %s", exc)
        return False, None
    return True, round((time.perf_counter() - started) * 1000, 1)


def pool_snapshot() -> dict | None:
    try:
        from app.db.base import pool_counts

        return pool_counts()
    except Exception as exc:
        logger.warning("Could not read the connection pool: %s", exc)
        return None
