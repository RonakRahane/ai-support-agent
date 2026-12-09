from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass
from typing import Sequence

from app.config import get_settings
from app.core.memory.short_term import _get_redis
from app.core.resilience.circuit_breaker import get_breaker

logger = logging.getLogger(__name__)

RATE_LIMIT_VERSION = "v1"

BUCKET_TTL_SECONDS = 300

MINUTES_PER_DAY = 24 * 60

ALARM_INTERVAL_SECONDS = 60

# Only tenant dimensions scale with the plan: an IP is shared behind NAT and a session is an anonymous visitor.
PLAN_SCALED_DIMENSIONS = frozenset({"user", "agent"})

_stats = {"allowed": 0, "limited": 0, "degraded": 0}
_last_fail_open: float | None = None
_last_alarm: float | None = None


_TOKEN_BUCKET = """
local capacity = tonumber(ARGV[1])
local refill_per_second = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])
local ttl = tonumber(ARGV[4])

local clock = redis.call('TIME')
local now = tonumber(clock[1]) + (tonumber(clock[2]) / 1000000)

local state = redis.call('HMGET', KEYS[1], 'tokens', 'ts')
local tokens = tonumber(state[1])
local last = tonumber(state[2])

if tokens == nil or last == nil then
  tokens = capacity
  last = now
end

local elapsed = now - last
if elapsed > 0 then
  tokens = math.min(capacity, tokens + (elapsed * refill_per_second))
end

local allowed = 0
local retry_after = 0
if tokens >= cost then
  allowed = 1
  tokens = tokens - cost
else
  retry_after = math.ceil((cost - tokens) / refill_per_second)
end

redis.call('HSET', KEYS[1], 'tokens', tokens, 'ts', now)
redis.call('EXPIRE', KEYS[1], ttl)

return {allowed, tostring(tokens), retry_after}
"""


@dataclass(frozen=True)
class Bucket:
    dimension: str
    identity: str
    limit: tuple[int, float]


@dataclass(frozen=True)
class Decision:
    allowed: bool
    dimension: str | None = None
    retry_after_seconds: int = 0
    degraded: bool = False


@dataclass(frozen=True)
class Ceiling:
    dimension: str
    burst: int
    per_minute: float


def ceilings(endpoint_class: str) -> tuple[Ceiling, ...]:
    """Narrowest first by design: an attacker must be refused by their own bucket before the agent's."""
    s = get_settings()
    table: dict[str, tuple[Ceiling, ...]] = {
        "chat": (
            Ceiling("session", s.RATE_LIMIT_CHAT_SESSION_BURST, s.RATE_LIMIT_CHAT_SESSION_PER_MINUTE),
            Ceiling("ip", s.RATE_LIMIT_CHAT_IP_BURST, s.RATE_LIMIT_CHAT_IP_PER_MINUTE),
            # One address at one agent over a rolling day; keyed "<agent>:<ip>" so each shop's allowance is its own.
            Ceiling("ip_day", s.RATE_LIMIT_CHAT_IP_PER_DAY, s.RATE_LIMIT_CHAT_IP_PER_DAY / MINUTES_PER_DAY),
            Ceiling("agent", s.RATE_LIMIT_CHAT_AGENT_BURST, s.RATE_LIMIT_CHAT_AGENT_PER_MINUTE),
        ),
        "session": (
            Ceiling("ip", s.RATE_LIMIT_SESSION_IP_BURST, s.RATE_LIMIT_SESSION_IP_PER_MINUTE),
            Ceiling("agent", s.RATE_LIMIT_SESSION_AGENT_BURST, s.RATE_LIMIT_SESSION_AGENT_PER_MINUTE),
        ),
        "stream": (
            Ceiling("session", s.RATE_LIMIT_STREAM_SESSION_BURST, s.RATE_LIMIT_STREAM_SESSION_PER_MINUTE),
            Ceiling("ip", s.RATE_LIMIT_STREAM_IP_BURST, s.RATE_LIMIT_STREAM_IP_PER_MINUTE),
        ),
        "handoff": (
            Ceiling("ip_hour", s.RATE_LIMIT_HANDOFF_IP_PER_HOUR, s.RATE_LIMIT_HANDOFF_IP_PER_HOUR / 60.0),
            Ceiling("ip_day", s.RATE_LIMIT_HANDOFF_IP_PER_DAY, s.RATE_LIMIT_HANDOFF_IP_PER_DAY / MINUTES_PER_DAY),
        ),
        "dashboard": (
            Ceiling("user", s.RATE_LIMIT_DASHBOARD_USER_BURST, s.RATE_LIMIT_DASHBOARD_USER_PER_MINUTE),
        ),
        "upload": (
            Ceiling("user", s.RATE_LIMIT_UPLOAD_USER_BURST, s.RATE_LIMIT_UPLOAD_USER_PER_MINUTE),
        ),
        "config": (
            Ceiling("ip", s.RATE_LIMIT_CONFIG_IP_BURST, s.RATE_LIMIT_CONFIG_IP_PER_MINUTE),
        ),
        "admin": (
            Ceiling("user", s.RATE_LIMIT_ADMIN_USER_BURST, s.RATE_LIMIT_ADMIN_USER_PER_MINUTE),
        ),
    }
    if endpoint_class not in table:
        raise KeyError(
            f"Unknown rate limit endpoint class {endpoint_class!r}. "
            f"Known classes: {sorted(table)}."
        )
    return table[endpoint_class]


ENDPOINT_CLASSES: tuple[str, ...] = (
    "chat", "session", "stream", "handoff", "dashboard", "upload", "config", "admin",
)


def scaled(ceiling: Ceiling, multiplier: float) -> tuple[int, float]:
    if multiplier == 1.0 or ceiling.dimension not in PLAN_SCALED_DIMENSIONS:
        return (ceiling.burst, ceiling.per_minute)
    return (max(1, int(-(-ceiling.burst * multiplier // 1))), ceiling.per_minute * multiplier)


def bucket_ttl(limit: tuple[int, float]) -> int:
    """A key may lapse only once its bucket would have refilled anyway, or a slow bucket resets to full early."""
    burst, per_minute = limit
    refill_seconds = burst * 60 / per_minute if per_minute > 0 else 0
    return max(BUCKET_TTL_SECONDS, math.ceil(refill_seconds))


def bucket_key(endpoint_class: str, bucket: Bucket) -> str:
    return f"{RATE_LIMIT_VERSION}:rl:{endpoint_class}:{bucket.dimension}:{bucket.identity}"


def stats() -> dict[str, int]:
    return dict(_stats)


def seconds_since_fail_open() -> float | None:
    """How long ago this process last let a request through unmetered; None if it never has."""
    return round(time.monotonic() - _last_fail_open, 1) if _last_fail_open is not None else None


def _alarm(exc: Exception) -> None:
    global _last_alarm
    now = time.monotonic()
    if _last_alarm is None or now - _last_alarm >= ALARM_INTERVAL_SECONDS:
        _last_alarm = now
        logger.error(
            "Rate limiter cannot reach Redis; requests are UNMETERED until it returns: %s",
            exc,
        )


_LOCAL_STATE: dict[str, tuple[float, float]] = {}
_LOCAL_MAX_KEYS = 50_000


def _consume_local(key: str, limit: tuple[int, float], cost: int, now: float | None = None) -> tuple[bool, int]:
    burst, per_minute = limit
    refill_per_second = per_minute / 60.0
    now = time.monotonic() if now is None else now

    tokens, last = _LOCAL_STATE.get(key, (float(burst), now))
    elapsed = now - last
    if elapsed > 0:
        tokens = min(float(burst), tokens + elapsed * refill_per_second)

    if tokens >= cost:
        tokens -= cost
        allowed, retry_after = True, 0
    else:
        allowed = False
        retry_after = math.ceil((cost - tokens) / refill_per_second) if refill_per_second > 0 else 1

    _LOCAL_STATE[key] = (tokens, now)

    if len(_LOCAL_STATE) > _LOCAL_MAX_KEYS:
        for stale in sorted(_LOCAL_STATE, key=lambda k: _LOCAL_STATE[k][1])[: _LOCAL_MAX_KEYS // 2]:
            _LOCAL_STATE.pop(stale, None)

    return allowed, retry_after


async def _consume(key: str, limit: tuple[int, float], cost: int) -> tuple[bool, int]:
    burst, per_minute = limit
    raw = await get_breaker("rate_limit_redis").call(
        lambda: _get_redis().eval(
            _TOKEN_BUCKET,
            1,
            key,
            burst,
            per_minute / 60.0,
            cost,
            bucket_ttl(limit),
        )
    )
    allowed, _tokens, retry_after = raw
    return bool(int(allowed)), int(retry_after)


async def check(
    endpoint_class: str,
    buckets: Sequence[Bucket],
    cost: int = 1,
) -> Decision:
    """When Redis is down, falls back to a per-process ceiling (RATE_LIMIT_LOCAL_FALLBACK) so paid
    endpoints are capped, not unmetered; origin and signature checks still hold either way."""
    global _last_fail_open
    settings = get_settings()
    if not settings.RATE_LIMIT_ENABLED:
        return Decision(allowed=True)

    degraded = False
    for bucket in buckets:
        key = bucket_key(endpoint_class, bucket)
        try:
            allowed, retry_after = await _consume(key, bucket.limit, cost)
        except Exception as exc:  # noqa: BLE001
            _stats["degraded"] += 1
            _last_fail_open = time.monotonic()
            _alarm(exc)
            degraded = True
            if not settings.RATE_LIMIT_LOCAL_FALLBACK:
                continue
            allowed, retry_after = _consume_local(key, bucket.limit, cost)

        if not allowed:
            _stats["limited"] += 1
            logger.info(
                "Rate limited on %s/%s (%s)%s.",
                endpoint_class, bucket.dimension, bucket.identity,
                " via the local fallback" if degraded else "",
            )
            return Decision(
                allowed=False,
                dimension=bucket.dimension,
                retry_after_seconds=max(1, retry_after),
                degraded=degraded,
            )

    _stats["allowed"] += 1
    return Decision(allowed=True, degraded=degraded)


async def enforce(
    endpoint_class: str,
    *,
    identities: dict[str, str],
    multiplier: float = 1.0,
    cost: int = 1,
) -> Decision:
    configured = ceilings(endpoint_class)
    unknown = set(identities) - {ceiling.dimension for ceiling in configured}
    if unknown:
        raise KeyError(
            f"Endpoint class {endpoint_class!r} has no ceiling for {sorted(unknown)}. "
            f"Configured: {[c.dimension for c in configured]}."
        )

    buckets = [
        Bucket(ceiling.dimension, identities[ceiling.dimension], scaled(ceiling, multiplier))
        for ceiling in configured
        if ceiling.dimension in identities
    ]
    return await check(endpoint_class, buckets, cost=cost)


def describe_limits() -> dict:
    """Config and process totals only, never per-tenant counters, which would reveal merchant volumes."""
    settings = get_settings()
    return {
        "enabled": settings.RATE_LIMIT_ENABLED,
        "trusted_proxy_hops": settings.RATE_LIMIT_TRUSTED_PROXY_HOPS,
        "plan_multipliers": settings.rate_limit_plan_multipliers,
        "plan_multipliers_apply_to": sorted(PLAN_SCALED_DIMENSIONS),
        "plan_cache_seconds": settings.RATE_LIMIT_PLAN_CACHE_SECONDS,
        "endpoint_classes": {
            name: [
                {
                    "dimension": ceiling.dimension,
                    "burst": ceiling.burst,
                    "per_minute": round(ceiling.per_minute, 3),
                    "plan_scaled": ceiling.dimension in PLAN_SCALED_DIMENSIONS,
                }
                for ceiling in ceilings(name)
            ]
            for name in ENDPOINT_CLASSES
        },
        "process_totals": stats(),
        "failed_open_seconds_ago": seconds_since_fail_open(),
    }


def client_ip(request) -> str:
    """X-Forwarded-For is client-controlled: read only behind known proxies, counting from the right."""
    hops_trusted = get_settings().RATE_LIMIT_TRUSTED_PROXY_HOPS

    if hops_trusted > 0:
        forwarded = request.headers.get("x-forwarded-for", "")
        hops = [hop.strip() for hop in forwarded.split(",") if hop.strip()]
        if len(hops) >= hops_trusted:
            return hops[-hops_trusted]

    client = getattr(request, "client", None)
    return getattr(client, "host", None) or "unknown"
