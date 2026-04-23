from __future__ import annotations

import logging

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

HEARTBEAT = "heartbeat"
HEARTBEAT_TIMEOUT_SECONDS = 10.0


async def heartbeat_job(ctx: dict) -> str:
    url = get_settings().HEARTBEAT_URL
    if not url:
        return "off"
    try:
        async with httpx.AsyncClient(timeout=HEARTBEAT_TIMEOUT_SECONDS) as client:
            response = await client.get(url)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        # The URL is a secret token, so only the error type is logged; a missed ping alerts on its own.
        logger.warning("Heartbeat ping failed: %s.", type(exc).__name__)
        return "failed"
    return "sent"
