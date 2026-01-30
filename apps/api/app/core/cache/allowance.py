"""When Redis is down the limits are not enforced."""

from __future__ import annotations

import logging

from app.core.cache import layer
from app.core.time import utc_now

logger = logging.getLogger(__name__)

DAILY_KEY_TTL_SECONDS = 26 * 3600


def daily_key(namespace: str, agent_id: str) -> str:
    return f"{layer.CACHE_VERSION}:{namespace}:{agent_id}:{utc_now():%Y%m%d}"


async def take_daily(namespace: str, agent_id: str, limit: int, *, what: str) -> bool:
    from app.core.memory.short_term import _get_redis

    key = daily_key(namespace, agent_id)
    try:
        redis = _get_redis()
        used = int(await redis.incr(key))
        if used == 1:
            await redis.expire(key, DAILY_KEY_TTL_SECONDS)
        if used > limit:
            await redis.decr(key)
            return False
        return True
    except Exception:  # noqa: BLE001
        logger.warning("%s allowance unreadable for agent %s; going ahead.", what, agent_id, exc_info=True)
        return True


async def used_today(namespace: str, agent_id: str, *, what: str) -> int:
    from app.core.memory.short_term import _get_redis

    try:
        return int(await _get_redis().get(daily_key(namespace, agent_id)) or 0)
    except Exception:  # noqa: BLE001
        logger.warning("%s allowance unreadable for agent %s.", what, agent_id, exc_info=True)
        return 0


async def give_back(namespace: str, agent_id: str, *, what: str) -> None:
    """Refunds a unit for work that never started; a failed model call may still be billed, so it stays spent."""
    from app.core.memory.short_term import _get_redis

    try:
        await _get_redis().decr(daily_key(namespace, agent_id))
    except Exception:  # noqa: BLE001
        logger.warning("Could not return a %s allowance for agent %s.", what.lower(), agent_id, exc_info=True)
