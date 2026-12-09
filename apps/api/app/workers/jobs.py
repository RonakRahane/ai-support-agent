from __future__ import annotations

import logging
import time
from dataclasses import asdict
from typing import Any

from arq.connections import ArqRedis, RedisSettings, create_pool
from arq.constants import default_queue_name, health_check_key_suffix

from app.core.knowledge.ingest_job import IngestionJob
from app.core.memory.short_term import _get_redis

logger = logging.getLogger(__name__)


INGEST_SOURCE = "ingest_source"
GENERATE_QA = "generate_qa"
LEARN_FROM_TICKET = "learn_from_ticket"
DRAFT_FROM_REPLY = "draft_from_reply"
TEST_SUGGESTION = "test_suggestion"
VERIFY_GAP = "verify_gap"
SWEEP_GAPS = "sweep_gaps"
SWEEP_RECENT_GAPS = "sweep_recent_gaps"
SWEEP_STRANDED = "sweep_stranded"
SWEEP_MEMORY = "sweep_memory"
SCORE_SENTIMENT = "score_sentiment"
SWEEP_SENTIMENT = "sweep_sentiment"
SWEEP_SHOPIFY_HEALTH = "sweep_shopify_health"
SYNC_SHOPIFY_KNOWLEDGE = "sync_shopify_knowledge"
SWEEP_SHOPIFY_KNOWLEDGE = "sweep_shopify_knowledge"
NOTIFY_ESCALATION = "notify_escalation"
PING = "ping"


HEALTH_CHECK_INTERVAL_SECONDS = 30


_pool: ArqRedis | None = None


async def get_queue() -> ArqRedis:
    global _pool
    if _pool is None:
        from app.config import get_settings

        _pool = await create_pool(RedisSettings.from_dsn(get_settings().REDIS_URL))
    return _pool


async def close_queue() -> None:
    global _pool
    if _pool is not None:
        await _pool.aclose()
        _pool = None


def worker_health_key() -> str:
    return default_queue_name + health_check_key_suffix


_worker_seen: bool | None = None


async def worker_is_alive() -> bool:
    global _worker_seen
    alive = bool(await _get_redis().exists(worker_health_key()))
    if alive != _worker_seen:
        if alive:
            logger.info("A job worker is alive; background work is being queued to it.")
        else:
            logger.warning(
                "No job worker has checked in (%s absent). Background work that "
                "has an inline fallback will run on the request; work that does not "
                "(sentiment scoring, Shopify sync, the sweeps) will not run until a "
                "worker starts. Start one with: uv run arq app.workers.main.WorkerSettings",
                worker_health_key(),
            )
        _worker_seen = alive
    return alive


async def _enqueue(name: str, *args: Any, job_id: str, **kwargs: Any) -> str | None:
    try:
        # None means nothing was queued and the caller runs the work inline; a duplicate job id returns the id instead.
        if not await worker_is_alive():
            return None
        queue = await get_queue()
        job = await queue.enqueue_job(name, *args, _job_id=job_id, **kwargs)
    except Exception:
        logger.exception("Could not enqueue %s (%s); nothing was scheduled.", name, job_id)
        return None

    if job is None:
        logger.info("Job %s is already queued or recently ran; not scheduling again.", job_id)
        return job_id

    logger.info("Enqueued %s as %s.", name, job_id)
    return job.job_id


async def enqueue_ingestion(job: IngestionJob) -> str | None:
    """Keyed ingest:{source_id} so duplicates collapse; a re-index uses reindex:{source_id}:{run} or arq refuses it."""
    return await _enqueue(INGEST_SOURCE, asdict(job), job_id=ingestion_job_id(job))


def ingestion_job_id(job: IngestionJob) -> str:
    if job.reindex_run:
        return f"reindex:{job.source_id}:{job.reindex_run}"
    return f"ingest:{job.source_id}"


async def enqueue_qa_generation(
    *, source_id: str, user_id: str, agent_id: str, run: str | None = None,
) -> str | None:
    """Keyed by source and second so a double click or retry collapses; a plain key would hit _guarded's done marker."""
    return await _enqueue(
        GENERATE_QA,
        job_id=qa_generation_job_id(source_id, run),
        source_id=str(source_id),
        user_id=user_id,
        agent_id=agent_id,
    )


def qa_generation_job_id(source_id: str, run: str | None = None) -> str:
    return f"qa:{source_id}:{run or int(time.time())}"


async def enqueue_ticket_learning(
    *, user_id: str, agent_id: str, conversation_id: str, ticket_id: str, notes: str = "",
) -> str | None:
    return await _enqueue(
        LEARN_FROM_TICKET,
        job_id=f"learn:{ticket_id}",
        user_id=user_id,
        agent_id=agent_id,
        conversation_id=str(conversation_id),
        ticket_id=str(ticket_id),
        notes=notes or "",
    )


async def enqueue_reply_draft(*, user_id: str, message_id: str) -> str | None:
    return await _enqueue(
        DRAFT_FROM_REPLY,
        job_id=f"reply:{message_id}",
        user_id=user_id,
        message_id=str(message_id),
    )


async def enqueue_suggestion_test(
    *, user_id: str, agent_id: str, suggestion_id: str, requested_by: str, run: str,
) -> str | None:
    return await _enqueue(
        TEST_SUGGESTION,
        job_id=f"test:{suggestion_id}:{run}",
        user_id=user_id,
        agent_id=agent_id,
        suggestion_id=str(suggestion_id),
        requested_by=requested_by,
        run=run,
    )


async def enqueue_gap_verification(
    *, user_id: str, agent_id: str, gap_id: str, resolved_at: Any = None,
) -> str | None:
    stamp = int(resolved_at.timestamp()) if resolved_at is not None else int(time.time())
    return await _enqueue(
        VERIFY_GAP,
        job_id=f"verify:{gap_id}:{stamp}",
        user_id=user_id,
        agent_id=agent_id,
        gap_id=str(gap_id),
    )


async def enqueue_gap_sweep(*, user_id: str, agent_id: str) -> str | None:
    bucket = int(time.time() // 60)
    return await _enqueue(
        SWEEP_GAPS,
        job_id=f"sweep:{agent_id}:{bucket}",
        user_id=user_id,
        agent_id=agent_id,
    )


async def enqueue_sentiment_scan(
    *, user_id: str, agent_id: str, conversation_id: str,
) -> str | None:
    bucket = int(time.time() // 60)
    return await _enqueue(
        SCORE_SENTIMENT,
        job_id=f"sentiment:{conversation_id}:{bucket}",
        user_id=user_id,
        agent_id=agent_id,
        conversation_id=str(conversation_id),
    )


async def enqueue_shopify_knowledge_sync(*, connection_id: str) -> str | None:
    bucket = int(time.time() // 60)
    return await _enqueue(
        SYNC_SHOPIFY_KNOWLEDGE,
        job_id=f"shopify-knowledge:{connection_id}:{bucket}",
        connection_id=str(connection_id),
    )


async def enqueue_escalation_alert(
    ticket_id: str,
    *,
    client_ip_hash: str | None = None,
) -> str | None:
    """Keyed notify_escalation:{ticket_id} so each ticket sends at most one alert."""
    return await _enqueue(
        NOTIFY_ESCALATION,
        ticket_id,
        client_ip_hash=client_ip_hash,
        job_id=f"notify_escalation:{ticket_id}",
    )


SWEEP_TRACE_RETENTION = "sweep_trace_retention"


SWEEP_LEDGER_INTEGRITY = "sweep_ledger_integrity"
