from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache.layer import CACHE_VERSION, cached_json
from app.core.gaps.clustering import cluster_key_for_question
from app.core.time import as_utc, utc_now

WINDOW_DAYS = 90
TTL_SECONDS = 60
MAX_HANDOFF_RUNS = 2000
TOP_REPEATS = 3


@dataclass
class Live:
    id: str
    key: str
    question: str
    since: datetime
    whole_life: bool
    outdated: bool = False
    chunk_ids: list[str] = field(default_factory=list)


def proof_key(agent_id: str) -> str:
    return f"{CACHE_VERSION}:improvement:proof:{agent_id}"


async def proof(db: AsyncSession, *, user_id: str, agent_id: str) -> dict:
    return await cached_json(
        proof_key(agent_id), ttl=TTL_SECONDS, compute=lambda: compute(db, user_id=user_id, agent_id=agent_id),
    )


async def compute(db: AsyncSession, *, user_id: str, agent_id: str, now: datetime | None = None) -> dict:
    now = now or utc_now()
    start = now - timedelta(days=WINDOW_DAYS)
    live = await live_answers(db, user_id=user_id, agent_id=agent_id, start=start)
    uses, customers = await answer_uses(db, user_id=user_id, agent_id=agent_id, live=live, start=start)
    handed, handed_total, truncated = await repeat_handoffs(db, user_id=user_id, agent_id=agent_id, live=live, start=start)

    answers = {
        answer.id: {
            "customers": uses.get(answer.id, {}).get("customers", 0),
            "last_used_at": uses.get(answer.id, {}).get("last_used_at"),
            "handed_off": handed.get(answer.id, 0),
            "since": answer.since.isoformat(),
            "whole_life": answer.whole_life,
        }
        for answer in live
    }
    repeats = sorted((a for a in live if handed.get(a.id)), key=lambda a: (-handed[a.id], a.question))[:TOP_REPEATS]
    return {
        "window_days": WINDOW_DAYS,
        "learned": len(live),
        "customers": customers,
        "handed_off": handed_total,
        "answers": answers,
        "repeats": [{"id": a.id, "question": a.question, "handed_off": handed[a.id]} for a in repeats],
        "outdated": sum(1 for answer in live if answer.outdated),
        "truncated": truncated,
    }


async def live_answers(db: AsyncSession, *, user_id: str, agent_id: str, start: datetime) -> list[Live]:
    """Applied answers whose team pair is still live, with the chunks a customer answer cites them by."""
    rows = (
        await db.execute(
            text(
                """
                SELECT s.id::text AS id, s.cluster_key, s.question, s.applied_at, d.id::text AS chunk_id,
                       (s.evidence ? 'outdated') AS outdated
                FROM improvement_suggestions s
                JOIN qa_pairs p ON p.id::text = s.applied_ref AND p.user_id = s.user_id AND p.status <> 'rejected'
                LEFT JOIN documents d
                       ON d.user_id = s.user_id AND d.agent_id = s.agent_id AND d.source_type = 'qa'
                      AND d.metadata->>'qa_pair_id' = s.applied_ref
                WHERE s.user_id = :user_id AND s.agent_id = :agent_id
                  AND s.kind = 'answer' AND s.status = 'applied' AND s.applied_at IS NOT NULL
                """
            ),
            {"user_id": user_id, "agent_id": agent_id},
        )
    ).all()
    found: dict[str, Live] = {}
    for row in rows:
        applied_at = as_utc(row.applied_at)
        answer = found.get(row.id)
        if answer is None:
            answer = found[row.id] = Live(
                id=row.id, key=row.cluster_key or "", question=row.question or "",
                since=max(applied_at, start), whole_life=applied_at >= start, outdated=bool(row.outdated),
            )
        if row.chunk_id:
            answer.chunk_ids.append(row.chunk_id)
    return list(found.values())


async def answer_uses(
    db: AsyncSession, *, user_id: str, agent_id: str, live: list[Live], start: datetime,
) -> tuple[dict[str, dict], int]:
    """Customers whose conversation got an answer citing the team answer; one customer counts once."""
    cited = [(chunk, answer.id, answer.since) for answer in live for chunk in answer.chunk_ids]
    if not cited:
        return {}, 0
    chunks, ids, sinces = (list(column) for column in zip(*cited))
    rows = (
        await db.execute(
            text(
                """
                WITH live (chunk_id, suggestion_id, since) AS (
                    SELECT * FROM unnest(CAST(:chunks AS text[]), CAST(:ids AS text[]), CAST(:sinces AS timestamptz[]))
                ),
                used AS (
                    SELECT DISTINCT live.suggestion_id, COALESCE(c.visitor_id, c.id::text) AS customer, m.created_at
                    FROM messages m
                    JOIN conversations c ON c.id = m.conversation_id
                    CROSS JOIN LATERAL jsonb_array_elements(
                        CASE WHEN jsonb_typeof(m.sources) = 'array' THEN m.sources ELSE '[]'::jsonb END
                    ) AS source(item)
                    JOIN live ON live.chunk_id = source.item->>'chunk_id' AND m.created_at >= live.since
                    WHERE c.user_id = :user_id AND c.agent_id = :agent_id
                      AND (c.source IS NULL OR c.source <> 'dashboard')
                      AND m.role = 'assistant' AND m.created_at >= :start
                )
                SELECT suggestion_id, count(DISTINCT customer) AS customers, max(created_at) AS last_used_at
                FROM used
                GROUP BY ROLLUP (suggestion_id)
                """
            ),
            {"user_id": user_id, "agent_id": agent_id, "start": start, "chunks": chunks, "ids": ids, "sinces": sinces},
        )
    ).all()
    total = 0
    uses: dict[str, dict] = {}
    for row in rows:
        if row.suggestion_id is None:
            total = int(row.customers)
            continue
        last = as_utc(row.last_used_at)
        uses[row.suggestion_id] = {"customers": int(row.customers), "last_used_at": last.isoformat() if last else None}
    return uses, total


async def repeat_handoffs(
    db: AsyncSession, *, user_id: str, agent_id: str, live: list[Live], start: datetime,
) -> tuple[dict[str, int], int, bool]:
    """Customers handed to a person on a question the team had already answered, after it went live."""
    from app.core.gaps.detector import _customer_questions

    by_key: dict[str, list[Live]] = defaultdict(list)
    for answer in live:
        if answer.key:
            by_key[answer.key].append(answer)
    if not by_key:
        return {}, 0, False
    runs = (
        await db.execute(
            text(
                """
                SELECT r.id, r.conversation_id, r.created_at, COALESCE(c.visitor_id, c.id::text) AS customer
                FROM agent_runs r
                JOIN conversations c ON c.id = r.conversation_id AND c.user_id = r.user_id
                WHERE r.user_id = :user_id AND r.agent_id = :agent_id AND r.created_at >= :since
                  AND (r.source IS NULL OR r.source <> 'dashboard') AND r.outcome = 'escalated'
                ORDER BY r.created_at DESC
                LIMIT :limit
                """
            ),
            {"user_id": user_id, "agent_id": agent_id, "limit": MAX_HANDOFF_RUNS + 1,
             "since": min(answer.since for group in by_key.values() for answer in group)},
        )
    ).all()
    truncated = len(runs) > MAX_HANDOFF_RUNS
    runs = runs[:MAX_HANDOFF_RUNS]
    questions = await _customer_questions(db, user_id=user_id, rows=runs) if runs else {}

    handed: dict[str, set] = defaultdict(set)
    every: set = set()
    for run in runs:
        asked = questions.get(run.conversation_id, {}).get(run.id)
        if not asked:
            continue
        at = as_utc(run.created_at)
        for answer in by_key.get(cluster_key_for_question(asked), []):
            if at >= answer.since:
                handed[answer.id].add(run.customer)
                every.add(run.customer)
    return {key: len(customers) for key, customers in handed.items()}, len(every), truncated
