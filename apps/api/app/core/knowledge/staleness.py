from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.observability.rag_stages import STAGE_CITATIONS
from app.core.time import as_utc, utc_now
from app.db.models import AgentRun, KnowledgeSource

logger = logging.getLogger(__name__)

STALE_AFTER_DAYS = 90

HEAVY_CITATIONS = 10

# Shorter than the staleness window on purpose, so a document used heavily long ago does not read as current.
CITATION_WINDOW_DAYS = 30


@dataclass(frozen=True)
class StaleSource:
    source_id: str
    title: str
    days_since_indexed: int
    citations: int


async def find_stale_sources(
    db: AsyncSession,
    *,
    user_id: str,
    agent_id: str,
    stale_after_days: int = STALE_AFTER_DAYS,
    heavy_citations: int = HEAVY_CITATIONS,
    citation_window_days: int = CITATION_WINDOW_DAYS,
) -> list[StaleSource]:
    now = utc_now()
    citation_since = now - timedelta(days=citation_window_days)

    runs = (
        await db.execute(
            select(AgentRun.rag_stages).where(
                AgentRun.user_id == user_id,
                AgentRun.agent_id == agent_id,
                AgentRun.created_at >= citation_since,
                # Customer questions only, not the merchant's own Testing tab.
                or_(AgentRun.source.is_(None), AgentRun.source != "dashboard"),
            )
        )
    ).scalars().all()

    counts: dict[str, int] = {}
    for stages in runs:
        for source_id in _cited_sources(stages):
            counts[source_id] = counts.get(source_id, 0) + 1

    heavy = {sid for sid, count in counts.items() if count >= heavy_citations}
    if not heavy:
        return []

    sources = (
        await db.execute(
            select(KnowledgeSource).where(
                KnowledgeSource.user_id == user_id,
                KnowledgeSource.agent_id == agent_id,
                KnowledgeSource.id.in_(heavy),
            )
        )
    ).scalars().all()

    cutoff = now - timedelta(days=stale_after_days)
    stale: list[StaleSource] = []
    for source in sources:
        indexed = as_utc(source.indexed_at)
        if indexed is None or indexed > cutoff:
            continue

        stale.append(
            StaleSource(
                source_id=str(source.id),
                title=source.title,
                days_since_indexed=(now - indexed).days,
                citations=counts[str(source.id)],
            )
        )

    stale.sort(key=lambda s: (-s.citations, -s.days_since_indexed))
    logger.info(
        "staleness sweep: %d of %d heavily-cited sources are older than %d days",
        len(stale), len(heavy), stale_after_days,
    )
    return stale


def _cited_sources(rag_stages: dict | None) -> list[str]:
    stages = rag_stages if isinstance(rag_stages, dict) else {}
    stage = stages.get(STAGE_CITATIONS)
    if not isinstance(stage, dict):
        return []

    cited = stage.get("cited_sources")
    if not isinstance(cited, list):
        return []
    return [str(s) for s in cited if isinstance(s, str) and s]
