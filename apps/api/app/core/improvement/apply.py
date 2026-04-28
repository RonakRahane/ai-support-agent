"""Neither step commits: the route commits, then re-asks the gap."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.improvement import suggestion_drafts
from app.core.improvement import suggestions as queue
from app.core.improvement.fix_impact import PROVEN, measure_impact
from app.core.time import as_utc, utc_now
from app.db.models import AgentMemory, ImprovementSuggestion, KnowledgeGap, QAPair

logger = logging.getLogger(__name__)

# Only 'ready' passed its replay; applying a draft or failed fix is recorded as applied_without_proof.
APPLIABLE = ("ready", "draft", "failed_test")

_REFUSALS = {
    "testing": "This fix is being tested right now. Apply it when the test finishes.",
    "applied": "This fix is already applied.",
    "rolled_back": (
        "This fix was rolled back. If the question needs a new answer, a new "
        "suggestion for it can be applied instead."
    ),
    "dismissed": "This suggestion was dismissed, so there is nothing to apply.",
}


class NotApplicable(ValueError):
    """The suggestion's status does not allow this action; the route answers 409."""


@dataclass
class Applied:
    row: ImprovementSuggestion
    gap_to_verify: KnowledgeGap | None = None


async def _memory(db: AsyncSession, row: ImprovementSuggestion) -> AgentMemory | None:
    if row.kind != queue.KIND_RULE:
        return None
    return await queue.memory_of(db, row)


async def apply_suggestion(db: AsyncSession, row: ImprovementSuggestion, *, applied_by: str) -> Applied:
    """Locks and re-reads the row so two applies cannot both act; one savepoint covers every write."""
    if not applied_by:
        raise ValueError("Applying a fix requires the person applying it.")
    await db.refresh(row, with_for_update=True)
    memory = await _memory(db, row)
    status = queue.effective_status(row, memory)
    if status not in APPLIABLE and not (status == "testing" and _test_stopped(row)):
        raise NotApplicable(_REFUSALS.get(status, f"A suggestion that is {status} cannot be applied."))
    if row.kind == queue.KIND_RULE:
        from app.core.billing.limits import require_room_for_memory

        await require_room_for_memory(db, row.user_id, row.agent_id)

    now = utc_now()
    gap = None
    async with db.begin_nested():
        if row.kind == queue.KIND_ANSWER:
            ref, gap = await _apply_answer(db, row, by=applied_by)
        else:
            ref = await _apply_rule(db, row, memory, by=applied_by)
        row.status, row.applied_by, row.applied_at, row.applied_ref = "applied", applied_by, now, ref
        row.impact = {
            "baseline": {"applied_from": status, "applied_without_proof": status != PROVEN},
            "resolved_gap": (
                {"id": str(gap.id), "resolved_at": as_utc(gap.resolved_at).isoformat()}
                if gap is not None else None
            ),
        }
        await measure_impact(db, row, now=now)

    logger.info(
        "Suggestion %s (%s) applied by %s from %s for agent %s; created %s.",
        row.id, row.kind, applied_by, status, row.agent_id, row.applied_ref,
    )
    return Applied(row=row, gap_to_verify=gap)


def _test_stopped(row: ImprovementSuggestion) -> bool:
    from app.core.improvement.replay import is_stale

    return is_stale(row)


async def superseded_answers(db: AsyncSession, row: ImprovementSuggestion) -> list[ImprovementSuggestion]:
    """Applying a newer answer rolls back older live ones: two answers to one question could contradict."""
    return list((
        await db.execute(
            select(ImprovementSuggestion).where(
                ImprovementSuggestion.user_id == row.user_id,
                ImprovementSuggestion.agent_id == row.agent_id,
                ImprovementSuggestion.kind == queue.KIND_ANSWER,
                ImprovementSuggestion.cluster_key == row.cluster_key,
                ImprovementSuggestion.status == "applied",
                ImprovementSuggestion.id != row.id,
            )
        )
    ).scalars().all())


async def superseded_pairs(db: AsyncSession, row: ImprovementSuggestion) -> list[QAPair]:
    pairs = [await _team_pair(db, older) for older in await superseded_answers(db, row)]
    return [pair for pair in pairs if pair is not None and pair.status == "approved"]


async def _apply_answer(db: AsyncSession, row: ImprovementSuggestion, *, by: str):
    from app.core.gaps.detector import STATUS_OPEN
    from app.core.gaps.review import get_gap, resolve_gap
    from app.core.knowledge.qa_team import create_team_pair

    for older in await superseded_answers(db, row):
        try:
            await roll_back(db, older, by=by, reason="Replaced by a newer answer to the same question.")
        except NotApplicable:
            continue

    pair, chunk = await create_team_pair(
        db, user_id=row.user_id, agent_id=row.agent_id,
        question=row.question, answer=row.proposed_answer or "",
        evidence=row.evidence, approved_by=by,
    )

    if row.gap_id is None:
        asked = next(iter((row.evidence or {}).get("customer_questions") or []), None)
        row.gap_id = await suggestion_drafts._gap_for(
            db, user_id=row.user_id, agent_id=row.agent_id, key=row.cluster_key,
            question=asked or row.question,
        )

    gap = None
    if row.gap_id is not None:
        found = await get_gap(db, user_id=row.user_id, gap_id=str(row.gap_id))
        if found is not None and found.agent_id == row.agent_id and found.status == STATUS_OPEN:
            # The pair's own chunk: resolve_gap maps a source id to its first chunk, which is another pair's.
            gap = await resolve_gap(
                db, user_id=row.user_id, gap_id=str(found.id), resolved_by=by,
                document_id=str(chunk.id),
            )
    return str(pair.id), gap


async def _apply_rule(db: AsyncSession, row: ImprovementSuggestion, memory: AgentMemory | None, *, by: str) -> str:
    from app.core.memory import store

    entry = None
    if memory is not None:
        entry = await store.activate(db, str(memory.id), agent_id=row.agent_id, activated_by=by)
    if entry is None:
        raise NotApplicable("The memory entry behind this rule no longer exists.")
    return str(entry.id)


async def roll_back(
    db: AsyncSession, row: ImprovementSuggestion, *, by: str, reason: str = "",
) -> ImprovementSuggestion:
    if not by:
        raise ValueError("Rolling back a fix requires the person doing it.")
    await db.refresh(row, with_for_update=True)
    if row.status == "rolled_back":
        return row
    memory = await _memory(db, row)
    if queue.effective_status(row, memory) != "applied":
        raise NotApplicable("Only an applied fix can be rolled back.")

    now = utc_now()
    note = (reason or "").strip()[:500]
    async with db.begin_nested():
        if row.kind == queue.KIND_ANSWER:
            await _reopen_gap(db, row, at=now)
            pair = await _team_pair(db, row)
            if pair is not None and pair.status != "rejected":
                from app.core.knowledge.qa import reject

                await reject(db, pair, rejected_by=by,
                             note=note or f"Rolled back from the Improvement page by {by}.")
        else:
            if memory is not None and memory.status != "archived":
                from app.core.memory import store

                await store.archive(db, str(memory.id), agent_id=row.agent_id, archived_by=by,
                                    reason=note or "rolled back in the Improvement queue")
            if row.applied_by is None or row.applied_at is None:
                row.applied_by = (memory.activated_by if memory is not None else None) or by
                row.applied_at = (memory.activated_at if memory is not None else None) or now
                row.applied_ref = row.applied_ref or (str(memory.id) if memory is not None else None)
        row.impact = {
            **(row.impact or {}),
            "rolled_back": {"by": by, "at": now.isoformat(), "reason": note or None},
        }
        row.status = "rolled_back"
        await db.flush()

    logger.info("Suggestion %s (%s) rolled back by %s for agent %s.", row.id, row.kind, by, row.agent_id)
    return row


async def _team_pair(db: AsyncSession, row: ImprovementSuggestion) -> QAPair | None:
    try:
        pair_id = uuid.UUID(str(row.applied_ref))
    except (TypeError, ValueError):
        return None
    return (
        await db.execute(
            select(QAPair).where(
                QAPair.id == pair_id, QAPair.user_id == row.user_id, QAPair.agent_id == row.agent_id,
            )
        )
    ).scalar_one_or_none()


async def _reopen_gap(db: AsyncSession, row: ImprovementSuggestion, *, at: datetime) -> KnowledgeGap | None:
    """Reopens only if the gap's resolved_at still matches the stamp from apply; a later fix is not undone."""
    stamp = (row.impact or {}).get("resolved_gap") or {}
    if not stamp.get("id") or not stamp.get("resolved_at"):
        return None
    from app.core.gaps.detector import STATUS_OPEN, STATUS_RESOLVED
    from app.core.gaps.review import get_gap

    gap = await get_gap(db, user_id=row.user_id, gap_id=str(stamp["id"]))
    if gap is None or gap.agent_id != row.agent_id or gap.status != STATUS_RESOLVED or gap.resolved_at is None:
        return None
    resolved_at = datetime.fromisoformat(stamp["resolved_at"])
    if abs((as_utc(gap.resolved_at) - as_utc(resolved_at)).total_seconds()) > 0.001:
        return None
    gap.status = STATUS_OPEN
    gap.verification_note = (
        f"Open again: the answer applied from the Improvement page was rolled back on {at:%Y-%m-%d}."
    )
    return gap
