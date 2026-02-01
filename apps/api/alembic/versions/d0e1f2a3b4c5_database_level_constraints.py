"""Adds range, enum and state check constraints, plus updated_at triggers.

Revision ID: d0e1f2a3b4c5
Revises: c9d0e1f2a3b4
Create Date: 2026-08-16
"""

from alembic import op


revision = "d0e1f2a3b4c5"
down_revision = "c9d0e1f2a3b4"
branch_labels = None
depends_on = None


NON_NEGATIVE = [
    ("usage_counters", "chk_usage_counters_count", "count >= 0"),
    ("usage_logs", "chk_usage_logs_tokens", "tokens_used >= 0"),
    ("usage_logs", "chk_usage_logs_cost", "cost_usd >= 0"),
    ("interaction_metrics", "chk_metrics_tokens", "tokens_used >= 0"),
    ("interaction_metrics", "chk_metrics_cost", "cost_usd >= 0"),
    ("interaction_metrics", "chk_metrics_resolution_ms", "resolution_time_ms >= 0"),
    ("tool_calls", "chk_tool_calls_duration", "duration_ms >= 0"),
    ("decision_traces", "chk_traces_tokens", "llm_tokens_used >= 0"),
    ("decision_traces", "chk_traces_duration", "duration_ms >= 0"),
    ("documents", "chk_documents_chunk_index", "chunk_index >= 0"),
    ("knowledge_sources", "chk_knowledge_sources_page_count", "page_count >= 0"),
]

CONFIDENCE_RANGE = [
    ("interaction_metrics", "chk_metrics_confidence_range"),
    ("decision_traces", "chk_traces_confidence_range"),
    ("messages", "chk_messages_confidence_range"),
]

ENUMS = [
    ("escalations", "chk_escalations_status",
     "status IN ('pending', 'assigned', 'resolved', 'closed')"),
    ("escalations", "chk_escalations_priority",
     "priority IN ('low', 'medium', 'high', 'critical')"),
    ("conversations", "chk_conversations_status",
     "status IN ('active', 'resolved', 'escalated')"),
    ("messages", "chk_messages_role", "role IN ('user', 'assistant')"),
    ("documents", "chk_documents_source_type",
     "source_type IN ('pdf', 'text', 'url', 'qa')"),
]

UPDATED_AT_TABLES = [
    "agents",
    "billing_customers",
    "billing_subscriptions",
    "knowledge_sources",
    "llm_models",
    "shopify_connections",
    "usage_counters",
]

JSONB_COMMENTS = {
    "agent_runs.trace_log":
        "[{action, reasoning, confidence_score, policy_applied, duration_ms, llm_tokens_used}] "
        "— capped at 100 steps, newest kept",
    "agents.config":
        "{greeting, layout, shape, style, color1, color2, icon, iconColor, size, placeholder} "
        "— widget appearance; a superset is tolerated, unknown keys ignored",
    "documents.metadata":
        "{page, section, heading_path, provider, url} — chunk provenance; all keys optional",
    "messages.sources":
        "[{chunk_id, title, excerpt}] — citations as approved by the verification gate",
    "tool_calls.arguments": "tool input after schema validation, redacted",
    "tool_calls.result_summary": "truncated tool output — never the full payload",
    "escalations.context":
        "{summary, docs_searched, suggested_response, similar_tickets}",
    "decision_traces.confidence_factors": "{retrieval, grounding, coverage, consistency}",
}


def upgrade() -> None:
    for table, name, expression in NON_NEGATIVE + ENUMS:
        op.create_check_constraint(name, table, expression)

    for table, name in CONFIDENCE_RANGE:
        op.create_check_constraint(
            name, table, "confidence_score IS NULL OR (confidence_score BETWEEN 0 AND 1)"
        )

    op.create_check_constraint(
        "chk_escalations_resolution",
        "escalations",
        "status <> 'resolved' OR resolved_at IS NOT NULL",
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
        BEGIN
            -- clock_timestamp(), not now(). `now()` is the *transaction* start
            -- time, and the models set `created_at` from Python wall-clock
            -- (`utc_now`) at flush time — which is later. A row created and
            -- updated in one transaction therefore ended up with
            -- `updated_at < created_at`, which the first run of the test below
            -- caught by asserting the value moved *forward* rather than merely
            -- changed.
            --
            -- Mixing a Python clock for defaults with a database clock for
            -- triggers is the underlying problem; `clock_timestamp()` advances
            -- within a transaction and so is never behind either.
            NEW.updated_at = clock_timestamp();
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    for table in UPDATED_AT_TABLES:
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_updated_at
            BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION set_updated_at()
            """
        )

    for target, contract in JSONB_COMMENTS.items():
        table, column = target.split(".")
        escaped = contract.replace("'", "''")
        op.execute(f"COMMENT ON COLUMN {table}.{column} IS '{escaped}'")


def downgrade() -> None:
    for target in JSONB_COMMENTS:
        table, column = target.split(".")
        op.execute(f"COMMENT ON COLUMN {table}.{column} IS NULL")

    for table in UPDATED_AT_TABLES:
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_updated_at ON {table}")
    op.execute("DROP FUNCTION IF EXISTS set_updated_at()")

    op.drop_constraint("chk_escalations_resolution", "escalations", type_="check")

    for table, name in CONFIDENCE_RANGE:
        op.drop_constraint(name, table, type_="check")

    for table, name, _ in NON_NEGATIVE + ENUMS:
        op.drop_constraint(name, table, type_="check")
