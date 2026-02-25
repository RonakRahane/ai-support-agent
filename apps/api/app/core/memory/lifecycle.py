"""Nothing is deleted or activated here."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.memory.store import archive, list_for_agent
from app.core.time import utc_now
from app.db.models import AgentMemory

logger = logging.getLogger(__name__)

# 30 days marks an abandoned review queue; 90 outlasts a seasonal pattern such as January returns.
UNREVIEWED_AFTER_DAYS = 30
UNREACHED_AFTER_DAYS = 90

AGENT_ACTIVE_WITHIN_DAYS = 14

SYSTEM_ACTOR = "system:auto-archive"

RULE_UNREVIEWED = "unreviewed"
RULE_UNREACHED = "never_reached_prompt"


@dataclass(frozen=True)
class ArchiveDecision:
    memory_id: str
    title: str
    rule: str
    reason: str


def _age_days(value: datetime | None, now: datetime) -> float | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return (now - value).total_seconds() / 86400.0


def _last_inclusion(entries: list[AgentMemory]) -> datetime | None:
    stamps = [e.last_used_at for e in entries if e.status == "active" and e.last_used_at]
    return max(stamps) if stamps else None


def _agent_was_answering(entries: list[AgentMemory], now: datetime) -> bool:
    age = _age_days(_last_inclusion(entries), now)
    return age is not None and age <= AGENT_ACTIVE_WITHIN_DAYS


def select_for_auto_archive(
    entries: list[AgentMemory],
    *,
    now: datetime | None = None,
    agent_last_active_at: datetime | None = None,
) -> list[ArchiveDecision]:
    now = now or utc_now()
    decisions: list[ArchiveDecision] = []

    active_recently = (
        (_age_days(agent_last_active_at, now) or 1e9) <= AGENT_ACTIVE_WITHIN_DAYS
        if agent_last_active_at is not None
        else _agent_was_answering(entries, now)
    )

    for entry in entries:
        if entry.status == "archived":
            continue

        if entry.status == "proposed":
            age = _age_days(entry.created_at, now)
            if age is not None and age >= UNREVIEWED_AFTER_DAYS:
                decisions.append(ArchiveDecision(
                    memory_id=str(entry.id),
                    title=entry.title,
                    rule=RULE_UNREVIEWED,
                    reason=(
                        f"proposed {int(age)} days ago and never reviewed; auto-archived "
                        f"after {UNREVIEWED_AFTER_DAYS} days. Nothing was activated — "
                        "it can still be read and restored from the archive."
                    ),
                ))
            continue

        if entry.status != "active":
            continue

        if not active_recently:
            continue

        # last_used_at marks prompt inclusion, not use: this rule archives entries that lose the budget race.
        # The clock starts at the later of approval and last inclusion: a fresh activation has none yet.
        last_seen = entry.last_used_at
        approved = entry.activated_at or entry.created_at
        reference = max(
            [t for t in (last_seen, approved) if t is not None],
            default=None,
        )
        age = _age_days(reference, now)
        if age is None or age < UNREACHED_AFTER_DAYS:
            continue

        decisions.append(ArchiveDecision(
            memory_id=str(entry.id),
            title=entry.title,
            rule=RULE_UNREACHED,
            reason=(
                f"active but not included in a prompt for {int(age)} days while this "
                f"agent was answering — it loses the {UNREACHED_AFTER_DAYS}-day context "
                "budget race to higher-priority entries, so it costs a slot in your "
                "memory list and reaches the agent never. Archived; restore it by "
                "activating it again."
            ),
        ))

    return decisions


async def sweep_agent(
    db: AsyncSession, agent_id: str, *, now: datetime | None = None, dry_run: bool = False,
) -> dict:
    now = now or utc_now()
    entries = await list_for_agent(db, agent_id)
    decisions = select_for_auto_archive(entries, now=now)

    if not dry_run:
        for decision in decisions:
            await archive(
                db,
                decision.memory_id,
                agent_id=agent_id,
                archived_by=SYSTEM_ACTOR,
                reason=decision.reason,
            )

    if decisions:
        logger.info(
            "Agent %s memory sweep: archived %d (%d unreviewed, %d unreached)%s.",
            agent_id,
            len(decisions),
            sum(1 for d in decisions if d.rule == RULE_UNREVIEWED),
            sum(1 for d in decisions if d.rule == RULE_UNREACHED),
            " [dry run]" if dry_run else "",
        )
    elif not _agent_was_answering(entries, now) and any(
        e.status == "active" for e in entries
    ):
        logger.info(
            "Agent %s memory sweep: active entries left alone — nothing has been "
            "included in a prompt for over %d days, so inclusion timestamps say "
            "the agent was idle, not that its memory is stale.",
            agent_id, AGENT_ACTIVE_WITHIN_DAYS,
        )

    return {
        "agent_id": agent_id,
        "archived": [
            {"id": d.memory_id, "title": d.title, "rule": d.rule, "reason": d.reason}
            for d in decisions
        ],
        "dry_run": dry_run,
    }
