from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Sequence

from sqlalchemy import Integer, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.gaps.clustering import cluster_questions
from app.core.observability.rag_stages import (
    STAGE_COMPRESSION,
    STAGE_CONFLICT,
    STAGE_HYBRID_SEARCH,
    STAGE_RELEVANCE_GATE,
    STAGE_RERANK,
)
from app.core.time import as_utc, utc_now
from app.db.models import AgentRun, Conversation, Message

FAILURE_NO_RESULTS = "no_results"
FAILURE_BELOW_THRESHOLD = "below_threshold"
FAILURE_ESCALATED = "escalated"
FAILURE_CONFLICT = "conflict"

FAILURE_PRECEDENCE = (
    FAILURE_CONFLICT,
    FAILURE_NO_RESULTS,
    FAILURE_BELOW_THRESHOLD,
    FAILURE_ESCALATED,
)

GAP_OUTCOMES = ("escalated",)
# Only a customer left without an answer reveals a gap; answered, refused or greeted runs do not.
GAP_ELIGIBLE_OUTCOMES = ("clarified", "escalated")
# Hand-offs for these reasons say nothing about the documents (asked for a person, crisis, legal, provider down).
NOT_A_KNOWLEDGE_REASON = frozenset({
    "customer_requested", "guardrail_self_harm", "legal_matter", "provider_unavailable", "budget_exceeded",
})
# The model chose a person although search found something: a gap only if retrieval itself failed.
RETRIEVAL_ONLY_REASON = frozenset({"agent_requested"})
OFF_TOPIC_CATEGORY = "other"

STATUS_OPEN = "open"
STATUS_RESOLVED = "resolved"
STATUS_DISMISSED = "dismissed"

DEFAULT_WINDOW_HOURS = 24 * 7

MAX_RUNS_PER_SWEEP = 1000

MAX_SAMPLE_RUN_IDS = 20


@dataclass
class GapCandidate:
    run_id: str
    question_text: str
    failure_mode: str
    occurred_at: datetime
    conflicting_sources: list[dict] = field(default_factory=list)


@dataclass
class DetectedGap:
    cluster_key: str
    cluster_terms: list[str]
    question_text: str
    failure_mode: str
    occurrences: int
    first_seen_at: datetime
    last_seen_at: datetime
    sample_run_ids: list[str] = field(default_factory=list)
    conflicting_sources: list[dict] = field(default_factory=list)


def derive_failure_mode(
    rag_stages: dict | None,
    outcome: str | None,
    *,
    escalation_reason: str | None = None,
    category: str | None = None,
) -> str | None:
    """Checks in order: a conflict beats its own escalation; a degraded reranker is an outage, not a gap."""
    if outcome is not None and outcome not in GAP_ELIGIBLE_OUTCOMES:
        return None
    if category == OFF_TOPIC_CATEGORY or escalation_reason in NOT_A_KNOWLEDGE_REASON:
        return None
    stages = rag_stages if isinstance(rag_stages, dict) else {}

    conflict = _stage(stages, STAGE_CONFLICT)
    if conflict.get("detected"):
        return FAILURE_CONFLICT

    if _stage(stages, STAGE_RERANK).get("degraded"):
        return None

    search = _stage(stages, STAGE_HYBRID_SEARCH)
    if search.get("fired"):
        if _as_int(search.get("candidates")) == 0:
            return FAILURE_NO_RESULTS

        gate = _stage(stages, STAGE_RELEVANCE_GATE)
        if gate.get("fired") and _as_int(gate.get("passed")) == 0:
            return FAILURE_BELOW_THRESHOLD

        compression = _stage(stages, STAGE_COMPRESSION)
        if compression.get("fired") and _as_int(compression.get("chunks_out")) == 0:
            return FAILURE_BELOW_THRESHOLD

    if outcome in GAP_OUTCOMES and escalation_reason not in RETRIEVAL_ONLY_REASON:
        return FAILURE_ESCALATED

    return None


def conflicting_sources(rag_stages: dict | None) -> list[dict]:
    stages = rag_stages or {}
    conflict = _stage(stages, STAGE_CONFLICT)
    if not conflict.get("detected"):
        return []

    sources = conflict.get("sources") or []
    if not isinstance(sources, list):
        return []
    return [s for s in sources if isinstance(s, dict) and s.get("title")]


def _stage(stages: dict, name: str) -> dict:
    value = stages.get(name)
    return value if isinstance(value, dict) and value.get("fired") else {}


def _as_int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


async def detect_gaps(
    db: AsyncSession,
    *,
    user_id: str,
    agent_id: str,
    window_hours: int = DEFAULT_WINDOW_HOURS,
    now: datetime | None = None,
) -> list[DetectedGap]:
    since = (now or utc_now()) - timedelta(hours=window_hours)

    rows = (
        await db.execute(
            select(
                AgentRun.id,
                AgentRun.conversation_id,
                AgentRun.outcome,
                AgentRun.rag_stages,
                AgentRun.query_intent,
                AgentRun.query_category,
                AgentRun.escalation_reason,
                AgentRun.created_at,
            )
            .where(
                AgentRun.user_id == user_id,
                AgentRun.agent_id == agent_id,
                AgentRun.created_at >= since,
                or_(AgentRun.source.is_(None), AgentRun.source != "dashboard"),
                or_(AgentRun.outcome.is_(None), AgentRun.outcome.in_(GAP_ELIGIBLE_OUTCOMES)),
                or_(
                    AgentRun.outcome.in_(GAP_OUTCOMES),
                    AgentRun.rag_stages[STAGE_HYBRID_SEARCH]["candidates"]
                    .astext.cast(Integer) == 0,
                    AgentRun.rag_stages[STAGE_RELEVANCE_GATE]["passed"]
                    .astext.cast(Integer) == 0,
                    AgentRun.rag_stages[STAGE_COMPRESSION]["chunks_out"]
                    .astext.cast(Integer) == 0,
                    AgentRun.rag_stages[STAGE_CONFLICT]["detected"].astext == "true",
                ),
            )
            .order_by(AgentRun.created_at.desc())
            .limit(MAX_RUNS_PER_SWEEP)
        )
    ).all()

    if not rows:
        return []

    questions = await _customer_questions(db, user_id=user_id, rows=rows)

    candidates: list[GapCandidate] = []
    for row in rows:
        mode = derive_failure_mode(
            row.rag_stages, row.outcome,
            escalation_reason=getattr(row, "escalation_reason", None),
            category=getattr(row, "query_category", None),
        )
        if mode is None:
            continue
        text = questions.get(row.conversation_id, {}).get(row.id)
        if not text or not text.strip():
            # query_intent is a classifier label, not the customer's words, and the gap re-ask sends this text verbatim.
            continue
        candidates.append(
            GapCandidate(
                run_id=str(row.id),
                question_text=text.strip(),
                failure_mode=mode,
                occurred_at=as_utc(row.created_at) or since,
                conflicting_sources=conflicting_sources(row.rag_stages),
            )
        )

    return await asyncio.to_thread(_to_detected_gaps, candidates)


def _to_detected_gaps(candidates: Sequence[GapCandidate]) -> list[DetectedGap]:
    if not candidates:
        return []

    clusters = cluster_questions([c.question_text for c in candidates])

    gaps: list[DetectedGap] = []
    for cluster in clusters:
        members = [candidates[i] for i in cluster.member_indexes]
        times = [m.occurred_at for m in members]
        gaps.append(
            DetectedGap(
                cluster_key=cluster.cluster_key,
                cluster_terms=cluster.cluster_terms,
                question_text=cluster.question_text,
                failure_mode=_dominant_failure_mode([m.failure_mode for m in members]),
                occurrences=len(members),
                first_seen_at=min(times),
                last_seen_at=max(times),
                sample_run_ids=[
                    m.run_id
                    for m in sorted(members, key=lambda m: m.occurred_at, reverse=True)
                ][:MAX_SAMPLE_RUN_IDS],
                conflicting_sources=next(
                    (
                        m.conflicting_sources
                        for m in sorted(members, key=lambda m: m.occurred_at, reverse=True)
                        if m.conflicting_sources
                    ),
                    [],
                ),
            )
        )

    gaps.sort(key=lambda g: (-g.occurrences, g.cluster_key))
    return gaps


def _dominant_failure_mode(modes: Sequence[str]) -> str:
    counts: dict[str, int] = {}
    for mode in modes:
        counts[mode] = counts.get(mode, 0) + 1
    return min(counts, key=lambda m: (-counts[m], _precedence(m)))


def _precedence(mode: str) -> int:
    try:
        return FAILURE_PRECEDENCE.index(mode)
    except ValueError:
        return len(FAILURE_PRECEDENCE)


async def _customer_questions(
    db: AsyncSession, *, user_id: str, rows: Sequence
) -> dict:
    """Joins conversations for the tenant: messages has no tenant column; a foreign id must not resolve."""
    conversation_ids = {row.conversation_id for row in rows}
    if not conversation_ids:
        return {}

    messages = (
        await db.execute(
            select(Message.conversation_id, Message.content, Message.created_at)
            .join(Conversation, Conversation.id == Message.conversation_id)
            .where(
                Message.conversation_id.in_(conversation_ids),
                Message.role == "user",
                Conversation.user_id == user_id,
            )
            .order_by(Message.created_at)
        )
    ).all()

    by_conversation: dict = {}
    for message in messages:
        by_conversation.setdefault(message.conversation_id, []).append(message)

    resolved: dict = {}
    for row in rows:
        history = by_conversation.get(row.conversation_id)
        if not history:
            continue
        run_at = as_utc(row.created_at)
        asked = [m for m in history if run_at is None or (as_utc(m.created_at) or run_at) <= run_at]
        chosen = asked[-1] if asked else history[0]
        resolved.setdefault(row.conversation_id, {})[row.id] = chosen.content

    return resolved
