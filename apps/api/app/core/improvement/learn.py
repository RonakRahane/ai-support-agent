from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.gaps.clustering import cluster_key_for_question
from app.core.improvement import suggestion_drafts
from app.core.improvement import suggestions as queue
from app.core.time import as_utc, utc_now
from app.db.models import ImprovementSuggestion, KnowledgeGap

logger = logging.getLogger(__name__)

CHECKING, LEARNED, NEEDS_LOOK, WAITING = "checking", "learned", "needs_look", "waiting"
LEARNABLE = ("draft", "failed_test", "ready")
STOPPED = "The check stopped before it finished. Run it again."


class TeachRefused(ValueError):
    def __init__(self, status_code: int, reason: str) -> None:
        super().__init__(reason)
        self.status_code = status_code
        self.reason = reason


def _set_auto(row: ImprovementSuggestion, state: str, **extra: Any) -> None:
    row.evidence = {**(row.evidence or {}), "auto": {"state": state, "at": utc_now().isoformat(), **extra}}


def auto_state(row: ImprovementSuggestion) -> str | None:
    return ((row.evidence or {}).get("auto") or {}).get("state")


def taught_by(row: ImprovementSuggestion) -> str | None:
    return ((row.evidence or {}).get("taught") or {}).get("by")


async def _owned_gap(db: AsyncSession, *, user_id: str, agent_id: str, gap_id: str) -> KnowledgeGap:
    try:
        uuid.UUID(str(gap_id))
    except ValueError as exc:
        raise TeachRefused(404, "That question was not found.") from exc
    gap = (
        await db.execute(
            select(KnowledgeGap).where(
                KnowledgeGap.id == gap_id,
                KnowledgeGap.user_id == user_id,
                KnowledgeGap.agent_id == agent_id,
            )
        )
    ).scalar_one_or_none()
    if gap is None:
        raise TeachRefused(404, "That question was not found.")
    return gap


def _clean(question: str, answer: str) -> tuple[str, str]:
    question = " ".join((question or "").split())
    answer = (answer or "").strip()
    if not question:
        raise TeachRefused(400, "Say which question this answers.")
    if not answer:
        raise TeachRefused(400, "Write the answer the agent should give.")
    if len(question) > queue.MAX_QUESTION_CHARS:
        raise TeachRefused(400, f"Keep the question under {queue.MAX_QUESTION_CHARS} characters.")
    if len(answer) > queue.MAX_ANSWER_CHARS:
        raise TeachRefused(400, f"Keep the answer under {queue.MAX_ANSWER_CHARS} characters.")
    found = suggestion_drafts.personal_data_in(question, answer)
    if found:
        raise TeachRefused(422, f"This contains {found}. The agent would repeat it to every customer, so remove it first.")
    return question, answer


def _auto_stalled(auto: dict) -> bool:
    """A learn whose background start never ran a test: older than any test could take."""
    from app.core.improvement.replay import stale_after_s

    try:
        started = as_utc(datetime.fromisoformat(auto["at"]))
    except (KeyError, TypeError, ValueError):
        return False
    return utc_now() - started >= timedelta(seconds=stale_after_s())


def _check_running(row: ImprovementSuggestion) -> bool:
    """A fresh test, or a learn whose background start is still on its way: a second start must wait."""
    from app.core.improvement.replay import is_stale

    if row.status == "testing":
        return not is_stale(row)
    auto = (row.evidence or {}).get("auto") or {}
    return auto.get("state") == CHECKING and not _auto_stalled(auto)


def _stopped(row: ImprovementSuggestion, auto: dict) -> bool:
    """A check that will never finish: a stale test (any kind), or a learn whose start never ran one."""
    from app.core.improvement.replay import is_stale

    if row.status == "testing":
        return is_stale(row)
    return auto.get("state") == CHECKING and _auto_stalled(auto)


def view_auto(row: ImprovementSuggestion) -> dict | None:
    """The learning state as a person should see it: a check that stopped is waiting, not checking."""
    auto = (row.evidence or {}).get("auto")
    if auto and _stopped(row, auto):
        return {**auto, "state": WAITING, "reason": STOPPED}
    return auto


async def teach(
    db: AsyncSession, *, user_id: str, agent_id: str, question: str, answer: str, taught_by: str,
    gap_id: str | None = None, ticket_id: str | None = None, key: str | None = None,
    customer_question: str | None = None,
) -> ImprovementSuggestion:
    """Records the person's exact question and answer as the open answer for that question group."""
    question, answer = _clean(question, answer)
    gap = await _owned_gap(db, user_id=user_id, agent_id=agent_id, gap_id=gap_id) if gap_id else None
    phrasing = gap.question_text if gap is not None else (" ".join((customer_question or "").split())[:queue.MAX_QUESTION_CHARS] or question)
    # A failing-question row sends its own group key, which the replay uses to find past questions.
    key = (key or "").strip()[:200] or (gap.cluster_key if gap is not None else cluster_key_for_question(question))

    row = await suggestion_drafts._open_answer(db, user_id=user_id, agent_id=agent_id, key=key)
    if row is None and gap is not None:
        # The gap's open answer is for the same question, even under a different key.
        row = await _open_answer_for_gap(db, user_id=user_id, agent_id=agent_id, gap_id=gap.id)
    if row is None:
        row = ImprovementSuggestion(
            user_id=user_id, agent_id=agent_id, kind=queue.KIND_ANSWER, status="draft", cluster_key=key,
            question=question, proposed_answer=answer, evidence={}, provenance=f"taught:{taught_by}",
            gap_id=gap.id if gap is not None else await suggestion_drafts._gap_for(
                db, user_id=user_id, agent_id=agent_id, key=key, question=phrasing,
            ),
        )
        try:
            async with db.begin_nested():
                db.add(row)
                await db.flush()
        except IntegrityError:
            # Another writer opened this group's answer first; teach into that one instead.
            row = await suggestion_drafts._open_answer(db, user_id=user_id, agent_id=agent_id, key=key)
            if row is None:
                raise
    if _check_running(row):
        raise TeachRefused(409, "An answer to this question is being checked right now. Try again when it finishes.")

    now = utc_now()
    row.question, row.proposed_answer = question, answer
    row.status, row.test_result, row.tested_at = "draft", None, None
    row.provenance = f"taught:{taught_by}"
    row.edited_by, row.edited_at = taught_by, now
    if row.gap_id is None and gap is not None:
        row.gap_id = gap.id
    merged = queue.merged_evidence(row.evidence, reply=None, customer_question=phrasing)
    taught = {"by": taught_by, "at": now.isoformat()}
    if ticket_id:
        taught["ticket_id"] = ticket_id
    row.evidence = {
        **(row.evidence or {}), **merged, "conflicts": [], "conflicts_checked_at": None, "taught": taught,
    }
    await db.flush()
    logger.info("Agent %s taught an answer for group %s by %s.", agent_id, key, taught_by)
    return row


async def _open_answer_for_gap(db: AsyncSession, *, user_id: str, agent_id: str, gap_id) -> ImprovementSuggestion | None:
    return (
        await db.execute(
            select(ImprovementSuggestion)
            .where(
                ImprovementSuggestion.user_id == user_id,
                ImprovementSuggestion.agent_id == agent_id,
                ImprovementSuggestion.kind == queue.KIND_ANSWER,
                ImprovementSuggestion.gap_id == gap_id,
                ImprovementSuggestion.status.in_(queue.OPEN_STATUSES),
            )
            .order_by(ImprovementSuggestion.updated_at.desc())
            .limit(1)
        )
    ).scalars().first()


async def learn_existing(db: AsyncSession, row: ImprovementSuggestion, *, by: str) -> ImprovementSuggestion:
    """Learn this exact text: the click approves the drafted answer as it stands on the card."""
    if _check_running(row):
        raise TeachRefused(409, "This answer is being checked right now. Try again when it finishes.")
    stopped = row.status == "testing"
    if row.status not in LEARNABLE and not stopped:
        raise TeachRefused(409, f"Only an open suggestion can be learned, and this one is {row.status.replace('_', ' ')}.")
    if row.kind != queue.KIND_ANSWER or not (row.proposed_answer or "").strip():
        raise TeachRefused(409, "There is no answer to learn on this suggestion.")
    found = suggestion_drafts.personal_data_in(row.question, row.proposed_answer)
    if found:
        raise TeachRefused(422, f"This contains {found}. Edit it out before the agent learns it.")
    if stopped:
        # A test that stopped is retried from the start, as teach() does.
        row.status, row.test_result, row.tested_at = "draft", None, None
    # Merged, not replaced: an answer taught from a ticket keeps its ticket link when learned again.
    taught = {**((row.evidence or {}).get("taught") or {}), "by": by, "at": utc_now().isoformat()}
    row.evidence = {**(row.evidence or {}), "taught": taught}
    await db.flush()
    return row


async def draft_for_ticket(db: AsyncSession, *, user_id: str, agent_id: str, ticket_id: str, answer: str) -> dict:
    """Turns what the team told one customer into a general question and answer; stores nothing."""
    from app.db.models import Escalation

    answer = (answer or "").strip()
    if not answer:
        raise TeachRefused(400, "Write what you told the customer.")
    conversation_id = (
        await db.execute(
            select(Escalation.conversation_id)
            .where(Escalation.ticket_id == ticket_id, Escalation.user_id == user_id, Escalation.agent_id == agent_id)
            .order_by(Escalation.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if conversation_id is None:
        raise TeachRefused(404, "Ticket not found.")
    customer_question = await queue.escalated_question(db, user_id=user_id, conversation_id=str(conversation_id))
    if not customer_question:
        raise TeachRefused(409, "This ticket has no customer question to answer.")
    if not await suggestion_drafts._daily_budget_left(agent_id):
        raise TeachRefused(429, "Today's drafts for this agent are used up. Write the question and answer yourself, or try tomorrow.")
    # Release the pooled connection while the model writes.
    await db.commit()
    try:
        draft = await suggestion_drafts.draft_from_texts(customer_question, answer)
    except Exception as exc:  # noqa: BLE001 — a provider failure is a retryable refusal, not a 500
        logger.warning("Drafting a reusable answer for ticket %s failed: %s", ticket_id, exc)
        raise TeachRefused(503, "The draft could not be written right now. Try again in a moment.") from exc
    base = {"customer_question": customer_question, "group_key": cluster_key_for_question(customer_question)}
    if draft is None:
        raise TeachRefused(503, "The draft could not be written right now. Try again in a moment.")
    if not draft.reusable:
        return {**base, "reusable": False, "question": "", "answer": "",
                "why_not": draft.why_not or "This reply is about this one customer, so there is nothing general to learn."}
    found = suggestion_drafts.personal_data_in(draft.question, draft.answer)
    if found:
        return {**base, "reusable": False, "question": "", "answer": "",
                "why_not": f"The draft still contains {found}, so it cannot be learned."}
    return {**base, "reusable": True, "question": draft.question, "answer": draft.answer, "why_not": ""}
