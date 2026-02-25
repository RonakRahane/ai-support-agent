from __future__ import annotations

import json
import re

from app.core.memory.extraction_types import (
    MALFORMED,
    MISSING_FIELD,
    TRUNCATED,
    UNKNOWN_SECTION,
    Candidate,
    Rejection,
)
from app.core.memory.store import SECTIONS

MAX_CANDIDATES_PER_CONVERSATION = 3


MAX_TRANSCRIPT_CHARS = 12_000


EXTRACTION_RESPONSE_SCHEMA = """{
  "candidates": [
    {
      "section": "vocabulary | playbook | correction | preference | escalation_cue",
      "title": "short label, under 80 characters",
      "summary": "one sentence: what the agent should do differently",
      "details_md": "markdown bullets the agent can act on",
      "why_not_a_document": "why this cannot be written as a knowledge-base document",
      "confidence": 0.0
    }
  ]
}"""

EXTRACTION_SYSTEM_PROMPT = """You extract durable lessons from finished support conversations.

You are writing an agent's memory. Memory holds *how to use* the knowledge base
and the tools — vocabulary, playbooks, corrections, preferences, escalation
cues. It never holds facts. A fact belongs in a knowledge-base document, where a
human can review it and the agent can cite it. Memory can never be cited.

Before proposing anything, apply this test to it:

    Could this be a document in the knowledge base instead?
      YES -> it is a knowledge gap, not memory. Do not propose it.
      NO  -> is it about how to interpret or apply knowledge?
               YES -> propose it
               NO  -> discard it

"Our return window is 30 days" is a document. "Customers say 'the blue one' when
they mean the Navy Cotton Shirt" is memory. The first is knowledge; the second is
knowledge about the knowledge.

The five sections, and what belongs in each:

- vocabulary      customer phrasing mapped to canonical terms the catalogue uses
- playbook        a resolution sequence that worked, in order
- correction      the agent was wrong and a human fixed it; record the fix
- preference      merchant tone or policy nuance written down nowhere else
- escalation_cue  a pattern that should escalate early instead of being answered

Rules you must follow:

- Never include a customer name, email address, phone number, order number or
  any other detail about one specific person. Memory is about patterns.
- `why_not_a_document` must explain why a document could not carry this. Do not
  restate the lesson there.
- Propose at most %(max_candidates)d candidates. Propose none — `{"candidates": []}` —
  rather than padding. Most conversations teach nothing worth remembering.
- Reply with JSON matching this schema exactly, and nothing else:

%(schema)s""" % {
    "max_candidates": MAX_CANDIDATES_PER_CONVERSATION,
    "schema": EXTRACTION_RESPONSE_SCHEMA,
}


def build_extraction_messages(transcript: str, human_correction: str | None = None) -> list[dict]:
    from app.tools.base import fence_document_text

    # Customer-written, so fenced; the real guard is that every result lands proposed for a person to activate.
    parts = [
        "Conversation transcript:\n\n"
        + fence_document_text(transcript[:MAX_TRANSCRIPT_CHARS])
    ]
    if human_correction:
        parts.append(
            "A human then corrected or completed this answer:\n\n"
            f"{human_correction[:MAX_TRANSCRIPT_CHARS]}"
        )
    parts.append("Extract the lessons, if any. Reply with JSON only.")

    return [
        {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


def _parse_candidates(raw: str) -> tuple[list[Candidate], list[Rejection]]:
    if not (raw or "").strip():
        return [], [Rejection(
            TRUNCATED,
            "the extractor returned nothing — a reasoning model that exhausts "
            "its token budget emits only thinking, which strips to an empty "
            "string. Raise EXTRACTION_MAX_TOKENS rather than blaming the parser.",
        )]

    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        return [], [Rejection(MALFORMED, "the extractor did not return JSON")]

    try:
        payload = json.loads(match.group())
    except json.JSONDecodeError as exc:
        return [], [Rejection(MALFORMED, f"the extractor returned unparseable JSON: {exc}")]

    raw_candidates = payload.get("candidates")
    if not isinstance(raw_candidates, list):
        return [], [Rejection(MALFORMED, "the extractor's reply had no candidates list")]

    candidates: list[Candidate] = []
    rejected: list[Rejection] = []

    for item in raw_candidates[:MAX_CANDIDATES_PER_CONVERSATION]:
        if not isinstance(item, dict):
            rejected.append(Rejection(MALFORMED, "a candidate was not an object"))
            continue

        section = str(item.get("section") or "").strip().lower()
        title = str(item.get("title") or "").strip()
        summary = str(item.get("summary") or "").strip()

        if section not in SECTIONS:
            rejected.append(Rejection(UNKNOWN_SECTION, f"section {section!r} is not one of {SECTIONS}"))
            continue
        if not title or not summary:
            rejected.append(Rejection(MISSING_FIELD, "a candidate had no title or no summary"))
            continue

        try:
            confidence = float(item.get("confidence") or 0.0)
        except (TypeError, ValueError):
            confidence = 0.0

        candidates.append(
            Candidate(
                section=section,
                title=title,
                summary=summary,
                details_md=str(item.get("details_md") or "").strip(),
                why_not_a_document=str(item.get("why_not_a_document") or "").strip(),
                confidence=max(0.0, min(1.0, confidence)),
            )
        )

    return candidates, rejected
