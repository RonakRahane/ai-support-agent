from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache.layer import CACHE_VERSION, cached_json
from app.core.improvement.question_groups import question_groups
from app.core.improvement.readings import _CUSTOMER, rate
from app.core.time import as_utc, utc_now, zone_or_utc
from app.db.models import User

HANDLED, HANDED_OFF, COMPLAINT, OTHER = "handled", "handed_off", "complaint", "other"

TREND_WEEKS = 12
CALIBRATION_WINDOW_DAYS = 90
MAX_CALIBRATION_RUNS = 5000
MIN_CALIBRATED = 50
BUCKETS: tuple[tuple[float, float], ...] = (
    (0.0, 0.5), (0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 1.0),
)
MEASURE_TTL_SECONDS = 60


def classify(*, answered: bool, escalated: bool, ticket: bool, complaint: bool) -> str:
    if escalated or ticket:
        return HANDED_OFF
    if complaint:
        return COMPLAINT
    if answered:
        return HANDLED
    return OTHER


def summarise(outcomes: Counter) -> dict:
    counts = {key: int(outcomes.get(key, 0)) for key in (HANDLED, HANDED_OFF, COMPLAINT, OTHER)}
    decided = counts[HANDLED] + counts[HANDED_OFF] + counts[COMPLAINT]
    return {**counts, "rate": rate(counts[HANDLED], decided)}


def week_start(moment: datetime, tz: ZoneInfo) -> date:
    local = as_utc(moment).astimezone(tz).date()
    return local - timedelta(days=local.weekday())


def bucket_index(confidence: float) -> int:
    for index, (low, high) in enumerate(BUCKETS):
        if confidence < high or index == len(BUCKETS) - 1:
            return index if confidence >= low else 0
    return len(BUCKETS) - 1


def calibration(samples: list[tuple[float, bool]]) -> dict:
    grouped: list[list[tuple[float, bool]]] = [[] for _ in BUCKETS]
    for confidence, bad in samples:
        grouped[bucket_index(max(0.0, min(1.0, float(confidence))))].append((confidence, bad))

    buckets, weighted_gap = [], 0.0
    total = len(samples)
    for (low, high), rows in zip(BUCKETS, grouped):
        answers = len(rows)
        bad = sum(1 for _, is_bad in rows if is_bad)
        mean = round(sum(c for c, _ in rows) / answers, 3) if answers else None
        buckets.append({
            "low": low, "high": high, "answers": answers, "bad": bad,
            "bad_rate": rate(bad, answers), "mean_confidence": mean,
        })
        if answers:
            held_up = (answers - bad) / answers
            weighted_gap += answers / total * abs(mean - held_up)
    return {
        "labelled": total,
        "enough_data": total >= MIN_CALIBRATED,
        "error": round(weighted_gap, 3) if total else None,
        "buckets": buckets,
    }


async def _timezone(db: AsyncSession, user_id: str) -> ZoneInfo:
    return zone_or_utc((await db.execute(select(User.display_timezone).where(User.id == user_id))).scalar())


async def handled_by_ai(db: AsyncSession, *, user_id: str, agent_id: str, tz: ZoneInfo, now: datetime) -> dict:
    this_week = week_start(now, tz)
    first_week = this_week - timedelta(weeks=TREND_WEEKS - 1)
    since = datetime.combine(first_week, datetime.min.time(), tzinfo=tz)
    since = min(since, now - timedelta(days=30))

    rows = (
        await db.execute(
            text(
                f"""
                WITH runs AS (
                    SELECT r.conversation_id,
                           bool_or(r.outcome = 'answered')  AS answered,
                           bool_or(r.outcome = 'escalated') AS escalated,
                           min(r.created_at)                AS first_at
                    FROM agent_runs r
                    WHERE r.user_id = :user_id AND r.agent_id = :agent_id
                      AND r.created_at >= :since AND {_CUSTOMER}
                    GROUP BY r.conversation_id
                )
                SELECT runs.first_at, runs.answered, runs.escalated,
                       EXISTS (SELECT 1 FROM escalations e
                               WHERE e.conversation_id = runs.conversation_id
                                 AND e.user_id = :user_id) AS ticket,
                       EXISTS (SELECT 1 FROM answer_feedback f
                               JOIN agent_runs fr ON fr.id = f.agent_run_id
                               WHERE fr.conversation_id = runs.conversation_id
                                 AND f.user_id = :user_id AND f.rating = 'down') AS complaint
                FROM runs
                """
            ),
            {"user_id": user_id, "agent_id": agent_id, "since": since},
        )
    ).all()

    last_7, last_30 = Counter(), Counter()
    weekly: dict[date, Counter] = {first_week + timedelta(weeks=i): Counter() for i in range(TREND_WEEKS)}
    for row in rows:
        outcome = classify(answered=bool(row.answered), escalated=bool(row.escalated),
                           ticket=bool(row.ticket), complaint=bool(row.complaint))
        started = as_utc(row.first_at)
        if started >= now - timedelta(days=7):
            last_7[outcome] += 1
        if started >= now - timedelta(days=30):
            last_30[outcome] += 1
        week = week_start(started, tz)
        if week in weekly:
            weekly[week][outcome] += 1

    return {
        "last_7_days": summarise(last_7),
        "last_30_days": summarise(last_30),
        "weekly": [{"week_start": week.isoformat(), **summarise(counts)} for week, counts in weekly.items()],
    }


async def calibration_samples(
    db: AsyncSession, *, user_id: str, agent_id: str, now: datetime,
) -> list[tuple[float, bool]]:
    rows = (
        await db.execute(
            text(
                f"""
                SELECT r.confidence_score AS confidence,
                       (EXISTS (SELECT 1 FROM answer_feedback f
                                WHERE f.agent_run_id = r.id AND f.rating = 'down')
                        OR EXISTS (SELECT 1 FROM escalations e
                                   WHERE e.conversation_id = r.conversation_id
                                     AND e.user_id = :user_id AND e.created_at > r.created_at)
                        OR EXISTS (SELECT 1 FROM agent_runs later
                                   WHERE later.conversation_id = r.conversation_id
                                     AND later.outcome = 'escalated'
                                     AND later.created_at > r.created_at)) AS bad
                FROM agent_runs r
                WHERE r.user_id = :user_id AND r.agent_id = :agent_id
                  AND r.created_at >= :since AND {_CUSTOMER}
                  AND r.outcome = 'answered' AND r.confidence_score IS NOT NULL
                ORDER BY r.created_at DESC
                LIMIT :limit
                """
            ),
            {"user_id": user_id, "agent_id": agent_id,
             "since": now - timedelta(days=CALIBRATION_WINDOW_DAYS), "limit": MAX_CALIBRATION_RUNS},
        )
    ).all()
    return [(float(row.confidence), bool(row.bad)) for row in rows]


async def confidence_check(db: AsyncSession, *, user_id: str, agent_id: str, now: datetime) -> dict:
    samples = await calibration_samples(db, user_id=user_id, agent_id=agent_id, now=now)
    return {"window_days": CALIBRATION_WINDOW_DAYS, **calibration(samples)}


async def measure(db: AsyncSession, *, user_id: str, agent_id: str) -> dict:
    async def compute() -> dict:
        now = utc_now()
        tz = await _timezone(db, user_id)
        return {
            "computed_at": now.isoformat(),
            "handled": await handled_by_ai(db, user_id=user_id, agent_id=agent_id, tz=tz, now=now),
            "questions": await question_groups(db, user_id=user_id, agent_id=agent_id, now=now),
            "calibration": await confidence_check(db, user_id=user_id, agent_id=agent_id, now=now),
        }

    return await cached_json(measure_key(agent_id), ttl=MEASURE_TTL_SECONDS, compute=compute)


def measure_key(agent_id: str) -> str:
    return f"{CACHE_VERSION}:improvement:measure:{agent_id}"
