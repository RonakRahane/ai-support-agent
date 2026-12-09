from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from pydantic import ValidationError

from app.api.routes.agents import AgentUpdateRequest
from app.workers.notification_jobs import notify_escalation_job
from app.core.inbox.email_alerts import (
    EscalationEmailRetryableError,
    build_escalation_email_payload,
    resolve_escalation_recipient,
    send_escalation_email,
)


def _agent(*, enabled: bool = True, email: str | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        id="agent_123",
        name="Acme Support",
        escalation_alerts_enabled=enabled,
        escalation_email=email,
    )


def _user(*, email: str | None = "owner@acme.com", verified: bool = True) -> SimpleNamespace:
    return SimpleNamespace(id="user_1", email=email, email_verified=verified)


def _escalation() -> SimpleNamespace:
    return SimpleNamespace(
        ticket_id="ESC-ABC123",
        priority="high",
        reason="No shipping policy found.",
        reason_code="knowledge_gap",
        context={"query": "Do you ship to <Canada>?"},
    )


def _mock_db(row) -> AsyncMock:
    result = MagicMock()
    result.first.return_value = row
    db = AsyncMock()
    db.execute.return_value = result
    return db


def test_resolve_recipient_prefers_custom_email():
    assert resolve_escalation_recipient(_agent(email=" support@acme.com "), _user()) == "support@acme.com"


def test_resolve_recipient_falls_back_to_signup_email():
    assert resolve_escalation_recipient(_agent(email=None), _user(email="owner@acme.com", verified=True)) == "owner@acme.com"
    assert resolve_escalation_recipient(_agent(email="   "), _user(email="owner@acme.com", verified=False)) == "owner@acme.com"


def test_resolve_recipient_skips_internal_placeholder_email():
    assert resolve_escalation_recipient(_agent(email=None), _user(email="user_1@user.internal", verified=False)) is None


def test_resolve_recipient_respects_disabled_toggle():
    assert resolve_escalation_recipient(_agent(enabled=False, email="support@acme.com"), _user()) is None


def test_build_payload_escapes_html_and_includes_ticket_link():
    payload = build_escalation_email_payload(
        ticket_id="ESC-1",
        agent_id="agent_1",
        agent_name="Acme <Store>",
        priority="high",
        reason="Missing <policy>",
        reason_code="knowledge_gap",
        query="Ship to <Canada>?",
        recipient="support@acme.com",
        from_email="Questo <alerts@questo.app>",
        dashboard_base_url="https://app.questo.app/",
    )
    assert payload["to"] == ["support@acme.com"]
    assert payload["from"] == "Questo <alerts@questo.app>"
    assert "ESC-1" in payload["subject"]
    assert "<Store>" not in payload["html"]
    assert "&lt;Store&gt;" in payload["html"]
    assert "&lt;Canada&gt;" in payload["html"]
    assert "https://app.questo.app/agents/agent_1/activity?ticket=ESC-1" in payload["html"]
    assert "https://app.questo.app/agents/agent_1/activity?ticket=ESC-1" in payload["text"]
    assert "https://app.questo.app/agents/agent_1/settings" in payload["html"]
    assert "src='cid:questo-banner'" in payload["html"]
    assert "src='cid:questo-logo'" in payload["html"]
    cids = {att["content_id"]: att["filename"] for att in payload["attachments"]}
    assert cids == {
        "questo-banner": "questo-banner-orange.jpg",
        "questo-logo": "questo-logo-light.png",
    }


@pytest.mark.asyncio
async def test_send_escalation_email_noop_when_unconfigured(monkeypatch):
    monkeypatch.setattr(
        "app.core.inbox.email_alerts.get_settings",
        lambda: SimpleNamespace(
            ESCALATION_EMAIL_ALERTS_ENABLED=True,
            RESEND_API_KEY="",
            ALERT_FROM_EMAIL="",
            DASHBOARD_BASE_URL="",
        ),
    )
    db = _mock_db((_escalation(), _agent(), _user()))
    sent = await send_escalation_email(db, "ESC-ABC123")
    assert sent is False
    db.execute.assert_not_called()


@pytest.mark.asyncio
async def test_send_escalation_email_posts_to_resend(monkeypatch):
    monkeypatch.setattr(
        "app.core.inbox.email_alerts.get_settings",
        lambda: SimpleNamespace(
            ESCALATION_EMAIL_ALERTS_ENABLED=True,
            RESEND_API_KEY="re_test_123",
            ALERT_FROM_EMAIL="Questo <alerts@questo.app>",
            DASHBOARD_BASE_URL="https://app.questo.app",
        ),
    )
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("authorization")
        captured["idem"] = request.headers.get("idempotency-key")
        captured["body"] = json.loads(request.content.decode())
        return httpx.Response(200, json={"id": "email_1"})

    db = _mock_db((_escalation(), _agent(), _user()))
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        sent = await send_escalation_email(db, "ESC-ABC123", client=client)

    assert sent is True
    assert captured["url"] == "https://api.resend.com/emails"
    assert captured["auth"] == "Bearer re_test_123"
    assert captured["idem"] == "notify_escalation:ESC-ABC123"
    assert captured["body"]["to"] == ["owner@acme.com"]


@pytest.mark.asyncio
@pytest.mark.parametrize("status_code", [429, 500, 503])
async def test_send_escalation_email_retries_on_transient_status(monkeypatch, status_code):
    monkeypatch.setattr(
        "app.core.inbox.email_alerts.get_settings",
        lambda: SimpleNamespace(
            ESCALATION_EMAIL_ALERTS_ENABLED=True,
            RESEND_API_KEY="re_test_123",
            ALERT_FROM_EMAIL="Questo <alerts@questo.app>",
            DASHBOARD_BASE_URL="",
        ),
    )
    db = _mock_db((_escalation(), _agent(), _user()))
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(status_code))
    ) as client:
        with pytest.raises(EscalationEmailRetryableError):
            await send_escalation_email(db, "ESC-ABC123", client=client)


@pytest.mark.asyncio
async def test_send_escalation_email_does_not_retry_400(monkeypatch):
    monkeypatch.setattr(
        "app.core.inbox.email_alerts.get_settings",
        lambda: SimpleNamespace(
            ESCALATION_EMAIL_ALERTS_ENABLED=True,
            RESEND_API_KEY="re_test_123",
            ALERT_FROM_EMAIL="Questo <alerts@questo.app>",
            DASHBOARD_BASE_URL="",
        ),
    )
    db = _mock_db((_escalation(), _agent(), _user()))
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(400))
    ) as client:
        assert await send_escalation_email(db, "ESC-ABC123", client=client) is False


def test_agent_update_request_normalises_blank_escalation_email():
    req = AgentUpdateRequest(escalation_email="   ")
    assert req.escalation_email is None
    assert "escalation_email" in req.model_fields_set

    with pytest.raises(ValidationError):
        AgentUpdateRequest(escalation_email="not-an-email")


@pytest.mark.asyncio
async def test_notify_escalation_job_calls_session_factory_and_sends(monkeypatch):
    fake_db = MagicMock()
    cm = AsyncMock()
    cm.__aenter__.return_value = fake_db
    cm.__aexit__.return_value = None
    factory = MagicMock(return_value=cm)

    monkeypatch.setattr("app.workers.notification_jobs._session_factory", lambda: factory)
    send_mock = AsyncMock(return_value=True)
    monkeypatch.setattr("app.workers.notification_jobs.send_escalation_email", send_mock)

    async def fake_guarded(ctx, *, name, kind, ref, work):
        return await work()

    monkeypatch.setattr("app.workers.notification_jobs._guarded", fake_guarded)

    result = await notify_escalation_job({"job_id": "notify_escalation:ESC-1"}, "ESC-1")
    assert result == "sent"
    factory.assert_called_once_with()
    send_mock.assert_awaited_once_with(fake_db, "ESC-1")

