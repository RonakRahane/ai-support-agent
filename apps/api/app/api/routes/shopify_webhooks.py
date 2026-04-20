"""No Clerk sign-in; trust comes from the HMAC, the payload's shop and the event id, and each event is stored once before it is acted on."""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.time import utc_now
from app.db.base import get_db
from app.db.models import ShopifyWebhookEvent
from app.integrations.shopify.client import normalize_shop_domain
from app.integrations.shopify.oauth import verify_webhook_hmac
from app.integrations.shopify.service import ShopifyConnectionService
from app.workers import enqueue_shopify_knowledge_sync

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/shopify", tags=["shopify"])


@router.post("/webhooks")
async def shopify_webhook(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    raw_body = await request.body()
    headers = {k.lower(): v for k, v in request.headers.items()}

    if not verify_webhook_hmac(raw_body, headers.get("x-shopify-hmac-sha256", "")):
        logger.warning("Shopify webhook rejected: HMAC verification failed.")
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    topic = headers.get("x-shopify-topic", "")
    event_id = headers.get("x-shopify-webhook-id", "")

    if not event_id:
        raise HTTPException(status_code=400, detail="Missing webhook id")

    payload, shop_domain = _verified_payload_and_shop(
        topic, headers.get("x-shopify-shop-domain", ""), raw_body
    )

    existing = await db.execute(
        select(ShopifyWebhookEvent).where(ShopifyWebhookEvent.event_id == event_id)
    )
    if existing.scalar_one_or_none() is not None:
        logger.info("Shopify webhook %s already processed — acknowledging.", event_id)
        return {"status": "duplicate"}

    event = ShopifyWebhookEvent(
        event_id=event_id,
        topic=topic,
        shop_domain=shop_domain,
        payload=payload,
    )
    db.add(event)

    handled = await _dispatch_webhook(db, topic, shop_domain, payload)

    event.processed_at = utc_now()
    await db.flush()

    logger.info("Shopify webhook processed: topic=%s shop=%s", topic, shop_domain)
    return {"status": "ok", "topic": topic, "handled": handled}


# Payload fields naming the shop, most trusted first; domain is often a custom host, so it is only a fallback.
_PAYLOAD_SHOP_FIELDS: dict[str, tuple[str, ...]] = {
    "app/uninstalled": ("myshopify_domain", "domain"),
    "shop/update": ("myshopify_domain", "domain"),
    "shop/redact": ("shop_domain",),
    "customers/redact": ("shop_domain",),
    "customers/data_request": ("shop_domain",),
}


def _verified_payload_and_shop(
    topic: str, header_shop: str, raw_body: bytes
) -> tuple[dict, str]:
    """HMAC alone is not enough (the secret also signs OAuth queries): require JSON and a matching shop."""
    try:
        payload = json.loads(raw_body)
    except (ValueError, RecursionError):
        payload = None
    if not isinstance(payload, dict):
        logger.warning("Shopify webhook refused: topic=%s body is not a JSON object.", topic)
        raise HTTPException(status_code=400, detail="Webhook body must be a JSON object")

    try:
        shop = normalize_shop_domain(header_shop)
    except ValueError:
        logger.warning("Shopify webhook refused: topic=%s has no valid shop header.", topic)
        raise HTTPException(status_code=400, detail="Missing or invalid shop domain") from None

    fields = _PAYLOAD_SHOP_FIELDS.get(topic)
    if fields is None:
        return payload, shop

    named = next(
        (payload[f] for f in fields if isinstance(payload.get(f), str) and payload[f].strip()),
        None,
    )
    try:
        payload_shop = normalize_shop_domain(named) if named else None
    except ValueError:
        payload_shop = None

    if payload_shop != shop:
        logger.warning(
            "Shopify webhook refused: topic=%s header shop=%s, payload names %r.",
            topic, shop, named,
        )
        raise HTTPException(status_code=400, detail="Webhook shop does not match its payload")

    return payload, payload_shop


async def _dispatch_webhook(
    db: AsyncSession,
    topic: str,
    shop_domain: str,
    payload: dict,
) -> bool:
    service = ShopifyConnectionService(db)

    if topic == "app/uninstalled":
        await service.mark_uninstalled(shop_domain)
        return True

    if topic in ("shop/redact", "customers/redact", "customers/data_request"):
        # GDPR topics: customer data is never stored, so only shop/redact has work (mark_uninstalled purges policies).
        if topic == "shop/redact":
            await service.mark_uninstalled(shop_domain)
        logger.info("GDPR webhook '%s' acknowledged for %s.", topic, shop_domain)
        return True

    if topic in _KNOWLEDGE_REFRESH_TOPICS:
        return await _schedule_knowledge_refresh(db, topic, shop_domain)

    logger.info("Unhandled Shopify webhook topic '%s' — stored for audit.", topic)
    return False


_KNOWLEDGE_REFRESH_TOPICS = frozenset(
    {"shop/update", "products/create", "products/update", "products/delete"}
)


async def _schedule_knowledge_refresh(
    db: AsyncSession, topic: str, shop_domain: str
) -> bool:
    if not shop_domain:
        return False

    from app.db.models import ShopifyConnection

    result = await db.execute(
        select(ShopifyConnection.id).where(
            ShopifyConnection.shop_domain == normalize_shop_domain(shop_domain),
            ShopifyConnection.status == "active",
            ShopifyConnection.agent_id.isnot(None),
        )
    )
    connection_ids = list(result.scalars().all())

    for connection_id in connection_ids:
        await enqueue_shopify_knowledge_sync(connection_id=str(connection_id))

    logger.info(
        "Shopify webhook '%s' scheduled a knowledge sync for %d connection(s) on %s.",
        topic, len(connection_ids), shop_domain,
    )
    return bool(connection_ids)
