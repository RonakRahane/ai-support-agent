from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.knowledge.qa import TEAM_ORIGIN, index_pair
from app.core.time import utc_now
from app.db.models import Document, QAPair
from app.rag.embeddings import embed_texts

logger = logging.getLogger(__name__)


TEAM_REPLY = "team_reply"
TEAM_EDIT = "team_edit"


def team_citations(evidence: dict | None, *, approved_by: str) -> list[dict]:
    # Privacy: the reply text is not copied (it addresses one customer and would outlive a purge); ids find it.
    cited = [
        {
            "kind": TEAM_REPLY,
            "message_id": reply.get("message_id"),
            "ticket_id": reply.get("ticket_id"),
            "conversation_id": reply.get("conversation_id"),
            "author_id": reply.get("author_id"),
            "at": reply.get("at"),
        }
        for reply in (evidence or {}).get("replies") or []
        if reply.get("message_id")
    ]
    return cited or [{"kind": TEAM_EDIT, "by": approved_by}]


async def create_team_pair(
    db: AsyncSession,
    *,
    user_id: str,
    agent_id: str,
    question: str,
    answer: str,
    evidence: dict | None,
    approved_by: str,
    vector: list[float] | None = None,
    embed_question: bool = True,
) -> tuple[QAPair, Document]:
    """Flushes, never commits: the replay test calls this inside a savepoint that is rolled back."""
    if not approved_by:
        raise ValueError("A team answer needs the person applying it in approved_by.")
    question, answer = (question or "").strip(), (answer or "").strip()
    if not question or not answer:
        raise ValueError("A Q&A pair needs both a question and an answer.")

    now = utc_now()
    pair = QAPair(
        user_id=user_id,
        agent_id=agent_id,
        source_id=None,
        origin=TEAM_ORIGIN,
        question=question,
        answer=answer,
        citations=team_citations(evidence, approved_by=approved_by),
        confidence=1.0,
        status="approved",
        approved_by=approved_by,
        approved_at=now,
    )
    if embed_question:
        try:
            pair.question_embedding = (await embed_texts([question]))[0]
        except Exception:  # noqa: BLE001
            logger.warning("Could not embed team question for agent %s; no dedup vector.", agent_id)
    db.add(pair)
    await db.flush()
    chunk = await index_pair(db, pair, vector=vector)
    return pair, chunk
