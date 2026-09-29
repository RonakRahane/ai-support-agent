from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError


@pytest_asyncio.fixture
async def scaffold(db, tenant):
    conversation = (
        await db.execute(
            text(
                """
                INSERT INTO conversations (id, user_id, agent_id, created_at, last_activity)
                VALUES (gen_random_uuid(), :u, :a, now(), now()) RETURNING id::text
                """
            ),
            {"u": tenant["user_id"], "a": tenant["agent_id"]},
        )
    ).scalar_one()
    return {**tenant, "conversation_id": conversation}


async def _rejects(db, constraint: str, sql: str, params: dict) -> None:
    with pytest.raises(IntegrityError, match=constraint):
        await db.execute(text(sql), params)
        await db.flush()
    await db.rollback()


@pytest.mark.asyncio
async def test_a_usage_counter_cannot_go_negative(db, tenant):
    await _rejects(
        db,
        "chk_usage_counters_count",
        """
        INSERT INTO usage_counters (id, user_id, agent_id, period, feature, count, updated_at)
        VALUES (gen_random_uuid(), :u, :a, '2026-08', 'conversations', -1, now())
        """,
        {"u": tenant["user_id"], "a": tenant["agent_id"]},
    )


@pytest.mark.asyncio
async def test_an_agents_temperature_cannot_leave_the_range_every_provider_accepts(db, tenant):
    await _rejects(
        db,
        "chk_agents_temperature_range",
        "UPDATE agents SET temperature = 1.7 WHERE id = :a",
        {"a": tenant["agent_id"]},
    )


@pytest.mark.asyncio
async def test_an_agents_refusal_floor_cannot_be_stored_as_zero(db, tenant):
    await _rejects(
        db,
        "chk_agents_escalation_threshold_range",
        "UPDATE agents SET escalation_threshold = 0 WHERE id = :a",
        {"a": tenant["agent_id"]},
    )


@pytest.mark.asyncio
async def test_an_agents_refusal_floor_cannot_be_stored_above_its_ceiling(db, tenant):
    await _rejects(
        db,
        "chk_agents_escalation_threshold_range",
        "UPDATE agents SET escalation_threshold = 0.95 WHERE id = :a",
        {"a": tenant["agent_id"]},
    )


@pytest.mark.asyncio
async def test_an_agent_may_hold_no_choice_at_all(db, tenant):
    await db.execute(
        text(
            "UPDATE agents SET temperature = NULL, escalation_threshold = NULL "
            "WHERE id = :a"
        ),
        {"a": tenant["agent_id"]},
    )
    await db.flush()

    row = (
        await db.execute(
            text(
                "SELECT temperature, escalation_threshold FROM agents WHERE id = :a"
            ),
            {"a": tenant["agent_id"]},
        )
    ).one()
    assert row == (None, None)


@pytest.mark.asyncio
async def test_a_negative_cost_is_refused(db, scaffold):
    await _rejects(
        db,
        "chk_metrics_cost",
        """
        INSERT INTO interaction_metrics
            (id, user_id, agent_id, conversation_id, outcome, cost_usd, created_at)
        VALUES (gen_random_uuid(), :u, :a, cast(:c as uuid), 'answered', -0.5, now())
        """,
        {"u": scaffold["user_id"], "a": scaffold["agent_id"], "c": scaffold["conversation_id"]},
    )


@pytest.mark.asyncio
async def test_negative_elapsed_time_is_refused(db, scaffold):
    await _rejects(
        db,
        "chk_metrics_resolution_ms",
        """
        INSERT INTO interaction_metrics
            (id, user_id, agent_id, conversation_id, outcome, resolution_time_ms, created_at)
        VALUES (gen_random_uuid(), :u, :a, cast(:c as uuid), 'answered', -3000, now())
        """,
        {"u": scaffold["user_id"], "a": scaffold["agent_id"], "c": scaffold["conversation_id"]},
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("score", [1.7, -0.2])
async def test_confidence_outside_zero_to_one_is_refused(db, scaffold, score):
    await _rejects(
        db,
        "chk_messages_confidence_range",
        """
        INSERT INTO messages (id, conversation_id, role, content, confidence_score, created_at)
        VALUES (gen_random_uuid(), cast(:c as uuid), 'assistant', 'x', :s, now())
        """,
        {"c": scaffold["conversation_id"], "s": score},
    )


@pytest.mark.asyncio
async def test_a_valid_confidence_score_is_accepted(db, scaffold):
    for score in (0.0, 0.5, 1.0):
        await db.execute(
            text(
                """
                INSERT INTO messages (id, conversation_id, role, content, confidence_score, created_at)
                VALUES (gen_random_uuid(), cast(:c as uuid), 'assistant', 'x', :s, now())
                """
            ),
            {"c": scaffold["conversation_id"], "s": score},
        )
    await db.flush()


@pytest.mark.asyncio
async def test_an_invented_source_type_is_refused(db, tenant):
    await _rejects(
        db,
        "chk_documents_source_type",
        """
        INSERT INTO documents (id, user_id, agent_id, title, content, source_type, chunk_index)
        VALUES (gen_random_uuid(), :u, :a, 't', 'c', 'manual', 0)
        """,
        {"u": tenant["user_id"], "a": tenant["agent_id"]},
    )


@pytest.mark.asyncio
async def test_an_invented_message_role_is_refused(db, scaffold):
    await _rejects(
        db,
        "chk_messages_role",
        """
        INSERT INTO messages (id, conversation_id, role, content, created_at)
        VALUES (gen_random_uuid(), cast(:c as uuid), 'system', 'x', now())
        """,
        {"c": scaffold["conversation_id"]},
    )


@pytest.mark.asyncio
async def test_an_invented_conversation_status_is_refused(db, tenant):
    await _rejects(
        db,
        "chk_conversations_status",
        """
        INSERT INTO conversations (id, user_id, agent_id, status, created_at, last_activity)
        VALUES (gen_random_uuid(), :u, :a, 'archived', now(), now())
        """,
        {"u": tenant["user_id"], "a": tenant["agent_id"]},
    )


@pytest.mark.asyncio
async def test_a_resolved_ticket_must_have_a_resolution_time(db, scaffold):
    await _rejects(
        db,
        "chk_escalations_state_resolution",
        """
        INSERT INTO escalations
            (id, conversation_id, ticket_id, status, priority, reason, context, created_at)
        VALUES (gen_random_uuid(), cast(:c as uuid), :t, 'resolved', 'low', 'r', '{}', now())
        """,
        {"c": scaffold["conversation_id"], "t": f"TKT-{uuid.uuid4().hex[:8]}"},
    )


@pytest.mark.asyncio
async def test_a_closed_ticket_must_have_a_resolution_time_too(db, scaffold):
    await _rejects(
        db,
        "chk_escalations_state_resolution",
        """
        INSERT INTO escalations
            (id, conversation_id, ticket_id, status, priority, reason, context, created_at)
        VALUES (gen_random_uuid(), cast(:c as uuid), :t, 'closed', 'low', 'r', '{}', now())
        """,
        {"c": scaffold["conversation_id"], "t": f"TKT-{uuid.uuid4().hex[:8]}"},
    )


@pytest.mark.asyncio
async def test_an_inserted_status_is_not_rewritten(db, scaffold):
    ticket = f"TKT-{uuid.uuid4().hex[:8]}"
    await db.execute(
        text(
            """
            INSERT INTO escalations
                (id, conversation_id, ticket_id, status, priority, reason, context,
                 created_at, resolved_at)
            VALUES (gen_random_uuid(), cast(:c as uuid), :t, 'resolved', 'low', 'r', '{}',
                    now(), now())
            """
        ),
        {"c": scaffold["conversation_id"], "t": ticket},
    )
    await db.flush()

    state, status = (
        await db.execute(
            text("SELECT state, status FROM escalations WHERE ticket_id = :t"),
            {"t": ticket},
        )
    ).one()

    assert (state, status) == ("RESOLVED", "resolved"), (
        "the row stored is not the row the caller asked for: a legacy writer's "
        "status was discarded and replaced from the state column's default"
    )


@pytest.mark.asyncio
async def test_an_inserted_state_fills_in_the_legacy_status(db, scaffold):
    ticket = f"TKT-{uuid.uuid4().hex[:8]}"
    await db.execute(
        text(
            """
            INSERT INTO escalations
                (id, conversation_id, ticket_id, state, priority, reason, context,
                 created_at, assigned_to)
            VALUES (gen_random_uuid(), cast(:c as uuid), :t, 'IN_PROGRESS', 'low', 'r', '{}',
                    now(), 'priya')
            """
        ),
        {"c": scaffold["conversation_id"], "t": ticket},
    )
    await db.flush()

    state, status = (
        await db.execute(
            text("SELECT state, status FROM escalations WHERE ticket_id = :t"),
            {"t": ticket},
        )
    ).one()

    assert (state, status) == ("IN_PROGRESS", "assigned")


@pytest.mark.asyncio
async def test_an_insert_that_contradicts_itself_is_refused(db, scaffold):
    await _rejects(
        db,
        "chk_escalations_state_status",
        """
        INSERT INTO escalations
            (id, conversation_id, ticket_id, state, status, priority, reason, context,
             created_at, resolved_at)
        VALUES (gen_random_uuid(), cast(:c as uuid), :t, 'RESOLVED', 'pending', 'low', 'r',
                '{}', now(), now())
        """,
        {"c": scaffold["conversation_id"], "t": f"TKT-{uuid.uuid4().hex[:8]}"},
    )


@pytest.mark.asyncio
async def test_a_resolved_ticket_with_a_timestamp_is_accepted(db, scaffold):
    await db.execute(
        text(
            """
            INSERT INTO escalations
                (id, conversation_id, ticket_id, status, priority, reason, context,
                 created_at, resolved_at)
            VALUES (gen_random_uuid(), cast(:c as uuid), :t, 'resolved', 'low', 'r', '{}',
                    now(), now())
            """
        ),
        {"c": scaffold["conversation_id"], "t": f"TKT-{uuid.uuid4().hex[:8]}"},
    )
    await db.flush()


@pytest.mark.asyncio
async def test_updated_at_moves_on_a_raw_sql_update(db, tenant):
    before = (
        await db.execute(
            text("SELECT updated_at FROM agents WHERE id = :a"), {"a": tenant["agent_id"]}
        )
    ).scalar_one()

    await db.execute(
        text("UPDATE agents SET name = 'Renamed' WHERE id = :a"), {"a": tenant["agent_id"]}
    )

    after = (
        await db.execute(
            text("SELECT updated_at FROM agents WHERE id = :a"), {"a": tenant["agent_id"]}
        )
    ).scalar_one()

    assert after > before, "updated_at did not move on a raw SQL update"


@pytest.mark.asyncio
async def test_every_updated_at_table_has_the_trigger(db):
    with_column = {
        r[0]
        for r in await db.execute(
            text(
                """
                SELECT table_name FROM information_schema.columns
                WHERE table_schema = 'public' AND column_name = 'updated_at'
                """
            )
        )
    }
    with_trigger = {
        r[0]
        for r in await db.execute(
            text(
                """
                SELECT c.relname FROM pg_trigger t
                JOIN pg_class c ON c.oid = t.tgrelid
                WHERE NOT t.tgisinternal AND t.tgname LIKE '%updated_at'
                """
            )
        )
    }

    assert not with_column - with_trigger, (
        f"tables with updated_at but no trigger: {sorted(with_column - with_trigger)}"
    )
