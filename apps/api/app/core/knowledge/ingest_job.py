from __future__ import annotations

import time
import uuid
from dataclasses import dataclass

from app.core.storage import is_stored_original
from app.db.models import KnowledgeSource


@dataclass(frozen=True)
class IngestionJob:
    source_id: uuid.UUID
    user_id: str
    agent_id: str
    source_type: str
    title: str
    original_key: str | None = None
    url: str | None = None
    crawl_scope: str = "page"
    crawl_max_pages: int | None = None
    crawl_max_depth: int | None = None
    # Re-index only: a unique arq job id per run, so a repeat re-index is not dropped as a duplicate,
    # and a finished source is the target of this run, not a stale retry.
    reindex_run: str | None = None


def reindex_job(source: KnowledgeSource) -> IngestionJob | None:
    run = str(int(time.time()))

    if source.source_type in ("url", "shopify"):
        return IngestionJob(
            source_id=source.id,
            user_id=source.user_id,
            agent_id=source.agent_id,
            source_type=source.source_type,
            title=source.title,
            url=source.original_uri,
            crawl_scope=getattr(source, "crawl_scope", None) or "page",
            crawl_max_pages=getattr(source, "crawl_max_pages", None),
            crawl_max_depth=getattr(source, "crawl_max_depth", None),
            reindex_run=run,
        )

    if not is_stored_original(source.original_uri):
        return None

    return IngestionJob(
        source_id=source.id,
        user_id=source.user_id,
        agent_id=source.agent_id,
        source_type=source.source_type,
        title=source.title,
        original_key=source.original_uri,
        reindex_run=run,
    )
