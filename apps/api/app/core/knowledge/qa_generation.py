from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from sqlalchemy import func, select
from sqlalchemy import text as sql_text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.knowledge.qa_candidates import (
    CONTAINS_PII,
    DUPLICATE,
    LOW_CONFIDENCE,
    MALFORMED,
    QUEUE_FULL,
    UNGROUNDED,
    UNRESOLVED_CITATION,
    QACandidate,
    Rejected,
    _parse_pairs,
    build_generation_messages,
    render_passages,
)
from app.core.knowledge.qa_grounding import citation_for, gate, source_chunks
from app.core.memory.admission import _find_pii
from app.core.memory.extraction_types import Candidate
from app.db.models import Document, KnowledgeSource, QAPair
from app.llm.completion import async_chat_completion
from app.rag.embeddings import embed_texts

logger = logging.getLogger(__name__)


CHUNKS_PER_CALL = 4

MAX_CALLS_PER_SOURCE = 8

MAX_PAIRS_PER_SOURCE = 20

# Daily allowance for runs a merchant starts: each run spends model calls on the platform's key.
GENERATION_ALLOWANCE = "qa:generations"

GENERATION_MAX_TOKENS = 3000

MIN_CONFIDENCE = 0.5

# 0.90, not memory's 0.6: unrelated short support questions already score 0.6-0.7 with Cohere.
DUPLICATE_SIMILARITY = 0.90


@dataclass
class GenerationResult:
    proposed: list[QAPair] = field(default_factory=list)
    rejected: list[Rejected] = field(default_factory=list)
    llm_calls: int = 0
    chunks_read: int = 0

    def summary(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        for item in self.rejected:
            counts[item.reason] = counts.get(item.reason, 0) + 1
        return {
            "proposed": len(self.proposed),
            "discarded": len(self.rejected),
            "discarded_by_reason": counts,
            "llm_calls": self.llm_calls,
            "chunks_read": self.chunks_read,
        }


async def _nearest_question(
    db: AsyncSession, *, agent_id: str, vector: list[float],
) -> tuple[QAPair | None, float]:
    row = (
        await db.execute(
            sql_text(
                """
                SELECT id, 1 - (question_embedding <=> cast(cast(:vec as text) as halfvec)) AS similarity
                  FROM qa_pairs
                 WHERE agent_id = :agent_id
                   AND question_embedding IS NOT NULL
                 ORDER BY question_embedding <=> cast(cast(:vec as text) as halfvec)
                 LIMIT 1
                """
            ),
            {"vec": str(list(vector)), "agent_id": agent_id},
        )
    ).first()

    if row is None:
        return None, 0.0
    existing = await db.get(QAPair, row.id)
    return existing, float(row.similarity or 0.0)


def _cosine(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right))
    norm_l = sum(a * a for a in left) ** 0.5
    norm_r = sum(b * b for b in right) ** 0.5
    if not norm_l or not norm_r:
        return 0.0
    return dot / (norm_l * norm_r)


def sample_chunks(chunks: list[Document], limit: int) -> list[Document]:
    if limit <= 0 or not chunks:
        return []
    if len(chunks) <= limit:
        return list(chunks)
    stride = len(chunks) / limit
    return [chunks[int(i * stride)] for i in range(limit)]


async def generate_for_source(
    db: AsyncSession,
    source: KnowledgeSource,
    *,
    judge: Callable[[str, list[dict]], Awaitable[bool | None]] | None = None,
) -> GenerationResult:
    """Writes drafts only, since a model must not approve its own output; the caller owns the transaction."""
    result = GenerationResult()

    existing = (
        await db.execute(
            select(func.count())
            .select_from(QAPair)
            .where(QAPair.source_id == source.id, QAPair.status != "rejected")
        )
    ).scalar() or 0
    remaining = MAX_PAIRS_PER_SOURCE - int(existing)
    if remaining <= 0:
        result.rejected.append(Rejected(
            QUEUE_FULL,
            f"source already has {existing} pairs awaiting review "
            f"(cap {MAX_PAIRS_PER_SOURCE}); nothing was generated",
        ))
        return result

    chunks = await source_chunks(
        db, source.id, user_id=source.user_id, agent_id=source.agent_id,
    )
    if not chunks:
        logger.info("Source %s has no chunks to generate from.", source.id)
        return result

    selected = sample_chunks(chunks, CHUNKS_PER_CALL * MAX_CALLS_PER_SOURCE)
    result.chunks_read = len(selected)

    batches = [
        selected[i:i + CHUNKS_PER_CALL] for i in range(0, len(selected), CHUNKS_PER_CALL)
    ][:MAX_CALLS_PER_SOURCE]

    survivors: list[tuple[QACandidate, list[Document], float]] = []

    for batch in batches:
        if len(survivors) >= remaining:
            break

        passages, labels = render_passages(batch)
        try:
            raw = await async_chat_completion(
                messages=build_generation_messages(passages, document_title=source.title),
                temperature=0.2,
                max_tokens=GENERATION_MAX_TOKENS,
            )
        except Exception as exc:  # noqa: BLE001 - a provider outage is not a defect
            logger.warning("Q&A generation call failed (%s); skipping this batch.", exc)
            result.rejected.append(Rejected(MALFORMED, f"the generator could not be reached: {exc}"))
            continue
        result.llm_calls += 1

        candidates, parse_rejections = _parse_pairs(raw, labels)
        result.rejected.extend(parse_rejections)

        by_id = {str(c.id): c for c in batch}
        for candidate in candidates:
            cited = [by_id[cid] for cid in candidate.chunk_ids if cid in by_id]
            if not cited:
                result.rejected.append(Rejected(
                    UNRESOLVED_CITATION, "no cited passage resolved to a chunk", candidate.question,
                ))
                continue

            pii = _find_pii(_as_pii_candidate(candidate))
            if pii is not None:
                result.rejected.append(Rejected(
                    CONTAINS_PII,
                    f"contains {pii}; a worked example in a document is not a policy",
                    candidate.question,
                ))
                continue

            passed, grounded_confidence, reason = await gate(candidate.answer, cited, judge=judge)
            if not passed:
                result.rejected.append(Rejected(UNGROUNDED, reason, candidate.question))
                continue

            confidence = min(candidate.confidence, grounded_confidence)
            if confidence < MIN_CONFIDENCE:
                result.rejected.append(Rejected(
                    LOW_CONFIDENCE,
                    f"confidence {confidence:.2f} is below {MIN_CONFIDENCE}",
                    candidate.question,
                ))
                continue

            survivors.append((candidate, cited, confidence))

    if not survivors:
        return result

    try:
        vectors = await embed_texts([c.question for c, _, _ in survivors])
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not embed generated questions (%s); proposing nothing.", exc)
        result.rejected.extend(
            Rejected(MALFORMED, f"questions could not be embedded: {exc}", c.question)
            for c, _, _ in survivors
        )
        return result

    accepted_vectors: list[list[float]] = []

    for (candidate, cited, confidence), vector in zip(survivors, vectors):
        if len(result.proposed) >= remaining:
            result.rejected.append(Rejected(
                QUEUE_FULL,
                f"the {MAX_PAIRS_PER_SOURCE}-pair review cap for this source is full",
                candidate.question,
            ))
            continue

        existing_pair, similarity = await _nearest_question(
            db, agent_id=source.agent_id, vector=vector
        )
        if existing_pair is not None and similarity >= DUPLICATE_SIMILARITY:
            result.rejected.append(Rejected(
                DUPLICATE,
                f"already asked as {existing_pair.question!r} (similarity {similarity:.2f})",
                candidate.question,
            ))
            continue

        if any(_cosine(vector, seen) >= DUPLICATE_SIMILARITY for seen in accepted_vectors):
            result.rejected.append(Rejected(
                DUPLICATE, "the same question was already proposed in this run", candidate.question,
            ))
            continue

        anchor = cited[0]
        meta = anchor.metadata_ or {}
        pair = QAPair(
            user_id=source.user_id,
            agent_id=source.agent_id,
            source_id=source.id,
            question=candidate.question,
            answer=candidate.answer,
            citations=[citation_for(c) for c in cited],
            page=meta.get("page"),
            heading_path=(meta.get("heading_path") or meta.get("context") or "")[:500] or None,
            confidence=confidence,
            status="draft",
            question_embedding=vector,
        )
        db.add(pair)
        await db.flush()
        result.proposed.append(pair)
        accepted_vectors.append(vector)

    logger.info(
        "Q&A generation for source %s: %s",
        source.id, result.summary(), extra={"user_id": source.user_id},
    )
    return result


def _as_pii_candidate(candidate: QACandidate) -> Candidate:
    return Candidate(
        section="playbook",
        title="",
        summary=candidate.question,
        details_md=candidate.answer,
        why_not_a_document="",
        confidence=candidate.confidence,
    )
