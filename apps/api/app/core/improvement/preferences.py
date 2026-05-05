"""A pair with PII is dropped, never redacted."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime

from app.core.memory.admission import _find_pii
from app.core.memory.extraction_types import Candidate

MEMORY_APPROVED = "memory_approved"
MEMORY_EDITED_THEN_APPROVED = "memory_edited_then_approved"
MEMORY_REJECTED = "memory_rejected"
ANSWER_THUMBS_DOWN = "answer_thumbs_down"
INBOX_HUMAN_REPLY = "inbox_human_reply"

SIGNALS = (
    MEMORY_APPROVED,
    MEMORY_EDITED_THEN_APPROVED,
    MEMORY_REJECTED,
    ANSWER_THUMBS_DOWN,
    INBOX_HUMAN_REPLY,
)

POSITIVE = "positive"
NEGATIVE = "negative"
CORRECTION = "correction"

MIN_TEXT_CHARS = 12


class PIILeak(RuntimeError):
    """A pair carrying personal detail reached serialisation."""


@dataclass(frozen=True)
class PreferencePair:
    signal: str
    label: str
    prompt: str
    chosen: str | None
    rejected: str | None
    reason: str = ""
    provenance: dict = field(default_factory=dict)
    rag_stages: dict | None = None
    occurred_at: datetime | None = None

    def texts(self) -> tuple[str, ...]:
        """Every free-text field, for the PII scan; a text field added to the pair must be listed here."""
        return tuple(
            t for t in (self.prompt, self.chosen, self.rejected, self.reason) if t
        )


@dataclass
class DatasetStats:
    considered: int = 0
    emitted: int = 0
    dropped_pii: dict[str, int] = field(default_factory=dict)
    dropped_empty: int = 0
    by_signal: dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "considered": self.considered,
            "emitted": self.emitted,
            "dropped_pii": dict(sorted(self.dropped_pii.items())),
            "dropped_pii_total": sum(self.dropped_pii.values()),
            "dropped_empty": self.dropped_empty,
            "by_signal": {s: self.by_signal.get(s, 0) for s in SIGNALS},
        }


@dataclass
class PreferenceDataset:
    agent_id: str
    pairs: list[PreferencePair] = field(default_factory=list)
    stats: DatasetStats = field(default_factory=DatasetStats)
    built_at: datetime | None = None

    @property
    def corrections(self) -> list[PreferencePair]:
        return [p for p in self.pairs if p.label == CORRECTION]


def pii_reason(pair: PreferencePair) -> str | None:
    """Reuses the extractor's _find_pii so the product has one definition of personal data."""
    joined = pair.texts()
    probe = Candidate(
        section="preference_pair",
        title=joined[0] if joined else "",
        summary=" ".join(joined[1:2]),
        details_md=" ".join(joined[2:]),
        why_not_a_document="",
        confidence=0.0,
    )
    return _find_pii(probe)


def to_jsonl(pairs: Iterable[PreferencePair]) -> str:
    """Re-scans for PII and raises: this is where data leaves the process, and a drop would hide a bypass."""
    lines: list[str] = []
    for pair in pairs:
        found = pii_reason(pair)
        if found is not None:
            raise PIILeak(
                f"Refusing to serialise a {pair.signal} pair containing {found}. "
                "Pairs must be built through build_dataset(), which filters them."
            )
        lines.append(json.dumps(serialise_pair(pair), ensure_ascii=False, sort_keys=True))
    return "\n".join(lines)


def serialise_pair(pair: PreferencePair) -> dict:
    return {
        "signal": pair.signal,
        "label": pair.label,
        "prompt": pair.prompt,
        "chosen": pair.chosen,
        "rejected": pair.rejected,
        "reason": pair.reason,
        "provenance": pair.provenance,
        "rag_stages": pair.rag_stages,
        "occurred_at": pair.occurred_at.isoformat() if pair.occurred_at else None,
    }


def summarise(dataset: PreferenceDataset) -> Mapping[str, object]:
    return {
        "agent_id": dataset.agent_id,
        "built_at": dataset.built_at.isoformat() if dataset.built_at else None,
        "pairs": len(dataset.pairs),
        "corrections": len(dataset.corrections),
        **dataset.stats.as_dict(),
    }
