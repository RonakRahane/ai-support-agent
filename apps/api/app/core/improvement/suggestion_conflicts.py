from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.improvement.suggestions import KIND_ANSWER, excerpt, owned
from app.core.time import utc_now
from app.db.models import (
    ImprovementSuggestion,
)

logger = logging.getLogger(__name__)


MAX_CONFLICT_SOURCES = 3


def _plain_explanation(explanation: str | None) -> str:
    """The checker names its inputs Excerpt A (the answer) and Excerpt B (the document); a merchant reads neither."""
    text = (explanation or "").strip().replace("Excerpt A", "the answer").replace("Excerpt B", "the document")
    return text[:1].upper() + text[1:]


class ConflictCheckFailed(RuntimeError):
    pass


async def conflicts_with_knowledge(
    db: AsyncSession, *, user_id: str, agent_id: str, question: str, answer: str,
) -> list[dict]:
    """Skips team-origin passages: an older team answer for the question is replaced when this one applies."""
    from app.llm.completion import async_chat_completion
    from app.rag.conflict import detect_conflict
    from app.rag.retriever import hybrid_search

    chunks = await hybrid_search(
        db, query=question, user_id=user_id, agent_id=agent_id, top_k=MAX_CONFLICT_SOURCES + 2,
    )
    passages = [
        c for c in chunks
        if (c.get("metadata") or {}).get("origin") != "team" and (c.get("content") or "").strip()
    ][:MAX_CONFLICT_SOURCES]
    candidate = {"id": "candidate", "content": f"Q: {question}\nA: {answer}"}
    found, failed = [], False
    for passage in passages:
        result = await detect_conflict(
            [candidate, {"id": str(passage.get("id")), "content": passage.get("content") or ""}],
            llm_fn=async_chat_completion,
        )
        failed = failed or result.failed
        if result.has_conflict:
            metadata = passage.get("metadata") or {}
            found.append({
                "chunk_id": str(passage.get("id")),
                "source_id": metadata.get("source_id"),
                "title": passage.get("title") or "Untitled",
                "excerpt": excerpt(passage.get("content") or ""),
                "explanation": _plain_explanation(result.explanation)[:300],
            })
    if failed and not found:
        # "No conflict" would be a guess: callers keep what they knew rather than record a clean check.
        raise ConflictCheckFailed("The model could not be asked whether the answer agrees with the knowledge base.")
    return found


async def check_conflicts(db: AsyncSession, row: ImprovementSuggestion) -> None:
    if row.kind != KIND_ANSWER or not (row.proposed_answer or "").strip():
        return
    try:
        found = await conflicts_with_knowledge(
            db, user_id=row.user_id, agent_id=row.agent_id,
            question=row.question, answer=row.proposed_answer,
        )
    except Exception:  # noqa: BLE001
        logger.warning("Could not check suggestion %s against the knowledge base.", row.id, exc_info=True)
        return
    # Reassigned, not mutated: SQLAlchemy does not see changes inside a JSONB value.
    row.evidence = {**(row.evidence or {}), "conflicts": found, "conflicts_checked_at": utc_now().isoformat()}
    await db.flush()


async def check_conflicts_in_background(*, user_id: str, agent_id: str, suggestion_id: str) -> None:
    from app.db.base import get_session_factory

    try:
        async with get_session_factory()() as session:
            row = await owned(session, user_id=user_id, agent_id=agent_id, suggestion_id=suggestion_id)
            if row is None:
                return
            await check_conflicts(session, row)
            await session.commit()
    except Exception:  # noqa: BLE001
        logger.exception("Re-checking suggestion %s for contradictions failed.", suggestion_id)
