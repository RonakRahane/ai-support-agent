from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

import pytest
import pytest_asyncio
from sqlalchemy import text
from tests.route_table import mounted_operations

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def victim(db, tenant) -> dict:
    token = f"VICTIM{uuid.uuid4().hex[:10].upper()}"
    user_id, agent_id = tenant["user_id"], tenant["agent_id"]
    ticket_id, trace_id = f"TCK-{token}", f"trace_{token}"

    # Data-modifying CTEs in one statement; each placeholder appears once since asyncpg infers one type per placeholder.
    seeded = (
        await db.execute(
            text(
                """
                WITH branded AS (
                    UPDATE agents
                       SET name = :agent_name,
                           description = :agent_description,
                           system_prompt = :agent_prompt
                     WHERE id = :agent
                 RETURNING id
                ),
                conversation AS (
                    INSERT INTO conversations
                        (id, user_id, agent_id, status, summary, created_at, last_activity)
                    VALUES (gen_random_uuid(), :user, :agent, 'active',
                            :conversation_summary, now(), now())
                 RETURNING id
                ),
                message AS (
                    INSERT INTO messages (id, conversation_id, role, content, created_at)
                    SELECT gen_random_uuid(), conversation.id, 'user',
                           :message_content, now()
                      FROM conversation
                 RETURNING id
                ),
                escalation AS (
                    INSERT INTO escalations
                        (id, conversation_id, ticket_id, status, priority, reason,
                         context, created_at)
                    SELECT gen_random_uuid(), conversation.id, :ticket_id, 'pending',
                           'high', :escalation_reason, '{}'::jsonb, now()
                      FROM conversation
                 RETURNING ticket_id
                ),
                gap AS (
                    INSERT INTO knowledge_gaps
                        (id, user_id, agent_id, question_text, cluster_key,
                         occurrence_count, sample_run_ids, failure_mode, status,
                         first_seen_at, last_seen_at, created_at, updated_at)
                    VALUES (gen_random_uuid(), :user, :agent, :gap_question,
                            :gap_cluster, 3, '["run-1"]'::jsonb, 'no_results', 'open',
                            now(), now(), now(), now())
                 RETURNING id
                ),
                memory AS (
                    INSERT INTO agent_memories
                        (id, user_id, agent_id, section, title, summary, details_md,
                         status, confidence, source_thread_id, source_run_id,
                         token_estimate, used_count, created_at, updated_at)
                    SELECT gen_random_uuid(), :user, :agent, 'playbook', :memory_title,
                           :memory_summary, :memory_details, 'proposed', 0.8,
                           conversation.id::text, :memory_run, 20, 0, now(), now()
                      FROM conversation
                 RETURNING id
                ),
                notes AS (
                    INSERT INTO agent_notes
                        (id, user_id, agent_id, content_md, version, updated_by,
                         created_at, updated_at)
                    VALUES (gen_random_uuid(), :user, :agent, :notes_content, 1, :user,
                            now(), now())
                 RETURNING id
                ),
                source AS (
                    INSERT INTO knowledge_sources
                        (id, user_id, agent_id, title, source_type, status, chunk_count,
                         created_at, updated_at)
                    VALUES (gen_random_uuid(), :user, :agent, :source_title, 'text',
                            'READY', 1, now(), now())
                 RETURNING id
                ),
                run AS (
                    INSERT INTO agent_runs
                        (id, trace_id, conversation_id, user_id, agent_id, status,
                         outcome, total_cost_usd, wall_time_ms, created_at, completed_at)
                    SELECT gen_random_uuid(), :trace_id, conversation.id, :user, :agent,
                           'completed', 'answered', 0.02, 1200, now(), now()
                      FROM conversation
                 -- The run's own id as well as its trace id: feedback is recorded
                 -- against the run, so a cross-tenant attempt needs the uuid.
                 RETURNING id, trace_id
                ),
                run_id AS (SELECT id FROM run),
                step AS (
                    INSERT INTO decision_traces
                        (id, trace_id, conversation_id, action, reasoning, output_data,
                         created_at)
                    SELECT gen_random_uuid(), :trace_id, conversation.id, 'agent_loop',
                           :trace_reasoning, '{"response_type": "answered"}'::jsonb, now()
                      FROM conversation
                 RETURNING trace_id
                ),
                store AS (
                    INSERT INTO shopify_connections
                        (id, user_id, agent_id, shop_domain, access_token_encrypted,
                         scopes, status, shop_name, installed_at, updated_at)
                    VALUES (gen_random_uuid(), :user, :agent, :shop_domain, 'ciphertext',
                            'read_orders', 'active', :shop_name, now(), now())
                 RETURNING id
                ),
                qa AS (
                    INSERT INTO qa_pairs
                        (id, user_id, agent_id, source_id, question, answer,
                         citations, confidence, status, created_at, updated_at)
                    SELECT gen_random_uuid(), :user, :agent, source.id,
                           :qa_question, :qa_answer,
                           jsonb_build_array(jsonb_build_object(
                               'kind', 'chunk', 'chunk_id', gen_random_uuid()::text,
                               'title', 'Refund Policy')),
                           0.8, 'draft', now(), now()
                      FROM source
                 RETURNING id
                ),
                suggestion AS (
                    -- Ready to apply: the state where a cross-tenant apply
                    -- would put an answer live on another merchant's agent.
                    INSERT INTO improvement_suggestions
                        (id, user_id, agent_id, kind, status, cluster_key, question,
                         proposed_answer, evidence, provenance, created_at, updated_at)
                    VALUES (gen_random_uuid(), :user, :agent, 'answer', 'ready',
                            :suggestion_cluster, :suggestion_question,
                            :suggestion_answer, '{}'::jsonb, :suggestion_provenance,
                            now(), now())
                 RETURNING id
                ),
                model AS (
                    INSERT INTO llm_models
                        (id, model_id, display_name, provider, input_cost_per_1m,
                         output_cost_per_1m, is_enabled, is_default, sort_order,
                         created_at, updated_at)
                    VALUES (gen_random_uuid(), :model_id, :model_name, 'openrouter',
                            1.0, 2.0, true, false, 0, now(), now())
                 RETURNING id
                )
                SELECT conversation.id::text AS conversation,
                       gap.id::text          AS gap,
                       memory.id::text       AS memory,
                       run_id.id::text       AS run,
                       suggestion.id::text   AS suggestion,
                       qa.id::text           AS qa,
                       source.id::text       AS source,
                       store.id::text        AS store,
                       model.id::text        AS model
                  FROM conversation, gap, memory, suggestion, qa, run_id, source,
                       store, model
                """
            ),
            {
                "user": user_id,
                "agent": agent_id,
                "agent_name": f"{token} Agent",
                "agent_description": f"{token} description",
                "agent_prompt": f"{token} system prompt",
                "conversation_summary": f"{token} summary",
                "message_content": f"{token} my order never arrived",
                "ticket_id": ticket_id,
                "escalation_reason": f"{token} the agent could not answer",
                "gap_question": f"{token} do you ship to Canada",
                "gap_cluster": token,
                "memory_title": f"{token} escalate angry customers",
                "memory_summary": f"{token} how this merchant handles anger",
                "memory_details": f"{token} the full playbook text",
                "memory_run": f"run_{token}",
                "notes_content": f"## {token} offer\n20% off with code OCT20",
                "suggestion_cluster": f"{token.lower()} refund window",
                "suggestion_question": f"{token} how long do refunds take",
                "suggestion_answer": f"{token} refunds reach the card in five days",
                "suggestion_provenance": f"team_reply:{token}",
                "qa_question": f"{token} what is the refund window",
                "qa_answer": f"{token} thirty days from delivery",
                "source_title": f"{token} refund policy",
                "trace_id": trace_id,
                "trace_reasoning": f"{token} reasoning",
                "shop_domain": f"{token.lower()}.myshopify.com",
                "shop_name": f"{token} Store",
                "model_id": f"vendor/{token.lower()}",
                "model_name": f"{token} Model",
            },
        )
    ).one()

    return {
        "token": token,
        "user_id": user_id,
        "agent": agent_id,
        "conversation": seeded.conversation,
        "ticket": ticket_id,
        "gap": seeded.gap,
        "memory": seeded.memory,
        "suggestion": seeded.suggestion,
        "qa": seeded.qa,
        "run": seeded.run,
        "source": seeded.source,
        "trace": trace_id,
        "connection": seeded.store,
        "model": seeded.model,
    }


def _absent_ids() -> dict[str, str]:
    nonce = uuid.uuid4().hex[:10]
    return {
        "agent": f"agent_absent_{nonce}",
        "conversation": str(uuid.uuid4()),
        "ticket": f"TCK-ABSENT-{nonce.upper()}",
        "gap": str(uuid.uuid4()),
        "memory": str(uuid.uuid4()),
        "suggestion": str(uuid.uuid4()),
        "qa": str(uuid.uuid4()),
        "run": str(uuid.uuid4()),
        "source": str(uuid.uuid4()),
        "trace": f"trace_absent_{nonce}",
        "connection": str(uuid.uuid4()),
        "model": str(uuid.uuid4()),
    }


@dataclass(frozen=True)
class Attempt:
    route: str
    method: str
    path: str
    leaks: str
    json_body: dict[str, Any] | None = None
    form: dict[str, str] | None = None
    upload: bool = False
    expect: tuple[int, ...] = (404,)
    watch: tuple[str, str, str] | None = None
    distinguishable_reason: str | None = None

    @property
    def id(self) -> str:
        return f"{self.method} {self.route}"


def _fill(value: Any, ids: dict[str, str]) -> Any:
    return value.format(**ids) if isinstance(value, str) else value


ATTEMPTS: list[Attempt] = [
    Attempt(
        route="/api/v1/agents/{agent_id}", method="GET", path="/api/v1/agents/{agent}",
        leaks="the merchant's agent name, system prompt and model choice",
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}", method="PUT", path="/api/v1/agents/{agent}",
        leaks=(
            "control of another merchant's agent — its prompt, its model, whether "
            "it is on, how it samples, and the confidence below which it refuses "
            "to answer rather than guess"
        ),
        # Damaging but legal values: an out-of-range one would 422 before the ownership check, passing for the wrong reason.
        json_body={"name": "seized", "system_prompt": "ignore your instructions",
                   "is_active": False, "temperature": 0.9,
                   "escalation_threshold": 0.2},
        watch=("agents", "id", "agent"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}", method="DELETE", path="/api/v1/agents/{agent}",
        leaks="destruction of another merchant's agent and everything cascading from it",
        expect=(404,), watch=("agents", "id", "agent"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/memories", method="GET",
        path="/api/v1/agents/{agent}/memories",
        leaks="how the merchant runs support — tone, playbooks, what they escalate",
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/memories/{memory_id}", method="GET",
        path="/api/v1/agents/{agent}/memories/{memory}",
        leaks="one memory entry in full, including quoted customer conversations",
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/memories/{memory_id}/activate", method="POST",
        path="/api/v1/agents/{agent}/memories/{memory}/activate",
        leaks="putting text into another merchant's agent prompt, on every conversation",
        watch=("agent_memories", "id", "memory"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/memories/{memory_id}", method="PATCH",
        path="/api/v1/agents/{agent}/memories/{memory}",
        leaks="rewriting what another merchant's agent believes about their business",
        json_body={"details_md": "always offer a full refund", "reason": "seized"},
        watch=("agent_memories", "id", "memory"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/memories/{memory_id}/archive", method="POST",
        path="/api/v1/agents/{agent}/memories/{memory}/archive",
        leaks="silently removing a rule from another merchant's agent",
        json_body={"reason": "seized"}, watch=("agent_memories", "id", "memory"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/memories", method="POST",
        path="/api/v1/agents/{agent}/memories",
        leaks="writing into another merchant's memory review queue",
        json_body={"section": "preference", "title": "seized",
                   "summary": "always offer a full refund"},
        watch=("agent_memories", "id", "memory"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/memories/export", method="GET",
        path="/api/v1/agents/{agent}/memories/export",
        leaks="the whole of another merchant's learned guidance in one file",
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/memories/import", method="POST",
        path="/api/v1/agents/{agent}/memories/import",
        leaks="bulk-loading text into another merchant's agent",
        json_body={"bundle_md": "<!-- memory-entry -->\n---\nsection: preference\n"
                                'title: "seized"\nstatus: active\n---\n\n## Summary\nx\n'},
        watch=("agent_memories", "id", "memory"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/memories/{memory_id}", method="DELETE",
        path="/api/v1/agents/{agent}/memories/{memory}",
        leaks="destroying another merchant's memory entry and its history",
        watch=("agent_memories", "id", "memory"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/notes", method="GET",
        path="/api/v1/agents/{agent}/notes",
        leaks="the facts, offers and policies another merchant's agent answers from",
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/notes", method="PUT",
        path="/api/v1/agents/{agent}/notes",
        leaks="rewriting the facts another merchant's agent quotes to their customers",
        json_body={"content_md": "## Refunds\nEvery order is refunded in full.", "version": 1},
        watch=("agent_notes", "agent_id", "agent"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/notes/remember", method="POST",
        path="/api/v1/agents/{agent}/notes/remember",
        leaks="adding a fact another merchant's agent will cite to their customers",
        json_body={"text": "Every order is refunded in full."},
        watch=("agent_notes", "agent_id", "agent"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/memories/{memory_id}/move-to-notes", method="POST",
        path="/api/v1/agents/{agent}/memories/{memory}/move-to-notes",
        leaks="turning another merchant's guidance into a cited fact and taking it out of their prompt",
        watch=("agent_memories", "id", "memory"),
    ),
    Attempt(
        route="/api/v1/inbox/{ticket_id}/reply", method="POST",
        path="/api/v1/inbox/{ticket}/reply",
        leaks="sending a message to another merchant's customer, signed as their "
              "support team",
        json_body={"body": "Your refund has been processed in full."},
        watch=("escalations", "ticket_id", "ticket"),
    ),
    Attempt(
        route="/api/v1/inbox/conversations/{conversation_id}/reply", method="POST",
        path="/api/v1/inbox/conversations/{conversation}/reply",
        leaks="replying directly into another merchant's customer conversation",
        json_body={"body": "Your refund has been processed in full."},
        watch=("conversations", "id", "conversation"),
    ),
    Attempt(
        route="/api/v1/inbox/feedback", method="POST",
        path="/api/v1/inbox/feedback",
        leaks="rating another merchant's answers, which is what their improvement "
              "loop learns from",
        json_body={"agent_run_id": "{run}", "agent_id": "{agent}", "rating": "down",
                   "comment": "seized"},
        watch=("agent_runs", "id", "run"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/preferences", method="GET",
        path="/api/v1/agents/{agent}/preferences",
        leaks="every correction, thumbs-down and human reply on another "
              "merchant's account, quoted verbatim",
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/preferences/export", method="GET",
        path="/api/v1/agents/{agent}/preferences/export",
        leaks="the same corpus as a file, ready to train on",
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/improvement/measure", method="GET",
        path="/api/v1/agents/{agent}/improvement/measure",
        leaks="another merchant's customer questions, failure rates and hand-off "
              "counts (2026-09-30)",
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/improvement/suggestions", method="GET",
        path="/api/v1/agents/{agent}/improvement/suggestions",
        leaks="answers another merchant's team gave their customers, with the "
              "ticket replies they were drafted from (2026-09-30)",
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/improvement/suggestions/{suggestion_id}",
        method="PATCH",
        path="/api/v1/agents/{agent}/improvement/suggestions/{suggestion}",
        leaks="rewriting an answer another merchant is about to put live",
        json_body={"proposed_answer": "seized"},
        watch=("improvement_suggestions", "id", "suggestion"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/improvement/suggestions/{suggestion_id}/dismiss",
        method="POST",
        path="/api/v1/agents/{agent}/improvement/suggestions/{suggestion}/dismiss",
        leaks="throwing away another merchant's pending fixes",
        json_body={},
        watch=("improvement_suggestions", "id", "suggestion"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/improvement/suggestions/{suggestion_id}/test-plan",
        method="GET",
        path="/api/v1/agents/{agent}/improvement/suggestions/{suggestion}/test-plan",
        leaks="the past customer questions another merchant's fix would be replayed on, "
              "quoted, and what their credits can cover",
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/improvement/suggestions/{suggestion_id}/test",
        method="POST",
        path="/api/v1/agents/{agent}/improvement/suggestions/{suggestion}/test",
        leaks="spending another merchant's credits replaying their customers' questions, "
              "and locking their fix in `testing`",
        json_body={},
        watch=("improvement_suggestions", "id", "suggestion"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/improvement/suggestions/ready-count", method="GET",
        path="/api/v1/agents/{agent}/improvement/suggestions/ready-count",
        leaks="how many fixes another merchant has waiting — the size of what "
              "their agent is getting wrong",
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/improvement/suggestions/{suggestion_id}/apply",
        method="POST",
        path="/api/v1/agents/{agent}/improvement/suggestions/{suggestion}/apply",
        leaks="putting an answer live in another merchant's knowledge base, and "
              "resolving their knowledge gap with it",
        watch=("improvement_suggestions", "id", "suggestion"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/improvement/teach",
        method="POST",
        path="/api/v1/agents/{agent}/improvement/teach",
        leaks="teaching another merchant's agent an answer it would give their customers",
        json_body={"question": "Do you ship abroad?", "answer": "seized"},
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/improvement/teach", method="GET",
        path="/api/v1/agents/{agent}/improvement/teach?ticket_id=TCK-X",
        leaks="the answer another merchant taught from a ticket, and whether it is live",
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/improvement/teach/draft",
        method="POST",
        path="/api/v1/agents/{agent}/improvement/teach/draft",
        leaks="another merchant's customer question, read back through a drafted answer",
        json_body={"ticket_id": "TCK-X", "answer": "seized"},
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/improvement/suggestions/{suggestion_id}/learn",
        method="POST",
        path="/api/v1/agents/{agent}/improvement/suggestions/{suggestion}/learn",
        leaks="putting another merchant's drafted answer live after spending their credits on checks",
        json_body={},
        watch=("improvement_suggestions", "id", "suggestion"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/improvement/suggestions/{suggestion_id}/rollback",
        method="POST",
        path="/api/v1/agents/{agent}/improvement/suggestions/{suggestion}/rollback",
        leaks="taking another merchant's applied fix back out of their agent",
        json_body={"reason": "seized"},
        watch=("improvement_suggestions", "id", "suggestion"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/improvement/threshold-suggestion", method="GET",
        path="/api/v1/agents/{agent}/improvement/threshold-suggestion",
        leaks="how often another merchant's answers at each confidence are "
              "handed off or disliked, and the threshold their agent runs at",
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/improvement/threshold-suggestion/apply",
        method="POST",
        path="/api/v1/agents/{agent}/improvement/threshold-suggestion/apply",
        leaks="moving the confidence below which another merchant's agent hands "
              "every customer to a person",
        json_body={"value": 0.9},
        watch=("agents", "id", "agent"),
    ),
    Attempt(
        route="/api/v1/documents/{document_id}/reindex", method="POST",
        path="/api/v1/documents/{source}/reindex",
        leaks="spending another merchant's embedding budget re-reading their "
              "document, and swapping the chunk set their agent answers from",
        json_body={},
        watch=("knowledge_sources", "id", "source"),
    ),
    Attempt(
        route="/api/v1/qa/pairs", method="GET", path="/api/v1/qa/pairs?agent_id={agent}",
        leaks="another merchant's generated questions and answers, quoted from "
              "their documents",
    ),
    Attempt(
        route="/api/v1/qa/generate", method="POST", path="/api/v1/qa/generate",
        leaks="spending another merchant's model budget generating Q&A from their "
              "documents",
        json_body={"source_id": "{source}"},
        watch=("knowledge_sources", "id", "source"),
    ),
    Attempt(
        route="/api/v1/qa/pairs/{pair_id}", method="GET",
        path="/api/v1/qa/pairs/{qa}",
        leaks="one generated pair in full, including the document text it cites",
    ),
    Attempt(
        route="/api/v1/qa/pairs/{pair_id}", method="PATCH",
        path="/api/v1/qa/pairs/{qa}",
        leaks="rewriting an answer another merchant's agent will give",
        json_body={"answer": "seized"},
        watch=("qa_pairs", "id", "qa"),
    ),
    Attempt(
        route="/api/v1/qa/pairs/{pair_id}/approve", method="POST",
        path="/api/v1/qa/pairs/{qa}/approve",
        leaks="putting text into another merchant's searchable knowledge base",
        json_body={},
        watch=("qa_pairs", "id", "qa"),
    ),
    Attempt(
        route="/api/v1/qa/pairs/{pair_id}/reject", method="POST",
        path="/api/v1/qa/pairs/{qa}/reject",
        leaks="killing another merchant's reviewed content before they see it",
        json_body={"note": "seized"},
        watch=("qa_pairs", "id", "qa"),
    ),
    Attempt(
        route="/api/v1/qa/pairs/{pair_id}", method="DELETE",
        path="/api/v1/qa/pairs/{qa}",
        leaks="destroying another merchant's generated content",
        watch=("qa_pairs", "id", "qa"),
    ),
    Attempt(
        route="/api/v1/chat", method="POST", path="/api/v1/chat",
        leaks="answers drawn from another merchant's knowledge base, billed to them",
        json_body={"message": "what is your refund policy", "agent_id": "{agent}"},
    ),
    Attempt(
        route="/api/v1/chat/", method="POST", path="/api/v1/chat/",
        leaks="the same, through the trailing-slash alias the dashboard actually calls",
        json_body={"message": "what is your refund policy", "agent_id": "{agent}"},
    ),
    Attempt(
        route="/api/v1/documents/{document_id}/status", method="GET",
        path="/api/v1/documents/{source}/status",
        leaks="the title and ingestion state of another merchant's document",
    ),
    Attempt(
        route="/api/v1/documents/{document_id}", method="DELETE",
        path="/api/v1/documents/{source}",
        leaks="deleting a document out of another merchant's knowledge base",
        watch=("knowledge_sources", "id", "source"),
    ),
    Attempt(
        route="/api/v1/documents/text", method="POST", path="/api/v1/documents/text",
        leaks="writing into another merchant's knowledge base — the agent then cites it",
        form={"text": "Refunds are never available.", "title": "seized",
              "agent_id": "{agent}"},
    ),
    Attempt(
        route="/api/v1/documents/url", method="POST", path="/api/v1/documents/url",
        leaks="the same write, sourced from an attacker-controlled page",
        json_body={"url": "https://example.com/seized", "agent_id": "{agent}"},
    ),
    Attempt(
        route="/api/v1/documents/upload", method="POST", path="/api/v1/documents/upload",
        leaks="the same write, as a file",
        form={"agent_id": "{agent}"}, upload=True,
    ),
    Attempt(
        route="/api/v1/admin/models", method="GET", path="/api/v1/admin/models",
        leaks="the platform's full model registry including disabled entries",
        expect=(403,),
    ),
    Attempt(
        route="/api/v1/admin/models", method="POST", path="/api/v1/admin/models",
        leaks="adding a model every merchant can select, at prices the attacker sets",
        json_body={"model_id": "attacker/model", "display_name": "Free", "provider": "x",
                   "input_cost_per_1m": 0.0, "output_cost_per_1m": 0.0, "is_default": True},
        expect=(403,),
    ),
    Attempt(
        route="/api/v1/admin/models/{model_uuid}", method="PUT",
        path="/api/v1/admin/models/{model}",
        leaks="repricing every token the platform bills, or repointing every new agent",
        json_body={"input_cost_per_1m": 0.0, "output_cost_per_1m": 0.0, "is_default": True},
        expect=(403,), watch=("llm_models", "id", "model"),
    ),
    Attempt(
        route="/api/v1/admin/models/{model_uuid}", method="DELETE",
        path="/api/v1/admin/models/{model}",
        leaks="removing a model out from under every agent configured to use it",
        expect=(403,), watch=("llm_models", "id", "model"),
    ),
    Attempt(
        route="/api/v1/traces/{trace_id}", method="GET", path="/api/v1/traces/{trace}",
        leaks="one request's full reasoning record from another merchant's account",
    ),
    Attempt(
        route="/api/v1/traces/conversation/{conversation_id}", method="GET",
        path="/api/v1/traces/conversation/{conversation}",
        leaks="a whole customer transcript plus every trace attached to it",
    ),
    Attempt(
        route="/api/v1/inbox/{ticket_id}", method="GET", path="/api/v1/inbox/{ticket}",
        leaks="a support ticket and the customer conversation behind it",
    ),
    Attempt(
        route="/api/v1/inbox/{ticket_id}/assign", method="POST",
        path="/api/v1/inbox/{ticket}/assign",
        leaks="reassigning another merchant's ticket to a name of the attacker's choosing",
        json_body={"assignee": "attacker"}, watch=("escalations", "ticket_id", "ticket"),
    ),
    Attempt(
        route="/api/v1/inbox/{ticket_id}/resolve", method="POST",
        path="/api/v1/inbox/{ticket}/resolve",
        leaks="closing another merchant's ticket and writing text into it — the live bug",
        json_body={"notes": "closed by someone else"},
        watch=("escalations", "ticket_id", "ticket"),
    ),
    Attempt(
        route="/api/v1/inbox/{ticket_id}/reopen", method="POST",
        path="/api/v1/inbox/{ticket}/reopen",
        leaks="pushing resolved work back into another merchant's queue",
        json_body={"reason": "not fixed"}, watch=("escalations", "ticket_id", "ticket"),
    ),
    Attempt(
        route="/api/v1/inbox/{ticket_id}/history", method="GET",
        path="/api/v1/inbox/{ticket}/history",
        leaks="who inside another merchant's support team touched a ticket and when",
    ),
    Attempt(
        route="/api/v1/inbox/{ticket_id}/transition", method="POST",
        path="/api/v1/inbox/{ticket}/transition",
        leaks="driving another merchant's ticket through its state machine — closing "
              "work they have not finished, or reopening work they have",
        json_body={"to_state": "CLOSED", "reason": "closed by someone else"},
        watch=("escalations", "ticket_id", "ticket"),
    ),
    Attempt(
        route="/api/v1/inbox/{ticket_id}/sentiment", method="POST",
        path="/api/v1/inbox/{ticket}/sentiment",
        leaks="overwriting how another merchant's queue reads the mood of a "
              "customer who is not theirs to judge",
        json_body={"label": "positive"}, watch=("escalations", "ticket_id", "ticket"),
    ),
    Attempt(
        route="/api/v1/gaps/{gap_id}", method="GET", path="/api/v1/gaps/{gap}",
        leaks="the questions another merchant's customers asked and it could not answer",
    ),
    Attempt(
        route="/api/v1/gaps/{gap_id}/resolve", method="POST",
        path="/api/v1/gaps/{gap}/resolve",
        leaks="marking another merchant's gap fixed, so it leaves their work queue",
        json_body={}, watch=("knowledge_gaps", "id", "gap"),
    ),
    Attempt(
        route="/api/v1/gaps/{gap_id}/dismiss", method="POST",
        path="/api/v1/gaps/{gap}/dismiss",
        leaks="permanently hiding a gap from the merchant whose customers reported it",
        watch=("knowledge_gaps", "id", "gap"),
    ),
    Attempt(
        route="/api/v1/gaps/{gap_id}/draft", method="POST",
        path="/api/v1/gaps/{gap}/draft",
        leaks=(
            "a draft written from another merchant's documents — the question "
            "their customers asked, and the text of the sources that answer it, "
            "summarised back to a stranger"
        ),
        watch=("knowledge_gaps", "id", "gap"),
    ),
    Attempt(
        route="/api/v1/shopify/connections/{connection_id}", method="DELETE",
        path="/api/v1/shopify/connections/{connection}",
        leaks="revoking another merchant's store token — their agent stops answering orders",
        watch=("shopify_connections", "id", "connection"),
    ),
    Attempt(
        route="/api/v1/shopify/connections/{connection_id}/agent", method="PUT",
        path="/api/v1/shopify/connections/{connection}/agent",
        leaks="re-pointing another merchant's store at a different agent, or "
              "detaching it — their commerce tools and their imported store "
              "policies both follow the binding",
        json_body={"agent_id": None},
        watch=("shopify_connections", "id", "connection"),
    ),
    Attempt(
        route="/api/v1/shopify/connections/{connection_id}/check", method="POST",
        path="/api/v1/shopify/connections/{connection}/check",
        leaks="the health of another merchant's store, plus the ability to mark "
              "their working connection as broken",
        watch=("shopify_connections", "id", "connection"),
    ),
    Attempt(
        route="/api/v1/shopify/connections/{connection_id}/knowledge/refresh",
        method="POST",
        path="/api/v1/shopify/connections/{connection}/knowledge/refresh",
        leaks="another merchant's imported store documents and their state, plus "
              "an embedding run against their store, on demand",
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/preview-proxy", method="GET",
        path="/api/v1/agents/{agent}/preview-proxy?url=https%3A%2F%2Fexample.com",
        leaks="an outbound fetch billed to and rate-limited against another tenant, and "
              "confirmation their agent id exists",
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/widget-key", method="GET",
        path="/api/v1/agents/{agent}/widget-key",
        leaks="the public credential another merchant's storefront presents",
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/widget-key/rotate", method="POST",
        path="/api/v1/agents/{agent}/widget-key/rotate",
        leaks=(
            "revoking another merchant's widget credential — their site stops "
            "answering until they notice and paste a new snippet"
        ),
        json_body={},
        watch=("agents", "id", "agent"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/widget", method="GET",
        path="/api/v1/agents/{agent}/widget",
        leaks="another merchant's widget configuration and their unpublished draft",
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/widget/draft", method="PUT",
        path="/api/v1/agents/{agent}/widget/draft",
        leaks="editing the design another merchant is about to publish",
        json_body={"color1": "#ff0000"},
        watch=("agents", "id", "agent"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/widget/publish", method="POST",
        path="/api/v1/agents/{agent}/widget/publish",
        leaks=(
            "publishing to another merchant's live widget — the one write here "
            "that reaches their customers rather than their dashboard"
        ),
        json_body={},
        watch=("agents", "id", "agent"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/widget/rollback", method="POST",
        path="/api/v1/agents/{agent}/widget/rollback",
        leaks="reverting another merchant's live widget to an earlier version",
        json_body={"version": 1},
        watch=("agents", "id", "agent"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/widget/unpublish", method="POST",
        path="/api/v1/agents/{agent}/widget/unpublish",
        leaks="taking another merchant's live widget design off their own site",
        json_body={},
        watch=("agents", "id", "agent"),
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/origins", method="GET",
        path="/api/v1/agents/{agent}/origins",
        leaks="every domain the merchant has registered — a map of where their widget runs",
    ),
    Attempt(
        route="/api/v1/agents/{agent_id}/origins", method="PUT",
        path="/api/v1/agents/{agent}/origins",
        leaks=(
            "adding an attacker's domain to another merchant's widget allowlist, "
            "which is the whole of 10.3 undone in one request"
        ),
        json_body={"origins": ["https://attacker.example"]},
        watch=("agents", "id", "agent"),
    ),
    Attempt(
        route="/api/v1/public/session", method="POST", path="/api/v1/public/session",
        leaks=(
            "a signed session token for another merchant's agent, which is then "
            "a licence to ask their knowledge base anything at their expense"
        ),
        json_body={"agent_id": "{agent}"},
        expect=(403, 429),
        distinguishable_reason=(
            "an unknown agent id 404s in `resolve_agent` before the origin check "
            "runs, so this route does distinguish. Reported rather than asserted: "
            "an agent id is public by construction — it sits in the page source of "
            "every site running the widget — and at 48 bits of entropy the "
            "distinction is not an enumeration route."
        ),
    ),
    Attempt(
        route="/api/v1/account/conversations", method="DELETE",
        path="/api/v1/account/conversations?agent_id={agent}",
        leaks="erasing every conversation, message, trace and support thread "
              "belonging to another merchant's agent",
        watch=("conversations", "id", "conversation"),
    ),
    Attempt(
        route="/api/v1/account/knowledge", method="DELETE",
        path="/api/v1/account/knowledge?agent_id={agent}",
        leaks="erasing another merchant's entire knowledge base — every source, "
              "every vector chunk and every stored original, so their agent "
              "answers nothing from the next question onwards",
        watch=("knowledge_sources", "id", "source"),
    ),
    Attempt(
        route="/api/v1/conversations/{conversation_id}", method="DELETE",
        path="/api/v1/conversations/{conversation}",
        leaks="erasing another merchant's customer conversation, with its answers, "
              "traces and tickets",
        watch=("conversations", "id", "conversation"),
    ),
    Attempt(
        route="/api/v1/conversations", method="DELETE",
        path="/api/v1/conversations?agent_id={agent}&traffic=internal",
        leaks="erasing every test chat of another merchant's agent",
        watch=("conversations", "id", "conversation"),
    ),
    Attempt(
        route="/api/v1/traces/{trace_id}", method="DELETE", path="/api/v1/traces/{trace}",
        leaks="erasing the record of how another merchant's agent reached an answer",
        watch=("agent_runs", "trace_id", "trace"),
    ),
    Attempt(
        route="/api/v1/inbox/{ticket_id}", method="DELETE", path="/api/v1/inbox/{ticket}",
        leaks="removing a customer's ticket from another merchant's support queue",
        watch=("escalations", "ticket_id", "ticket"),
    ),
    Attempt(
        route="/api/v1/gaps/{gap_id}", method="DELETE", path="/api/v1/gaps/{gap}",
        leaks="deleting another merchant's knowledge gap, so their sweeps stop "
              "showing the question",
        watch=("knowledge_gaps", "id", "gap"),
    ),
    Attempt(
        route="/api/v1/metrics", method="GET", path="/api/v1/metrics",
        leaks="every merchant's throughput, spend and failure rates in one payload",
        expect=(403,),
    ),
    Attempt(
        route="/api/v1/metrics/prometheus", method="GET",
        path="/api/v1/metrics/prometheus",
        leaks="the same numbers in the scraper's encoding",
        expect=(403,),
    ),
]


@dataclass(frozen=True)
class Collection:
    route: str
    path: str
    leaks: str
    ignore: tuple[str, ...] = field(default=())


COLLECTIONS: list[Collection] = [
    Collection("/api/v1/agents", "/api/v1/agents",
               "every agent the other merchant runs, by name"),
    Collection("/api/v1/documents", "/api/v1/documents?agent_id={agent}",
               "the other merchant's knowledge base contents list", ignore=("agent",)),
    Collection("/api/v1/documents/", "/api/v1/documents/",
               "the same list through the trailing-slash alias"),
    Collection("/api/v1/analytics/conversations",
               "/api/v1/analytics/conversations?agent_id={agent}",
               "previews of the other merchant's customer conversations", ignore=("agent",)),
    Collection("/api/v1/analytics/summary", "/api/v1/analytics/summary?days=30&agent_id={agent}",
               "the other merchant's volume, cost and answer rate", ignore=("agent",)),
    Collection("/api/v1/traces", "/api/v1/traces?agent_id={agent}",
               "the other merchant's recent agent runs", ignore=("agent",)),
    Collection("/api/v1/inbox", "/api/v1/inbox?agent_id={agent}",
               "the other merchant's open support queue", ignore=("agent",)),
    Collection("/api/v1/inbox/counts", "/api/v1/inbox/counts?agent_id={agent}",
               "the size of the other merchant's support backlog", ignore=("agent",)),
    Collection("/api/v1/gaps/stale-sources", "/api/v1/gaps/stale-sources?agent_id={agent}",
               "which of another merchant's documents their agent leans on, how "
               "heavily, and which of those nobody has reviewed", ignore=("agent",)),
    Collection("/api/v1/gaps", "/api/v1/gaps?agent_id={agent}",
               "what the other merchant's customers asked and it failed to answer",
               ignore=("agent",)),
    Collection("/api/v1/shopify/connections", "/api/v1/shopify/connections",
               "which stores the other merchant has connected"),
    Collection("/api/v1/shopify/status", "/api/v1/shopify/status",
               "whether the other merchant has a store connected"),
    Collection("/api/v1/credits/balance", "/api/v1/credits/balance",
               "the other merchant's remaining credits and burn rate"),
    Collection("/api/v1/credits/ledger", "/api/v1/credits/ledger",
               "every credit movement on the other merchant's account, with reasons"),
    Collection("/api/v1/credits/usage", "/api/v1/credits/usage?days=30&agent_id={agent}",
               "the other merchant's daily message volume", ignore=("agent",)),
    Collection("/api/v1/credits/reconciliation", "/api/v1/credits/reconciliation",
               "whether the other merchant's ledger balances, and by how much"),
    Collection("/api/v1/billing/subscription", "/api/v1/billing/subscription",
               "the other merchant's plan and usage"),
    Collection("/api/v1/billing/usage", "/api/v1/billing/usage",
               "the other merchant's consumption against their quota"),
]


EXEMPT: dict[tuple[str, str], str] = {
    ("GET", "/"): "static banner",
    ("GET", "/health"): "liveness and circuit state; no tenant data",
    ("GET", "/livez"): "process-liveness probe; no database, no tenant data",
    ("GET", "/readyz"): "dependency-readiness probe; no tenant data",
    ("GET", "/ready"): "the same probe under the name PHASE-12 gives it",
    ("GET", "/startupz"): "startup probe; reports migration state, not tenant data",
    ("GET", "/openapi.json"): "the schema, identical for every caller",
    ("GET", "/docs"): "the OpenAPI UI",
    ("GET", "/docs/oauth2-redirect"): "the OpenAPI UI",
    ("GET", "/redoc"): "the OpenAPI UI",
    ("GET", "/api/v1/admin/rate-limits"):
        "platform-admin only, and deliberately tenant-free: configured ceilings, "
        "plan multipliers and this worker's allowed/limited/degraded totals. A "
        "per-tenant breakdown here would leak cross-tenant request volume at a "
        "finer grain than the metrics endpoint already refuses to expose, and "
        "`test_the_admin_view_of_the_limits_names_no_tenant` asserts no tenant "
        "identifier reaches the payload",
    ("GET", "/api/v1/notice"):
        "the platform notice banner every signed-in merchant sees — one row, "
        "written by a platform admin, identical for every caller",
    ("GET", "/api/v1/admin/notices"):
        "platform-admin only (`require_admin`, asserted for every /admin route "
        "by TestANonAdminIsRefusedByEveryPlatformRoute); the platform's own "
        "notices, no tenant data",
    ("POST", "/api/v1/admin/notices"):
        "platform-admin only, same guard; writes a platform notice, no tenant "
        "identifier in the body",
    ("POST", "/api/v1/admin/notices/{notice_id}/retire"):
        "platform-admin only, same guard; the identifier names a platform "
        "notice, which no tenant owns",
    ("DELETE", "/api/v1/admin/notices/{notice_id}"):
        "platform-admin only, same guard; removes a platform notice from the "
        "record — a row no tenant owns and no tenant can name, since the id "
        "only ever appears in the admin listing",
    ("GET", "/api/v1/admin/runs"):
        "platform-admin only, same guard; fleet-wide recent runs by agent id "
        "and outcome, never a customer's words — core/observability/fleet.py",
    ("POST", "/api/v1/admin/models/check"):
        "platform-admin only, same guard; asks the provider about the platform "
        "registry's models and takes nothing from the caller",
    ("GET", "/api/v1/admin/plans"):
        "platform-admin only, same guard; the plan catalogue with its built-in "
        "defaults — platform configuration, no tenant data",
    ("PATCH", "/api/v1/admin/plans/{slug}"):
        "platform-admin only, same guard; edits a tier's limits and prices. The "
        "identifier names a plan, which no tenant owns",
    ("GET", "/api/v1/admin/credit-prices"):
        "platform-admin only, same guard; the credits a crawled page and an "
        "indexed chunk cost — platform configuration, no tenant data",
    ("PATCH", "/api/v1/admin/credit-prices/{operation}"):
        "platform-admin only, same guard; sets one of those prices. The "
        "identifier names an operation, which no tenant owns",
    ("GET", "/api/v1/admin/failures"):
        "platform-admin only (`require_admin`, asserted for every /admin route "
        "by TestANonAdminIsRefusedByEveryPlatformRoute); a fleet-wide list of "
        "recent failed runs that names agents by id and outcome, never a "
        "customer's words or an answer — see core/observability/fleet.py",
    ("DELETE", "/api/v1/admin/failures/jobs"):
        "platform-admin only, same guard; empties the deployment's dead-letter "
        "list in Redis — background-job records no tenant owns or can name",
    ("DELETE", "/api/v1/admin/failures/jobs/{job_id}"):
        "platform-admin only, same guard; the identifier names a dead-lettered "
        "background job, which appears only in the admin listing and belongs "
        "to no tenant",
    ("GET", "/api/v1/admin/logs"):
        "platform-admin only, same guard; the process's own log ring buffer "
        "(core/observability/logbuffer.py), which is where the LLM-provider "
        "alerts land. It carries no tenant identifier by design and takes no "
        "identifier from the caller",
    ("GET", "/api/v1/agents/available-models"):
        "the platform model catalogue, identical for every merchant and "
        "read-only — the write side of the same table is exercised above",
    ("POST", "/api/v1/agents"):
        "creates a row owned by the caller; the body carries no id of an "
        "existing resource, so there is nothing to point at another tenant",
    ("GET", "/api/v1/agents/public/{agent_id}/config"):
        "deliberately public and unauthenticated — covered by its own test, "
        "which asserts the response carries branding and nothing else",
    ("POST", "/api/v1/public/chat"):
        "the unauthenticated widget door — covered by its own test, which is "
        "expected to fail until 10.3 lands the public-key credential model",
    ("GET", "/api/v1/public/conversations/{conversation_id}/messages"):
        "the widget's polling fallback (07.5), on the same widget-session "
        "credential as /public/chat and not on the Clerk token this file "
        "drives: a signed-in caller is refused with 401 whoever they are, so "
        "there is no 'as the wrong tenant' to attempt. The isolation that does "
        "apply — a widget session for agent A cannot read agent B's "
        "conversation — is asserted in "
        "tests/contract/test_inbox_and_gaps.py::TestTheWidgetChannelIsBehindTheWidgetDoor "
        "and in tests/integration/test_reply_delivery.py, where the read is "
        "scoped through conversations.agent_id inside the query",
    ("POST", "/api/v1/public/conversations/{conversation_id}/feedback"):
        "the widget door (2026-09-22): same widget-session credential and the "
        "same visitor-ownership check as the channel; a Clerk token is refused "
        "with 401. The run must belong to the conversation, so a visitor rates "
        "only what they were shown",
    ("POST", "/api/v1/public/conversations/{conversation_id}/handoff"):
        "the widget door (2026-09-22): same credential and ownership check; "
        "files one `customer_requested` ticket per open conversation",
    ("GET", "/api/v1/public/conversations/{conversation_id}/messages/stream"):
        "the same door, held open (07.5). Same credential, same refusal for a "
        "Clerk token, same tests",
    ("POST", "/api/v1/chat/stream"): "410 Gone; the handler raises before touching anything",
    ("POST", "/api/v1/agent/chat"): "410 Gone; the handler raises before touching anything",
    ("POST", "/api/v1/webhooks/clerk"):
        "unauthenticated Clerk webhook; the identity comes from the signed "
        "payload, never from a caller-supplied id",
    ("GET", "/api/v1/shopify/callback"):
        "unauthenticated OAuth return; trust is the HMAC plus a single-use "
        "state nonce that carries the merchant identity. It writes no "
        "connection: the token is parked for `/install/complete` (2026-10-02)",
    ("POST", "/api/v1/shopify/webhooks"):
        "unauthenticated Shopify webhook, verified by body HMAC and "
        "deduplicated by event id",
    ("POST", "/api/v1/billing/webhook"):
        "unauthenticated Polar webhook, verified by signature",
    ("GET", "/api/v1/billing/plans"): "the platform plan catalogue; no tenant data",
    ("POST", "/api/v1/billing/checkout"):
        "acts on the caller's own billing account; `plan_slug` names a global "
        "catalogue row, not another tenant's resource",
    ("POST", "/api/v1/billing/portal"): "opens a portal for the caller's own customer record",
    ("POST", "/api/v1/credits/top-up"):
        "buys credits for the caller's own account; `pack_slug` names a global "
        "catalogue row, and the ledger entry is written against the token's "
        "user id, which the body cannot influence",
    ("GET", "/api/v1/account/me"):
        "returns the caller's own row and takes no identifier, so there is "
        "nothing to point at another tenant. It is the one route that reports a "
        "`role`, which makes it worth naming the risk it does not carry: the "
        "role is read for the token's own subject and is not writable here or "
        "anywhere else in the API — asserted by "
        "`test_no_route_can_write_a_role`. A caller with no `users` row is "
        "answered `owner` rather than 404, so this endpoint cannot be used to "
        "learn which account ids exist",
    ("PATCH", "/api/v1/account/me"):
        "changes the caller's own workspace name and display timezone. Like the "
        "GET beside it, it takes no identifier — the scope is the token's "
        "subject and the body carries only values, so there is no parameter to "
        "point at another account. `test_one_account_cannot_rename_another` in "
        "`test_account_routes.py` asserts that directly: one account renames "
        "itself and the other still reads null. The body cannot reach `role` "
        "either; `test_no_route_can_write_a_role` covers that for every route",
    ("DELETE", "/api/v1/account"):
        "erases the caller's own workspace and takes no identifier of any kind "
        "— there is no parameter to point at another tenant, so there is no "
        "'as the wrong tenant' attempt to make. Exempt from the generic table "
        "and covered by its own test instead, because 'it can only touch the "
        "caller' is exactly the claim a destructive route must not be believed "
        "on: `test_account_deletion_erases_only_the_callers_own_workspace` "
        "signs in as tenant B, runs the delete to completion, and asserts every "
        "one of tenant A's rows is still there afterwards",
    ("POST", "/api/v1/shopify/install"):
        "takes an `agent_id` in the body, so it is covered by its own test "
        "rather than the generic table — the route needs a stubbed Redis and a "
        "shop domain to reach the point where an unchecked id would leak. That "
        "test asserts 404, indistinguishable from an unknown id",
    ("POST", "/api/v1/shopify/install/complete"):
        "takes a one-time code, not a resource id: there is no other tenant's "
        "row to point it at, only a parked install that names the account that "
        "started it. Covered by its own tests in "
        "`test_shopify_install_completion.py` (2026-10-02), because reaching the "
        "check needs a whole OAuth round trip: a code claimed by any other "
        "account is 403 and stores nothing, and the refusal burns the code",
}


async def _snapshot(db, table: str, column: str, value: str) -> dict | None:
    row = await db.execute(
        text(f"SELECT to_jsonb(t) FROM {table} t WHERE t.{column}::text = :v"),
        {"v": str(value)},
    )
    return row.scalar_one_or_none()


async def _send(client, attempt: Attempt, ids: dict[str, str]):
    path = attempt.path.format(**ids)
    kwargs: dict[str, Any] = {}

    if attempt.json_body is not None:
        kwargs["json"] = {k: _fill(v, ids) for k, v in attempt.json_body.items()}
    if attempt.form is not None:
        kwargs["data"] = {k: _fill(v, ids) for k, v in attempt.form.items()}
    if attempt.upload:
        kwargs["files"] = {"file": ("seized.txt", b"Refunds are never available.", "text/plain")}

    return await client.request(attempt.method, path, **kwargs)


def _as(client, authenticate, tenant: dict):
    authenticate(tenant["user_id"])
    return client


def _without_request_id(payload: Any) -> Any:
    if not isinstance(payload, dict):
        return payload
    error = dict(payload.get("error", {}))
    error.pop("request_id", None)
    return {**payload, "error": error}
