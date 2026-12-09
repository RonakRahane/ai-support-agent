from __future__ import annotations

from arq import cron
from arq.worker import func

from app.core.improvement.fix_impact import MEASURE_IMPACT, measure_impact_job
from app.core.improvement.recheck import RECHECK_ANSWERS, RECHECK_TIMEOUT_S, recheck_job
from app.core.improvement.replay import job_timeout_s as replay_job_timeout_s
from app.workers.heartbeat_jobs import HEARTBEAT, heartbeat_job
from app.workers.improvement_jobs import (
    draft_from_reply_job,
    learn_from_ticket_job,
    sweep_gaps_job,
    sweep_recent_gaps_job,
    test_suggestion_job,
    verify_gap_job,
)
from app.workers.ingestion_jobs import generate_qa_job, ingest_source_job
from app.workers.jobs import (
    DRAFT_FROM_REPLY,
    GENERATE_QA,
    INGEST_SOURCE,
    LEARN_FROM_TICKET,
    PING,
    SCORE_SENTIMENT,
    SWEEP_GAPS,
    SWEEP_LEDGER_INTEGRITY,
    SWEEP_MEMORY,
    SWEEP_RECENT_GAPS,
    SWEEP_SENTIMENT,
    SWEEP_SHOPIFY_HEALTH,
    SWEEP_SHOPIFY_KNOWLEDGE,
    SWEEP_STRANDED,
    SWEEP_TRACE_RETENTION,
    SYNC_SHOPIFY_KNOWLEDGE,
    TEST_SUGGESTION,
    VERIFY_GAP,
    NOTIFY_ESCALATION,
)
from app.workers.notification_jobs import notify_escalation_job
from app.workers.maintenance_jobs import (
    sweep_ledger_integrity_job,
    sweep_memory_job,
    sweep_trace_retention_job,
)
from app.workers.runner import MAX_TRIES, once_a_day, ping
from app.workers.sentiment_jobs import score_sentiment_job, sweep_sentiment_job
from app.workers.shopify_jobs import (
    sweep_shopify_health_job,
    sweep_shopify_knowledge_job,
    sync_shopify_knowledge_job,
)
from app.workers.stranded_jobs import sweep_stranded_job

INGEST_TIMEOUT_SECONDS = 20 * 60

VERIFY_TIMEOUT_SECONDS = 180

QA_TIMEOUT_SECONDS = 360

SENTIMENT_TIMEOUT_SECONDS = 60

SHOPIFY_HEALTH_TIMEOUT_SECONDS = 120

SHOPIFY_KNOWLEDGE_TIMEOUT_SECONDS = 300

IMPACT_TIMEOUT_SECONDS = 600


FUNCTIONS = [
    func(ingest_source_job, name=INGEST_SOURCE, timeout=INGEST_TIMEOUT_SECONDS),
    func(generate_qa_job, name=GENERATE_QA, timeout=QA_TIMEOUT_SECONDS),
    func(learn_from_ticket_job, name=LEARN_FROM_TICKET),
    func(draft_from_reply_job, name=DRAFT_FROM_REPLY),
    func(test_suggestion_job, name=TEST_SUGGESTION, timeout=replay_job_timeout_s()),
    func(verify_gap_job, name=VERIFY_GAP, timeout=VERIFY_TIMEOUT_SECONDS),
    func(sweep_gaps_job, name=SWEEP_GAPS),
    func(sweep_stranded_job, name=SWEEP_STRANDED),
    func(sweep_memory_job, name=SWEEP_MEMORY, timeout=300),
    func(score_sentiment_job, name=SCORE_SENTIMENT, timeout=SENTIMENT_TIMEOUT_SECONDS),
    func(sweep_sentiment_job, name=SWEEP_SENTIMENT, timeout=SENTIMENT_TIMEOUT_SECONDS),
    func(
        sweep_shopify_health_job,
        name=SWEEP_SHOPIFY_HEALTH,
        timeout=SHOPIFY_HEALTH_TIMEOUT_SECONDS,
    ),
    func(
        sync_shopify_knowledge_job,
        name=SYNC_SHOPIFY_KNOWLEDGE,
        timeout=SHOPIFY_KNOWLEDGE_TIMEOUT_SECONDS,
    ),
    func(
        sweep_shopify_knowledge_job,
        name=SWEEP_SHOPIFY_KNOWLEDGE,
        timeout=SHOPIFY_KNOWLEDGE_TIMEOUT_SECONDS,
    ),
    func(sweep_recent_gaps_job, name=SWEEP_RECENT_GAPS),
    func(measure_impact_job, name=MEASURE_IMPACT, timeout=IMPACT_TIMEOUT_SECONDS),
    func(recheck_job, name=RECHECK_ANSWERS, timeout=RECHECK_TIMEOUT_S),
    func(notify_escalation_job, name=NOTIFY_ESCALATION, timeout=30),
    func(ping, name=PING),
]


def _scheduled(coroutine, **schedule):
    # arq's cron() defaults to one try, which would refuse _guarded's backoff retry and skip the failure list.
    return cron(coroutine, max_tries=MAX_TRIES, **schedule)


def _daily(coroutine, *, name: str, hour: int, minute: int, **schedule):
    """Planned for hour:minute and offered again at that minute every later hour of the day, run once a day."""
    return _scheduled(
        once_a_day(coroutine, name=name), name=name, hour=set(range(hour, 24)), minute={minute}, second=0,
        unique=True, **schedule,
    )


CRON_JOBS = [
    _scheduled(
        heartbeat_job,
        name=HEARTBEAT,
        minute=set(range(0, 60, 5)),
        second=30,
        run_at_startup=True,
        unique=True,
        timeout=30,
    ),
    _scheduled(
        sweep_stranded_job,
        name=SWEEP_STRANDED,
        minute={0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55},
        second=0,
        run_at_startup=True,
        unique=True,
        timeout=300,
    ),
    _scheduled(
        sweep_sentiment_job,
        name=SWEEP_SENTIMENT,
        second=0,
        run_at_startup=True,
        unique=True,
        timeout=SENTIMENT_TIMEOUT_SECONDS,
    ),
    _daily(sweep_memory_job, name=SWEEP_MEMORY, hour=3, minute=17, timeout=300),
    _daily(sweep_trace_retention_job, name=SWEEP_TRACE_RETENTION, hour=3, minute=41, timeout=900),
    _daily(sweep_ledger_integrity_job, name=SWEEP_LEDGER_INTEGRITY, hour=2, minute=53, timeout=900),
    _scheduled(
        sweep_shopify_health_job,
        name=SWEEP_SHOPIFY_HEALTH,
        minute={0, 15, 30, 45},
        second=0,
        run_at_startup=True,
        unique=True,
        timeout=SHOPIFY_HEALTH_TIMEOUT_SECONDS,
    ),
    _daily(
        sweep_shopify_knowledge_job, name=SWEEP_SHOPIFY_KNOWLEDGE, hour=4, minute=41,
        timeout=SHOPIFY_KNOWLEDGE_TIMEOUT_SECONDS,
    ),
    _scheduled(
        sweep_recent_gaps_job,
        name=SWEEP_RECENT_GAPS,
        minute={23},
        second=0,
        unique=True,
    ),
    _daily(measure_impact_job, name=MEASURE_IMPACT, hour=5, minute=7, timeout=IMPACT_TIMEOUT_SECONDS),
    _daily(recheck_job, name=RECHECK_ANSWERS, hour=4, minute=11, timeout=RECHECK_TIMEOUT_S),
]
