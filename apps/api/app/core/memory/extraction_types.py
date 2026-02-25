from __future__ import annotations

from dataclasses import dataclass, field

from app.db.models import AgentMemory


@dataclass(frozen=True)
class Candidate:
    section: str
    title: str
    summary: str
    details_md: str
    why_not_a_document: str
    confidence: float


@dataclass(frozen=True)
class Rejection:
    reason: str
    detail: str
    candidate: Candidate | None = None


@dataclass
class ExtractionResult:
    proposed: list[AgentMemory] = field(default_factory=list)
    rejected: list[Rejection] = field(default_factory=list)

    @property
    def knowledge_gap_candidates(self) -> list[Rejection]:
        return [r for r in self.rejected if r.reason == DOCUMENT_SHAPED]


MALFORMED = "malformed"
TRUNCATED = "truncated"
UNKNOWN_SECTION = "unknown_section"
MISSING_FIELD = "missing_field"
DOCUMENT_SHAPED = "document_shaped"
NO_JUSTIFICATION = "no_justification"
JUSTIFICATION_RESTATES_THE_FACT = "justification_restates_the_fact"
CONTAINS_PII = "contains_pii"
LOW_CONFIDENCE = "low_confidence"
DUPLICATE = "duplicate"
DAILY_CAP = "daily_cap"
