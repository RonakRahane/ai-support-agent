from __future__ import annotations

import logging

from pydantic import BaseModel

logger = logging.getLogger(__name__)


def _parse_plan_multipliers(raw: str, name: str) -> dict[str, float]:
    parsed: dict[str, float] = {}
    for entry in raw.split(","):
        entry = entry.strip()
        if not entry:
            continue
        slug, _, value = entry.partition(":")
        try:
            multiplier = float(value)
        except ValueError:
            logger.warning("%s entry %r is not 'slug:number' — ignored.", name, entry)
            continue
        if multiplier <= 0:
            logger.warning("%s entry %r is not positive — ignored.", name, entry)
            continue
        parsed[slug.strip().casefold()] = multiplier
    return parsed


class LimitSettings(BaseModel):
    CIRCUIT_BREAKER_FAILURE_THRESHOLD: int = 5
    CIRCUIT_BREAKER_RESET_SECONDS: int = 30

    RATE_LIMIT_ENABLED: bool = True

    RATE_LIMIT_LOCAL_FALLBACK: bool = True

    RATE_LIMIT_CHAT_SESSION_BURST: int = 8
    RATE_LIMIT_CHAT_SESSION_PER_MINUTE: float = 4.0
    RATE_LIMIT_CHAT_IP_BURST: int = 20
    RATE_LIMIT_CHAT_IP_PER_MINUTE: float = 10.0
    RATE_LIMIT_CHAT_AGENT_BURST: int = 120
    RATE_LIMIT_CHAT_AGENT_PER_MINUTE: float = 60.0
    # Messages one address may send one agent per rolling day, so refilling per-minute limits cannot drain credits.
    RATE_LIMIT_CHAT_IP_PER_DAY: int = 300

    RATE_LIMIT_SESSION_IP_BURST: int = 10
    RATE_LIMIT_SESSION_IP_PER_MINUTE: float = 5.0
    RATE_LIMIT_SESSION_AGENT_BURST: int = 3000
    RATE_LIMIT_SESSION_AGENT_PER_MINUTE: float = 3000.0

    RATE_LIMIT_STREAM_SESSION_BURST: int = 20
    RATE_LIMIT_STREAM_SESSION_PER_MINUTE: float = 20.0
    RATE_LIMIT_STREAM_IP_BURST: int = 60
    RATE_LIMIT_STREAM_IP_PER_MINUTE: float = 60.0

    # Handoff ticket creation per IP at one agent: prevents multi-tab "Talk to a person" spam.
    RATE_LIMIT_HANDOFF_IP_PER_HOUR: int = 2
    RATE_LIMIT_HANDOFF_IP_PER_DAY: int = 5

    LIVE_MAX_CHANNELS_PER_WORKER: int = 1000
    LIVE_MAX_CHANNELS_PER_AGENT: int = 250

    LOAD_SHED_LOOP_LAG_SECONDS: float = 0.02
    LOAD_SHED_POOL_SATURATION: float = 0.8

    RATE_LIMIT_DASHBOARD_USER_BURST: int = 20
    RATE_LIMIT_DASHBOARD_USER_PER_MINUTE: float = 30.0

    RATE_LIMIT_UPLOAD_USER_BURST: int = 30
    RATE_LIMIT_UPLOAD_USER_PER_MINUTE: float = 15.0

    RATE_LIMIT_CONFIG_IP_BURST: int = 60
    RATE_LIMIT_CONFIG_IP_PER_MINUTE: float = 30.0

    RATE_LIMIT_ADMIN_USER_BURST: int = 40
    RATE_LIMIT_ADMIN_USER_PER_MINUTE: float = 60.0

    # X-Forwarded-For hops to trust: 0 uses the socket peer, 1 suits a single load balancer.
    # Trusting too many lets a client forge its address and skip the IP limit.
    RATE_LIMIT_TRUSTED_PROXY_HOPS: int = 0

    RATE_LIMIT_PLAN_CACHE_SECONDS: int = 300

    # Scales only user and agent limits. List every plan slug: an unknown slug falls back to 1.0, the free level.
    RATE_LIMIT_PLAN_MULTIPLIERS: str = "free:1.0,starter:3.0,growth:6.0,pro:10.0,internal:1000.0"

    RATE_LIMIT_CHAT_PLAN_MULTIPLIERS: str = "free:1.0,starter:3.0,growth:6.0,pro:50.0,internal:1000.0"

    @property
    def rate_limit_plan_multipliers(self) -> dict[str, float]:
        return _parse_plan_multipliers(self.RATE_LIMIT_PLAN_MULTIPLIERS, "RATE_LIMIT_PLAN_MULTIPLIERS")

    @property
    def rate_limit_chat_plan_multipliers(self) -> dict[str, float]:
        return _parse_plan_multipliers(
            self.RATE_LIMIT_CHAT_PLAN_MULTIPLIERS, "RATE_LIMIT_CHAT_PLAN_MULTIPLIERS"
        )
