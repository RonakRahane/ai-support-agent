from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache.layer import cached_json, forget, timezone_key
from app.core.time import zone_or_utc
from app.db.models import User

logger = logging.getLogger(__name__)

# Settings changes clear the cache; the TTL only bounds a missed invalidation.
TIMEZONE_TTL_SECONDS = 3600


async def account_timezone(db: AsyncSession | None, user_id: str | None) -> str:
    """The account's IANA zone name, or UTC; anything but a real AsyncSession reads as UTC."""
    if not user_id or not isinstance(db, AsyncSession):
        return "UTC"

    async def read() -> str:
        return (await db.execute(select(User.display_timezone).where(User.id == user_id))).scalar() or "UTC"

    try:
        name = await cached_json(timezone_key(user_id), ttl=TIMEZONE_TTL_SECONDS, compute=read)
    except Exception:
        logger.exception("Could not read the timezone of account %s; dating the prompt in UTC.", user_id)
        return "UTC"
    return zone_or_utc(name if isinstance(name, str) else None).key


async def forget_account_timezone(user_id: str) -> None:
    await forget(timezone_key(user_id))
