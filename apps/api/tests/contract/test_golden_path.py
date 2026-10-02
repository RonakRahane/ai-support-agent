from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import text

from app.config import get_settings

pytestmark = pytest.mark.asyncio

KNOWLEDGE = (
    "Refund policy. Customers may return any item within 30 days of delivery "
    "for a full refund. Items must be unused and in original packaging. "
    "Refunds are issued to the original payment method within 5 business days."
)

ANSWERABLE = "What is your refund window?"
UNANSWERABLE = "How many employees work at the company?"


def _llm_that(tool_calls: list[dict]):
    remaining = list(tool_calls)

    def _call(*args, **kwargs) -> dict:
        step = remaining.pop(0) if remaining else {
            "name": "escalate_to_human",
            "arguments": {"reason": "Out of scripted steps.", "priority": "medium"},
        }
        return {
            "content": None,
            "tool_calls": [{
                "id": f"call_{len(tool_calls) - len(remaining)}",
                "function": {
                    "name": step["name"],
                    "arguments": json.dumps(step["arguments"]),
                },
            }],
            "finish_reason": "tool_calls",
            "tokens_used": 500,
        }

    return _call


async def _seed_knowledge(db, user_id: str, agent_id: str) -> str:
    dimension = get_settings().EMBEDDING_DIMENSION
    source_id = (
        await db.execute(
            text("""
                INSERT INTO knowledge_sources
                    (id, user_id, agent_id, title, source_type, status,
                     chunk_count, created_at, updated_at)
                VALUES
                    (gen_random_uuid(), :u, :a, 'Refund Policy', 'text', 'READY',
                     1, now(), now())
                RETURNING id
            """),
            {"u": user_id, "a": agent_id},
        )
    ).scalar_one()

    row = await db.execute(
        text("""
            INSERT INTO documents
                (id, user_id, agent_id, title, content, source_type, chunk_index,
                 parent_doc_id, embedding)
            VALUES
                (gen_random_uuid(), :u, :a, 'Refund Policy', :c, 'text', 0,
                 :s, cast(:e as vector))
            RETURNING id::text
        """),
        {
            "u": user_id, "a": agent_id, "c": KNOWLEDGE, "s": source_id,
            "e": "[" + ",".join(["0.1"] * dimension) + "]",
        },
    )
    return row.scalar_one()


def _stub_retrieval(chunk_id: str, *, relevant: bool):
    settings = get_settings()
    score = settings.RAG_RERANK_THRESHOLD + 0.5 if relevant else settings.RAG_RERANK_THRESHOLD - 0.2

    async def _rerank(query, documents, top_n=5, **kwargs):
        return [{**d, "rerank_score": score, "similarity": score} for d in documents][:top_n]

    return (
        patch("app.rag.retriever.embed_queries_batch",
              new=AsyncMock(return_value=[[0.1] * settings.EMBEDDING_DIMENSION] * 4)),
        patch("app.rag.retriever.rerank_documents", side_effect=_rerank),
    )


async def test_golden_path_answer_is_grounded_in_a_real_chunk(
    client, db, tenant, authenticate
):
    authenticate(tenant["user_id"])
    chunk_id = await _seed_knowledge(db, tenant["user_id"], tenant["agent_id"])

    script = _llm_that([
        {"name": "search_kb", "arguments": {"query": "refund window", "top_k": 3}},
        {"name": "submit_answer", "arguments": {
            "answer": "You can return any item within 30 days of delivery for a full refund.",
            "citations": [{
                "chunk_id": chunk_id,
                "title": "Refund Policy",
                "excerpt": "Customers may return any item within 30 days",
            }],
            "confidence": 0.95,
        }},
    ])

    embed_patch, rerank_patch = _stub_retrieval(chunk_id, relevant=True)
    with embed_patch, rerank_patch, patch(
        "app.core.agent.loop._call_llm_with_tools",
        new=AsyncMock(side_effect=lambda *a, **k: script()),
    ):
        response = await client.post(
            "/api/v1/chat/",
            json={"message": ANSWERABLE, "agent_id": tenant["agent_id"]},
        )

    assert response.status_code == 200, response.text
    body = response.json()

    # A failed tool becomes a generic error and the stub cites the chunk anyway, so only this catches a broken search.
    failed = [
        f"{call['tool_name']}: {call.get('error')}"
        for call in (body.get("tool_calls") or [])
        if not call.get("success")
    ]
    assert not failed, f"a tool failed and the answer was produced anyway: {failed}"
    assert any(
        call["tool_name"] == "search_kb" for call in (body.get("tool_calls") or [])
    ), "the knowledge base was never searched"

    stages = (
        await db.execute(
            text("SELECT rag_stages FROM agent_runs WHERE trace_id = :t"),
            {"t": body["trace_id"]},
        )
    ).scalar_one()

    assert stages is not None, "a run that searched the knowledge base recorded no telemetry"
    # Two searches: the runtime's speculative one, then the scripted model's own.
    assert stages["search_count"] == 2
    assert body["tool_calls"][0]["tool_name"] == "search_kb"
    assert body["tool_calls"][0].get("speculative") is True, (
        "the knowledge base was not searched before the first model call"
    )
    for stage in ("s1_hybrid_search", "s3_rerank", "s2_relevance_gate"):
        assert stages[stage]["fired"] is True, f"{stage} did not report firing"
    assert stages["s1_hybrid_search"]["candidates"] >= 1
    assert stages["s2_relevance_gate"]["passed"] >= 1, "the gate admitted nothing on an answerable question"

    assert "30 days" in body["message"], f"answer lost its content: {body['message']}"
    assert body["citations"], "a factual answer arrived with no citations"

    cited = str(body["citations"][0].get("chunk_id", ""))
    owner = await db.execute(
        text("SELECT user_id FROM documents WHERE id = cast(:c as uuid)"), {"c": cited}
    )
    resolved = owner.scalar_one_or_none()

    assert resolved is not None, f"citation {cited!r} does not resolve to any chunk"
    assert resolved == tenant["user_id"], "citation resolved to another tenant's chunk"


async def test_golden_path_unanswerable_question_escalates(
    client, db, tenant, authenticate
):
    authenticate(tenant["user_id"])
    chunk_id = await _seed_knowledge(db, tenant["user_id"], tenant["agent_id"])

    script = _llm_that([
        {"name": "search_kb", "arguments": {"query": "employee count", "top_k": 3}},
        {"name": "escalate_to_human", "arguments": {
            "reason": "The knowledge base has nothing about staffing.",
            "priority": "medium",
        }},
    ])

    embed_patch, rerank_patch = _stub_retrieval(chunk_id, relevant=False)
    with embed_patch, rerank_patch, patch(
        "app.core.agent.loop._call_llm_with_tools",
        new=AsyncMock(side_effect=lambda *a, **k: script()),
    ):
        response = await client.post(
            "/api/v1/chat/",
            json={"message": UNANSWERABLE, "agent_id": tenant["agent_id"]},
        )

    assert response.status_code == 200, response.text
    body = response.json()

    assert body["confidence_action"] == "escalate", (
        f"expected escalation for an unanswerable question, got "
        f"{body['confidence_action']!r} with citations {body['citations']}"
    )
    assert not body["citations"], "an escalation carried citations"


async def test_golden_path_conversation_is_recorded(client, db, tenant, authenticate):
    authenticate(tenant["user_id"])
    chunk_id = await _seed_knowledge(db, tenant["user_id"], tenant["agent_id"])

    script = _llm_that([
        {"name": "submit_answer", "arguments": {
            "answer": "Returns are accepted within 30 days of delivery.",
            "citations": [{"chunk_id": chunk_id, "title": "Refund Policy", "excerpt": "30 days"}],
            "confidence": 0.9,
        }},
    ])

    embed_patch, rerank_patch = _stub_retrieval(chunk_id, relevant=True)
    with embed_patch, rerank_patch, patch(
        "app.core.agent.loop._call_llm_with_tools",
        new=AsyncMock(side_effect=lambda *a, **k: script()),
    ):
        response = await client.post(
            "/api/v1/chat/",
            json={"message": ANSWERABLE, "agent_id": tenant["agent_id"]},
        )

    conversation_id = response.json()["conversation_id"]

    stored = await db.execute(
        text("SELECT role, content FROM messages WHERE conversation_id = cast(:c as uuid) ORDER BY created_at"),
        {"c": conversation_id},
    )
    roles = [r[0] for r in stored]

    assert "user" in roles, "the customer's message was not recorded"
    assert "assistant" in roles, "the agent's reply was not recorded"

    # Run persistence swallows failures, so this row is the only proof the analytics record is written.
    runs = await db.execute(
        text(
            """
            SELECT outcome, status, runtime_type, verification_passed, rag_stages
            FROM agent_runs WHERE conversation_id = cast(:c as uuid)
            """
        ),
        {"c": conversation_id},
    )
    recorded = runs.all()

    assert len(recorded) == 1, f"expected one agent_run for the request, got {len(recorded)}"
    assert recorded[0].status == "completed"
    assert recorded[0].runtime_type == "agentic"

    # The scripted model never searches, but the speculative search still records telemetry for one.
    assert recorded[0].rag_stages is not None
    assert recorded[0].rag_stages["search_count"] == 1

    # Outcome deliberately unpinned (other tests own it); a completed run must still record outcome and verdict.
    assert recorded[0].outcome is not None
    assert recorded[0].verification_passed is not None
