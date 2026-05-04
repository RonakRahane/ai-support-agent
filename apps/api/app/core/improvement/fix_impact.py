from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from fractions import Fraction

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.improvement import question_groups, readings, suggestion_views
from app.core.improvement import suggestions as queue
from app.core.time import as_utc, utc_now
from app.db.models import AgentMemory, ImprovementSuggestion

logger = logging.getLogger(__name__)


PROVEN = "ready"


COLLECTING, HELPED, NO_CHANGE, WORSE = "collecting", "helped", "no_change", "worse"

RATE_CHANGE_POINTS = 15
MIN_FAILURES_FOR_WORSE = 2

TRACKED_DAYS = 30
MAX_IMPACT_RUNS = 10_000

MEASURE_IMPACT = "measure_impact"


def impact_verdict(
    before_asked: int, before_failed: int, after_asked: int, after_failed: int, min_asks: int,
) -> dict:
    no_baseline = before_asked <= 0
    result = {
        "n": after_asked,
        "of": min_asks,
        "before_rate": readings.rate(before_failed, before_asked),
        "after_rate": readings.rate(after_failed, after_asked),
        "change": None,
        "no_baseline": no_baseline,
    }
    if after_asked < min_asks:
        return {**result, "verdict": COLLECTING}
    if no_baseline:
        return {**result, "verdict": HELPED if after_failed == 0 else NO_CHANGE}

    before = Fraction(before_failed, before_asked) * 100
    after = Fraction(after_failed, after_asked) * 100
    result["change"] = round(float(after - before), 1)
    if before - after >= RATE_CHANGE_POINTS and after * 2 <= before:
        return {**result, "verdict": HELPED}
    if after - before >= RATE_CHANGE_POINTS and after_failed >= MIN_FAILURES_FOR_WORSE:
        return {**result, "verdict": WORSE}
    return {**result, "verdict": NO_CHANGE}


@dataclass
class GroupCounts:
    asked: int = 0
    failed: int = 0


def count_group(rows: list, key: str, *, since: datetime, until: datetime) -> GroupCounts:
    window = [row for row in rows if row[3] is not None and since <= row[3] < until]
    for group in question_groups.group_questions(window):
        if group.key == key:
            return GroupCounts(asked=group.answered + group.failed, failed=group.failed)
    return GroupCounts()


def _window() -> timedelta:
    return timedelta(days=get_settings().IMPROVEMENT_IMPACT_WINDOW_DAYS)


def _side(counts: GroupCounts, *, since: datetime, until: datetime, window_days: int) -> dict:
    return {
        "asked": counts.asked,
        "failed": counts.failed,
        "rate": readings.rate(counts.failed, counts.asked),
        "window_days": window_days,
        "since": since.isoformat(),
        "until": until.isoformat(),
    }


async def measure_impact(
    db: AsyncSession, row: ImprovementSuggestion, *, now: datetime | None = None,
    rows: list | None = None, truncated: bool = False,
) -> dict:
    now = now or utc_now()
    settings = get_settings()
    window, min_asks = _window(), settings.IMPROVEMENT_IMPACT_MIN_ASKS
    applied_at = as_utc(row.applied_at)
    start, end = applied_at - window, min(now, applied_at + window)
    if rows is None:
        rows, truncated = await question_groups.question_rows(
            db, user_id=row.user_id, agent_id=row.agent_id, since=start, until=end,
            limit=MAX_IMPACT_RUNS,
        )
    before = count_group(rows, row.cluster_key, since=start, until=applied_at)
    after = count_group(rows, row.cluster_key, since=applied_at, until=end)
    verdict = impact_verdict(before.asked, before.failed, after.asked, after.failed, min_asks)

    kept = dict(row.impact or {})
    applied_how = {
        key: (kept.get("baseline") or {}).get(key)
        for key in ("applied_from", "applied_without_proof")
    }
    if (kept.get("baseline") or {}).get("applied_on"):
        applied_how["applied_on"] = kept["baseline"]["applied_on"]
    impact = {
        **kept,
        "window_days": settings.IMPROVEMENT_IMPACT_WINDOW_DAYS,
        "min_asks": min_asks,
        "baseline": {
            **_side(before, since=start, until=applied_at, window_days=settings.IMPROVEMENT_IMPACT_WINDOW_DAYS),
            **applied_how,
        },
        "after": _side(after, since=applied_at, until=end, window_days=settings.IMPROVEMENT_IMPACT_WINDOW_DAYS),
        "new_asks": after.asked,
        "verdict": verdict["verdict"],
        "change": verdict["change"],
        "no_baseline": verdict["no_baseline"],
        "truncated": bool(truncated),
    }
    row.impact = impact
    row.impact_measured_at = now
    await db.flush()
    return impact


async def sync_with_sources(db: AsyncSession, *, user_id: str, agent_id: str, now: datetime) -> int:
    rows = list((
        await db.execute(
            select(ImprovementSuggestion).where(
                ImprovementSuggestion.user_id == user_id,
                ImprovementSuggestion.agent_id == agent_id,
                or_(
                    ImprovementSuggestion.status == "applied",
                    and_(ImprovementSuggestion.kind == queue.KIND_RULE,
                         ImprovementSuggestion.status.in_(queue.OPEN_STATUSES)),
                ),
            )
        )
    ).scalars().all())
    if not rows:
        return 0
    memories = await queue._memories(db, user_id=user_id, rows=rows)
    pairs = await suggestion_views._team_pairs(db, user_id=user_id, rows=rows)
    changed = 0
    for row in rows:
        memory = memories.get(row.memory_id)
        shown = queue.effective_status(row, memory, suggestion_views._pair_for(row, pairs))
        if shown == row.status:
            continue
        if shown == "applied" and memory is not None:
            row.impact = {
                "baseline": {"applied_from": row.status, "applied_without_proof": row.status != PROVEN,
                             "applied_on": "memory"},
                "resolved_gap": None,
            }
            row.status, row.applied_by = "applied", memory.activated_by
            row.applied_at, row.applied_ref = memory.activated_at or now, str(memory.id)
        elif shown == "rolled_back":
            where = "the Memory page" if row.kind == queue.KIND_RULE else "the Q&A page"
            row.impact = {
                **(row.impact or {}),
                "rolled_back": {"by": None, "at": now.isoformat(), "reason": f"Taken out on {where}."},
            }
            row.status = "rolled_back"
        elif shown == "dismissed":
            row.status = "dismissed"
        else:
            continue
        changed += 1
    await db.flush()
    return changed


async def measure_agent(db: AsyncSession, *, user_id: str, agent_id: str, now: datetime) -> int:
    await sync_with_sources(db, user_id=user_id, agent_id=agent_id, now=now)
    rows = list((
        await db.execute(
            select(ImprovementSuggestion).where(
                ImprovementSuggestion.user_id == user_id,
                ImprovementSuggestion.agent_id == agent_id,
                ImprovementSuggestion.status == "applied",
                ImprovementSuggestion.applied_at >= now - timedelta(days=TRACKED_DAYS),
            )
        )
    ).scalars().all())
    if not rows:
        return 0
    since = min(as_utc(row.applied_at) for row in rows) - _window()
    runs, truncated = await question_groups.question_rows(
        db, user_id=user_id, agent_id=agent_id, since=since, until=now, limit=MAX_IMPACT_RUNS,
    )
    for row in rows:
        await measure_impact(db, row, now=now, rows=runs, truncated=truncated)
    return len(rows)


async def measure_impact_job(ctx: dict) -> int:
    """Discovery spans tenants by design; each agent is measured on its own session and commit, plan-gated."""
    from app.core.billing.limits import self_improvement_allowed
    from app.workers.runner import _guarded, _session_factory

    async def work() -> int:
        now = utc_now()
        async with _session_factory()() as session:
            cutoff = now - timedelta(days=TRACKED_DAYS)
            pairs = (
                await session.execute(
                    select(ImprovementSuggestion.user_id, ImprovementSuggestion.agent_id)
                    .outerjoin(
                        AgentMemory,
                        and_(AgentMemory.id == ImprovementSuggestion.memory_id,
                             AgentMemory.user_id == ImprovementSuggestion.user_id),
                    )
                    .where(
                        or_(
                            and_(ImprovementSuggestion.status == "applied",
                                 ImprovementSuggestion.applied_at >= cutoff),
                            and_(ImprovementSuggestion.kind == queue.KIND_RULE,
                                 ImprovementSuggestion.status.in_(queue.OPEN_STATUSES),
                                 or_(AgentMemory.id.is_(None), AgentMemory.status != "proposed")),
                        )
                    )
                    .distinct()
                )
            ).all()

        measured, allowed = 0, {}
        for user_id, agent_id in pairs:
            try:
                async with _session_factory()() as session:
                    if user_id not in allowed:
                        allowed[user_id] = await self_improvement_allowed(session, user_id)
                    if not allowed[user_id]:
                        continue
                    measured += await measure_agent(session, user_id=user_id, agent_id=agent_id, now=now)
                    await session.commit()
            except Exception:  # noqa: BLE001 — one agent's failure is logged, not everyone's
                logger.exception("Could not measure the applied fixes of agent %s.", agent_id)
        if measured:
            logger.info("Measured %d applied fix(es) across %d agent(s).", measured, len(pairs))
        return measured

    return await _guarded(
        ctx,
        name=MEASURE_IMPACT,
        kind="impact",
        ref=f"daily:{utc_now():%Y%m%d}",
        work=work,
        detail={"scope": "fixes-applied-in-the-last-30-days"},
    )
