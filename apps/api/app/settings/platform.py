from __future__ import annotations

import logging

from pydantic import BaseModel

_RECOGNISED_DEV_ENVS = frozenset({"development", "dev", "local", "test", "ci"})
_logger = logging.getLogger(__name__)


def _parse_plan_int_limits(raw: str, name: str) -> dict[str, int]:
    parsed: dict[str, int] = {}
    for entry in raw.split(","):
        entry = entry.strip()
        if not entry:
            continue
        slug, _, value = entry.partition(":")
        try:
            limit = int(value)
        except ValueError:
            _logger.warning("%s entry %r is not 'slug:integer' — ignored.", name, entry)
            continue
        if limit < 0:
            _logger.warning("%s entry %r is negative — ignored.", name, entry)
            continue
        parsed[slug.strip().casefold()] = limit
    return parsed


class PlatformSettings(BaseModel):
    DATABASE_URL: str = "postgresql+asyncpg://support_agent:support_agent_dev@localhost:5432/support_agent"

    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_MAX_CONNECTIONS: int = 100
    REDIS_POOL_TIMEOUT_SECONDS: float = 2.0
    REDIS_SOCKET_TIMEOUT_SECONDS: float = 5.0

    APP_ENV: str = "development"

    # Explicit opt-in for the dev auth shortcuts, never inferred from APP_ENV, so an unset APP_ENV fails closed.
    DEV_AUTH_BYPASS: bool = False

    LOG_LEVEL: str = "INFO"

    # Monitoring, both off when empty: Sentry error tracking and the worker's uptime heartbeat URL.
    SENTRY_DSN: str = ""
    HEARTBEAT_URL: str = ""
    CORS_ORIGINS: str = "*"

    # Hand-off email alerts via Resend; off when RESEND_API_KEY or ALERT_FROM_EMAIL is empty.
    RESEND_API_KEY: str = ""
    ALERT_FROM_EMAIL: str = ""
    DASHBOARD_BASE_URL: str = ""
    ESCALATION_EMAIL_ALERTS_ENABLED: bool = True
    ESCALATION_ALERTS_IP_LIMIT: int = 2
    ESCALATION_ALERTS_IP_WINDOW_SECONDS: int = 3600
    ESCALATION_ALERTS_DAILY_LIMITS: str = "free:10,starter:25,growth:50,pro:100"

    @property
    def escalation_alert_daily_limits(self) -> dict[str, int]:
        return _parse_plan_int_limits(
            self.ESCALATION_ALERTS_DAILY_LIMITS, "ESCALATION_ALERTS_DAILY_LIMITS"
        )

    DB_STATEMENT_TIMEOUT_MS: int = 15_000

    DB_KEEPALIVE_SECONDS: int = 60

    DB_PRE_PING_IDLE_SECONDS: int = 30

    # Per-connection asyncpg statement cache; 0 behind a pooler without prepared statements (PgBouncer before 1.21).
    DB_STATEMENT_CACHE_SIZE: int = 100

    DB_POOL_SIZE: int = 25
    DB_MAX_OVERFLOW: int = 25
    DB_POOL_TIMEOUT_SECONDS: int = 30

    DB_RELEASE_DURING_MODEL_CALLS: bool = True

    # Verified emails only (ids cannot be verified), applied on Clerk sync. Empty means no platform admins.
    PLATFORM_ADMIN_EMAILS: str = ""

    METRICS_SCRAPE_TOKEN: str = ""

    @property
    def platform_admin_allowlist(self) -> frozenset[str]:
        from app.core.account.roles import platform_admin_emails

        return platform_admin_emails(self.PLATFORM_ADMIN_EMAILS)

    CLERK_ISSUER: str | None = None
    CLERK_WEBHOOK_SECRET: str | None = None
    CLERK_AUDIENCE: str = ""

    WIDGET_SESSION_TTL_SECONDS: int = 900

    ENCRYPTION_KEY: str = ""

    STORAGE_BACKEND: str = "local"

    STORAGE_LOCAL_ROOT: str = "var/storage"

    STORAGE_S3_BUCKET: str = ""
    STORAGE_S3_ENDPOINT_URL: str = ""
    STORAGE_S3_REGION: str = ""
    STORAGE_S3_ACCESS_KEY_ID: str = ""
    STORAGE_S3_SECRET_ACCESS_KEY: str = ""
    STORAGE_S3_PREFIX: str = ""

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.strip().lower() not in _RECOGNISED_DEV_ENVS

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]
