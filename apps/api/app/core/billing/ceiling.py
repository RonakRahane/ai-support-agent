from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.config import get_settings

logger = logging.getLogger(__name__)

# Count reused for 20 s to save a ~170 ms round trip per answer; an agent can overshoot by that much traffic.
_CACHE_SECONDS = 20.0

_cache: dict[str, tuple[str, int, float]] = {}


def _utc_day() -> tuple[str, datetime]:
    now = datetime.now(timezone.utc)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight.strftime("%Y-%m-%d"), midnight


def reset_cache() -> None:
    _cache.clear()


def _cached_count(agent_id: str, day: str) -> int | None:
    cached = _cache.get(agent_id)
    if cached and cached[0] == day and cached[2] > time.monotonic():
        return cached[1]
    return None


def _count_query(agent_id: str, midnight: datetime):
    from app.db.models import AgentRun

    return (
        select(func.count())
        .select_from(AgentRun)
        .where(AgentRun.agent_id == agent_id, AgentRun.created_at >= midnight)
    )


def count_due(agent_id: str | None):
    """(day, query) when a read is due, else None; a caller that runs the query itself passes it to remember()."""
    day, midnight = _utc_day()
    if get_settings().AGENT_DAILY_ANSWER_CEILING <= 0 or not agent_id or _cached_count(agent_id, day) is not None:
        return None
    return day, _count_query(agent_id, midnight)


def remember(agent_id: str, day: str, count: int | None) -> int:
    count = int(count or 0)
    _cache[agent_id] = (day, count, time.monotonic() + _CACHE_SECONDS)
    return count


async def answered_today(db, agent_id: str) -> int:
    day, midnight = _utc_day()
    cached = _cached_count(agent_id, day)
    if cached is not None:
        return cached
    return remember(agent_id, day, await db.scalar(_count_query(agent_id, midnight)))


async def exceeded(db, agent_id: str | None) -> tuple[bool, int, int]:
    """Fails open on a database error on purpose: this bounds spend, it is not a permission check."""
    ceiling = get_settings().AGENT_DAILY_ANSWER_CEILING

    if ceiling <= 0 or not agent_id:
        return (False, 0, ceiling)

    try:
        used = await answered_today(db, agent_id)
    except Exception:
        logger.exception(
            "Daily ceiling check failed for agent %s — allowing the request.", agent_id
        )
        return (False, 0, ceiling)

    if used < ceiling:
        return (False, used, ceiling)

    logger.warning(
        "Agent %s hit its daily ceiling (%d/%d answered turns since UTC midnight).",
        agent_id, used, ceiling,
    )
    return (True, used, ceiling)


def hours_until_reset() -> int:
    now = datetime.now(timezone.utc)
    tomorrow = (now + timedelta(days=1)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    return max(1, round((tomorrow - now).total_seconds() / 3600))
