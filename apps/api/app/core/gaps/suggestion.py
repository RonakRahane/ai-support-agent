"""The draft is saved as a suggestion only; nothing writes it into the knowledge base."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.gaps.detector import (
    FAILURE_BELOW_THRESHOLD,
    FAILURE_CONFLICT,
    FAILURE_ESCALATED,
    FAILURE_NO_RESULTS,
)
from app.db.models import Document, KnowledgeGap, KnowledgeSource
from app.llm.completion import async_chat_completion
from sqlalchemy import select

logger = logging.getLogger(__name__)

MAX_SOURCE_CHARS = 1_200
MAX_SOURCES = 3

MAX_DRAFT_TOKENS = 500

SYSTEM = (
    "You help a shop owner write the missing piece of their support knowledge "
    "base. You write the document, not advice about writing it.\n\n"
    "Rules you do not break:\n"
    "- Never invent a fact about their business: no prices, dates, windows, "
    "addresses or policies that are not in the material you were given.\n"
    "- Where a fact is needed and you were not given it, write a placeholder in "
    "square brackets, e.g. [how many days], so the owner can see exactly what "
    "they have to fill in.\n"
    "- Plain sentences a customer would understand. No headings deeper than one "
    "level, no preamble, no sign-off."
)

_INSTRUCTION = {
    FAILURE_NO_RESULTS: (
        "Nothing in their knowledge base covers this question. Write a short "
        "document that would answer it, using placeholders for every fact you "
        "do not have. Begin with one line naming what the document is."
    ),
    FAILURE_BELOW_THRESHOLD: (
        "Their knowledge base covers this topic, but the existing text does not "
        "answer the question as it was asked. Rewrite the relevant part so that "
        "it does, keeping every fact that is already there and marking anything "
        "missing with a placeholder."
    ),
    FAILURE_CONFLICT: (
        "Two of their documents answer this question and contradict each other. "
        "Write the single reconciled passage that should replace both. Where the "
        "documents disagree on a fact, do not choose for them — put both values "
        "in a placeholder, e.g. [30 days or 60 days — which is right?]."
    ),
    FAILURE_ESCALATED: (
        "The agent stopped on a policy or on something it cannot do, not on "
        "missing content. Write the short policy note that would let it answer "
        "next time, marking every decision the owner has to make as a "
        "placeholder."
    ),
}


async def gather_evidence(
    db: AsyncSession, gap: KnowledgeGap, *, user_id: str
) -> list[dict[str, str]]:
    """Filters chunks by user_id as well: conflicting-source ids sit in a JSON column, not a foreign key."""
    source_ids = [
        entry.get("source_id")
        for entry in (gap.conflicting_sources or [])
        if isinstance(entry, dict) and entry.get("source_id")
    ]
    if not source_ids:
        return []

    rows = (
        await db.execute(
            select(Document.title, Document.content, KnowledgeSource.title)
            .join(KnowledgeSource, KnowledgeSource.id == Document.parent_doc_id)
            .where(
                Document.parent_doc_id.in_(source_ids),
                Document.user_id == user_id,
                Document.agent_id == gap.agent_id,
            )
            .order_by(Document.chunk_index)
            .limit(MAX_SOURCES * 4)
        )
    ).all()

    seen: dict[str, str] = {}
    for chunk_title, content, source_title in rows:
        title = source_title or chunk_title or "Untitled"
        body = seen.get(title, "")
        if len(body) >= MAX_SOURCE_CHARS:
            continue
        seen[title] = (body + "\n" + (content or "")).strip()[:MAX_SOURCE_CHARS]

    return [{"title": title, "text": text} for title, text in list(seen.items())[:MAX_SOURCES]]


def build_prompt(gap: KnowledgeGap, evidence: list[dict[str, str]]) -> list[dict[str, str]]:
    """Without evidence every mode becomes 'write from scratch'; rewriting absent text can return empty."""
    mode = gap.failure_mode or ""
    if not evidence and mode in (FAILURE_BELOW_THRESHOLD, FAILURE_CONFLICT):
        mode = FAILURE_NO_RESULTS
    instruction = _INSTRUCTION.get(mode, _INSTRUCTION[FAILURE_NO_RESULTS])

    parts = [
        f"Question customers asked ({gap.occurrence_count or 1} time"
        f"{'s' if (gap.occurrence_count or 1) != 1 else ''}):",
        f"  {gap.question_text}",
        "",
        instruction,
    ]

    if evidence:
        parts += ["", "Their existing material:"]
        for item in evidence:
            parts += [f"--- {item['title']} ---", item["text"]]
    else:
        parts += [
            "",
            "You have none of their existing material for this topic, so every "
            "specific fact must be a placeholder.",
        ]

    return [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": "\n".join(parts)},
    ]


async def draft_suggestion(
    db: AsyncSession, gap: KnowledgeGap, *, user_id: str, llm_fn: Any = None
) -> str:
    evidence = await gather_evidence(db, gap, user_id=user_id)
    messages = build_prompt(gap, evidence)
    call = llm_fn or async_chat_completion

    from app.db.base import release_connection_for_model_call

    await release_connection_for_model_call(db)
    text = await call(messages, temperature=0.2, max_tokens=MAX_DRAFT_TOKENS)
    draft = (text or "").strip()
    if not draft:
        raise ValueError("The model returned nothing to suggest.")

    logger.info(
        "Drafted a suggestion for gap %s (mode=%s, %d source(s) of evidence).",
        gap.id, gap.failure_mode, len(evidence),
    )
    return draft


async def take_draft_allowance(agent_id: str) -> bool:
    from app.config import get_settings
    from app.core.cache.allowance import take_daily

    return await take_daily(
        "gaps:drafts", agent_id, get_settings().GAP_DRAFTS_PER_AGENT_PER_DAY, what="Gap draft",
    )
