"""Transactional hand-off email alerts via Resend."""

from __future__ import annotations

import logging

from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.billing.limits import plan_slug_for
from app.core.inbox.email_alert_limits import (
    check_and_reserve_ip_alert,
    is_within_daily_alert_cap,
    record_daily_alert_sent,
    resolve_daily_limit,
)
from app.core.inbox.email_template import build_escalation_email_payload
from app.db.models import Agent, Escalation, User

logger = logging.getLogger(__name__)

RESEND_EMAILS_URL = "https://api.resend.com/emails"
_REQUEST_TIMEOUT_SECONDS = 10.0


class EscalationEmailRetryableError(RuntimeError):
    """Transient delivery failure that should be retried by the worker."""


def resolve_escalation_recipient(agent: Agent, user: User | None) -> str | None:
    """Return the alert recipient: custom agent email, else real account signup email."""
    if not getattr(agent, "escalation_alerts_enabled", True):
        return None
    custom = getattr(agent, "escalation_email", None)
    if isinstance(custom, str) and custom.strip():
        return custom.strip()
    if user is not None and isinstance(user.email, str):
        signup_email = user.email.strip()
        if signup_email and not signup_email.lower().endswith("@user.internal"):
            return signup_email
    return None


async def send_escalation_email(
    db: AsyncSession,
    ticket_id: str,
    *,
    client_ip_hash: str | None = None,
    client: httpx.AsyncClient | None = None,
    redis: Any = None,
) -> bool:
    """Send a hand-off alert email for ``ticket_id`` if configured and enabled.

    Returns ``True`` when an email was accepted by Resend, ``False`` on a clean no-op
    or non-retryable configuration error. Raises ``EscalationEmailRetryableError`` on
    transient provider/network failures so ``arq`` can retry with backoff.
    """
    settings = get_settings()
    if not settings.ESCALATION_EMAIL_ALERTS_ENABLED:
        logger.info("Hand-off email alerts globally disabled; skipping ticket %s.", ticket_id)
        return False
    api_key = settings.RESEND_API_KEY.strip()
    from_email = settings.ALERT_FROM_EMAIL.strip()
    if not api_key or not from_email:
        logger.info(
            "Hand-off email alert skipped for ticket %s: RESEND_API_KEY or ALERT_FROM_EMAIL not set.",
            ticket_id,
        )
        return False

    row = (
        await db.execute(
            select(Escalation, Agent, User)
            .join(Agent, Agent.id == Escalation.agent_id)
            .outerjoin(User, User.id == Escalation.user_id)
            .where(Escalation.ticket_id == ticket_id)
        )
    ).first()
    if row is None:
        logger.warning("Escalation %s not found; skipping email alert.", ticket_id)
        return False

    escalation, agent, user = row
    recipient = resolve_escalation_recipient(agent, user)
    if not recipient:
        logger.info(
            "Hand-off email alert skipped for ticket %s (agent=%s, alerts_enabled=%s, custom_email=%s).",
            ticket_id,
            agent.id,
            getattr(agent, "escalation_alerts_enabled", True),
            bool(getattr(agent, "escalation_email", None)),
        )
        return False

    plan_slug = await plan_slug_for(db, agent.user_id)
    daily_limit = resolve_daily_limit(plan_slug, settings.escalation_alert_daily_limits)
    if not await is_within_daily_alert_cap(agent.user_id, daily_limit, redis=redis):
        logger.info(
            "Hand-off email alert skipped for ticket %s: account %s reached daily cap (%s).",
            ticket_id,
            agent.user_id,
            daily_limit,
        )
        return False

    if not await check_and_reserve_ip_alert(
        agent.id, client_ip_hash, ticket_id=escalation.ticket_id, redis=redis
    ):
        logger.info(
            "Hand-off email alert skipped for ticket %s: IP cooldown active for agent %s.",
            ticket_id,
            agent.id,
        )
        return False

    context = escalation.context if isinstance(escalation.context, dict) else {}
    query = context.get("query")
    classification = context.get("classification")
    visitor_contact = (
        classification.get("contact") if isinstance(classification, dict) else None
    )
    payload = build_escalation_email_payload(
        ticket_id=escalation.ticket_id,
        agent_id=agent.id,
        agent_name=agent.name,
        priority=escalation.priority,
        reason=escalation.reason,
        reason_code=escalation.reason_code,
        query=str(query) if query else None,
        recipient=recipient,
        from_email=from_email,
        dashboard_base_url=settings.DASHBOARD_BASE_URL,
        reply_to=str(visitor_contact) if visitor_contact else None,
    )

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Idempotency-Key": f"notify_escalation:{escalation.ticket_id}",
    }

    owns_client = client is None
    http = client or httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS)
    try:
        try:
            response = await http.post(RESEND_EMAILS_URL, json=payload, headers=headers)
        except httpx.HTTPError as exc:
            raise EscalationEmailRetryableError(
                f"Resend request failed for {ticket_id}: {exc}"
            ) from exc

        if response.status_code == 429 or response.status_code >= 500:
            raise EscalationEmailRetryableError(
                f"Resend transient status {response.status_code} for {ticket_id}"
            )
        if response.status_code >= 400:
            logger.error(
                "Resend rejected hand-off alert for ticket %s (status=%s body=%s).",
                ticket_id,
                response.status_code,
                response.text[:300],
            )
            return False

        await record_daily_alert_sent(agent.user_id, redis=redis)
        logger.info("Sent hand-off email alert for ticket %s (agent=%s).", ticket_id, agent.id)
        return True
    finally:
        if owns_client:
            await http.aclose()

