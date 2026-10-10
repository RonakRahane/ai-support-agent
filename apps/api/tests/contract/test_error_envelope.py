from __future__ import annotations

import pytest

from app.core.observability.logging import REQUEST_ID_HEADER

pytestmark = pytest.mark.asyncio


async def test_unknown_route_returns_the_error_envelope(client):
    response = await client.get("/api/v1/definitely-not-a-route")

    assert response.status_code == 404
    body = response.json()
    assert "error" in body, f"expected the error envelope, got {body}"
    assert body["error"]["code"] == "not_found"
    assert isinstance(body["error"]["message"], str)


async def test_every_response_carries_a_request_id(client):
    response = await client.get("/health")

    assert REQUEST_ID_HEADER in response.headers
    assert response.headers[REQUEST_ID_HEADER].startswith("req_")


async def test_inbound_request_id_is_honoured(client):
    supplied = "req_from_the_caller_123"
    response = await client.get("/health", headers={REQUEST_ID_HEADER: supplied})

    assert response.headers[REQUEST_ID_HEADER] == supplied


async def test_validation_failure_is_422_with_field_detail(client, authenticate):
    authenticate("user_contract_test")
    response = await client.post("/api/v1/chat/", json={"wrong_field": "value"})

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert "message" in body["error"]


async def test_error_body_never_leaks_internals(client):
    response = await client.get("/api/v1/definitely-not-a-route")
    message = response.json()["error"]["message"]

    for leak in ("Traceback", "/Users/", "app.api", ".py", "sqlalchemy", "asyncpg"):
        assert leak not in message, f"error message leaked {leak!r}: {message}"


async def test_health_reports_dependencies(client, db, monkeypatch):
    from app.api.routes import health

    # The probe opens its own session; here it gets the test's, which is open on this event loop.
    class _Session:
        async def __aenter__(self):
            return db

        async def __aexit__(self, *exc_info):
            return False

    monkeypatch.setattr(health, "get_session_factory", lambda: (lambda: _Session()))
    health.reset_probe_state()

    response = await client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["checks"]["database"]["status"] == "ok"
    assert body["status"] in ("ok", "degraded"), "degraded only when Redis is down"
    assert "features" in body
