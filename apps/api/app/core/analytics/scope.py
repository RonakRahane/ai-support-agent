"""Every dashboard number filters runs through the shared _WHERE here, so they all count the same runs."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.time import utc_now, zone_or_utc
from app.db.models import User

MAX_RANGE_DAYS = 1826

MAX_LIST_ROWS = 100


@dataclass(frozen=True)
class Scope:
    user_id: str
    agent_id: str | None
    since: datetime | None
    until: datetime
    timezone: str
    include_tests: bool = False
    # With include_tests, test runs count only from this instant, so messages match what credits charged.
    tests_since: datetime | None = None

    def params(self) -> dict:
        return {
            "user_id": self.user_id,
            "agent_id": self.agent_id,
            "since": self.since,
            "until": self.until,
            "tz": self.timezone,
            "include_tests": self.include_tests,
            "tests_since": self.tests_since,
        }


async def resolve_scope(
    db: AsyncSession,
    *,
    user_id: str,
    agent_id: str | None = None,
    days: int = 7,
    include_tests: bool = False,
    tests_since: datetime | None = None,
) -> Scope:
    if days < 0:
        raise ValueError("days cannot be negative")
    if days > MAX_RANGE_DAYS:
        raise ValueError(f"range exceeds the {MAX_RANGE_DAYS}-day maximum")

    tz = (
        await db.execute(select(User.display_timezone).where(User.id == user_id))
    ).scalar() or "UTC"

    until = utc_now()
    # N days = N calendar days in the account's zone, today included: start at local midnight N-1 days ago.
    since = _local_midnight_days_ago(until, days - 1, tz) if days > 0 else None

    return Scope(
        user_id=user_id, agent_id=agent_id, since=since, until=until, timezone=tz,
        include_tests=include_tests, tests_since=tests_since,
    )


def _local_midnight_days_ago(now: datetime, days_ago: int, tz_name: str) -> datetime:
    local = now.astimezone(zone_or_utc(tz_name))
    start = (local - timedelta(days=days_ago)).replace(hour=0, minute=0, second=0, microsecond=0)
    return start.astimezone(timezone.utc)


# Testing-tab runs are the merchant's own tests and never count; Playground runs do; NULL (old rows) counts.
_WHERE = """
    r.user_id = :user_id
    AND (CAST(:agent_id AS text) IS NULL OR r.agent_id = :agent_id)
    AND (CAST(:since AS timestamptz) IS NULL OR r.created_at >= :since)
    AND r.created_at <= :until
    AND (
        r.source IS NULL OR r.source != 'dashboard'
        OR (CAST(:include_tests AS boolean)
            AND r.runtime_type <> 'free_check'
            AND (CAST(:tests_since AS timestamptz) IS NULL OR r.created_at >= :tests_since))
    )
"""


# Test chats as the Testing tab lists them: dashboard chats with messages (fix checks leave empty ones).
TEST_CHATS = (
    "conversations.source = 'dashboard' AND EXISTS (SELECT 1 FROM messages m"
    " WHERE m.conversation_id = conversations.id AND conversations.user_id = :user_id)"
)


# Drafts that went through the checks; outcome is tested too because older rows set TRUE on hand-offs.
CHECKED_ANSWER = "(r.verification_passed IS FALSE OR (r.verification_passed IS TRUE AND r.outcome = 'answered'))"
PASSED_ANSWER = "(r.verification_passed IS TRUE AND r.outcome = 'answered')"


def percent(numerator, denominator) -> float | None:
    """A share in percent, one decimal; None when there is nothing to divide by, never a made-up 0."""
    return round((numerator or 0) / denominator * 100, 1) if denominator else None
