from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.gaps.clustering import (
    STICKY_MATCH_SIMILARITY,
    cluster_key_for_question,
    normalize_terms,
    terms_similarity,
)
from app.core.improvement.readings import _CUSTOMER, rate
from app.core.time import as_utc
from app.db.models import KnowledgeGap

QUESTION_WINDOW_DAYS = 30
MAX_QUESTION_RUNS = 2000
TOP_GROUPS = 8


@dataclass
class QuestionGroup:
    key: str
    phrasings: Counter = field(default_factory=Counter)
    asked: int = 0
    answered: int = 0
    failed: int = 0
    clarified: int = 0
    last_asked_at: datetime | None = None

    def add(self, question: str, *, outcome: str, disliked: bool, at: datetime | None) -> None:
        self.phrasings[question.strip()] += 1
        self.asked += 1
        if outcome == "escalated" or disliked:
            self.failed += 1
        elif outcome == "answered":
            self.answered += 1
        elif outcome == "clarified":
            self.clarified += 1
        if at is not None and (self.last_asked_at is None or at > self.last_asked_at):
            self.last_asked_at = at

    @property
    def question(self) -> str:
        top = max(self.phrasings.values())
        return min((q for q, n in self.phrasings.items() if n == top), key=len)


def group_questions(rows: list[tuple[str, str, bool, datetime | None]]) -> list[QuestionGroup]:
    groups: dict[str, QuestionGroup] = {}
    for question, outcome, disliked, at in rows:
        if not question or not question.strip():
            continue
        key = cluster_key_for_question(question)
        groups.setdefault(key, QuestionGroup(key=key)).add(
            question, outcome=outcome, disliked=disliked, at=at,
        )
    return list(groups.values())


def failing_groups(groups: list[QuestionGroup], *, limit: int = TOP_GROUPS) -> list[QuestionGroup]:
    failing = [g for g in groups if g.failed > 0]
    failing.sort(key=lambda g: (-g.failed, -g.asked, g.key))
    return failing[:limit]


def match_gap(group: QuestionGroup, gaps: list[KnowledgeGap]) -> str | None:
    """Scores against the gap's question as well as cluster_terms, which grow with every merged phrasing."""
    for gap in gaps:
        if gap.cluster_key == group.key:
            return str(gap.id)
    terms = normalize_terms(group.question)
    best, best_score = None, 0.0
    for gap in gaps:
        if gap.status != "open":
            continue
        score = max(
            terms_similarity(terms, gap.cluster_terms or []),
            terms_similarity(terms, normalize_terms(gap.question_text or "")),
        )
        if score >= STICKY_MATCH_SIMILARITY and score > best_score:
            best, best_score = gap, score
    return str(best.id) if best is not None else None


async def question_rows(
    db: AsyncSession, *, user_id: str, agent_id: str, since: datetime,
    until: datetime | None = None, limit: int = MAX_QUESTION_RUNS,
) -> tuple[list[tuple[str, str, bool, datetime | None]], bool]:
    from app.core.gaps.detector import _customer_questions

    before = "AND r.created_at < :until" if until is not None else ""
    params = {"user_id": user_id, "agent_id": agent_id, "since": since, "limit": limit + 1}
    if until is not None:
        params["until"] = until
    runs = (
        await db.execute(
            text(
                f"""
                SELECT r.id, r.conversation_id, r.outcome, r.created_at,
                       EXISTS (SELECT 1 FROM answer_feedback f
                               WHERE f.agent_run_id = r.id AND f.rating = 'down') AS disliked
                FROM agent_runs r
                WHERE r.user_id = :user_id AND r.agent_id = :agent_id
                  AND r.created_at >= :since {before} AND {_CUSTOMER}
                  AND r.outcome IN ('answered', 'escalated', 'clarified')
                ORDER BY r.created_at DESC
                LIMIT :limit
                """
            ),
            params,
        )
    ).all()
    truncated = len(runs) > limit
    runs = runs[:limit]

    questions = await _customer_questions(db, user_id=user_id, rows=runs) if runs else {}
    return [
        (questions.get(run.conversation_id, {}).get(run.id) or "", run.outcome, bool(run.disliked),
         as_utc(run.created_at))
        for run in runs
    ], truncated


async def question_groups(db: AsyncSession, *, user_id: str, agent_id: str, now: datetime) -> dict:
    runs, truncated = await question_rows(
        db, user_id=user_id, agent_id=agent_id, since=now - timedelta(days=QUESTION_WINDOW_DAYS),
    )
    groups = group_questions(runs)
    top = failing_groups(groups)

    gaps = []
    if top:
        gaps = list((
            await db.execute(
                select(KnowledgeGap).where(
                    KnowledgeGap.user_id == user_id,
                    KnowledgeGap.agent_id == agent_id,
                    KnowledgeGap.status != "dismissed",
                )
            )
        ).scalars().all())

    return {
        "window_days": QUESTION_WINDOW_DAYS,
        "runs_considered": len(runs),
        "truncated": truncated,
        "groups": [
            {
                "key": group.key,
                "question": group.question,
                "asked": group.asked,
                "answered": group.answered,
                "failed": group.failed,
                "clarified": group.clarified,
                "success_rate": rate(group.answered, group.answered + group.failed),
                "gap_id": match_gap(group, gaps),
                "last_asked_at": group.last_asked_at.isoformat() if group.last_asked_at else None,
            }
            for group in top
        ],
    }
