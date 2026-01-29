from __future__ import annotations

import asyncio
import logging
import random

from fastapi import HTTPException

logger = logging.getLogger(__name__)

SAMPLE_SECONDS = 0.1

_ALPHA = 0.2

BUSY_DETAIL = "Busier than usual right now. Please try again in a few seconds."

# The refused share rises fast (~2 s) and falls slower (~5 s), so one quiet sample does not readmit a flood.
# _MAX_SHARE stays below 1 so lag is still measured.
_RAISE_PER_SAMPLE = 0.05
_LOWER_PER_SAMPLE = 0.02
_MAX_SHARE = 0.95

_lag = 0.0
_pool = 0.0
_share = 0.0
_shed_total = 0
_pool_full = False


def _threshold() -> float:
    from app.config import get_settings

    return max(0.0, float(get_settings().LOAD_SHED_LOOP_LAG_SECONDS or 0))


def _pool_limit() -> float:
    from app.config import get_settings

    return max(0.0, float(get_settings().LOAD_SHED_POOL_SATURATION or 0))


def _pool_saturation() -> float:
    """A pool that cannot be read is not evidence of overload, so it counts as empty."""
    from app.db.base import pool_counts

    try:
        counts = pool_counts()
    except Exception:  # noqa: BLE001
        return 0.0
    return float(counts["saturation"]) if counts else 0.0


def current_lag() -> float:
    return _lag


def shed_total() -> int:
    return _shed_total


def overloaded() -> bool:
    return _share > 0


def shed_share() -> float:
    return _share


def observe(lag: float, pool_saturation: float = 0.0) -> None:
    """Either signal raises the refused share; the pool counts because a full pool never slows the loop."""
    global _lag, _pool, _share, _pool_full
    _lag += _ALPHA * (max(0.0, lag) - _lag)
    _pool += _ALPHA * (max(0.0, pool_saturation) - _pool)
    lag_limit, pool_limit = _threshold(), _pool_limit()
    behind = lag_limit > 0 and _lag > lag_limit
    full = pool_limit > 0 and _pool >= pool_limit
    _pool_full = full
    before = _share
    if behind or full:
        _share = min(_MAX_SHARE, _share + _RAISE_PER_SAMPLE)
    else:
        _share = max(0.0, _share - _LOWER_PER_SAMPLE)
    if before == 0 and _share > 0:
        reason = (
            f"event loop {_lag * 1000:.0f} ms behind" if behind
            else f"database pool {_pool:.0%} in use"
        )
        logger.warning("Overloaded (%s); refusing a share of new customer turns.", reason)
    elif before > 0 and _share == 0:
        logger.info(
            "Recovered (event loop %.0f ms behind, database pool %.0f%% in use); admitting every turn.",
            _lag * 1000, _pool * 100,
        )


async def refuse_when_overloaded() -> None:
    """Declared on the route so it runs before get_db opens a transaction: a refusal costs no DB trip."""
    global _shed_total
    if _share <= 0 or random.random() >= _share:
        return
    _shed_total += 1
    raise HTTPException(
        status_code=503,
        detail=BUSY_DETAIL,
        headers={"Retry-After": str(random.randint(3, 8))},
    )


async def refuse_start_when_pool_full() -> None:
    """For chat starts: a lagging loop still admits them (one quick read); a nearly full pool refuses them."""
    if _pool_full:
        await refuse_when_overloaded()


async def _watch() -> None:
    loop = asyncio.get_running_loop()
    while True:
        started = loop.time()
        await asyncio.sleep(SAMPLE_SECONDS)
        observe(loop.time() - started - SAMPLE_SECONDS, _pool_saturation())


def start_loop_lag_monitor() -> asyncio.Task:
    return asyncio.get_running_loop().create_task(_watch())


def reset() -> None:
    global _lag, _pool, _share, _shed_total, _pool_full
    _lag, _pool, _share, _shed_total, _pool_full = 0.0, 0.0, 0.0, 0, False
