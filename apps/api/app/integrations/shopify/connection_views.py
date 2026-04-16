from __future__ import annotations

from sqlalchemy import select

from app.db.models import ShopifyConnection


class ConnectionViews:
    async def list_for_user(self, user_id: str) -> list[dict]:
        from app.integrations.shopify.store_sources import knowledge_summary, store_sources
        from app.integrations.shopify.scopes import scope_gaps

        result = await self._db.execute(
            select(ShopifyConnection)
            .where(ShopifyConnection.user_id == user_id)
            .order_by(ShopifyConnection.installed_at.desc())
        )
        connections = list(result.scalars().all())

        all_sources = await store_sources(self._db, user_id=user_id)

        rows = []
        for c in connections:
            granted = [s for s in (c.scopes or "").split(",") if s]
            mine = [
                src
                for src in all_sources
                if (parse := _locator_shop(src.original_uri)) and parse == c.shop_domain
            ]
            rows.append(
                {
                    "id": str(c.id),
                    "agent_id": c.agent_id,
                    "shop_domain": c.shop_domain,
                    "shop_name": c.shop_name,
                    "status": c.status,
                    "scopes": granted,
                    "scope_gaps": [gap.as_dict() for gap in scope_gaps(granted)],
                    "last_error": c.last_error,
                    "installed_at": c.installed_at.isoformat() if c.installed_at else None,
                    "last_verified_at": (
                        c.last_verified_at.isoformat() if c.last_verified_at else None
                    ),
                    "knowledge": knowledge_summary(mine),
                }
            )
        return rows

    async def count_active(self, user_id: str) -> int:
        from sqlalchemy import func

        result = await self._db.execute(
            select(func.count(ShopifyConnection.id)).where(
                ShopifyConnection.user_id == user_id,
                ShopifyConnection.status == "active",
            )
        )
        return result.scalar() or 0

    async def granted_scopes(self, user_id: str) -> set[str] | None:
        """Union of scopes across active stores; None means unknown and must not disable commerce tools."""
        from app.integrations.shopify.scopes import parse_scopes

        result = await self._db.execute(
            select(ShopifyConnection.scopes).where(
                ShopifyConnection.user_id == user_id,
                ShopifyConnection.status == "active",
            )
        )
        recorded = [row for row in result.scalars().all() if row]
        if not recorded:
            return None

        granted: set[str] = set()
        for entry in recorded:
            granted |= parse_scopes(entry)
        return granted or None


def _locator_shop(original_uri: str | None) -> str | None:
    from app.integrations.shopify.knowledge import parse_locator

    parsed = parse_locator(original_uri)
    return parsed[0] if parsed else None
