from __future__ import annotations

import uuid
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import text


@pytest.fixture
def store(tmp_path, monkeypatch):
    from app.core.knowledge import sources as sources_module
    from app.core.storage.local import LocalObjectStore

    local = LocalObjectStore(str(tmp_path))
    monkeypatch.setattr(sources_module, "get_object_store", lambda: local)
    return local


async def _count(db, table, agent_id):
    return (await db.execute(text(f"SELECT count(*) FROM {table} WHERE agent_id = :a"), {"a": agent_id})).scalar()


async def test_deleting_an_agent_removes_its_originals_rows_and_caches(
    client, authenticate, db, tenant, store, monkeypatch,
):
    from app.core.account import purge

    agent_id, user_id = tenant["agent_id"], tenant["user_id"]
    key = f"originals/{user_id}/{uuid.uuid4()}/original.txt"
    await store.put(key, b"refunds within thirty days", content_type="text/plain")
    await db.execute(
        text("INSERT INTO knowledge_sources (id, user_id, agent_id, title, source_type, status, chunk_count,"
             " original_uri, created_at, updated_at) VALUES (gen_random_uuid(), :u, :a, 'Policy', 'pdf',"
             " 'READY', 1, :uri, now(), now())"),
        {"u": user_id, "a": agent_id, "uri": key},
    )
    await db.execute(
        text("INSERT INTO conversations (id, user_id, agent_id, status, created_at)"
             " VALUES (gen_random_uuid(), :u, :a, 'active', now())"),
        {"u": user_id, "a": agent_id},
    )
    cache = AsyncMock(return_value=0)
    monkeypatch.setattr(purge, "purge_agent_cache", cache)
    authenticate(user_id)

    response = await client.delete(f"/api/v1/agents/{agent_id}")

    assert response.status_code == 204, response.text
    assert not await store.exists(key), "the original outlived its agent"
    assert await _count(db, "knowledge_sources", agent_id) == 0
    assert await _count(db, "conversations", agent_id) == 0
    assert (await db.execute(text("SELECT count(*) FROM agents WHERE id = :a"), {"a": agent_id})).scalar() == 0
    # purge_knowledge also clears the cache per removed source, so the call count is at least one.
    assert all(c.args == (agent_id,) for c in cache.await_args_list) and cache.await_count >= 1


async def test_an_agent_with_no_knowledge_still_has_its_caches_cleared(
    client, authenticate, db, tenant, store, monkeypatch,
):
    from app.core.account import purge

    cache = AsyncMock(return_value=0)
    monkeypatch.setattr(purge, "purge_agent_cache", cache)
    authenticate(tenant["user_id"])

    response = await client.delete(f"/api/v1/agents/{tenant['agent_id']}")

    assert response.status_code == 204
    cache.assert_awaited_once_with(tenant["agent_id"])
