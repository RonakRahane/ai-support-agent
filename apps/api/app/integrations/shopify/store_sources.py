from __future__ import annotations

import logging

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import KnowledgeSource, ShopifyConnection
from app.integrations.shopify.client import normalize_shop_domain
from app.integrations.shopify.knowledge import SOURCE_TYPE, parse_locator

logger = logging.getLogger(__name__)


async def store_sources(
    db: AsyncSession, *, user_id: str, shop_domain: str | None = None
) -> list[KnowledgeSource]:
    """Filters on the parsed locator, not LIKE: a shop domain in a pattern could match another store."""
    result = await db.execute(
        select(KnowledgeSource)
        .where(
            KnowledgeSource.user_id == user_id,
            KnowledgeSource.source_type == SOURCE_TYPE,
        )
        .order_by(KnowledgeSource.title)
    )

    sources: list[KnowledgeSource] = []
    for source in result.scalars().all():
        parsed = parse_locator(source.original_uri)
        if parsed is None:
            continue
        if shop_domain is not None and parsed[0] != shop_domain:
            continue
        sources.append(source)
    return sources


async def _delete_source(db: AsyncSession, source: KnowledgeSource) -> None:
    source_id, user_id, title = source.id, source.user_id, source.title

    await db.execute(
        delete(KnowledgeSource).where(
            KnowledgeSource.id == source_id,
            KnowledgeSource.user_id == user_id,
        )
    )
    logger.info("Removed store-knowledge source %s (%s).", source_id, title)


async def purge_store_knowledge(
    db: AsyncSession, *, shop_domain: str, user_id: str | None = None
) -> int:
    shop = normalize_shop_domain(shop_domain)

    if user_id is not None:
        owners = [user_id]
    else:
        # Two merchants can connect the same shop, so an uninstall must reach every one of them.
        result = await db.execute(
            select(ShopifyConnection.user_id).where(
                ShopifyConnection.shop_domain == shop
            )
        )
        owners = [row for row in result.scalars().all()]

    removed = 0
    for owner in owners:
        for source in await store_sources(db, user_id=owner, shop_domain=shop):
            await _delete_source(db, source)
            removed += 1

    if removed:
        await db.flush()
        logger.info("Purged %d store-knowledge source(s) for %s.", removed, shop)
    return removed


def knowledge_summary(sources: list[KnowledgeSource]) -> dict:
    return {
        "documents": [
            {
                "id": str(s.id),
                "title": s.title,
                "status": s.status,
                "chunk_count": s.chunk_count,
                "failure_reason": s.failure_reason,
                "indexed_at": s.indexed_at.isoformat() if s.indexed_at else None,
                "kind": (parse_locator(s.original_uri) or ("", ""))[1],
            }
            for s in sorted(sources, key=lambda s: s.title)
        ],
        "indexed_at": _oldest_indexed_at(sources),
    }


def _oldest_indexed_at(sources: list[KnowledgeSource]) -> str | None:
    if not sources:
        return None
    stamps = [s.indexed_at for s in sources]
    if any(stamp is None for stamp in stamps):
        return None
    return min(stamps).isoformat()  # type: ignore[union-attr,arg-type]
