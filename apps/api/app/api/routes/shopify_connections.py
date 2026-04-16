from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import User, verify_token
from app.config import get_settings
from app.core.cache.layer import commerce_key, forget
from app.core.security.rate_limit_http import limit_by_user
from app.db.base import after_commit, get_db
from app.integrations.shopify.service import ShopifyConnectionService
from app.workers import enqueue_shopify_knowledge_sync

router = APIRouter(prefix="/api/v1/shopify", tags=["shopify"])


@router.get("/connections")
async def list_connections(
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    service = ShopifyConnectionService(db)

    return {
        "configured": settings.shopify_configured,
        "commerce_tools_enabled": settings.AGENT_ENABLE_COMMERCE_TOOLS,
        "connections": await service.list_for_user(user.id),
    }


@router.delete("/connections/{connection_id}")
async def disconnect_store(
    connection_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    service = ShopifyConnectionService(db)
    removed = await service.disconnect(user.id, connection_id)

    if not removed:
        raise HTTPException(status_code=404, detail="Connection not found")

    after_commit(db, lambda: forget(commerce_key(user.id)))

    return {"status": "disconnected", "connection_id": connection_id}


@router.get("/status")
async def connection_status(
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    service = ShopifyConnectionService(db)
    active = await service.count_active(user.id)

    return {
        "configured": settings.shopify_configured,
        "commerce_tools_enabled": settings.AGENT_ENABLE_COMMERCE_TOOLS,
        "active_stores": active,
        "connected": active > 0,
    }


class AgentBindingRequest(BaseModel):
    agent_id: str | None = Field(
        None,
        description=(
            "The agent this store answers for. Null unbinds it, so any of the "
            "merchant's agents may use the connection."
        ),
    )


@router.put("/connections/{connection_id}/agent")
async def set_connection_agent(
    connection_id: str,
    body: AgentBindingRequest,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    service = ShopifyConnectionService(db)

    try:
        connection = await service.set_agent_binding(user.id, connection_id, body.agent_id)
    except ValueError:
        # 404, not 400: an agent that exists but is not yours must look like one that does not exist.
        raise HTTPException(status_code=404, detail="Agent not found")

    if connection is None:
        raise HTTPException(status_code=404, detail="Connection not found")

    await db.commit()
    await enqueue_shopify_knowledge_sync(connection_id=str(connection.id))

    return {
        "id": str(connection.id),
        "shop_domain": connection.shop_domain,
        "agent_id": connection.agent_id,
    }


@router.post(
    "/connections/{connection_id}/check",
    dependencies=[Depends(limit_by_user("dashboard"))],
)
async def check_connection_now(
    connection_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    from app.integrations.shopify.health import check_connection

    service = ShopifyConnectionService(db)
    connection = await service.get(user.id, connection_id)
    if connection is None:
        raise HTTPException(status_code=404, detail="Connection not found")

    if not connection.access_token_encrypted:
        return {
            "id": str(connection.id),
            "ok": False,
            "status": connection.status,
            "detail": "This store is disconnected. Reconnect it to restore service.",
            "last_verified_at": None,
        }

    result = await check_connection(db, connection)
    await db.commit()

    return {
        "id": result.connection_id,
        "ok": result.ok,
        "status": result.status,
        "detail": result.detail,
        "last_verified_at": (
            connection.last_verified_at.isoformat()
            if connection.last_verified_at
            else None
        ),
    }


@router.post(
    "/connections/{connection_id}/knowledge/refresh",
    dependencies=[Depends(limit_by_user("upload"))],
)
async def refresh_store_knowledge(
    connection_id: str,
    user: User = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
):
    from app.integrations.shopify.store_sources import knowledge_summary, store_sources

    service = ShopifyConnectionService(db)
    connection = await service.get(user.id, connection_id)
    if connection is None:
        raise HTTPException(status_code=404, detail="Connection not found")

    scheduled = await enqueue_shopify_knowledge_sync(connection_id=str(connection.id))

    sources = await store_sources(
        db, user_id=user.id, shop_domain=connection.shop_domain
    )
    return {
        "id": str(connection.id),
        "scheduled": scheduled is not None,
        "agent_id": connection.agent_id,
        "knowledge": knowledge_summary(sources),
    }
