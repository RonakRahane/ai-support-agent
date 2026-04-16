"""Only an auth failure changes status; other failures just record last_error. Callers commit."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.resilience import CircuitBreakerError, get_breaker
from app.core.time import utc_now
from app.db.models import ShopifyConnection
from app.integrations.shopify.client import ShopifyGraphQLClient
from app.integrations.shopify.errors import ShopifyAuthError, ShopifyError, ShopifyTransientError
from app.integrations.shopify.crypto import TokenDecryptionError, decrypt_secret

logger = logging.getLogger(__name__)

HEALTH_STALE_MINUTES = 15

# A stamp further ahead than this came from a fast clock, not a check, and must not hold checks off.
CLOCK_SKEW_MINUTES = 5

MAX_CONNECTIONS_PER_SWEEP = 200

TOKEN_REJECTED = (
    "Shopify rejected our access token, so the agent cannot read this store. "
    "This normally means the app was removed or its permissions were changed "
    "in Shopify admin. Reconnect the store to restore service."
)
CREDENTIAL_UNREADABLE = (
    "The stored credential for this store could not be decrypted, so the agent "
    "cannot read it. Reconnect the store to replace it."
)
UNREACHABLE = "The last health check could not reach Shopify ({reason})."


@dataclass(frozen=True)
class HealthResult:
    connection_id: str
    shop_domain: str
    ok: bool
    status: str
    detail: str | None = None
    changed: bool = False


async def due_for_check(
    db: AsyncSession,
    *,
    older_than_minutes: int = HEALTH_STALE_MINUTES,
    limit: int = MAX_CONNECTIONS_PER_SWEEP,
) -> list[ShopifyConnection]:
    """Active connections only (errored ones keep failing into the shop's breaker); never-verified first."""
    now = utc_now()
    cutoff = now - timedelta(minutes=older_than_minutes)
    impossible = now + timedelta(minutes=CLOCK_SKEW_MINUTES)

    result = await db.execute(
        select(ShopifyConnection)
        .where(
            ShopifyConnection.status == "active",
            ShopifyConnection.access_token_encrypted != "",
            (ShopifyConnection.last_verified_at.is_(None))
            | (ShopifyConnection.last_verified_at < cutoff)
            | (ShopifyConnection.last_verified_at > impossible),
        )
        .order_by(ShopifyConnection.last_verified_at.asc().nullsfirst())
        .limit(limit)
    )
    return list(result.scalars().all())


async def check_connection(
    db: AsyncSession, connection: ShopifyConnection
) -> HealthResult:
    shop = connection.shop_domain

    try:
        token = decrypt_secret(connection.access_token_encrypted)
    except TokenDecryptionError:
        logger.error("Shopify connection %s has an unreadable credential.", connection.id)
        return await _fail(db, connection, CREDENTIAL_UNREADABLE)

    client = ShopifyGraphQLClient(shop_domain=shop, access_token=token)

    try:
        info = await client.get_shop_info()
    except ShopifyAuthError as exc:
        logger.warning("Shopify rejected the token for %s: %s", shop, exc)
        return await _fail(db, connection, TOKEN_REJECTED)
    except (ShopifyTransientError, CircuitBreakerError) as exc:
        return await _unreachable(db, connection, type(exc).__name__)
    except ShopifyError as exc:
        logger.warning("Shopify health check for %s failed: %s", shop, exc)
        return await _unreachable(db, connection, type(exc).__name__)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Unexpected failure checking Shopify connection %s.", connection.id)
        return await _unreachable(db, connection, type(exc).__name__)

    connection.last_verified_at = utc_now()
    connection.last_error = None
    if info.name:
        connection.shop_name = info.name
    await db.flush()

    return HealthResult(
        connection_id=str(connection.id),
        shop_domain=shop,
        ok=True,
        status="active",
        changed=True,
    )


async def _fail(
    db: AsyncSession, connection: ShopifyConnection, reason: str
) -> HealthResult:
    connection.status = "error"
    connection.last_error = reason[:500]
    await db.flush()

    return HealthResult(
        connection_id=str(connection.id),
        shop_domain=connection.shop_domain,
        ok=False,
        status="error",
        detail=reason,
        changed=True,
    )


async def _unreachable(
    db: AsyncSession, connection: ShopifyConnection, reason: str
) -> HealthResult:
    note = UNREACHABLE.format(reason=reason)
    connection.last_error = note[:500]
    await db.flush()

    return HealthResult(
        connection_id=str(connection.id),
        shop_domain=connection.shop_domain,
        ok=False,
        status=connection.status,
        detail=note,
        changed=True,
    )


async def mark_token_rejected(
    db: AsyncSession, connection: ShopifyConnection
) -> HealthResult:
    return await _fail(db, connection, TOKEN_REJECTED)


def reset_breaker(shop_domain: str) -> None:
    """Closes the shop's breaker after a reconnect: failures from the dead token have usually opened it."""
    get_breaker(f"shopify:{shop_domain}").reset()
