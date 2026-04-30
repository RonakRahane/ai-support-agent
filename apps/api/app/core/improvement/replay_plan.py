from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Callable

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.gaps.clustering import cluster_key_for_question
from app.core.improvement.question_groups import QUESTION_WINDOW_DAYS
from app.core.improvement.readings import _CUSTOMER
from app.core.improvement.replay import GUARD, TARGET, Candidate, Case, Plan
from app.core.time import as_utc, utc_now
from app.db.models import Conversation, Message

TARGET_WINDOW_DAYS = 90
GUARD_WINDOW_DAYS = QUESTION_WINDOW_DAYS
MAX_TARGET_RUNS = 500
MAX_GUARD_RUNS = 300
HISTORY_ROLES = ("user", "assistant", "agent")


def normalized(question: str) -> str:
    return " ".join(re.findall(r"\w+", (question or "").casefold()))


def question_and_history(messages: list, run_at: datetime | None, *, limit: int) -> tuple[str, list[dict]] | None:
    asked_by_customer = [
        index for index, message in enumerate(messages)
        if message.role == "user" and (message.content or "").strip()
    ]
    if not asked_by_customer:
        return None
    at = as_utc(run_at)
    before_run = [
        index for index in asked_by_customer
        if at is None or (as_utc(messages[index].created_at) or at) <= at
    ]
    chosen = before_run[-1] if before_run else asked_by_customer[0]
    history = [
        {"role": message.role, "content": message.content}
        for message in messages[:chosen]
        if message.role in HISTORY_ROLES and (message.content or "").strip()
    ]
    return messages[chosen].content.strip(), (history[-limit:] if limit > 0 else [])


def evidence_cases(evidence: dict | None, *, limit: int) -> list[Case]:
    cases: list[Case] = []
    seen: set[str] = set()
    for phrasing in (evidence or {}).get("customer_questions") or []:
        question = str(phrasing or "").strip()
        if not question or normalized(question) in seen:
            continue
        seen.add(normalized(question))
        cases.append(Case(role=TARGET, question=question, source="evidence"))
        if len(cases) >= limit:
            break
    return cases


def _history_limit() -> int:
    from app.core.chat.service import HISTORY_FALLBACK_LIMIT

    return HISTORY_FALLBACK_LIMIT


async def _failed_runs(db: AsyncSession, *, user_id: str, agent_id: str, since: datetime, limit: int):
    return (
        await db.execute(
            text(
                f"""
                SELECT r.id, r.conversation_id, r.created_at
                FROM agent_runs r
                WHERE r.user_id = :user_id AND r.agent_id = :agent_id
                  AND r.created_at >= :since AND {_CUSTOMER}
                  AND (r.outcome = 'escalated'
                       OR EXISTS (SELECT 1 FROM answer_feedback f
                                  WHERE f.agent_run_id = r.id AND f.rating = 'down'))
                ORDER BY r.created_at DESC
                LIMIT :limit
                """
            ),
            {"user_id": user_id, "agent_id": agent_id, "since": since, "limit": limit},
        )
    ).all()


async def _answered_runs(db: AsyncSession, *, user_id: str, agent_id: str, since: datetime, limit: int):
    """verification_passed is also set on hand-offs and clarifications, so outcome is checked too."""
    return (
        await db.execute(
            text(
                f"""
                SELECT r.id, r.conversation_id, r.created_at
                FROM agent_runs r
                WHERE r.user_id = :user_id AND r.agent_id = :agent_id
                  AND r.created_at >= :since AND {_CUSTOMER}
                  AND r.outcome = 'answered' AND r.verification_passed IS TRUE
                  AND CASE WHEN jsonb_typeof(r.verification -> 'citation_resolution' -> 'resolved') = 'number'
                           THEN (r.verification -> 'citation_resolution' ->> 'resolved')::numeric > 0
                           ELSE false END
                  AND NOT EXISTS (SELECT 1 FROM answer_feedback f
                                  WHERE f.agent_run_id = r.id AND f.rating = 'down')
                  AND NOT EXISTS (SELECT 1 FROM escalations e
                                  WHERE e.conversation_id = r.conversation_id
                                    AND e.user_id = :user_id AND e.created_at > r.created_at)
                  AND NOT EXISTS (SELECT 1 FROM agent_runs later
                                  WHERE later.conversation_id = r.conversation_id
                                    AND later.outcome = 'escalated'
                                    AND later.created_at > r.created_at)
                ORDER BY r.created_at DESC
                LIMIT :limit
                """
            ),
            {"user_id": user_id, "agent_id": agent_id, "since": since, "limit": limit},
        )
    ).all()


async def _histories(db: AsyncSession, *, user_id: str, conversation_ids: set) -> dict:
    """messages has no user_id, so tenant scope comes from joining the conversation."""
    if not conversation_ids:
        return {}
    rows = (
        await db.execute(
            select(Message.conversation_id, Message.role, Message.content, Message.created_at)
            .join(Conversation, Conversation.id == Message.conversation_id)
            .where(Message.conversation_id.in_(list(conversation_ids)), Conversation.user_id == user_id)
            .order_by(Message.created_at)
        )
    ).all()
    grouped: dict = {}
    for row in rows:
        grouped.setdefault(row.conversation_id, []).append(row)
    return grouped


async def _cases(
    db: AsyncSession, *, user_id: str, runs, role: str, keep: Callable[[str], bool],
    limit: int, one_per_group: bool,
) -> list[Case]:
    from app.core.gaps.detector import _customer_questions

    if not runs or limit <= 0:
        return []
    questions = await _customer_questions(db, user_id=user_id, rows=runs)
    chosen, seen = [], set()
    for run in runs:
        question = (questions.get(run.conversation_id, {}).get(run.id) or "").strip()
        if not question:
            continue
        key = cluster_key_for_question(question)
        if not keep(key):
            continue
        mark = key if one_per_group else normalized(question)
        if mark in seen:
            continue
        seen.add(mark)
        chosen.append((run, question))
        if len(chosen) >= limit:
            break
    if not chosen:
        return []

    histories = await _histories(db, user_id=user_id, conversation_ids={run.conversation_id for run, _ in chosen})
    limit_history = _history_limit()
    cases = []
    for run, question in chosen:
        found = question_and_history(histories.get(run.conversation_id, []), run.created_at, limit=limit_history)
        asked, history = found if found else (question, [])
        cases.append(Case(role=role, question=asked, history=history, asked_at=as_utc(run.created_at)))
    return cases


async def build_plan(db: AsyncSession, candidate: Candidate, *, now: datetime | None = None) -> Plan:
    settings = get_settings()
    now = now or utc_now()
    target_limit = max(0, settings.IMPROVEMENT_REPLAY_TARGETS)
    guard_limit = max(0, settings.IMPROVEMENT_REPLAY_GUARDS)

    targets: list[Case] = []
    if target_limit:
        failed = await _failed_runs(
            db, user_id=candidate.user_id, agent_id=candidate.agent_id,
            since=now - timedelta(days=TARGET_WINDOW_DAYS), limit=MAX_TARGET_RUNS,
        )
        targets = await _cases(
            db, user_id=candidate.user_id, runs=failed, role=TARGET,
            keep=lambda key: key == candidate.cluster_key, limit=target_limit, one_per_group=False,
        )
        if not targets:
            targets = evidence_cases(candidate.evidence, limit=target_limit)

    guards: list[Case] = []
    if guard_limit:
        answered = await _answered_runs(
            db, user_id=candidate.user_id, agent_id=candidate.agent_id,
            since=now - timedelta(days=GUARD_WINDOW_DAYS), limit=MAX_GUARD_RUNS,
        )
        guards = await _cases(
            db, user_id=candidate.user_id, runs=answered, role=GUARD,
            keep=lambda key: key != candidate.cluster_key, limit=guard_limit, one_per_group=True,
        )
    from app.core.billing.pricing import agent_message_price

    price = await agent_message_price(db, user_id=candidate.user_id, agent_id=candidate.agent_id)
    return Plan(targets=targets, guards=guards, credits_per_run=price.credits)
