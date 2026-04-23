from __future__ import annotations

import logging
import time

from sqlalchemy import select

from app.workers.jobs import (
    SWEEP_SHOPIFY_HEALTH,
    SWEEP_SHOPIFY_KNOWLEDGE,
    SYNC_SHOPIFY_KNOWLEDGE,
    enqueue_ingestion,
    enqueue_shopify_knowledge_sync,
)
from app.workers.runner import (
    _as_uuid,
    _guarded,
    _session_factory,
)

logger = logging.getLogger(__name__)


async def sweep_shopify_health_job(ctx: dict) -> int:
    from app.integrations.shopify.health import check_connection, due_for_check

    written = 0
    broken = 0

    async def work() -> int:
        nonlocal written, broken
        async with _session_factory()() as session:
            for connection in await due_for_check(session):
                result = await check_connection(session, connection)
                await session.commit()
                written += 1
                if not result.ok and result.status == "error":
                    broken += 1
                    logger.error(
                        "Shopify connection %s (%s) failed its health check: %s",
                        result.connection_id, result.shop_domain, result.detail,
                    )
        if broken:
            logger.error(
                "Shopify health sweep marked %d of %d connection(s) as needing "
                "reconnection.", broken, written,
            )
        return written

    return await _guarded(
        ctx,
        name=SWEEP_SHOPIFY_HEALTH,
        kind="shopify-health",
        ref=f"sweep:{int(time.time() // 60)}",
        work=work,
        detail={"scope": "all-active-connections"},
    )


async def sync_shopify_knowledge_job(ctx: dict, *, connection_id: str) -> dict:
    from app.db.models import ShopifyConnection as _Connection
    from app.integrations.shopify.store_sync import sync_store_knowledge

    async def work() -> dict:
        async with _session_factory()() as session:
            connection = await session.get(_Connection, _as_uuid(connection_id))
            if connection is None:
                logger.info("Shopify connection %s no longer exists; sync skipped.",
                            connection_id)
                return {"connection_id": connection_id, "skipped": "deleted"}

            report = await sync_store_knowledge(session, connection)
            await session.commit()

            for job in report.jobs:
                await enqueue_ingestion(job)

            if report.blocked:
                logger.info("Store knowledge sync for %s did nothing: %s",
                            report.shop_domain, report.blocked)
            else:
                logger.info(
                    "Store knowledge sync for %s: %d created, %d refreshed, "
                    "%d removed, %d already running.",
                    report.shop_domain, len(report.created), len(report.refreshed),
                    len(report.removed), len(report.already_running),
                )
            return {"connection_id": connection_id, **report.as_dict()}

    return await _guarded(
        ctx,
        name=SYNC_SHOPIFY_KNOWLEDGE,
        kind="shopify-knowledge",
        ref=str(connection_id),
        work=work,
        detail={"connection_id": str(connection_id)},
    )


async def sweep_shopify_knowledge_job(ctx: dict) -> int:
    """Shopify has no policy-update webhook, so this daily pass bounds policy staleness; shop/update is only a hint."""
    from app.db.models import ShopifyConnection as _Connection

    async def work() -> int:
        scheduled = 0
        async with _session_factory()() as session:
            rows = (
                await session.execute(
                    select(_Connection.id).where(
                        _Connection.status == "active",
                        _Connection.agent_id.isnot(None),
                    )
                )
            ).scalars().all()

            for connection_id in rows:
                if await enqueue_shopify_knowledge_sync(connection_id=str(connection_id)):
                    scheduled += 1

        if scheduled:
            logger.info("Scheduled a store-knowledge sync for %d store(s).", scheduled)
        return scheduled

    return await _guarded(
        ctx,
        name=SWEEP_SHOPIFY_KNOWLEDGE,
        kind="shopify-knowledge",
        ref=f"sweep:{int(time.time() // 3600)}",
        work=work,
        detail={"scope": "all-bound-connections"},
    )
