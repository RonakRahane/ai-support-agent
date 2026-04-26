from __future__ import annotations

import uuid
from collections.abc import Set as AbstractSet
from datetime import timedelta

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.gaps.clustering import cluster_key_for_question
from app.core.improvement.suggestions import (
    KIND_ANSWER,
    OPEN_STATUSES,
    UNLOADED,
    _memories,
    _test_abandoned,
    effective_status,
    excerpt,
)
from app.core.time import utc_now
from app.db.models import (
    AgentMemory,
    Escalation,
    ImprovementSuggestion,
    QAPair,
)

FILTERS = {
    "open": OPEN_STATUSES,
    "applied": ("applied", "rolled_back"),
    "dismissed": ("dismissed",),
}


MAX_FEEDBACK = 3


LIST_LIMIT = 200


def _pair_ref(row: ImprovementSuggestion) -> uuid.UUID | None:
    if row.kind != KIND_ANSWER or row.status != "applied" or not row.applied_ref:
        return None
    try:
        return uuid.UUID(str(row.applied_ref))
    except ValueError:
        return None


async def _team_pairs(db: AsyncSession, *, user_id: str, rows: list[ImprovementSuggestion]) -> dict:
    ids = [ref for ref in (_pair_ref(row) for row in rows) if ref is not None]
    if not ids:
        return {}
    found = (
        await db.execute(select(QAPair).where(QAPair.id.in_(ids), QAPair.user_id == user_id))
    ).scalars().all()
    return {pair.id: pair for pair in found}


def _pair_for(row: ImprovementSuggestion, pairs: dict):
    ref = _pair_ref(row)
    return UNLOADED if ref is None else pairs.get(ref)


def _cited_tickets(row: ImprovementSuggestion) -> set[str]:
    """The tickets a card links to: those of its quoted replies, and the one a rule was learned from."""
    replies = (row.evidence or {}).get("replies") or []
    cited = {str(reply["ticket_id"]) for reply in replies if isinstance(reply, dict) and reply.get("ticket_id")}
    if (row.provenance or "").startswith("ticket:"):
        cited.add(row.provenance.removeprefix("ticket:"))
    return cited


async def _deleted_tickets(db: AsyncSession, *, user_id: str, rows: list[ImprovementSuggestion]) -> set[str]:
    """Cited tickets that no longer exist, so a card can say deleted instead of linking to a missing ticket."""
    cited = set().union(*(_cited_tickets(row) for row in rows))
    if not cited:
        return set()
    kept = (
        await db.execute(
            select(Escalation.ticket_id).where(Escalation.user_id == user_id, Escalation.ticket_id.in_(cited))
        )
    ).scalars().all()
    return cited - set(kept)


async def feedback_by_group(db: AsyncSession, *, user_id: str, agent_id: str, keys: set[str]) -> dict[str, list]:
    if not keys:
        return {}
    from app.core.gaps.detector import _customer_questions

    rows = (
        await db.execute(
            text(
                """
                SELECT r.id, r.conversation_id, r.created_at, f.comment, f.created_at AS rated_at
                FROM answer_feedback f
                JOIN agent_runs r ON r.id = f.agent_run_id
                WHERE f.user_id = :user_id AND f.agent_id = :agent_id AND f.rating = 'down'
                  AND f.comment IS NOT NULL AND length(btrim(f.comment)) > 0
                  AND f.created_at >= :since
                ORDER BY f.created_at DESC
                LIMIT 300
                """
            ),
            {"user_id": user_id, "agent_id": agent_id, "since": utc_now() - timedelta(days=30)},
        )
    ).all()
    if not rows:
        return {}
    questions = await _customer_questions(db, user_id=user_id, rows=rows)
    grouped: dict[str, list] = {}
    for row in rows:
        question = questions.get(row.conversation_id, {}).get(row.id)
        if not question:
            continue
        key = cluster_key_for_question(question)
        if key in keys and len(grouped.setdefault(key, [])) < MAX_FEEDBACK:
            grouped[key].append({"comment": excerpt(row.comment),
                                 "at": row.rated_at.isoformat() if row.rated_at else None})
    return grouped


def serialize(
    row: ImprovementSuggestion, *, memory: AgentMemory | None, feedback: list, pair=UNLOADED,
    deleted: AbstractSet[str] = frozenset(),
) -> dict:
    evidence = row.evidence or {}
    return {
        "id": str(row.id),
        "kind": row.kind,
        "status": effective_status(row, memory, pair),
        "question": row.question,
        "proposed_answer": row.proposed_answer,
        "cluster_key": row.cluster_key,
        "gap_id": str(row.gap_id) if row.gap_id else None,
        "memory": (
            {"id": str(memory.id), "title": memory.title, "summary": memory.summary,
             "section": memory.section, "status": memory.status}
            if memory is not None else None
        ),
        "evidence": {
            "replies": list(evidence.get("replies") or []),
            "customer_questions": list(evidence.get("customer_questions") or []),
            "feedback": feedback,
            "conflicts": list(evidence.get("conflicts") or []),
            "conflicts_checked_at": evidence.get("conflicts_checked_at"),
        },
        "provenance": row.provenance,
        "deleted_tickets": sorted(_cited_tickets(row) & deleted),
        "taught": evidence.get("taught"),
        "auto": _view_auto(row),
        "outdated": evidence.get("outdated"),
        "edited_by": row.edited_by,
        "edited_at": row.edited_at.isoformat() if row.edited_at else None,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
        "test_result": row.test_result,
        "test_stale": _test_abandoned(row),
        "tested_at": row.tested_at.isoformat() if row.tested_at else None,
        "applied_by": row.applied_by,
        "applied_at": row.applied_at.isoformat() if row.applied_at else None,
        "applied_ref": row.applied_ref,
        "impact": row.impact,
        "impact_measured_at": row.impact_measured_at.isoformat() if row.impact_measured_at else None,
        "uses": None,
    }


def _view_auto(row: ImprovementSuggestion) -> dict | None:
    from app.core.improvement.learn import view_auto

    return view_auto(row)


async def list_for_agent(db: AsyncSession, *, user_id: str, agent_id: str, status: str = "open") -> dict:
    rows = list((
        await db.execute(
            select(ImprovementSuggestion)
            .where(ImprovementSuggestion.user_id == user_id, ImprovementSuggestion.agent_id == agent_id)
            .order_by(ImprovementSuggestion.created_at.desc())
            .limit(LIST_LIMIT)
        )
    ).scalars().all())
    memories = await _memories(db, user_id=user_id, rows=rows)
    pairs = await _team_pairs(db, user_id=user_id, rows=rows)
    statuses = [
        (row, effective_status(row, memories.get(row.memory_id), _pair_for(row, pairs))) for row in rows
    ]

    counts = {name: sum(1 for _, s in statuses if s in wanted) for name, wanted in FILTERS.items()}
    wanted = None if status == "all" else FILTERS.get(status, OPEN_STATUSES)
    shown = [row for row, s in statuses if wanted is None or s in wanted]
    feedback = await feedback_by_group(
        db, user_id=user_id, agent_id=agent_id, keys={row.cluster_key for row in shown if row.kind == KIND_ANSWER},
    )
    deleted = await _deleted_tickets(db, user_id=user_id, rows=shown)
    return {
        "counts": counts,
        "suggestions": [
            serialize(row, memory=memories.get(row.memory_id),
                      feedback=feedback.get(row.cluster_key, []) if row.kind == KIND_ANSWER else [],
                      pair=_pair_for(row, pairs), deleted=deleted)
            for row in shown
        ],
    }


async def one(db: AsyncSession, row: ImprovementSuggestion) -> dict:
    memories = await _memories(db, user_id=row.user_id, rows=[row])
    pairs = await _team_pairs(db, user_id=row.user_id, rows=[row])
    feedback = await feedback_by_group(db, user_id=row.user_id, agent_id=row.agent_id, keys={row.cluster_key}) \
        if row.kind == KIND_ANSWER else {}
    deleted = await _deleted_tickets(db, user_id=row.user_id, rows=[row])
    return serialize(row, memory=memories.get(row.memory_id), feedback=feedback.get(row.cluster_key, []),
                     pair=_pair_for(row, pairs), deleted=deleted)
