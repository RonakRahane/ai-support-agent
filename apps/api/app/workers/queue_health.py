"""None means Redis could not be read, never an empty queue."""

from __future__ import annotations

import logging
import re
import time

from arq.constants import (
    default_queue_name,
    health_check_key_suffix,
    in_progress_key_prefix,
)

from app.core.memory.short_term import _get_redis
from app.workers.jobs import HEALTH_CHECK_INTERVAL_SECONDS
from app.workers.runner import DEAD_LETTER_KEY

logger = logging.getLogger(__name__)

_COUNTERS = re.compile(r"j_complete=(\d+) j_failed=(\d+) j_retried=(\d+) j_ongoing=(\d+)")


def _text(value) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)


def parse_check_in(raw, ttl_ms: int | None) -> dict | None:
    """arq rewrites its check-in every interval with a TTL one second longer; the TTL left gives its age."""
    if not raw:
        return None
    found = _COUNTERS.search(_text(raw))
    age = None
    if ttl_ms is not None and ttl_ms >= 0:
        age = round(max(0.0, HEALTH_CHECK_INTERVAL_SECONDS + 1 - ttl_ms / 1000), 1)
    return {
        "age_seconds": age,
        "completed": int(found.group(1)) if found else None,
        "failed": int(found.group(2)) if found else None,
        "retried": int(found.group(3)) if found else None,
        "running": int(found.group(4)) if found else None,
    }


async def queue_health() -> dict | None:
    try:
        redis = _get_redis()
        now_ms = time.time() * 1000
        ready = int(await redis.zcount(default_queue_name, "-inf", now_ms) or 0)
        scheduled = int(await redis.zcount(default_queue_name, f"({now_ms}", "+inf") or 0)
        head = await redis.zrangebyscore(default_queue_name, "-inf", now_ms, start=0, num=1, withscores=True)
        in_progress = 0
        async for _ in redis.scan_iter(match=f"{in_progress_key_prefix}*", count=100):
            in_progress += 1
        failed_for_good = int(await redis.llen(DEAD_LETTER_KEY) or 0)
        key = default_queue_name + health_check_key_suffix
        raw = await redis.get(key)
        ttl_ms = await redis.pttl(key) if raw else None
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not read the job queue: %s", exc)
        return None

    return {
        "ready": ready,
        "scheduled": scheduled,
        "oldest_ready_seconds": round(max(0.0, (now_ms - float(head[0][1])) / 1000), 1) if head else None,
        "in_progress": in_progress,
        "failed_for_good": failed_for_good,
        "worker": parse_check_in(raw, ttl_ms),
        "check_in_every_seconds": HEALTH_CHECK_INTERVAL_SECONDS,
    }
