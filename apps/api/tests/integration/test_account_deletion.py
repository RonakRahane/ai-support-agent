from __future__ import annotations

import uuid as uuidlib

import pytest
from sqlalchemy import text

from app.core.account.purge import purge_account, purge_conversations, purge_knowledge
from app.core.account.identity_close import close_deleted_identity

pytestmark = pytest.mark.asyncio


_OWNED_TABLES: dict[str, str] = {
    "agents": "SELECT count(*) FROM agents WHERE user_id = :u",
    "conversations": "SELECT count(*) FROM conversations WHERE user_id = :u",
    "messages": (
        "SELECT count(*) FROM messages m JOIN conversations c "
        "ON c.id = m.conversation_id WHERE c.user_id = :u"
    ),
    "decision_traces": (
        "SELECT count(*) FROM decision_traces d JOIN conversations c "
        "ON c.id = d.conversation_id WHERE c.user_id = :u"
    ),
    "agent_runs": "SELECT count(*) FROM agent_runs WHERE user_id = :u",
    "escalations": (
        "SELECT count(*) FROM escalations e JOIN conversations c "
        "ON c.id = e.conversation_id WHERE c.user_id = :u"
    ),
    "support_thread_events": (
        "SELECT count(*) FROM support_thread_events s JOIN escalations e "
        "ON e.id = s.escalation_id JOIN conversations c "
        "ON c.id = e.conversation_id WHERE c.user_id = :u"
    ),
    "interaction_metrics": "SELECT count(*) FROM interaction_metrics WHERE user_id = :u",
    "tool_calls": "SELECT count(*) FROM tool_calls WHERE user_id = :u",
    "answer_feedback": "SELECT count(*) FROM answer_feedback WHERE user_id = :u",
    "knowledge_sources": "SELECT count(*) FROM knowledge_sources WHERE user_id = :u",
    "documents": "SELECT count(*) FROM documents WHERE user_id = :u",
    "qa_pairs": "SELECT count(*) FROM qa_pairs WHERE user_id = :u",
    "agent_memories": "SELECT count(*) FROM agent_memories WHERE user_id = :u",
    "agent_notes": "SELECT count(*) FROM agent_notes WHERE user_id = :u",
    "agent_note_versions": "SELECT count(*) FROM agent_note_versions WHERE user_id = :u",
    "knowledge_gaps": "SELECT count(*) FROM knowledge_gaps WHERE user_id = :u",
    "gap_suppressions": "SELECT count(*) FROM gap_suppressions WHERE user_id = :u",
    "unanswered_queries": "SELECT count(*) FROM unanswered_queries WHERE user_id = :u",
    "usage_logs": "SELECT count(*) FROM usage_logs WHERE user_id = :u",
    "usage_counters": "SELECT count(*) FROM usage_counters WHERE user_id = :u",
    "policies": "SELECT count(*) FROM policies WHERE user_id = :u",
    "shopify_connections": "SELECT count(*) FROM shopify_connections WHERE user_id = :u",
    "credit_ledger": "SELECT count(*) FROM credit_ledger WHERE user_id = :u",
    "users": "SELECT count(*) FROM users WHERE id = :u",
}


async def _counts(db, user_id: str) -> dict[str, int]:
    """Label is tbl, not t: SQLAlchemy's Row.t is an alias for the whole row, not the column."""
    union = " UNION ALL ".join(
        f"SELECT '{table}' AS tbl, (%s) AS n" % sql
        for table, sql in _OWNED_TABLES.items()
    )
    rows = (await db.execute(text(union), {"u": user_id})).all()
    return {row.tbl: int(row.n) for row in rows}


async def _seed(db, *, user_id: str, agent_id: str, marker: str) -> dict:
    seeded = (
        await db.execute(
            text(
                """
                WITH conversation AS (
                    INSERT INTO conversations (id, user_id, agent_id, status, summary,
                                               created_at, last_activity)
                    VALUES (gen_random_uuid(), :user, :agent, 'active', :summary,
                            now(), now())
                 RETURNING id
                ),
                msg AS (
                    INSERT INTO messages (id, conversation_id, role, content, created_at)
                    SELECT gen_random_uuid(), conversation.id, 'user', :message, now()
                      FROM conversation RETURNING id
                ),
                run AS (
                    INSERT INTO agent_runs (id, trace_id, conversation_id, user_id,
                                            agent_id, status, outcome, created_at)
                    SELECT gen_random_uuid(), :trace, conversation.id, :user, :agent,
                           'completed', 'answered', now()
                      FROM conversation RETURNING id
                ),
                step AS (
                    INSERT INTO decision_traces (id, trace_id, conversation_id, action,
                                                 created_at)
                    SELECT gen_random_uuid(), :trace, conversation.id, 'agent_loop', now()
                      FROM conversation RETURNING id
                ),
                escalation AS (
                    INSERT INTO escalations (id, conversation_id, ticket_id, status,
                                             priority, reason, context, created_at)
                    SELECT gen_random_uuid(), conversation.id, :ticket, 'pending',
                           'high', :reason, '{}'::jsonb, now()
                      FROM conversation RETURNING id, ticket_id
                ),
                thread_event AS (
                    INSERT INTO support_thread_events (id, escalation_id, ticket_id,
                                                       to_state, actor, created_at)
                    SELECT gen_random_uuid(), escalation.id, escalation.ticket_id,
                           'ESCALATED', 'agent', now()
                      FROM escalation RETURNING id
                ),
                metric AS (
                    INSERT INTO interaction_metrics (id, user_id, conversation_id,
                                                     agent_id, outcome, created_at)
                    SELECT gen_random_uuid(), :user, conversation.id, :agent,
                           'answered', now()
                      FROM conversation RETURNING id
                ),
                tool AS (
                    INSERT INTO tool_calls (id, trace_id, conversation_id, user_id,
                                            agent_id, tool_name, created_at)
                    SELECT gen_random_uuid(), :trace, conversation.id, :user, :agent,
                           'search_kb', now()
                      FROM conversation RETURNING id
                ),
                feedback AS (
                    INSERT INTO answer_feedback (id, user_id, agent_id, agent_run_id,
                                                 conversation_id, rating, source,
                                                 created_at)
                    SELECT gen_random_uuid(), :user, :agent, run.id, conversation.id,
                           'up', 'widget', now()
                      FROM run, conversation RETURNING id
                ),
                source AS (
                    INSERT INTO knowledge_sources (id, user_id, agent_id, title,
                                                   source_type, status, chunk_count,
                                                   original_uri, created_at, updated_at)
                    VALUES (gen_random_uuid(), :user, :agent, :source_title, 'text',
                            'READY', 1, :original_uri, now(), now())
                 RETURNING id
                ),
                chunk AS (
                    INSERT INTO documents (id, user_id, agent_id, title, content,
                                           source_type, chunk_index, parent_doc_id,
                                           created_at)
                    SELECT gen_random_uuid(), :user, :agent, :chunk_title,
                           :chunk_content, 'text', 0, source.id, now()
                      FROM source RETURNING id
                ),
                orphan AS (
                    INSERT INTO documents (id, user_id, agent_id, title, content,
                                           source_type, chunk_index, parent_doc_id,
                                           created_at)
                    VALUES (gen_random_uuid(), :user, :agent, :orphan_title,
                            :orphan_content, 'text', 0, NULL, now())
                 RETURNING id
                ),
                qa AS (
                    INSERT INTO qa_pairs (id, user_id, agent_id, source_id, question,
                                          answer, citations, created_at, updated_at)
                    SELECT gen_random_uuid(), :user, :agent, source.id, :qa_question,
                           :qa_answer,
                           jsonb_build_array(jsonb_build_object(
                               'kind', 'chunk', 'chunk_id', gen_random_uuid()::text,
                               'title', 'Refund Policy')),
                           now(), now()
                      FROM source RETURNING id
                ),
                memory AS (
                    INSERT INTO agent_memories (id, user_id, agent_id, section, title,
                                                summary, details_md, status, confidence,
                                                source_thread_id, source_run_id,
                                                token_estimate, used_count, created_at,
                                                updated_at)
                    SELECT gen_random_uuid(), :user, :agent, 'playbook', :memory_title,
                           :memory_summary, :memory_details, 'proposed', 0.8,
                           conversation.id::text, :trace, 20, 0, now(), now()
                      FROM conversation RETURNING id
                ),
                note AS (
                    INSERT INTO agent_notes (id, user_id, agent_id, content_md, version,
                                             updated_by, created_at, updated_at)
                    VALUES (gen_random_uuid(), :user, :agent, :note_md, 1, :user, now(), now())
                 ON CONFLICT (agent_id) DO NOTHING
                 RETURNING id
                ),
                note_version AS (
                    INSERT INTO agent_note_versions (id, note_id, user_id, agent_id, version,
                                                     content_md, changed_by, changed_at)
                    SELECT gen_random_uuid(), note.id, :user, :agent, 0, '', :user, now()
                      FROM note RETURNING id
                ),
                gap AS (
                    INSERT INTO knowledge_gaps (id, user_id, agent_id, question_text,
                                                cluster_key, occurrence_count,
                                                sample_run_ids, failure_mode, status,
                                                first_seen_at, last_seen_at, created_at,
                                                updated_at)
                    VALUES (gen_random_uuid(), :user, :agent, :gap_question, :cluster, 3,
                            '["run-1"]'::jsonb, 'no_results', 'open', now(), now(),
                            now(), now())
                 RETURNING id
                ),
                suppression AS (
                    INSERT INTO gap_suppressions (user_id, agent_id, cluster_key, deleted_at)
                    VALUES (:user, :agent, :suppressed_cluster, now())
                 RETURNING agent_id
                ),
                unanswered AS (
                    INSERT INTO unanswered_queries (id, user_id, agent_id, query,
                                                    created_at)
                    VALUES (gen_random_uuid(), :user, :agent, :unanswered_query, now())
                 RETURNING id
                ),
                usage_log AS (
                    INSERT INTO usage_logs (id, user_id, agent_id, action, created_at)
                    VALUES (gen_random_uuid(), :user, :agent, 'chat_message', now())
                 RETURNING id
                ),
                counter AS (
                    -- `ON CONFLICT DO NOTHING` because `uq_usage_user_period_feature`
                    -- is per (user, period, feature) and not per agent: a test that
                    -- seeds two agents for one merchant would otherwise fail on the
                    -- constraint working correctly. One counter row is all the
                    -- scope assertions need.
                    INSERT INTO usage_counters (id, user_id, agent_id, period, feature,
                                                count, updated_at)
                    VALUES (gen_random_uuid(), :user, :agent, '2026-08', 'conversations',
                            1, now())
                 ON CONFLICT DO NOTHING
                 RETURNING id
                ),
                policy AS (
                    INSERT INTO policies (id, user_id, agent_id, name, policy_type,
                                          refusal_message, created_at)
                    VALUES (gen_random_uuid(), :user, :agent, :policy_name, 'regex',
                            :refusal, now())
                 RETURNING id
                ),
                store AS (
                    INSERT INTO shopify_connections (id, user_id, agent_id, shop_domain,
                                                     access_token_encrypted, scopes,
                                                     status, installed_at, updated_at)
                    VALUES (gen_random_uuid(), :user, :agent, :shop, 'ciphertext',
                            'read_orders', 'active', now(), now())
                 RETURNING id
                ),
                ledger AS (
                    INSERT INTO credit_ledger (id, user_id, entry_type, amount,
                                               balance_after, reason, period, cost_usd,
                                               idempotency_key, created_at)
                    VALUES (gen_random_uuid(), :user, 'topup', 1000, 1000, :ledger_reason,
                            '2026-08', 0, :idempotency, now())
                 RETURNING id
                )
                SELECT conversation.id::text AS conversation,
                       source.id::text       AS source,
                       orphan.id::text       AS orphan,
                       ledger.id::text       AS ledger
                  FROM conversation, source, orphan, ledger
                """
            ),
            {
                "user": user_id,
                "agent": agent_id,
                "summary": f"{marker} summary",
                "message": f"{marker} where is my order",
                "trace": f"trace_{marker}",
                "ticket": f"TCK-{marker}",
                "reason": f"{marker} could not answer",
                "source_title": f"{marker} refund policy",
                "original_uri": f"originals/{user_id}/{marker}/original.txt",
                "chunk_title": f"{marker} refund policy chunk",
                "chunk_content": f"{marker} refunds within thirty days",
                "orphan_title": f"{marker} legacy chunk",
                "orphan_content": f"{marker} a chunk with no parent source",
                "qa_question": f"{marker} what is the refund window",
                "qa_answer": f"{marker} thirty days",
                "memory_title": f"{marker} escalate angry customers",
                "memory_summary": f"{marker} how anger is handled",
                "memory_details": f"{marker} the playbook",
                "note_md": f"## {marker} offer\n10% off this week",
                "gap_question": f"{marker} do you ship to Canada",
                "cluster": marker,
                "suppressed_cluster": f"{marker}-deleted",
                "unanswered_query": f"{marker} do you ship to Mars",
                "policy_name": f"{marker} no refunds promise",
                "refusal": f"{marker} I cannot promise that",
                "shop": f"{marker.lower()}.myshopify.com",
                "ledger_reason": f"{marker} top-up",
                "idempotency": f"idem_{marker}",
            },
        )
    ).one()
    await db.commit()
    return {
        "conversation": seeded.conversation,
        "source": seeded.source,
        "orphan": seeded.orphan,
        "ledger": seeded.ledger,
    }


def _marker() -> str:
    return f"ACC{uuidlib.uuid4().hex[:10].upper()}"


def _assert_scope(before: dict, after: dict, *, emptied: set[str]) -> None:
    for table in before:
        if table in emptied:
            assert after[table] == 0, (
                f"{table} still holds {after[table]} row(s) after a delete whose "
                f"scope includes it"
            )
        else:
            assert after[table] == before[table], (
                f"{table} went from {before[table]} to {after[table]} rows — this "
                f"delete is not supposed to touch it"
            )


async def test_deleting_conversations_leaves_the_agent_its_knowledge_and_its_ledger(
    db, tenant
):
    marker = _marker()
    await _seed(db, user_id=tenant["user_id"], agent_id=tenant["agent_id"], marker=marker)

    before = await _counts(db, tenant["user_id"])
    result = await purge_conversations(db, user_id=tenant["user_id"])
    after = await _counts(db, tenant["user_id"])

    assert result.deleted == 1
    assert result.complete
    _assert_scope(before, after, emptied={
        "conversations", "messages", "decision_traces", "agent_runs",
        "escalations", "support_thread_events", "interaction_metrics",
        "tool_calls", "answer_feedback",
    })


async def test_deleting_conversations_clears_the_redis_buffer(db, tenant):
    from app.core.memory.short_term import ShortTermMemory, _conv_key, _get_redis

    marker = _marker()
    ids = await _seed(db, user_id=tenant["user_id"], agent_id=tenant["agent_id"],
                      marker=marker)

    memory = ShortTermMemory()
    await memory.save_messages(ids["conversation"], [{"role": "user", "content": marker}])
    assert await _get_redis().get(_conv_key(ids["conversation"])) is not None

    result = await purge_conversations(db, user_id=tenant["user_id"])

    assert await _get_redis().get(_conv_key(ids["conversation"])) is None, (
        "the transcript is gone from Postgres but still in the buffer the agent "
        "reads before it — the merchant was told their conversations were deleted "
        "and the next customer message will still be answered with this one in "
        "context"
    )
    assert result.buffers_cleared == 1, (
        "the buffer was cleared but the count was not reported, so the page's "
        "summary understates what happened"
    )


async def test_a_purge_narrowed_to_one_agent_leaves_the_other_agent_alone(
    db, tenant, make_agent
):
    marker, other_marker = _marker(), _marker()
    second = await make_agent(user_id=tenant["user_id"], name="Second Agent")
    await _seed(db, user_id=tenant["user_id"], agent_id=tenant["agent_id"], marker=marker)
    await _seed(db, user_id=tenant["user_id"], agent_id=second, marker=other_marker)

    result = await purge_conversations(
        db, user_id=tenant["user_id"], agent_id=tenant["agent_id"]
    )

    assert result.deleted == 1
    survivors = await db.execute(
        text("SELECT count(*) FROM conversations WHERE agent_id = :a"), {"a": second}
    )
    assert survivors.scalar() == 1, "narrowing to one agent cleared the other one too"


async def test_deleting_conversations_drops_the_words_the_improvement_queue_quoted(
    db, tenant, make_agent
):
    import json

    marker, other_marker = _marker(), _marker()
    second = await make_agent(user_id=tenant["user_id"], name="Second Agent")
    await _seed(db, user_id=tenant["user_id"], agent_id=tenant["agent_id"], marker=marker)

    def evidence(tag: str) -> str:
        return json.dumps({
            "replies": [{"message_id": f"m-{tag}", "ticket_id": f"TCK-{tag}",
                         "excerpt": f"{tag} Hi Sam, your parcel to 12 Elm St left today"}],
            "customer_questions": [f"{tag} where is my order to 12 Elm St"],
        })

    for agent_id, tag in ((tenant["agent_id"], marker), (second, other_marker)):
        await db.execute(
            text(
                "INSERT INTO improvement_suggestions (id, user_id, agent_id, kind, status, "
                "cluster_key, question, proposed_answer, evidence, provenance, created_at, updated_at) "
                "VALUES (gen_random_uuid(), :u, :a, 'answer', 'draft', :k, 'Where is my order?', "
                "'Orders ship within two business days.', CAST(:e AS jsonb), :p, now(), now())"
            ),
            {"u": tenant["user_id"], "a": agent_id, "k": f"where order {tag}", "e": evidence(tag),
             "p": f"team_reply:m-{tag}"},
        )

    await purge_conversations(db, user_id=tenant["user_id"], agent_id=tenant["agent_id"])

    rows = {
        row.agent_id: row
        for row in (await db.execute(
            text("SELECT agent_id, evidence, question, proposed_answer FROM improvement_suggestions "
                 "WHERE user_id = :u"),
            {"u": tenant["user_id"]},
        )).all()
    }
    purged, kept = rows[tenant["agent_id"]], rows[second]
    assert "Elm St" not in json.dumps(purged.evidence), "the queue kept the purged transcript's words"
    assert purged.evidence == {
        "replies": [{"message_id": f"m-{marker}", "ticket_id": f"TCK-{marker}"}],
        "customer_questions": [],
    }
    assert (purged.question, purged.proposed_answer) == (
        "Where is my order?", "Orders ship within two business days.",
    )
    assert f"{other_marker} Hi Sam" in json.dumps(kept.evidence), (
        "narrowing to one agent scrubbed the other one too"
    )


async def test_deleting_knowledge_leaves_every_conversation_standing(db, tenant):
    marker = _marker()
    await _seed(db, user_id=tenant["user_id"], agent_id=tenant["agent_id"], marker=marker)

    before = await _counts(db, tenant["user_id"])
    result = await purge_knowledge(db, user_id=tenant["user_id"])
    after = await _counts(db, tenant["user_id"])

    assert result.deleted == 1
    assert result.orphan_chunks_removed == 1, (
        "the pre-02.5 chunk with no parent source survived — those are live "
        "vectors in a knowledge base the merchant was told is empty"
    )
    assert result.complete
    _assert_scope(
        before, after,
        emptied={"knowledge_sources", "documents", "qa_pairs", "agent_notes", "agent_note_versions"},
    )


async def test_deleting_knowledge_removes_the_stored_original(db, tenant, tmp_path):
    from app.core.knowledge import sources as sources_module
    from app.core.storage.local import LocalObjectStore

    marker = _marker()
    store = LocalObjectStore(str(tmp_path))
    key = f"originals/{tenant['user_id']}/{uuidlib.uuid4()}/original.txt"
    await store.put(key, b"refunds within thirty days", content_type="text/plain")
    assert await store.exists(key)

    await db.execute(
        text(
            "INSERT INTO knowledge_sources (id, user_id, agent_id, title, source_type,"
            " status, chunk_count, original_uri, created_at, updated_at)"
            " VALUES (gen_random_uuid(), :u, :a, :t, 'pdf', 'READY', 1, :uri,"
            " now(), now())"
        ),
        {"u": tenant["user_id"], "a": tenant["agent_id"], "t": f"{marker} policy",
         "uri": key},
    )
    await db.commit()

    original_getter = sources_module.get_object_store
    sources_module.get_object_store = lambda: store
    try:
        result = await purge_knowledge(db, user_id=tenant["user_id"])
    finally:
        sources_module.get_object_store = original_getter

    assert result.originals_removed == 1
    assert not await store.exists(key), (
        "the row is gone and the merchant's file is still in our storage, with "
        "nothing left that knows it is there"
    )


async def test_deleting_an_account_empties_every_scoped_table_and_keeps_the_ledger(
    db, tenant
):
    """The users row stays (the next request recreates it) and the ledger, anchored to it, is retained."""
    marker = _marker()
    await _seed(db, user_id=tenant["user_id"], agent_id=tenant["agent_id"], marker=marker)

    before = await _counts(db, tenant["user_id"])
    result = await purge_account(db, user_id=tenant["user_id"])
    after = await _counts(db, tenant["user_id"])

    assert result["complete"], result
    assert result["credit_entries_retained"] == 1, (
        "the response did not report the credit ledger entry it is supposed to be "
        "keeping. Either the ledger was destroyed — which is the silent cascade "
        "`purge_account` exists to avoid — or the retention stopped being stated, "
        "which leaves a caller believing the erasure was total"
    )
    _assert_scope(before, after, emptied=set(_OWNED_TABLES) - {"credit_ledger", "users"})


async def test_account_deletion_removes_a_store_no_agent_was_pointed_at(db, tenant):
    marker = _marker()
    await db.execute(
        text(
            "INSERT INTO shopify_connections (id, user_id, agent_id, shop_domain,"
            " access_token_encrypted, scopes, status, installed_at, updated_at)"
            " VALUES (gen_random_uuid(), :u, NULL, :shop, 'ciphertext', 'read_orders',"
            " 'active', now(), now())"
        ),
        {"u": tenant["user_id"], "shop": f"{marker.lower()}-unbound.myshopify.com"},
    )
    await db.commit()

    result = await purge_account(db, user_id=tenant["user_id"])

    assert result["complete"], result
    left = await db.execute(
        text("SELECT count(*) FROM shopify_connections WHERE user_id = :u"),
        {"u": tenant["user_id"]},
    )
    assert left.scalar() == 0, (
        "an unbound Shopify connection survived account deletion, so the "
        "merchant's encrypted store token is still in our database after they "
        "asked for everything to be erased"
    )


async def test_re_running_the_account_delete_succeeds_and_changes_nothing(db, tenant):
    marker = _marker()
    await _seed(db, user_id=tenant["user_id"], agent_id=tenant["agent_id"], marker=marker)

    first = await purge_account(db, user_id=tenant["user_id"])
    settled = await _counts(db, tenant["user_id"])
    second = await purge_account(db, user_id=tenant["user_id"])

    assert first["complete"] and second["complete"]
    assert second["conversations"]["deleted"] == 0
    assert second["knowledge"]["deleted"] == 0
    assert second["agents"]["deleted"] == 0
    assert await _counts(db, tenant["user_id"]) == settled, (
        "re-running the delete changed something, so it is not idempotent"
    )


async def test_a_large_account_is_deleted_in_bounded_pages(db, tenant):
    from app.core.account.purge import CONVERSATION_PAGE

    over = CONVERSATION_PAGE + 7
    await db.execute(
        text(
            "INSERT INTO conversations (id, user_id, agent_id, status, created_at,"
            " last_activity) SELECT gen_random_uuid(), :u, :a, 'active', now(), now()"
            " FROM generate_series(1, :n)"
        ),
        {"u": tenant["user_id"], "a": tenant["agent_id"], "n": over},
    )
    await db.commit()

    first = await purge_conversations(db, user_id=tenant["user_id"])
    assert first.deleted == CONVERSATION_PAGE
    assert first.remaining == 7, "the page bound did not hold"
    assert not first.complete

    second = await purge_conversations(db, user_id=tenant["user_id"])
    assert second.deleted == 7
    assert second.complete


async def test_the_clerk_webhook_erases_the_ledger_and_says_how_many(db, tenant):
    marker = _marker()
    await _seed(db, user_id=tenant["user_id"], agent_id=tenant["agent_id"], marker=marker)

    outcome = await close_deleted_identity(db, user_id=tenant["user_id"])

    assert outcome["credit_entries_erased"] == 1
    after = await _counts(db, tenant["user_id"])
    assert after == {table: 0 for table in _OWNED_TABLES}, (
        f"a deleted Clerk identity left rows behind: "
        f"{ {t: n for t, n in after.items() if n} }"
    )
