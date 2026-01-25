"""Adds the agent_runs table, one row per request.

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
Create Date: 2026-08-16
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "f6a7b8c9d0e1"
down_revision = "e5f6a7b8c9d0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "agent_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("trace_id", sa.String(length=100), nullable=False),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.String(length=100), nullable=False),
        sa.Column("agent_id", sa.String(length=100), nullable=True),
        sa.Column("runtime_type", sa.String(length=30), nullable=False, server_default="agentic"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="running"),
        sa.Column("outcome", sa.String(length=50), nullable=True),
        sa.Column("tool_call_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_cost_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("wall_time_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column("verification_passed", sa.Boolean(), nullable=True),
        sa.Column("query_category", sa.String(length=100), nullable=True),
        sa.Column("query_intent", sa.String(length=255), nullable=True),
        sa.Column("trace_log", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="CASCADE"),
        sa.CheckConstraint(
            "(status = 'running' AND outcome IS NULL AND completed_at IS NULL) "
            "OR (status IN ('completed', 'failed') AND outcome IS NOT NULL)",
            name="chk_agent_runs_completed_state",
        ),
        sa.CheckConstraint("tool_call_count >= 0", name="chk_agent_runs_tool_calls_non_negative"),
        sa.CheckConstraint("prompt_tokens >= 0", name="chk_agent_runs_prompt_tokens_non_negative"),
        sa.CheckConstraint(
            "completion_tokens >= 0", name="chk_agent_runs_completion_tokens_non_negative"
        ),
        sa.CheckConstraint("total_cost_usd >= 0", name="chk_agent_runs_cost_non_negative"),
        sa.CheckConstraint("wall_time_ms >= 0", name="chk_agent_runs_wall_time_non_negative"),
        sa.CheckConstraint(
            "confidence_score IS NULL OR (confidence_score >= 0 AND confidence_score <= 1)",
            name="chk_agent_runs_confidence_range",
        ),
    )

    op.create_index("ix_agent_runs_trace_id", "agent_runs", ["trace_id"], unique=True)
    op.create_index("ix_agent_runs_user_created", "agent_runs", ["user_id", "created_at"])
    op.create_index("ix_agent_runs_agent_created", "agent_runs", ["agent_id", "created_at"])
    op.create_index(
        "ix_agent_runs_conversation", "agent_runs", ["conversation_id", "created_at"]
    )

    _backfill()


def _backfill() -> None:
    op.execute(
        """
        WITH matched AS (
            SELECT
                m.id                AS metric_id,
                m.conversation_id,
                m.user_id,
                m.agent_id,
                m.outcome,
                m.cost_usd,
                m.resolution_time_ms,
                m.confidence_score,
                m.query_category,
                m.query_intent,
                m.created_at,
                t.trace_id,
                t.steps,
                -- Several metrics rows in one conversation can fall inside the
                -- same 60-second window and match the same trace. Only the
                -- closest one may claim it; the rest keep their data under a
                -- synthetic id. An earlier version used ON CONFLICT DO NOTHING
                -- here, which silently discarded 24 of 103 interactions —
                -- a backfill that loses a quarter of history while reporting
                -- success is worse than one that fails.
                ROW_NUMBER() OVER (
                    PARTITION BY t.trace_id
                    ORDER BY abs(extract(epoch FROM (m.created_at - t.first_step)))
                ) AS claim_rank
            FROM interaction_metrics m
            -- Inner join, deliberately: rows whose user no longer exists cannot
            -- be attributed and must not enter a table that enforces the key.
            JOIN users u ON u.id = m.user_id
            LEFT JOIN LATERAL (
                SELECT
                    d.trace_id,
                    min(d.created_at) AS first_step,
                    jsonb_agg(
                        jsonb_build_object(
                            'action', d.action,
                            'reasoning', d.reasoning,
                            'confidence_score', d.confidence_score,
                            'policy_applied', d.policy_applied,
                            'duration_ms', d.duration_ms,
                            'created_at', d.created_at
                        ) ORDER BY d.created_at
                    ) AS steps
                FROM decision_traces d
                WHERE d.conversation_id = m.conversation_id
                  AND d.created_at BETWEEN m.created_at - interval '60 seconds'
                                       AND m.created_at + interval '60 seconds'
                GROUP BY d.trace_id
                ORDER BY min(d.created_at)
                LIMIT 1
            ) t ON TRUE
        )
        INSERT INTO agent_runs (
            id, trace_id, conversation_id, user_id, agent_id,
            runtime_type, status, outcome,
            tool_call_count, prompt_tokens, completion_tokens,
            total_cost_usd, wall_time_ms,
            confidence_score, query_category, query_intent,
            trace_log, created_at, completed_at
        )
        SELECT
            gen_random_uuid(),
            CASE
                WHEN matched.trace_id IS NOT NULL AND matched.claim_rank = 1
                    THEN matched.trace_id
                ELSE 'backfill-' || matched.metric_id::text
            END,
            matched.conversation_id,
            matched.user_id,
            matched.agent_id,
            'backfilled',
            'completed',
            COALESCE(matched.outcome, 'unknown'),
            COALESCE(tc.call_count, 0),
            0,                                  -- the split was never recorded
            0,
            COALESCE(matched.cost_usd, 0),
            COALESCE(matched.resolution_time_ms, 0),
            matched.confidence_score,
            matched.query_category,
            matched.query_intent,
            CASE WHEN matched.claim_rank = 1 THEN matched.steps END,
            matched.created_at,
            matched.created_at
        FROM matched
        LEFT JOIN LATERAL (
            SELECT count(*) AS call_count
            FROM tool_calls c
            WHERE matched.claim_rank = 1 AND c.trace_id = matched.trace_id
        ) tc ON TRUE
        """
    )


def downgrade() -> None:
    op.drop_index("ix_agent_runs_conversation", table_name="agent_runs")
    op.drop_index("ix_agent_runs_agent_created", table_name="agent_runs")
    op.drop_index("ix_agent_runs_user_created", table_name="agent_runs")
    op.drop_index("ix_agent_runs_trace_id", table_name="agent_runs")
    op.drop_table("agent_runs")
