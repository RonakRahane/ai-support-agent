from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.config import get_settings
from app.core.improvement.checks import checks_charged
from app.core.time import as_utc, utc_now
from app.db.models import ImprovementSuggestion

CASE_MARGIN_S = 30
JOB_MARGIN_S = 120
STALE_MARGIN_S = 300

TARGET, GUARD = "target", "guard"
ANSWERED, HANDED_OFF, CLARIFIED, OTHER, ERROR = "answered", "handed_off", "clarified", "other", "error"


def max_cases() -> int:
    settings = get_settings()
    return max(0, settings.IMPROVEMENT_REPLAY_TARGETS) + max(0, settings.IMPROVEMENT_REPLAY_GUARDS)


def job_timeout_s() -> int:
    return max_cases() * (get_settings().AGENT_MAX_SECONDS + CASE_MARGIN_S) + JOB_MARGIN_S


def stale_after_s() -> int:
    return job_timeout_s() + STALE_MARGIN_S


def is_stale(row: ImprovementSuggestion, *, now: datetime | None = None) -> bool:
    if row.status != "testing":
        return False
    started = as_utc(row.updated_at)
    return started is None or (now or utc_now()) - started >= timedelta(seconds=stale_after_s())


@dataclass
class Case:
    role: str
    question: str
    history: list[dict] = field(default_factory=list)
    asked_at: datetime | None = None
    source: str = "conversation"

    def describe(self) -> dict:
        return {
            "question": self.question,
            "asked_at": self.asked_at.isoformat() if self.asked_at else None,
            "earlier_messages": len(self.history),
            "source": self.source,
        }


@dataclass
class Plan:
    targets: list[Case]
    guards: list[Case]
    # What one answered replay costs on the agent's model (core/billing/pricing.py).
    credits_per_run: int = 1

    @property
    def replays(self) -> int:
        return len(self.targets) + len(self.guards)

    @property
    def max_credits(self) -> int:
        """Upper bound on spend: every replay answered, though only an answered replay is charged."""
        return self.replays * self.credits_per_run

    def capped(self, limit: int) -> Plan:
        targets = self.targets[: max(0, limit)]
        return Plan(
            targets=targets, guards=self.guards[: max(0, limit - len(targets))],
            credits_per_run=self.credits_per_run,
        )

    def describe(self) -> dict:
        return {
            "targets": [case.describe() for case in self.targets],
            "guards": [case.describe() for case in self.guards],
            "max_replays": self.replays,
            "max_credits": self.max_credits,
            "charged": checks_charged(),
        }


@dataclass(frozen=True)
class Candidate:
    suggestion_id: str
    user_id: str
    agent_id: str
    kind: str
    cluster_key: str
    question: str
    answer: str
    evidence: dict
    memory_id: str | None


def candidate_from(row: ImprovementSuggestion) -> Candidate:
    return Candidate(
        suggestion_id=str(row.id), user_id=row.user_id, agent_id=row.agent_id, kind=row.kind,
        cluster_key=row.cluster_key, question=row.question or "", answer=row.proposed_answer or "",
        evidence=dict(row.evidence or {}), memory_id=str(row.memory_id) if row.memory_id else None,
    )


@dataclass(frozen=True)
class Staged:
    chunk_id: str | None = None
    pair_id: str | None = None
    memory_id: str | None = None
