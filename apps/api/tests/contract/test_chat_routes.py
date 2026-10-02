from __future__ import annotations

import pytest
from tests.route_table import mounted_operations

RETIRED = [
    ("/api/v1/chat/stream", "Accept: text/event-stream"),
    ("/api/v1/agent/chat", "/api/v1/public/chat"),
]


@pytest.mark.asyncio
@pytest.mark.parametrize("path,pointer", RETIRED)
async def test_retired_routes_are_gone_and_say_where_to_go(client, path, pointer):
    response = await client.post(path, json={"message": "hi"})

    assert response.status_code == 410
    assert pointer in response.json()["error"]["message"]


@pytest.mark.asyncio
async def test_both_doors_are_registered(app):
    posts = {path for method, path in mounted_operations(app) if method == "POST"}

    assert "/api/v1/chat" in posts
    assert "/api/v1/public/chat" in posts

    # The trailing-slash form is an explicit alias, not a 307: a redirected POST may lose its body.
    assert "/api/v1/chat/" in posts


@pytest.mark.asyncio
async def test_oversized_message_is_rejected_before_the_model_runs(
    client, tenant, authenticate
):
    authenticate(tenant["user_id"])

    response = await client.post(
        "/api/v1/chat",
        json={"message": "x" * 50_000, "agent_id": tenant["agent_id"]},
    )

    # 422 from the schema bound or 413 from the configured limit: both refuse before any work.
    assert response.status_code in (413, 422)
