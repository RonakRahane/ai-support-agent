from __future__ import annotations

import logging
import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.gaps.clustering import cluster_key_for_question
from app.core.time import utc_now
from app.db.models import (
    AgentMemory,
    Conversation,
    ImprovementSuggestion,
    Message,
)

logger = logging.getLogger(__name__)

KIND_ANSWER, KIND_RULE = "answer", "rule"
OPEN_STATUSES = ("draft", "testing", "ready", "failed_test")

MAX_EXCERPT_CHARS = 280
MAX_EVIDENCE_REPLIES = 5
MAX_CUSTOMER_QUESTIONS = 5
MAX_QUESTION_CHARS = 500
MAX_ANSWER_CHARS = 4000


def excerpt(value: str | None) -> str:
    value = " ".join((value or "").split())
    return value if len(value) <= MAX_EXCERPT_CHARS else value[: MAX_EXCERPT_CHARS - 1].rstrip() + "…"


def merged_evidence(existing: dict | None, *, reply: dict | None, customer_question: str | None) -> dict:
    evidence = {
        "replies": list((existing or {}).get("replies") or []),
        "customer_questions": list((existing or {}).get("customer_questions") or []),
    }
    if reply and all(r.get("message_id") != reply["message_id"] for r in evidence["replies"]):
        evidence["replies"] = [reply, *evidence["replies"]][:MAX_EVIDENCE_REPLIES]
    phrasing = (customer_question or "").strip()
    if phrasing and phrasing.lower() not in {q.lower() for q in evidence["customer_questions"]}:
        evidence["customer_questions"] = [phrasing, *evidence["customer_questions"]][:MAX_CUSTOMER_QUESTIONS]
    return evidence


# Sentinel: the team pair was not loaded, as opposed to loaded and gone (None).
UNLOADED = object()


def effective_status(row: ImprovementSuggestion, memory: AgentMemory | None, pair=UNLOADED) -> str:
    """Row status, unless what it put live disagrees: a rule follows its memory entry, an answer its pair."""
    if row.kind == KIND_ANSWER:
        if row.status == "applied" and pair is not UNLOADED and (pair is None or pair.status == "rejected"):
            return "rolled_back"
        return row.status
    if row.status == "applied":
        return "rolled_back" if memory is None or memory.status == "archived" else "applied"
    if row.status in ("rolled_back", "dismissed"):
        return row.status
    if memory is None or memory.status == "archived":
        return "dismissed"
    if memory.status == "active":
        return "applied"
    return row.status


async def escalated_question(db: AsyncSession, *, user_id: str, conversation_id: str) -> str:
    first_human = (
        select(func.min(Message.created_at))
        .where(Message.conversation_id == conversation_id, Message.role == "agent")
        .scalar_subquery()
    )
    question = (
        await db.execute(
            select(Message.content)
            .join(Conversation, Conversation.id == Message.conversation_id)
            .where(
                Message.conversation_id == conversation_id,
                Message.role == "user",
                Conversation.user_id == user_id,
                (first_human.is_(None)) | (Message.created_at <= first_human),
            )
            .order_by(Message.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    return (question or "").strip()


async def record_rules_from_ticket(
    db: AsyncSession, *, user_id: str, agent_id: str, conversation_id: str, ticket_id: str,
    memories: list[AgentMemory],
) -> int:
    if not memories:
        return 0
    try:
        # Savepoint: a failure here must not abort the transaction holding the ticket's memory and gap writes.
        async with db.begin_nested():
            question = await escalated_question(db, user_id=user_id, conversation_id=conversation_id)
            filed = 0
            for memory in memories:
                if await record_rule(db, user_id=user_id, agent_id=agent_id, memory=memory,
                                     question=question, ticket_id=ticket_id):
                    filed += 1
        return filed
    except Exception:  # noqa: BLE001
        logger.exception("Could not file ticket %s's memory entries as suggestions.", ticket_id)
        return 0


async def record_rule(
    db: AsyncSession, *, user_id: str, agent_id: str, memory: AgentMemory, question: str, ticket_id: str,
) -> ImprovementSuggestion | None:
    exists = (
        await db.execute(
            select(ImprovementSuggestion.id).where(
                ImprovementSuggestion.memory_id == memory.id,
                ImprovementSuggestion.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if exists is not None:
        return None
    phrasing = (question or memory.title or "").strip()[:MAX_QUESTION_CHARS]
    row = ImprovementSuggestion(
        user_id=user_id, agent_id=agent_id, kind=KIND_RULE, status="draft",
        cluster_key=cluster_key_for_question(phrasing), question=phrasing,
        memory_id=memory.id, provenance=f"ticket:{ticket_id}",
        evidence=merged_evidence(None, reply=None, customer_question=question),
    )
    try:
        async with db.begin_nested():
            db.add(row)
            await db.flush()
    except IntegrityError:
        return None
    return row


async def edit(
    db: AsyncSession, row: ImprovementSuggestion, *, editor: str,
    question: str | None = None, proposed_answer: str | None = None,
) -> ImprovementSuggestion:
    if row.kind != KIND_ANSWER or row.status not in OPEN_STATUSES:
        raise ValueError("Only an open answer can be edited.")
    if row.status == "testing" and not _test_abandoned(row):
        raise ValueError("This fix is being tested; edit it when the test finishes.")
    if question is not None:
        row.question = question.strip()[:MAX_QUESTION_CHARS]
    if proposed_answer is not None:
        row.proposed_answer = proposed_answer.strip()[:MAX_ANSWER_CHARS]
    row.edited_by, row.edited_at = editor, utc_now()
    row.status, row.test_result, row.tested_at = "draft", None, None
    evidence = {k: v for k, v in (row.evidence or {}).items() if k != "auto"}
    row.evidence = {**evidence, "conflicts": [], "conflicts_checked_at": None}
    await db.flush()
    return row


def _test_abandoned(row: ImprovementSuggestion) -> bool:
    from app.core.improvement.replay import is_stale

    return is_stale(row)


async def dismiss(db: AsyncSession, row: ImprovementSuggestion, *, by: str) -> ImprovementSuggestion:
    memory = (await _memories(db, user_id=row.user_id, rows=[row])).get(row.memory_id)
    status = effective_status(row, memory)
    if status in ("applied", "rolled_back"):
        raise ValueError("An applied fix is rolled back, not dismissed.")
    if status == "testing" and not _test_abandoned(row):
        raise ValueError("This fix is being tested; dismiss it when the test finishes.")
    if row.kind == KIND_RULE and memory is not None and memory.status == "proposed":
        from app.core.memory import store

        await store.archive(db, str(memory.id), agent_id=row.agent_id, archived_by=by,
                            reason="dismissed in the Improvement queue")
    row.status = "dismissed"
    await db.flush()
    return row


async def owned(db: AsyncSession, *, user_id: str, agent_id: str, suggestion_id: str) -> ImprovementSuggestion | None:
    try:
        uuid.UUID(str(suggestion_id))
    except ValueError:
        return None
    return (
        await db.execute(
            select(ImprovementSuggestion).where(
                ImprovementSuggestion.id == suggestion_id,
                ImprovementSuggestion.user_id == user_id,
                ImprovementSuggestion.agent_id == agent_id,
            )
        )
    ).scalar_one_or_none()


async def _memories(db: AsyncSession, *, user_id: str, rows: list[ImprovementSuggestion]) -> dict:
    ids = [row.memory_id for row in rows if row.memory_id is not None]
    if not ids:
        return {}
    found = (
        await db.execute(select(AgentMemory).where(AgentMemory.id.in_(ids), AgentMemory.user_id == user_id))
    ).scalars().all()
    return {m.id: m for m in found}


async def memory_of(db: AsyncSession, row: ImprovementSuggestion) -> AgentMemory | None:
    if row.memory_id is None:
        return None
    return (
        await db.execute(
            select(AgentMemory).where(
                AgentMemory.id == row.memory_id,
                AgentMemory.user_id == row.user_id,
                AgentMemory.agent_id == row.agent_id,
            )
        )
    ).scalar_one_or_none()
