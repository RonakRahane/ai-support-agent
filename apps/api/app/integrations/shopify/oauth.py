"""The token waits in Redis under a one-time code that only the account that started the install can claim."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
from dataclasses import dataclass, field
from urllib.parse import urlencode

import httpx

from app.config import get_settings
from app.core.memory.short_term import _get_redis
from app.core.time import utc_now
from app.integrations.shopify.client import normalize_shop_domain
from app.integrations.shopify.crypto import TokenDecryptionError, decrypt_secret, encrypt_secret

logger = logging.getLogger(__name__)

STATE_TTL_SECONDS = 600


class ShopifyOAuthError(RuntimeError):
    """Raised when an OAuth step fails verification or the token exchange."""


def _state_key(state: str) -> str:
    return f"shopify:oauth:state:{state}"


async def build_install_url(user_id: str, shop_domain: str, agent_id: str | None = None) -> str:
    settings = get_settings()

    if not settings.SHOPIFY_API_KEY:
        raise ShopifyOAuthError("Shopify app credentials are not configured.")

    shop = normalize_shop_domain(shop_domain)

    state = secrets.token_urlsafe(32)
    await _get_redis().set(
        _state_key(state),
        json.dumps({"user_id": user_id, "agent_id": agent_id, "shop": shop}),
        ex=STATE_TTL_SECONDS,
    )

    params = {
        "client_id": settings.SHOPIFY_API_KEY,
        "scope": ",".join(settings.shopify_scope_list),
        "redirect_uri": settings.SHOPIFY_REDIRECT_URI,
        "state": state,
        # Empty grant_options[] asks for offline access: a long-lived shop token, which a background agent needs.
        "grant_options[]": "",
    }

    logger.info("Shopify install initiated for shop=%s user=%s agent=%s", shop, user_id, agent_id)
    return f"https://{shop}/admin/oauth/authorize?{urlencode(params)}"


async def consume_state(state: str, shop: str) -> tuple[str, str | None]:
    if not state:
        raise ShopifyOAuthError("Missing OAuth state parameter.")

    redis = _get_redis()
    raw = await redis.get(_state_key(state))
    if raw is None:
        raise ShopifyOAuthError("OAuth state is unknown or expired. Please restart the install.")

    await redis.delete(_state_key(state))

    try:
        payload = json.loads(raw)
    except (ValueError, TypeError) as exc:
        raise ShopifyOAuthError("OAuth state is corrupt. Please restart the install.") from exc

    if payload.get("shop") != shop:
        raise ShopifyOAuthError("OAuth state does not match the requesting store.")

    user_id = payload.get("user_id")
    if not user_id:
        raise ShopifyOAuthError("OAuth state is missing the requesting user.")

    return user_id, payload.get("agent_id")


def verify_callback_hmac(query_params: dict[str, str]) -> bool:
    settings = get_settings()
    if not settings.SHOPIFY_API_SECRET:
        return False

    provided = query_params.get("hmac", "")
    if not provided:
        return False

    message = "&".join(
        f"{key}={value}"
        for key, value in sorted(query_params.items())
        if key not in ("hmac", "signature")
    )

    expected = hmac.new(
        settings.SHOPIFY_API_SECRET.encode(),
        message.encode(),
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(expected, provided)


def verify_webhook_hmac(raw_body: bytes, header_hmac: str) -> bool:
    """Verifies a webhook: base64 HMAC-SHA256 over the exact raw body; re-serialized JSON fails."""
    import base64

    settings = get_settings()
    if not settings.SHOPIFY_API_SECRET or not header_hmac:
        return False

    digest = hmac.new(
        settings.SHOPIFY_API_SECRET.encode(),
        raw_body,
        hashlib.sha256,
    ).digest()
    expected = base64.b64encode(digest).decode()

    return hmac.compare_digest(expected, header_hmac)


async def exchange_code_for_token(shop: str, code: str) -> dict:
    settings = get_settings()
    shop = normalize_shop_domain(shop)

    if not (settings.SHOPIFY_API_KEY and settings.SHOPIFY_API_SECRET):
        raise ShopifyOAuthError("Shopify app credentials are not configured.")

    try:
        async with httpx.AsyncClient(timeout=settings.SHOPIFY_TIMEOUT_SECONDS) as client:
            response = await client.post(
                f"https://{shop}/admin/oauth/access_token",
                json={
                    "client_id": settings.SHOPIFY_API_KEY,
                    "client_secret": settings.SHOPIFY_API_SECRET,
                    "code": code,
                },
                headers={"Accept": "application/json"},
            )
    except httpx.HTTPError as exc:
        logger.error("Shopify token exchange transport error for %s: %s", shop, type(exc).__name__)
        raise ShopifyOAuthError("Could not reach Shopify to complete the install.") from exc

    if response.status_code != 200:
        logger.error(
            "Shopify token exchange failed for %s with status %s",
            shop, response.status_code,
        )
        raise ShopifyOAuthError("Shopify rejected the authorization code.")

    payload = response.json()
    access_token = payload.get("access_token")
    if not access_token:
        raise ShopifyOAuthError("Shopify did not return an access token.")

    return {
        "access_token": access_token,
        "scope": payload.get("scope", ""),
    }


PENDING_TTL_SECONDS = 600


@dataclass(frozen=True)
class PendingInstall:
    user_id: str
    agent_id: str | None
    shop: str
    access_token: str = field(repr=False)
    scopes: str = ""


def _pending_key(code: str) -> str:
    return f"shopify:oauth:pending:{hashlib.sha256(code.encode()).hexdigest()}"


async def park_install(
    *, user_id: str, agent_id: str | None, shop: str, access_token: str, scopes: str
) -> str:
    code = secrets.token_urlsafe(32)
    record = {
        "user_id": user_id,
        "agent_id": agent_id,
        "shop": shop,
        "access_token_encrypted": encrypt_secret(access_token),
        "scopes": scopes,
        "created_at": utc_now().isoformat(),
    }
    await _get_redis().set(_pending_key(code), json.dumps(record), ex=PENDING_TTL_SECONDS)
    return code


async def claim_install(code: str) -> PendingInstall | None:
    """Takes the parked install for a code; GETDEL keeps it single-use, a refused claim still burns it."""
    if not code:
        return None

    raw = await _get_redis().getdel(_pending_key(code))
    if raw is None:
        return None

    try:
        record = json.loads(raw)
        return PendingInstall(
            user_id=record["user_id"],
            agent_id=record.get("agent_id"),
            shop=record["shop"],
            access_token=decrypt_secret(record["access_token_encrypted"]),
            scopes=record.get("scopes") or "",
        )
    except (ValueError, TypeError, KeyError, TokenDecryptionError):
        logger.warning("Parked Shopify install could not be read; treating it as expired.")
        return None
