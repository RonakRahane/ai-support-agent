from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy import DateTime, String, and_, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.improvement import suggestion_conflicts
from app.core.improvement import suggestions as queue
from app.core.time import as_utc, utc_now
from app.db.models import Document, ImprovementSuggestion, QAPair

logger = logging.getLogger(__name__)

RECHECK_ANSWERS = "recheck_answers"
RECHECK_TIMEOUT_S = 3600

MAX_PER_AGENT = 20
MAX_PER_RUN = 500
MAX_CONFLICTS = 2


def _last_checked():
    return func.coalesce(
        cast(ImprovementSuggestion.evidence["outdated_checked_at"].astext, DateTime(timezone=True)),
        ImprovementSuggestion.applied_at,
    )


def _due(*columns):
    """Live answers with newer non-team knowledge, or still marked: an edit or deleted document can clear a mark."""
    newer_knowledge = select(Document.id).where(
        Document.user_id == ImprovementSuggestion.user_id,
        Document.agent_id == ImprovementSuggestion.agent_id,
        Document.source_type != "qa",
        Document.created_at > _last_checked(),
    ).exists()
    return (
        select(*columns)
        .select_from(ImprovementSuggestion)
        .join(QAPair, and_(
            cast(QAPair.id, String) == ImprovementSuggestion.applied_ref,
            QAPair.user_id == ImprovementSuggestion.user_id,
            QAPair.status != "rejected",
        ))
        .where(
            ImprovementSuggestion.kind == queue.KIND_ANSWER,
            ImprovementSuggestion.status == "applied",
            ImprovementSuggestion.applied_at.isnot(None),
            or_(newer_knowledge, ImprovementSuggestion.evidence.has_key("outdated")),
        )
    )


async def recheck_agent_answers(
    db: AsyncSession, *, user_id: str, agent_id: str, now: datetime | None = None, limit: int | None = None,
) -> int:
    """Checks the agent's due answers, longest unchecked first, at most MAX_PER_AGENT. Flushes, never commits."""
    now = as_utc(now) if now is not None else utc_now()
    stamp = now.isoformat()
    cap = MAX_PER_AGENT if limit is None else min(limit, MAX_PER_AGENT)
    rows = (
        await db.execute(
            _due(ImprovementSuggestion, QAPair.question, QAPair.answer)
            .where(ImprovementSuggestion.user_id == user_id, ImprovementSuggestion.agent_id == agent_id)
            .order_by(_last_checked(), ImprovementSuggestion.id)
            .limit(cap)
        )
    ).all()

    checked = outdated = 0
    for row, question, answer in rows:
        # The pair's own text: that is what customers are answered with, even after an edit on the Q&A page.
        try:
            found = await suggestion_conflicts.conflicts_with_knowledge(
                db, user_id=user_id, agent_id=agent_id, question=question, answer=answer,
            )
        except Exception:  # noqa: BLE001 — the answer keeps its evidence and is retried on the next run
            logger.warning("Could not re-check learned answer %s against the knowledge base.", row.id, exc_info=True)
            continue
        evidence = {key: value for key, value in (row.evidence or {}).items() if key != "outdated"}
        if found:
            evidence["outdated"] = {"at": stamp, "conflicts": list(found[:MAX_CONFLICTS])}
            outdated += 1
        # Reassigned, not mutated: SQLAlchemy does not see changes inside a JSONB value.
        row.evidence = {**evidence, "outdated_checked_at": stamp}
        checked += 1
    await db.flush()

    if rows:
        logger.info(
            "Agent %s: re-checked %d learned answer(s); %d disagree with the knowledge base.",
            agent_id, checked, outdated,
        )
    return checked


async def recheck_job(ctx: dict) -> int:
    """Discovery spans tenants by design; each agent is re-checked on its own session and commit, plan-gated."""
    from app.core.billing.limits import self_improvement_allowed
    from app.workers.runner import _guarded, _session_factory

    async def work() -> int:
        now = utc_now()
        async with _session_factory()() as session:
            agents = (
                await session.execute(
                    _due(ImprovementSuggestion.user_id, ImprovementSuggestion.agent_id)
                    .group_by(ImprovementSuggestion.user_id, ImprovementSuggestion.agent_id)
                    .order_by(func.min(_last_checked()), ImprovementSuggestion.agent_id)
                )
            ).all()

        checked, allowed = 0, {}
        for user_id, agent_id in agents:
            if checked >= MAX_PER_RUN:
                break
            try:
                async with _session_factory()() as session:
                    if user_id not in allowed:
                        allowed[user_id] = await self_improvement_allowed(session, user_id)
                    if not allowed[user_id]:
                        continue
                    done = await recheck_agent_answers(
                        session, user_id=user_id, agent_id=agent_id, now=now, limit=MAX_PER_RUN - checked,
                    )
                    await session.commit()
                checked += done
            except Exception:  # noqa: BLE001 — one agent's failure is logged, not everyone's
                logger.exception("Could not re-check the learned answers of agent %s.", agent_id)
        logger.info("Re-checked %d learned answer(s) across %d agent(s) with new knowledge.", checked, len(agents))
        return checked

    return await _guarded(
        ctx,
        name=RECHECK_ANSWERS,
        kind="recheck",
        ref=f"daily:{utc_now():%Y%m%d}",
        work=work,
        detail={"scope": "live-answers-with-new-knowledge"},
    )
