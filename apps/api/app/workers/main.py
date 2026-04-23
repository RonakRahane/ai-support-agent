from __future__ import annotations

import logging

from arq.connections import RedisSettings

from app.core.observability.error_tracking import init_error_tracking
from app.workers.jobs import HEALTH_CHECK_INTERVAL_SECONDS
from app.workers.runner import JOB_TIME_LIMITS, MAX_TRIES
from app.workers.schedule import CRON_JOBS, FUNCTIONS

logger = logging.getLogger(__name__)


# Under the container's stop_grace_period, or the runtime kills a job mid-drain; cancelled jobs are re-queued.
JOB_COMPLETION_WAIT = 30

# Bounded by the DB pool, since every job holds a session for its whole run: raise both together.
MAX_CONCURRENT_JOBS = 4


def configure_worker_logging() -> None:
    from app.config import get_settings
    from app.core.observability.logging import configure_logging

    settings = get_settings()
    configure_logging(level=settings.LOG_LEVEL, json_output=settings.is_production)


ARQ_LOG_CONFIG: dict = {
    "version": 1,
    "disable_existing_loggers": False,
    "loggers": {"arq": {"level": "INFO", "handlers": [], "propagate": True}},
}


def route_arq_logs_through_root() -> None:
    arq_logger = logging.getLogger("arq")
    for handler in arq_logger.handlers[:]:
        arq_logger.removeHandler(handler)
    arq_logger.propagate = True


async def bind_job_context(ctx: dict) -> None:
    from app.core.observability.logging import bind_context

    bind_context(job_id=ctx.get("job_id"), job_try=ctx.get("job_try"))


configure_worker_logging()
init_error_tracking("worker")


async def startup(ctx: dict) -> None:
    from app.config import get_settings
    from app.db.base import check_db_schema

    route_arq_logs_through_root()
    settings = get_settings()
    revision = await check_db_schema()
    logger.info(
        "Worker starting: env=%s redis=%s migration=%s concurrency=%d max_tries=%d",
        settings.APP_ENV,
        settings.REDIS_URL.rsplit("@", 1)[-1],
        revision or "UNKNOWN",
        MAX_CONCURRENT_JOBS,
        MAX_TRIES,
    )
    if revision is None:
        logger.error(
            "Worker could not reach the database at startup; jobs will retry their "
            "own connections."
        )


async def shutdown(ctx: dict) -> None:
    from app.workers.jobs import close_queue

    await close_queue()
    logger.info("Worker stopped.")


def _redis_settings() -> RedisSettings:
    from app.config import get_settings

    return RedisSettings.from_dsn(get_settings().REDIS_URL)


class WorkerSettings:
    functions = FUNCTIONS
    cron_jobs = CRON_JOBS

    redis_settings = _redis_settings()
    on_startup = startup
    on_shutdown = shutdown
    on_job_start = bind_job_context

    max_jobs = MAX_CONCURRENT_JOBS
    job_timeout = 300
    max_tries = MAX_TRIES
    # Re-queues a job cancelled by SIGTERM instead of recording a failure; backoff comes from runner._guarded.
    retry_jobs = True
    job_completion_wait = JOB_COMPLETION_WAIT
    health_check_interval = HEALTH_CHECK_INTERVAL_SECONDS
    keep_result = 3600


def _time_limits() -> dict[str, float]:
    limits = {f.name: f.timeout_s or WorkerSettings.job_timeout for f in WorkerSettings.functions}
    limits.update({c.name: c.timeout_s or WorkerSettings.job_timeout for c in WorkerSettings.cron_jobs})
    return limits


JOB_TIME_LIMITS.update(_time_limits())
