from __future__ import annotations

import logging
import time

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.security.rate_limit import ALARM_INTERVAL_SECONDS

logger = logging.getLogger(__name__)


_last_plan_alarm = 0.0

_plan_cache: dict[str, tuple[float, float]] = {}


def _plan_alarm(context: str, exc: Exception) -> None:
    global _last_plan_alarm
    now = time.monotonic()
    if now - _last_plan_alarm >= ALARM_INTERVAL_SECONDS:
        _last_plan_alarm = now
        logger.warning(
            "Could not resolve a plan multiplier for %s; using base limits: %s", context, exc
        )


def reset_plan_cache() -> None:
    _plan_cache.clear()


def _cached(key: str) -> float | None:
    entry = _plan_cache.get(key)
    if entry is None:
        return None
    multiplier, expires_at = entry
    if time.monotonic() >= expires_at:
        _plan_cache.pop(key, None)
        return None
    return multiplier


def _remember(key: str, multiplier: float) -> None:
    _plan_cache[key] = (multiplier, time.monotonic() + get_settings().RATE_LIMIT_PLAN_CACHE_SECONDS)


async def plan_multiplier_for_user(db: AsyncSession, user_id: str) -> float:
    settings = get_settings()
    if not settings.BILLING_ENABLED:
        return 1.0

    try:
        return await _user_multiplier(db, user_id)
    except Exception as exc:  # noqa: BLE001
        _plan_alarm(f"user {user_id}", exc)
        return 1.0


async def _user_multiplier(db: AsyncSession, user_id: str, *, chat: bool = False) -> float:
    settings = get_settings()
    key = f"{'chat:' if chat else ''}user:{user_id}"
    cached = _cached(key)
    if cached is not None:
        return cached

    from app.core.billing.usage import UsageService

    slug = await UsageService(db).get_plan_slug(user_id)
    table = settings.rate_limit_chat_plan_multipliers if chat else settings.rate_limit_plan_multipliers
    multiplier = table.get(str(slug).casefold(), 1.0)
    _remember(key, multiplier)
    return multiplier


async def plan_multiplier_for_agent(db: AsyncSession, agent_id: str) -> float:
    """Only for ids from a signed session: on the handshake a plan lookup would turn a flood into queries."""
    settings = get_settings()
    if not settings.BILLING_ENABLED:
        return 1.0

    key = f"agent:{agent_id}"
    cached = _cached(key)
    if cached is not None:
        return cached

    try:
        from sqlalchemy import select

        from app.db.models import Agent

        result = await db.execute(select(Agent.user_id).where(Agent.id == agent_id))
        owner = result.scalar_one_or_none()
        if not owner:
            _remember(key, 1.0)
            return 1.0
        multiplier = await _user_multiplier(db, owner, chat=True)
    except Exception as exc:  # noqa: BLE001
        _plan_alarm(f"agent {agent_id}", exc)
        return 1.0

    _remember(key, multiplier)
    return multiplier
