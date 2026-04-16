from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import KnowledgeSource, ShopifyConnection
from app.integrations.shopify.errors import (
    ShopifyAuthError,
    ShopifyError,
    ShopifyPolicyScopeMissing,
)
from app.integrations.shopify.knowledge import (
    CATALOGUE_KIND,
    CATALOGUE_LABEL,
    SOURCE_TYPE,
    StoreKnowledgeUnavailable,
    catalogue_locator,
    client_for_connection,
    parse_locator,
    policy_locator,
)
from app.integrations.shopify.schemas import ShopifyPolicy
from app.integrations.shopify.store_sources import _delete_source, store_sources

logger = logging.getLogger(__name__)


@dataclass
class SyncReport:
    shop_domain: str = ""
    created: list[str] = field(default_factory=list)
    refreshed: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    already_running: list[str] = field(default_factory=list)
    blocked: str | None = None
    jobs: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "shop_domain": self.shop_domain,
            "created": self.created,
            "refreshed": self.refreshed,
            "removed": self.removed,
            "already_running": self.already_running,
            "blocked": self.blocked,
        }


BLOCKED_NOT_ACTIVE = (
    "This store's connection is not active, so its knowledge was not imported."
)
BLOCKED_NO_AGENT = (
    "This store is not assigned to an agent yet. Choose which agent should "
    "answer from it, and its policies will be imported."
)
BLOCKED_DISABLED = (
    "Importing store knowledge is turned off on this server."
)
BLOCKED_NOT_AUTHORIZED = (
    "Shopify would not let us read this store. Reconnect it to re-authorise."
)
BLOCKED_POLICIES_NOT_PERMITTED = (
    "Shopify has not given us permission to read this store's policies. "
    "Reconnect the store to grant it; orders and products keep working."
)


async def sync_store_knowledge(
    db: AsyncSession, connection: ShopifyConnection
) -> SyncReport:
    """Syncs sources with Shopify, deleting removed ones; flush only, callers commit before jobs run."""
    settings = get_settings()
    report = SyncReport(shop_domain=connection.shop_domain)

    if not settings.SHOPIFY_INGEST_POLICIES and not settings.SHOPIFY_INGEST_CATALOGUE:
        report.blocked = BLOCKED_DISABLED
        return report
    if connection.status != "active" or not connection.access_token_encrypted:
        report.blocked = BLOCKED_NOT_ACTIVE
        return report
    if not connection.agent_id:
        report.blocked = BLOCKED_NO_AGENT
        return report

    try:
        client = await client_for_connection(connection)
        policies = (
            await client.get_store_policies()
            if settings.SHOPIFY_INGEST_POLICIES
            else []
        )
    except StoreKnowledgeUnavailable:
        report.blocked = BLOCKED_NOT_AUTHORIZED
        return report
    except ShopifyPolicyScopeMissing:
        # Stop and change nothing: read as 'no policies' it would delete every imported policy,
        # and read as an auth error it would mark a working token rejected.
        report.blocked = BLOCKED_POLICIES_NOT_PERMITTED
        return report
    except ShopifyAuthError:
        from app.integrations.shopify.health import mark_token_rejected

        await mark_token_rejected(db, connection)
        report.blocked = BLOCKED_NOT_AUTHORIZED
        return report
    except ShopifyError as exc:
        logger.warning("Store knowledge sync could not reach %s: %s",
                       connection.shop_domain, exc)
        raise

    desired = _desired_documents(
        connection.shop_domain, policies, settings.SHOPIFY_INGEST_CATALOGUE
    )
    existing = await store_sources(
        db, user_id=connection.user_id, shop_domain=connection.shop_domain
    )
    by_kind = {parse_locator(s.original_uri)[1]: s for s in existing}  # type: ignore[index]

    # Removals run first so a deleted and an added policy never coexist, and sources of an old agent stop answering.
    for kind, source in list(by_kind.items()):
        stale_kind = kind not in desired
        wrong_agent = source.agent_id != connection.agent_id
        if stale_kind or wrong_agent:
            title = source.title
            await _delete_source(db, source)
            report.removed.append(title)
            by_kind.pop(kind, None)

    from app.workers.stranded_jobs import WORKING_STATUSES

    for kind, (title, locator) in desired.items():
        source = by_kind.get(kind)

        if source is not None and source.status in WORKING_STATUSES:
            # Skip a source still extracting: two pipelines on a source race to swap chunks (hence retry_source's 409).
            report.already_running.append(title)
            continue

        if source is None:
            source = await _open_store_source(
                db, connection=connection, title=title, locator=locator
            )
            report.created.append(title)
        else:
            source.title = title
            source.status = "EXTRACTING"
            source.failure_reason = None
            report.refreshed.append(title)

        report.jobs.append(_ingestion_job(source, locator))

    await db.flush()
    return report


def _desired_documents(
    shop_domain: str, policies: list[ShopifyPolicy], include_catalogue: bool
) -> dict[str, tuple[str, str]]:
    wanted: dict[str, tuple[str, str]] = {}
    for policy in policies:
        if policy.has_content():
            wanted[policy.kind] = (policy.label, policy_locator(shop_domain, policy.kind))
    if include_catalogue:
        wanted[CATALOGUE_KIND] = (CATALOGUE_LABEL, catalogue_locator(shop_domain))
    return wanted


async def _open_store_source(
    db: AsyncSession,
    *,
    connection: ShopifyConnection,
    title: str,
    locator: str,
) -> KnowledgeSource:
    source = KnowledgeSource(
        id=uuid.uuid4(),
        user_id=connection.user_id,
        agent_id=connection.agent_id,
        title=title[:500],
        source_type=SOURCE_TYPE,
        original_uri=locator,
        status="EXTRACTING",
    )
    db.add(source)
    await db.flush()
    return source


def _ingestion_job(source: KnowledgeSource, locator: str):
    """Always a re-index run: arq dedupes on the job key, so ingest:{source_id} would drop each refresh."""
    import time

    from app.core.knowledge.ingest_job import IngestionJob

    return IngestionJob(
        source_id=source.id,
        user_id=source.user_id,
        agent_id=source.agent_id,
        source_type=SOURCE_TYPE,
        title=source.title,
        url=locator or source.original_uri,
        reindex_run=str(int(time.time())),
    )
