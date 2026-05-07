from __future__ import annotations

from app.core.observability.signals import INFORMATIONAL, PLATFORM, signal

_OLDEST_READY_ALERT_SECONDS = 300


def worker_signals(queue: dict | None) -> list[dict]:
    if queue is None:
        return [signal(
            "worker_check_in_age_seconds", None, unit="seconds", scope=PLATFORM,
            meaning="Redis could not be read, so the job queue and the worker are unknown.",
            alert_when="Read Redis first.",
            breached=None,
        )]

    worker = queue["worker"]
    window = queue["check_in_every_seconds"] + 1
    if worker is None:
        check_in = signal(
            "worker_check_in_age_seconds", None, unit="seconds", scope=PLATFORM,
            meaning=f"No worker has checked in within {window} s. Work with an inline fallback runs on "
                    "the request; sentiment scoring, Shopify sync and the sweeps wait for a worker.",
            alert_when=f"No check-in within {window} s.",
            breached=True, runbook="worker-down",
        )
    else:
        check_in = signal(
            "worker_check_in_age_seconds", worker["age_seconds"], unit="seconds", scope=PLATFORM,
            meaning=f"The newest worker check-in; workers check in every {queue['check_in_every_seconds']} s. "
                    f"Since that worker started: {worker['completed']} jobs done, {worker['failed']} failed, "
                    f"{worker['retried']} retried.",
            alert_when=f"No check-in within {window} s.",
            breached=False, runbook="worker-down",
        )

    oldest = queue["oldest_ready_seconds"]
    return [
        check_in,
        signal(
            "jobs_waiting", queue["ready"], unit="jobs", scope=PLATFORM,
            meaning=f"Jobs due now and not yet picked up; {queue['scheduled']} more are scheduled for later "
                    f"and {queue['in_progress']} are running.",
            alert_when="Read with the oldest waiting job, which carries the alert.",
            breached=INFORMATIONAL,
        ),
        signal(
            "oldest_waiting_job_seconds", oldest, unit="seconds", scope=PLATFORM,
            meaning="How long the oldest job due now has been waiting.",
            alert_when=f"> {_OLDEST_READY_ALERT_SECONDS // 60} minutes: workers are saturated or stuck.",
            breached=oldest > _OLDEST_READY_ALERT_SECONDS if oldest is not None else False,
            runbook="worker-down",
        ),
        signal(
            "jobs_failed_for_good", queue["failed_for_good"], unit="jobs", scope=PLATFORM,
            meaning="Jobs kept in the failure list after their last try (newest 500), listed under Recent "
                    "failures.",
            alert_when="Read the list; each entry names the job and its error.",
            breached=INFORMATIONAL,
        ),
    ]
