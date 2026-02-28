from __future__ import annotations

import json
import re
from dataclasses import dataclass

from app.db.models import Document

MAX_PAIRS_PER_CALL = 3

MAX_CHUNK_CHARS = 3000


MALFORMED = "malformed"
UNRESOLVED_CITATION = "unresolved_citation"
CONTAINS_PII = "contains_pii"
UNGROUNDED = "ungrounded"
LOW_CONFIDENCE = "low_confidence"
DUPLICATE = "duplicate"
QUEUE_FULL = "queue_full"


@dataclass(frozen=True)
class QACandidate:
    question: str
    answer: str
    chunk_ids: tuple[str, ...]
    confidence: float


@dataclass(frozen=True)
class Rejected:
    reason: str
    detail: str
    question: str = ""


GENERATION_RESPONSE_SCHEMA = """{
  "pairs": [
    {
      "question": "a question a customer would actually ask, in their words",
      "answer": "the answer, stated only from the passages",
      "passages": [1],
      "confidence": 0.0
    }
  ]
}"""

GENERATION_SYSTEM_PROMPT = f"""You write support question/answer pairs from a merchant's own documentation.

You will be shown numbered passages from one document. Everything you write must
come from those passages and nothing else.

Rules, in order of importance:

1. Every sentence of every answer must be supported by the passages you cite. If
   a passage says returns are accepted within 30 days, you may not write "usually
   30 days" or "30 days, though exceptions are sometimes made". Your answer is
   checked against the passages automatically and anything unsupported is thrown
   away, so padding costs you the whole pair.
2. Cite the passage numbers you used, in `passages`. Cite only numbers you were
   shown.
3. Ask what a customer would ask, not what the document is about. "How long do I
   have to return something?" — not "What is the returns policy section?".
4. Never include a person's name, email address, phone number, order number or
   any other detail about a specific customer, even if a passage contains one.
   A worked example in a handbook is not a policy.
5. If the passages support nothing worth asking about — a table of contents, a
   legal boilerplate page, a page of headings — return an empty list. An empty
   list is a correct answer and is cheaper for everyone than a padded one.

Write at most {MAX_PAIRS_PER_CALL} pairs.

`confidence` is how sure you are that the answer is both correct and complete
given only these passages. Be honest; a low number is not a failure, it is what
routes the pair to a person's attention.

Reply with JSON only, in exactly this shape:

{GENERATION_RESPONSE_SCHEMA}"""


def render_passages(chunks: list[Document]) -> tuple[str, dict[str, Document]]:
    labelled: dict[str, Document] = {}
    blocks: list[str] = []

    for index, chunk in enumerate(chunks, start=1):
        label = str(index)
        labelled[label] = chunk
        meta = chunk.metadata_ or {}
        where = []
        if meta.get("page") is not None:
            where.append(f"page {meta['page']}")
        heading = meta.get("heading_path") or meta.get("context") or ""
        if heading:
            where.append(str(heading))
        location = " · ".join(where) or "location unknown"
        blocks.append(f"[{label}] {location}\n{(chunk.content or '')[:MAX_CHUNK_CHARS]}")

    return "\n\n".join(blocks), labelled


def build_generation_messages(passages: str, *, document_title: str) -> list[dict]:
    return [
        {"role": "system", "content": GENERATION_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Document: {document_title}\n\n"
                f"Passages:\n\n{passages}\n\n"
                "Write the question/answer pairs. Reply with JSON only."
            ),
        },
    ]


def _parse_pairs(raw: str, labels: dict[str, Document]) -> tuple[list[QACandidate], list[Rejected]]:
    if not (raw or "").strip():
        return [], [Rejected(MALFORMED, "the generator returned nothing")]

    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        return [], [Rejected(MALFORMED, "the generator did not return JSON")]

    try:
        payload = json.loads(match.group())
    except json.JSONDecodeError as exc:
        return [], [Rejected(MALFORMED, f"the generator returned unparseable JSON: {exc}")]

    raw_pairs = payload.get("pairs")
    if not isinstance(raw_pairs, list):
        return [], [Rejected(MALFORMED, "the generator's reply had no pairs list")]

    candidates: list[QACandidate] = []
    rejected: list[Rejected] = []

    for item in raw_pairs[:MAX_PAIRS_PER_CALL]:
        if not isinstance(item, dict):
            rejected.append(Rejected(MALFORMED, "a pair was not an object"))
            continue

        question = str(item.get("question") or "").strip()
        answer = str(item.get("answer") or "").strip()
        if not question or not answer:
            rejected.append(Rejected(MALFORMED, "a pair had no question or no answer", question))
            continue

        claimed = item.get("passages") or item.get("chunk_ids") or []
        if isinstance(claimed, (str, int)):
            claimed = [claimed]
        resolved: list[str] = []
        unknown: list[str] = []
        for label in claimed:
            chunk = labels.get(str(label).strip())
            if chunk is None:
                unknown.append(str(label))
            else:
                resolved.append(str(chunk.id))

        if unknown:
            rejected.append(Rejected(
                UNRESOLVED_CITATION,
                f"cited passage(s) {unknown} that were not in the prompt",
                question,
            ))
            continue
        if not resolved:
            rejected.append(Rejected(
                UNRESOLVED_CITATION, "cited no passage at all", question,
            ))
            continue

        try:
            confidence = float(item.get("confidence") or 0.0)
        except (TypeError, ValueError):
            confidence = 0.0

        candidates.append(QACandidate(
            question=question,
            answer=answer,
            chunk_ids=tuple(dict.fromkeys(resolved)),
            confidence=max(0.0, min(1.0, confidence)),
        ))

    return candidates, rejected
