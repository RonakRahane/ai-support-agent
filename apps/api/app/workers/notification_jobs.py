from __future__ import annotations

import logging

from app.core.inbox.email_alerts import send_escalation_email
from app.workers.jobs import NOTIFY_ESCALATION
from app.workers.runner import _guarded, _session_factory

logger = logging.getLogger(__name__)


async def notify_escalation_job(
    ctx: dict,
    ticket_id: str,
    *,
    client_ip_hash: str | None = None,
) -> str:
    async def _run() -> str:
        async with _session_factory()() as db:
            sent = await send_escalation_email(
                db, ticket_id, client_ip_hash=client_ip_hash
            )
        return "sent" if sent else "skipped"

    return await _guarded(
        ctx,
        name=NOTIFY_ESCALATION,
        kind="escalation_alert",
        ref=ticket_id,
        work=_run,
    )

