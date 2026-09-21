"""The callback has no Clerk sign-in; trust comes from the HMAC and the state nonce."""

from __future__ import annotations

import logging
from urllib.parse import quote, urlencode, urlsplit, urlunsplit

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, verify_token
from app.api.dependencies.ownership import owned_agent_id
from app.config import get_settings
from app.core.billing.plans import is_within_limit
from app.core.billing.usage import UsageService
from app.core.cache.layer import commerce_key, forget
from app.core.time import utc_now
from app.db.base import after_commit, get_db
from app.db.models import Agent
from app.integrations.shopify.client import normalize_shop_domain
from app.integrations.shopify.oauth import (
    ShopifyOAuthError,
    build_install_url,
    claim_install,
    consume_state,
    exchange_code_for_token,
    park_install,
    verify_callback_hmac,
)
from app.integrations.shopify.service import ShopifyConnectionService
from app.workers import enqueue_shopify_knowledge_sync

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/shopify", tags=["shopify"])


class InstallRequest(BaseModel):
    shop_domain: str = Field(
        ...,
        min_length=3,
        max_length=255,
        description="Store domain, e.g. 'acme.myshopify.com' or 'acme'.",
    )
    agent_id: str | None = Field(
        None,
        description="Optional Agent ID to bind this store to.",
    )


class InstallResponse(BaseModel):
    install_url: str


@router.post("/install", response_model=InstallResponse)
async def start_install(
    body: InstallRequest,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()

    # Ownership first: this agent id seeds the state nonce the callback trusts, so an unchecked id writes elsewhere.
    await owned_agent_id(db, body.agent_id, user.id)

    await _refuse_implicit_rebind(db, user.id, body)

    if not settings.shopify_configured:
        logger.warning(
            "Shopify install refused: SHOPIFY_API_KEY, SHOPIFY_API_SECRET and "
            "ENCRYPTION_KEY must all be set."
        )
        raise HTTPException(
            status_code=503,
            detail="Connecting a Shopify store is not available right now.",
        )

    await _enforce_store_limit(db, user.id, body.shop_domain)

    try:
        install_url = await build_install_url(user.id, body.shop_domain, agent_id=body.agent_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ShopifyOAuthError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return InstallResponse(install_url=install_url)


async def _refuse_implicit_rebind(
    db: AsyncSession, user_id: str, body: InstallRequest
) -> None:
    if not body.agent_id:
        return

    try:
        shop = normalize_shop_domain(body.shop_domain)
    except ValueError:
        return

    existing = await ShopifyConnectionService(db).get_by_shop(user_id, shop)
    if existing is None or not existing.agent_id:
        return
    if existing.agent_id == body.agent_id:
        return

    bound = await db.execute(select(Agent.name).where(Agent.id == existing.agent_id))
    name = bound.scalar_one_or_none() or existing.agent_id

    raise HTTPException(
        status_code=409,
        detail=(
            f"{shop} is already connected and answers for '{name}'. Reconnecting "
            f"keeps that assignment. To move the store to a different agent, "
            f"change its agent on the store's row first, then reconnect."
        ),
    )


async def _enforce_store_limit(db: AsyncSession, user_id: str, shop_domain: str) -> None:
    settings = get_settings()
    if not settings.BILLING_ENABLED:
        return

    service = ShopifyConnectionService(db)
    existing = await service.list_for_user(user_id)

    try:
        normalized = normalize_shop_domain(shop_domain)
    except ValueError:
        return

    if any(c["shop_domain"] == normalized for c in existing):
        return

    plan = await UsageService(db).get_plan(user_id)
    active = await service.count_active(user_id)

    if not is_within_limit(active, plan.max_stores):
        raise HTTPException(
            status_code=402,
            detail=(
                f"Your {plan.name} plan allows {plan.max_stores} connected "
                f"store(s). Disconnect a store or upgrade to add another."
            ),
        )


@router.get("/callback")
async def oauth_callback(request: Request):
    """Parks the token instead of storing it: this browser does not prove who is finishing the install."""
    params = dict(request.query_params)

    if not verify_callback_hmac(params):
        logger.warning("Shopify callback rejected: HMAC verification failed.")
        return _redirect_with_error("invalid_signature")

    shop = params.get("shop", "")
    code = params.get("code", "")
    state = params.get("state", "")

    if not (shop and code):
        return _redirect_with_error("missing_parameters")

    agent_id: str | None = None
    try:
        shop = normalize_shop_domain(shop)
        user_id, agent_id = await consume_state(state, shop)
        token_data = await exchange_code_for_token(shop, code)
    except (ShopifyOAuthError, ValueError) as exc:
        logger.warning("Shopify callback failed: %s", exc)
        return _redirect_with_error("authorization_failed", agent_id)

    completion = await park_install(
        user_id=user_id,
        agent_id=agent_id,
        shop=shop,
        access_token=token_data["access_token"],
        scopes=token_data.get("scope", ""),
    )

    logger.info("Shopify install parked for user=%s shop=%s agent=%s", user_id, shop, agent_id)
    return RedirectResponse(
        url=_return_url(agent_id, shopify_complete=completion), status_code=302
    )


def _redirect_with_error(code: str, agent_id: str | None = None) -> RedirectResponse:
    return RedirectResponse(url=_return_url(agent_id, shopify_error=code), status_code=302)


_LEGACY_RETURN_PAGES = ("/integrations", "/shopify")


def _return_url(agent_id: str | None, **query: str) -> str:
    base = get_settings().SHOPIFY_APP_URL
    if agent_id:
        parts = urlsplit(base)
        prefix = parts.path.rstrip("/")
        for page in _LEGACY_RETURN_PAGES:
            if prefix.endswith(page):
                prefix = prefix[: -len(page)]
                break
        path = f"{prefix}/agents/{quote(agent_id, safe='')}/integrations/shopify"
        base = urlunsplit((parts.scheme, parts.netloc, path, "", ""))
    separator = "&" if urlsplit(base).query else "?"
    return f"{base}{separator}{urlencode(query)}" if query else base


class CompleteInstallRequest(BaseModel):
    code: str = Field(
        ...,
        min_length=1,
        max_length=256,
        description="The `shopify_complete` value the callback put on the dashboard URL.",
    )


@router.post("/install/complete")
async def complete_install(
    body: CompleteInstallRequest,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    pending = await claim_install(body.code)
    if pending is None:
        raise HTTPException(
            status_code=404, detail="This install link expired. Connect the store again."
        )

    if pending.user_id != user.id:
        logger.warning(
            "Shopify install claim refused: started by user=%s, claimed by user=%s, shop=%s",
            pending.user_id, user.id, pending.shop,
        )
        raise HTTPException(
            status_code=404, detail="This install link expired. Connect the store again."
        )

    service = ShopifyConnectionService(db)

    connection = await service.upsert(
        user_id=user.id,
        shop_domain=pending.shop,
        access_token=pending.access_token,
        scopes=pending.scopes,
        agent_id=pending.agent_id,
    )

    try:
        client = await service.get_active_client(user.id, agent_id=pending.agent_id)
        info = await client.get_shop_info()
        connection.shop_name = info.name or pending.shop
        connection.last_verified_at = utc_now()
        await db.flush()
    except Exception as exc:
        logger.warning("Could not verify new Shopify connection for %s: %s", pending.shop, exc)

    # Drop the cache after commit: dropping it earlier lets a turn re-cache 'no store'.
    # The enqueue races the commit; if the job loses, the daily sweep covers the store.
    after_commit(db, lambda: forget(commerce_key(user.id)))

    await enqueue_shopify_knowledge_sync(connection_id=str(connection.id))

    logger.info("Shopify install completed for user=%s shop=%s agent=%s",
                user.id, pending.shop, connection.agent_id)
    return {
        "status": "connected",
        "id": str(connection.id),
        "shop_domain": connection.shop_domain,
        "agent_id": connection.agent_id,
    }
