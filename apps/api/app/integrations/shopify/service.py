"""The only code that reads or writes stored access tokens; tools get a client and never see the token."""

from __future__ import annotations

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ShopifyConnection, User, Agent
from app.integrations.shopify.client import ShopifyGraphQLClient, normalize_shop_domain
from app.integrations.shopify.crypto import (
    TokenDecryptionError,
    decrypt_secret,
    encrypt_secret,
)
from app.core.time import utc_now
from app.integrations.shopify.connection_views import ConnectionViews

logger = logging.getLogger(__name__)


class ShopifyNotConnectedError(RuntimeError):
    """Raised when a tenant has no usable Shopify connection."""


class ShopifyConnectionService(ConnectionViews):
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def upsert(
        self,
        user_id: str,
        shop_domain: str,
        access_token: str,
        scopes: str = "",
        shop_name: str | None = None,
        agent_id: str | None = None,
    ) -> ShopifyConnection:
        shop = normalize_shop_domain(shop_domain)
        encrypted = encrypt_secret(access_token)

        user_res = await self._db.execute(select(User).where(User.id == user_id))
        if not user_res.scalar_one_or_none():
            self._db.add(User(id=user_id, email=f"{user_id}@user.internal"))
            await self._db.flush()

        valid_agent_id = None
        if agent_id:
            agent_res = await self._db.execute(
                select(Agent.id).where(Agent.id == agent_id)
            )
            if agent_res.scalar_one_or_none():
                valid_agent_id = agent_id

        connection = await self._get_row(user_id, shop)

        if connection is None:
            connection = ShopifyConnection(
                user_id=user_id,
                agent_id=valid_agent_id,
                shop_domain=shop,
                access_token_encrypted=encrypted,
                scopes=scopes,
                shop_name=shop_name,
                status="active",
                last_verified_at=utc_now(),
            )
            self._db.add(connection)
        else:
            connection.access_token_encrypted = encrypted
            connection.scopes = scopes
            connection.status = "active"
            connection.last_error = None
            connection.last_verified_at = utc_now()
            # A reconnect keeps an existing agent binding; changing one goes through set_agent_binding.
            if valid_agent_id and not connection.agent_id:
                connection.agent_id = valid_agent_id
            if shop_name:
                connection.shop_name = shop_name

        await self._db.flush()

        from app.integrations.shopify.health import reset_breaker

        reset_breaker(shop)

        logger.info(
            "Shopify connection stored for user=%s shop=%s agent=%s",
            user_id, shop, connection.agent_id,
        )
        return connection

    async def set_agent_binding(
        self, user_id: str, connection_id: str, agent_id: str | None
    ) -> ShopifyConnection | None:
        """Binds a store to an agent or unbinds it; the only rebind path, and it checks agent ownership."""
        if _as_uuid(connection_id) is None:
            return None

        result = await self._db.execute(
            select(ShopifyConnection).where(
                ShopifyConnection.id == connection_id,
                ShopifyConnection.user_id == user_id,
            )
        )
        connection = result.scalar_one_or_none()
        if connection is None:
            return None

        if agent_id:
            owns = await self._db.execute(
                select(Agent.id).where(Agent.id == agent_id, Agent.user_id == user_id)
            )
            if owns.scalar_one_or_none() is None:
                raise ValueError("Agent not found")

        previous = connection.agent_id
        connection.agent_id = agent_id or None
        await self._db.flush()

        logger.info(
            "Shopify connection %s rebound from agent=%s to agent=%s",
            connection_id, previous, connection.agent_id,
        )
        return connection

    async def get(self, user_id: str, connection_id: str) -> ShopifyConnection | None:
        if _as_uuid(connection_id) is None:
            return None
        result = await self._db.execute(
            select(ShopifyConnection).where(
                ShopifyConnection.id == connection_id,
                ShopifyConnection.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_shop(self, user_id: str, shop_domain: str) -> ShopifyConnection | None:
        return await self._get_row(user_id, normalize_shop_domain(shop_domain))

    async def mark_error(self, user_id: str, shop_domain: str, message: str) -> None:
        connection = await self._get_row(user_id, normalize_shop_domain(shop_domain))
        if connection is None:
            return
        connection.status = "error"
        connection.last_error = message[:500]
        await self._db.flush()

    async def mark_uninstalled(self, shop_domain: str) -> int:
        """Revokes a shop's connections for the uninstall webhook (no user scope) and erases its knowledge."""
        shop = normalize_shop_domain(shop_domain)
        result = await self._db.execute(
            select(ShopifyConnection).where(ShopifyConnection.shop_domain == shop)
        )
        connections = result.scalars().all()

        from app.integrations.shopify.store_sources import purge_store_knowledge

        for connection in connections:
            connection.status = "revoked"
            connection.access_token_encrypted = ""
            connection.last_error = "App was uninstalled from the store."

        if connections:
            await purge_store_knowledge(self._db, shop_domain=shop)

        await self._db.flush()
        logger.info("Marked %d connection(s) revoked for shop=%s", len(connections), shop)
        return len(connections)

    async def disconnect(self, user_id: str, connection_id: str) -> bool:
        if _as_uuid(connection_id) is None:
            return False

        result = await self._db.execute(
            select(ShopifyConnection).where(
                ShopifyConnection.id == connection_id,
                ShopifyConnection.user_id == user_id,
            )
        )
        connection = result.scalar_one_or_none()
        if connection is None:
            return False

        from app.integrations.shopify.store_sources import purge_store_knowledge

        await purge_store_knowledge(
            self._db, shop_domain=connection.shop_domain, user_id=user_id
        )

        connection.status = "revoked"
        connection.access_token_encrypted = ""
        connection.last_error = None
        await self._db.flush()
        return True

    async def get_active_client(
        self, user_id: str, agent_id: str | None = None
    ) -> ShopifyGraphQLClient:
        connection = None

        if agent_id:
            res = await self._db.execute(
                select(ShopifyConnection)
                .where(
                    ShopifyConnection.user_id == user_id,
                    ShopifyConnection.agent_id == agent_id,
                    ShopifyConnection.status == "active",
                )
                .order_by(ShopifyConnection.installed_at.desc())
                .limit(1)
            )
            connection = res.scalar_one_or_none()

        if connection is None:
            res = await self._db.execute(
                select(ShopifyConnection)
                .where(
                    ShopifyConnection.user_id == user_id,
                    ShopifyConnection.status == "active",
                )
                .order_by(ShopifyConnection.installed_at.desc())
                .limit(1)
            )
            connection = res.scalar_one_or_none()

        if connection is None or not connection.access_token_encrypted:
            raise ShopifyNotConnectedError(
                "No Shopify store is connected for this account."
            )

        try:
            token = decrypt_secret(connection.access_token_encrypted)
        except TokenDecryptionError as exc:
            connection.status = "error"
            connection.last_error = "Stored credential could not be decrypted."
            await self._db.flush()
            raise ShopifyNotConnectedError(str(exc)) from exc

        return ShopifyGraphQLClient(
            shop_domain=connection.shop_domain,
            access_token=token,
        )

    async def _get_row(self, user_id: str, shop_domain: str) -> ShopifyConnection | None:
        result = await self._db.execute(
            select(ShopifyConnection).where(
                ShopifyConnection.user_id == user_id,
                ShopifyConnection.shop_domain == shop_domain,
            )
        )
        return result.scalar_one_or_none()


def _as_uuid(value: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError):
        return None
