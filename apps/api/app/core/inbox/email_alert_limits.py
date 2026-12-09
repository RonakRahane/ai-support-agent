"""Anti-spam cooldowns and per-plan daily quotas for hand-off email alerts."""

from __future__ import annotations

import contextlib
import hashlib
import logging
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, Iterator

from app.config import get_settings
from app.core.billing.plans import FREE_PLAN_SLUG, INTERNAL_PLAN_SLUG
from app.core.cache.layer import CACHE_VERSION
from app.core.memory.short_term import _get_redis
from app.core.time import utc_now

logger = logging.getLogger(__name__)

_DEFAULT_FREE_DAILY_LIMIT = 10
_DAILY_KEY_TTL_SECONDS = 90_000  # 25 hours: outlives one UTC day cleanly.

HANDOFF_RATE_LIMITED_MESSAGE = (
    "You've opened several support requests recently. Please wait a little while before opening another."
)


@dataclass(frozen=True)
class AlertClientContext:
    agent_id: str
    raw_ip: str
    ip_hash: str


_client_ctx_var: ContextVar[AlertClientContext | None] = ContextVar(
    "escalation_alert_client_context", default=None
)


def hash_alert_client_ip(agent_id: str | None, ip: str | None) -> str | None:
    """Return a short per-agent hash of ``ip`` so raw visitor IPs are never queued or stored."""
    if not agent_id or not ip:
        return None
    cleaned = ip.strip()
    if not cleaned or cleaned.lower() == "unknown":
        return None
    return hashlib.sha256(f"{agent_id}:{cleaned}".encode("utf-8")).hexdigest()[:16]


@contextlib.contextmanager
def alert_client_scope(agent_id: str | None, ip: str | None) -> Iterator[None]:
    """Bind raw IP (in-process only) and per-agent IP hash for the current async context."""
    ip_hash = hash_alert_client_ip(agent_id, ip)
    ctx = (
        AlertClientContext(agent_id=str(agent_id), raw_ip=ip.strip(), ip_hash=ip_hash)
        if ip_hash and ip is not None
        else None
    )
    token = _client_ctx_var.set(ctx)
    try:
        yield
    finally:
        _client_ctx_var.reset(token)


def current_alert_client() -> AlertClientContext | None:
    return _client_ctx_var.get()


def current_alert_client_ip_hash() -> str | None:
    ctx = _client_ctx_var.get()
    return ctx.ip_hash if ctx is not None else None


def resolve_daily_limit(plan_slug: str | None, limits: dict[str, int]) -> int | None:
    """Return the daily email alert cap for ``plan_slug`` (``None`` means unlimited)."""
    if plan_slug is None:
        return None
    slug = plan_slug.strip().casefold()
    if slug == INTERNAL_PLAN_SLUG:
        return None
    if slug in limits:
        return limits[slug]
    return limits.get(FREE_PLAN_SLUG, _DEFAULT_FREE_DAILY_LIMIT)


def _ip_key(agent_id: str, client_ip_hash: str) -> str:
    return f"{CACHE_VERSION}:alert_ip:{agent_id}:{client_ip_hash}"


def _daily_key(user_id: str) -> str:
    return f"{CACHE_VERSION}:alert_daily:{user_id}:{utc_now().date().isoformat()}"


async def check_and_reserve_ip_alert(
    agent_id: str,
    client_ip_hash: str | None,
    *,
    ticket_id: str | None = None,
    redis: Any = None,
) -> bool:
    """Enforce the per-IP alert cooldown; idempotent per ``ticket_id`` across worker retries."""
    if not client_ip_hash:
        return True
    settings = get_settings()
    limit = int(settings.ESCALATION_ALERTS_IP_LIMIT)
    window = int(settings.ESCALATION_ALERTS_IP_WINDOW_SECONDS)
    if limit <= 0 or window <= 0:
        return True

    client = redis if redis is not None else _get_redis()
    key = _ip_key(agent_id, client_ip_hash)
    try:
        if ticket_id:
            seen_key = f"{CACHE_VERSION}:alert_ip_seen:{ticket_id}"
            first_try = await client.set(seen_key, "1", ex=window, nx=True)
            if not first_try:
                raw = await client.get(key)
                return (int(raw) if raw is not None else 0) <= limit
        count = int(await client.incr(key))
        if count == 1:
            await client.expire(key, window, nx=True)
        return count <= limit
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis unavailable for alert IP cooldown (%s); allowing.", exc)
        return True


async def is_within_daily_alert_cap(
    user_id: str,
    daily_limit: int | None,
    *,
    redis: Any = None,
) -> bool:
    """Check the account's daily cap without incrementing it."""
    if daily_limit is None:
        return True
    if daily_limit <= 0:
        return False

    client = redis if redis is not None else _get_redis()
    key = _daily_key(user_id)
    try:
        raw = await client.get(key)
        current = int(raw) if raw is not None else 0
        return current < daily_limit
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis unavailable for alert daily cap read (%s); allowing.", exc)
        return True


async def record_daily_alert_sent(
    user_id: str,
    *,
    redis: Any = None,
) -> None:
    """Increment the account's daily counter after a successful Resend response."""
    client = redis if redis is not None else _get_redis()
    key = _daily_key(user_id)
    try:
        count = int(await client.incr(key))
        if count == 1:
            await client.expire(key, _DAILY_KEY_TTL_SECONDS, nx=True)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not record daily alert send for %s: %s", user_id, exc)
