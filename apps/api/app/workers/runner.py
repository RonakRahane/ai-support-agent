from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import socket
import uuid
from datetime import datetime
from typing import Any, Awaitable, Callable

from arq.worker import Retry

from app.core.cache.layer import CACHE_VERSION
from app.core.memory.short_term import _get_redis
from app.core.time import utc_now
from app.db.transient import is_transient_db_error

logger = logging.getLogger(__name__)


MAX_TRIES = 5

BACKOFF_BASE_SECONDS = 10
BACKOFF_CAP_SECONDS = 300


_ALIVE_PREFIX = f"{CACHE_VERSION}:job:alive:"

_DONE_PREFIX = f"{CACHE_VERSION}:job:done:"
_DONE_TTL = 24 * 3600

DEAD_LETTER_KEY = f"{CACHE_VERSION}:jobs:dead"
DEAD_LETTER_MAX = 500

HEARTBEAT_TTL_SECONDS = 90
HEARTBEAT_INTERVAL_SECONDS = 20


def _worker_identity() -> str:
    return f"{socket.gethostname()}/{os.getpid()}"


def _alive_key(kind: str, ref: str) -> str:
    return f"{_ALIVE_PREFIX}{kind}:{ref}"


async def is_running(kind: str, ref: str) -> bool:
    try:
        return bool(await _get_redis().exists(_alive_key(kind, ref)))
    except Exception as exc:  # noqa: BLE001
        # Fail towards running: a Redis blip must not get a live job's source marked failed.
        logger.warning("Could not read the heartbeat for %s:%s: %s", kind, ref, exc)
        return True


@contextlib.asynccontextmanager
async def heartbeat(kind: str, ref: str):
    key = _alive_key(kind, ref)
    payload = json.dumps({"worker": _worker_identity(), "started_at": utc_now().isoformat()})

    async def write() -> None:
        try:
            await _get_redis().set(key, payload, ex=HEARTBEAT_TTL_SECONDS)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Heartbeat write failed for %s: %s", key, exc)

    async def beat() -> None:
        while True:
            await asyncio.sleep(HEARTBEAT_INTERVAL_SECONDS)
            await write()

    # Write the first beat before the body runs: a job with no heartbeat looks stranded to the sweeper.
    await write()
    task = asyncio.create_task(beat(), name=f"heartbeat:{key}")
    try:
        yield
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task
        with contextlib.suppress(Exception):
            await _get_redis().delete(key)


async def _already_done(job_id: str) -> bool:
    try:
        return bool(await _get_redis().exists(f"{_DONE_PREFIX}{job_id}"))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not read the completion marker for %s: %s", job_id, exc)
        return False


async def _mark_done(job_id: str) -> None:
    with contextlib.suppress(Exception):
        await _get_redis().set(f"{_DONE_PREFIX}{job_id}", "1", ex=_DONE_TTL)


def once_a_day(job: Callable[[dict], Awaitable[Any]], *, name: str) -> Callable[[dict], Awaitable[Any]]:
    """Runs a daily job once, at the first planned hour the worker is up; a failed run leaves no marker and retries."""
    async def run(ctx: dict) -> Any:
        # The worker's local date, as arq's cron reads the worker's local clock.
        marker = f"daily:{name}:{datetime.now().date().isoformat()}"
        if await _already_done(marker):
            return "already-ran-today"
        result = await job(ctx)
        await _mark_done(marker)
        return result

    run.__qualname__ = run.__name__ = getattr(job, "__name__", name)
    run.__wrapped__ = job  # type: ignore[attr-defined]
    return run


async def _dead_letter(
    name: str, job_id: str, error: BaseException, detail: dict, *, why: str = "exhausted its retries",
) -> None:
    entry = json.dumps(
        {
            "function": name,
            "job_id": job_id,
            "error": f"{type(error).__name__}: {error}",
            "worker": _worker_identity(),
            "failed_at": utc_now().isoformat(),
            **detail,
        }
    )
    try:
        redis = _get_redis()
        await redis.lpush(DEAD_LETTER_KEY, entry)
        await redis.ltrim(DEAD_LETTER_KEY, 0, DEAD_LETTER_MAX - 1)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not dead-letter %s: %s", job_id, exc)

    logger.error("Job %s (%s) %s: %s", job_id, name, why, error)


async def dead_letters(limit: int = 50) -> list[dict] | None:
    """None when Redis cannot be read: an unreadable list is not an empty one."""
    try:
        raw = await _get_redis().lrange(DEAD_LETTER_KEY, 0, max(0, limit - 1))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not read the dead-letter list: %s", exc)
        return None

    entries = []
    for item in raw:
        try:
            entries.append(json.loads(item))
        except (TypeError, ValueError):
            continue
    return entries


async def remove_dead_letters(job_id: str | None = None) -> int:
    redis = _get_redis()
    if job_id is None:
        count = int(await redis.llen(DEAD_LETTER_KEY))
        await redis.delete(DEAD_LETTER_KEY)
        return count

    removed = 0
    for item in await redis.lrange(DEAD_LETTER_KEY, 0, -1):
        try:
            entry = json.loads(item)
        except (TypeError, ValueError):
            continue
        if isinstance(entry, dict) and entry.get("job_id") == job_id:
            removed += int(await redis.lrem(DEAD_LETTER_KEY, 0, item))
    return removed


# Each job's time limit, filled in by the worker settings. A job stops itself just before arq would cancel it,
# so a timeout reaches the failure list instead of vanishing as a cancellation.
JOB_TIME_LIMITS: dict[str, float] = {}
_TIME_LIMIT_MARGIN_SECONDS = 2.0


class JobTimeLimit(Exception):
    """The job ran out of its time limit; never retried, like arq's own timeout."""


async def _within_time_limit(name: str, work: Callable[[], Awaitable[Any]]) -> Any:
    limit = JOB_TIME_LIMITS.get(name)
    if not limit:
        return await work()
    budget = max(1.0, limit - _TIME_LIMIT_MARGIN_SECONDS)
    deadline = asyncio.timeout(budget)
    try:
        async with deadline:
            return await work()
    except TimeoutError:
        if deadline.expired():
            raise JobTimeLimit(f"stopped after {budget:g} s, its time limit") from None
        raise


async def _recorded(ctx: dict, *, name: str, work: Callable[[], Awaitable[Any]]) -> Any:
    """For never-retried jobs: failures go to the failure list; a dropped connection is only logged and re-raised."""
    try:
        return await _within_time_limit(name, work)
    except Exception as exc:
        if is_transient_db_error(exc):
            logger.warning("Job %s lost its database connection; its next scheduled run repeats it.", name)
            raise
        await _dead_letter(name, ctx.get("job_id") or "unknown", exc, {"ref": name}, why="failed")
        raise


async def _guarded(
    ctx: dict,
    *,
    name: str,
    kind: str,
    ref: str,
    work: Callable[[], Awaitable[Any]],
    detail: dict | None = None,
) -> Any:
    """Raises Retry for backoff (arq re-queues a plain exception at once); CancelledError passes through for SIGTERM."""
    job_id = ctx.get("job_id") or "unknown"
    job_try = int(ctx.get("job_try") or 1)

    if await _already_done(job_id):
        logger.info("Job %s already completed; retry skipped.", job_id)
        return "already-done"

    try:
        async with heartbeat(kind, ref):
            result = await _within_time_limit(name, work)
    except Retry:
        raise
    except JobTimeLimit as exc:
        await _dead_letter(name, job_id, exc, detail or {"ref": ref}, why="ran out of time")
        raise
    except Exception as exc:
        if job_try >= MAX_TRIES:
            await _dead_letter(name, job_id, exc, detail or {"ref": ref})
            raise
        defer = min(BACKOFF_BASE_SECONDS * (2 ** (job_try - 1)), BACKOFF_CAP_SECONDS)
        logger.warning(
            "Job %s failed on attempt %d/%d (%s); retrying in %ds.",
            job_id, job_try, MAX_TRIES, exc, defer,
        )
        raise Retry(defer=defer) from exc

    await _mark_done(job_id)
    return result


def _session_factory():
    from app.db.base import get_session_factory

    return get_session_factory()


async def ping(ctx: dict, note: str = "") -> dict:
    logger.info("ping %s", note or "(no note)")
    return {"pong": True, "worker": _worker_identity(), "note": note}


def _as_uuid(value: Any) -> uuid.UUID:
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
