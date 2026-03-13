"""Turns escalations into support threads with a state machine, an event trail, SLAs and sentiment.

Revision ID: a5b6c7d8e9f0
Revises: f3a4b5c6d7e8
Create Date: 2026-08-22
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "a5b6c7d8e9f0"
down_revision = "f3a4b5c6d7e8"
branch_labels = None
depends_on = None


TIMESTAMPTZ = sa.DateTime(timezone=True)

THREAD_STATES = (
    "ESCALATED",
    "ASSIGNED",
    "IN_PROGRESS",
    "WAITING_FOR_CUSTOMER",
    "RESOLVED",
    "CLOSED",
)
STATE_TO_STATUS = {
    "ESCALATED": "pending",
    "ASSIGNED": "assigned",
    "IN_PROGRESS": "assigned",
    "WAITING_FOR_CUSTOMER": "assigned",
    "RESOLVED": "resolved",
    "CLOSED": "closed",
}
SENTIMENT_LABELS = ("positive", "neutral", "negative", "frustrated", "unknown")
SENTIMENT_TRENDS = ("improving", "stable", "declining", "insufficient_data")

_LOCK_SQL = "LOCK TABLE escalations, conversations, messages IN ACCESS EXCLUSIVE MODE"

OPEN_STATES_SQL = "('ESCALATED', 'ASSIGNED', 'IN_PROGRESS', 'WAITING_FOR_CUSTOMER')"

SLA_BY_PRIORITY = {
    "critical": ("15 minutes", "4 hours"),
    "high": ("1 hour", "8 hours"),
    "medium": ("4 hours", "24 hours"),
    "low": ("8 hours", "72 hours"),
}


def upgrade() -> None:
    op.execute(_LOCK_SQL)

    op.add_column("escalations", sa.Column("state", sa.String(24), nullable=True))
    op.add_column("escalations", sa.Column("reason_code", sa.String(40), nullable=True))
    op.add_column("escalations", sa.Column("queue", sa.String(60), nullable=True))
    op.add_column("escalations", sa.Column("resolved_by", sa.String(100), nullable=True))
    op.add_column("escalations", sa.Column("updated_at", TIMESTAMPTZ, nullable=True))
    op.add_column("escalations", sa.Column("first_response_at", TIMESTAMPTZ, nullable=True))
    op.add_column("escalations", sa.Column("sla_first_response_due_at", TIMESTAMPTZ, nullable=True))
    op.add_column("escalations", sa.Column("sla_resolution_due_at", TIMESTAMPTZ, nullable=True))
    op.add_column("escalations", sa.Column("sentiment_current", sa.String(20), nullable=True))
    op.add_column("escalations", sa.Column("sentiment_trend", sa.String(20), nullable=True))
    op.add_column("escalations", sa.Column("sentiment_confidence", sa.Float(), nullable=True))
    op.add_column("escalations", sa.Column("sentiment_updated_at", TIMESTAMPTZ, nullable=True))
    op.add_column("escalations", sa.Column("sentiment_override", sa.String(20), nullable=True))
    op.add_column("escalations", sa.Column("sentiment_override_by", sa.String(100), nullable=True))
    op.add_column(
        "escalations",
        sa.Column(
            "sentiment_priority_bumped",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )

    op.execute(
        """
        UPDATE escalations SET
            state = CASE
                WHEN status = 'assigned' AND assigned_to IS NOT NULL THEN 'ASSIGNED'
                WHEN status = 'assigned' THEN 'ESCALATED'
                WHEN status = 'resolved' THEN 'RESOLVED'
                WHEN status = 'closed' THEN 'CLOSED'
                ELSE 'ESCALATED'
            END,
            status = CASE
                WHEN status = 'assigned' AND assigned_to IS NULL THEN 'pending'
                WHEN status IS NULL THEN 'pending'
                ELSE status
            END,
            queue = CASE WHEN assigned_to IS NULL THEN 'unassigned' ELSE 'assigned' END,
            updated_at = COALESCE(created_at, now())
        """
    )
    op.execute(
        """
        UPDATE escalations
        SET resolved_at = COALESCE(resolved_at, created_at, now())
        WHERE state IN ('RESOLVED', 'CLOSED') AND resolved_at IS NULL
        """
    )

    op.alter_column("escalations", "state", nullable=False, server_default="ESCALATED")
    op.alter_column("escalations", "queue", nullable=False, server_default="unassigned")

    op.create_check_constraint(
        "chk_escalations_state", "escalations", f"state IN {THREAD_STATES}"
    )
    op.create_check_constraint(
        "chk_escalations_state_status",
        "escalations",
        " OR ".join(
            f"(state = '{state}' AND status = '{status}')"
            for state, status in STATE_TO_STATUS.items()
        ),
    )
    op.create_check_constraint(
        "chk_escalations_state_resolution",
        "escalations",
        "state NOT IN ('RESOLVED', 'CLOSED') OR resolved_at IS NOT NULL",
    )
    op.create_check_constraint(
        "chk_escalations_sentiment_current",
        "escalations",
        f"sentiment_current IS NULL OR sentiment_current IN {SENTIMENT_LABELS}",
    )
    op.create_check_constraint(
        "chk_escalations_sentiment_override",
        "escalations",
        f"sentiment_override IS NULL OR sentiment_override IN {SENTIMENT_LABELS}",
    )
    op.create_check_constraint(
        "chk_escalations_sentiment_trend",
        "escalations",
        f"sentiment_trend IS NULL OR sentiment_trend IN {SENTIMENT_TRENDS}",
    )
    op.create_index(
        "ix_escalations_state_priority", "escalations", ["state", "priority"]
    )
    op.create_index("ix_escalations_queue_state", "escalations", ["queue", "state"])

    op.execute(
        """
        CREATE TRIGGER trg_escalations_updated_at
        BEFORE UPDATE ON escalations
        FOR EACH ROW EXECUTE FUNCTION set_updated_at()
        """
    )

    sla_case_first = "\n".join(
        f"            WHEN NEW.priority = '{p}' THEN interval '{first}'"
        for p, (first, _) in SLA_BY_PRIORITY.items()
    )
    sla_case_resolve = "\n".join(
        f"            WHEN NEW.priority = '{p}' THEN interval '{res}'"
        for p, (_, res) in SLA_BY_PRIORITY.items()
    )
    op.execute(
        f"""
        CREATE OR REPLACE FUNCTION set_thread_sla() RETURNS trigger AS $$
        BEGIN
            IF NEW.sla_first_response_due_at IS NULL THEN
                NEW.sla_first_response_due_at :=
                    COALESCE(NEW.created_at, clock_timestamp()) + CASE
{sla_case_first}
                        ELSE interval '4 hours'
                    END;
            END IF;
            IF NEW.sla_resolution_due_at IS NULL THEN
                NEW.sla_resolution_due_at :=
                    COALESCE(NEW.created_at, clock_timestamp()) + CASE
{sla_case_resolve}
                        ELSE interval '24 hours'
                    END;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_escalations_sla
        BEFORE INSERT ON escalations
        FOR EACH ROW EXECUTE FUNCTION set_thread_sla()
        """
    )
    op.execute(
        f"""
        UPDATE escalations SET
            sla_first_response_due_at = created_at + CASE
                WHEN priority = 'critical' THEN interval '15 minutes'
                WHEN priority = 'high' THEN interval '1 hour'
                WHEN priority = 'low' THEN interval '8 hours'
                ELSE interval '4 hours' END,
            sla_resolution_due_at = created_at + CASE
                WHEN priority = 'critical' THEN interval '4 hours'
                WHEN priority = 'high' THEN interval '8 hours'
                WHEN priority = 'low' THEN interval '72 hours'
                ELSE interval '24 hours' END
        WHERE created_at IS NOT NULL AND sla_first_response_due_at IS NULL
        """
    )

    op.execute(
        f"""
        CREATE OR REPLACE FUNCTION sync_thread_state_status() RETURNS trigger AS $$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                IF NEW.state IS NULL THEN
                    NEW.state := CASE NEW.status
                        WHEN 'assigned' THEN 'ASSIGNED'
                        WHEN 'resolved' THEN 'RESOLVED'
                        WHEN 'closed'   THEN 'CLOSED'
                        ELSE 'ESCALATED' END;
                END IF;
                NEW.status := {_status_case_sql()};
                RETURN NEW;
            END IF;

            IF NEW.state IS DISTINCT FROM OLD.state THEN
                -- The state moved: the legacy spelling follows it.
                NEW.status := {_status_case_sql()};
            ELSIF NEW.status IS DISTINCT FROM OLD.status THEN
                -- Only the legacy spelling moved: derive the state from it,
                -- unless the state already maps to this status (ASSIGNED,
                -- IN_PROGRESS and WAITING_FOR_CUSTOMER all read 'assigned',
                -- and a write of 'assigned' must not demote IN_PROGRESS).
                IF {_status_case_sql()} IS DISTINCT FROM NEW.status THEN
                    NEW.state := CASE NEW.status
                        WHEN 'assigned' THEN 'ASSIGNED'
                        WHEN 'resolved' THEN 'RESOLVED'
                        WHEN 'closed'   THEN 'CLOSED'
                        ELSE 'ESCALATED' END;
                END IF;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_escalations_state_status
        BEFORE INSERT OR UPDATE ON escalations
        FOR EACH ROW EXECUTE FUNCTION sync_thread_state_status()
        """
    )

    op.execute(
        f"""
        CREATE OR REPLACE FUNCTION sync_conversation_from_threads()
        RETURNS trigger AS $$
        DECLARE
            conv uuid;
            desired text;
        BEGIN
            conv := COALESCE(NEW.conversation_id, OLD.conversation_id);

            -- Fired on every UPDATE rather than `UPDATE OF state`, because the
            -- BEFORE trigger derives `state` for a statement that never named
            -- it — `UPDATE escalations SET status = 'resolved'` changes the
            -- state without mentioning the column, and `UPDATE OF state` would
            -- not fire. Cheaper to filter here than to miss the write.
            IF TG_OP = 'UPDATE' AND NEW.state IS NOT DISTINCT FROM OLD.state THEN
                RETURN NEW;
            END IF;

            IF NOT EXISTS (SELECT 1 FROM escalations WHERE conversation_id = conv) THEN
                -- No threads left: the inbox has no opinion about this
                -- conversation, so it keeps whatever the agent set.
                RETURN COALESCE(NEW, OLD);
            END IF;

            IF EXISTS (
                SELECT 1 FROM escalations
                WHERE conversation_id = conv AND state IN {OPEN_STATES_SQL}
            ) THEN
                desired := 'escalated';
            ELSE
                desired := 'resolved';
            END IF;

            UPDATE conversations SET status = desired
            WHERE id = conv AND status IS DISTINCT FROM desired;

            RETURN COALESCE(NEW, OLD);
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_escalations_sync_conversation
        AFTER INSERT OR DELETE OR UPDATE ON escalations
        FOR EACH ROW EXECUTE FUNCTION sync_conversation_from_threads()
        """
    )

    op.execute(
        f"""
        CREATE OR REPLACE FUNCTION enforce_conversation_thread_consistency()
        RETURNS trigger AS $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM escalations
                WHERE conversation_id = NEW.id AND state IN {OPEN_STATES_SQL}
            ) THEN
                IF NEW.status IS DISTINCT FROM 'escalated' THEN
                    RAISE EXCEPTION
                        'conversation_thread_state_conflict: conversation % cannot be % while it has an open support thread',
                        NEW.id, NEW.status
                        USING ERRCODE = '23514';
                END IF;
            ELSIF EXISTS (SELECT 1 FROM escalations WHERE conversation_id = NEW.id) THEN
                IF NEW.status = 'escalated' THEN
                    RAISE EXCEPTION
                        'conversation_thread_state_conflict: conversation % cannot be escalated when every support thread on it is finished',
                        NEW.id
                        USING ERRCODE = '23514';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_conversations_thread_consistency
        BEFORE INSERT OR UPDATE OF status ON conversations
        FOR EACH ROW EXECUTE FUNCTION enforce_conversation_thread_consistency()
        """
    )

    op.create_table(
        "support_thread_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column(
            "escalation_id",
            UUID(as_uuid=True),
            sa.ForeignKey("escalations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("ticket_id", sa.String(100), nullable=False),
        sa.Column("from_state", sa.String(24)),
        sa.Column("to_state", sa.String(24), nullable=False),
        sa.Column("actor", sa.String(100), nullable=False),
        sa.Column("actor_kind", sa.String(16), nullable=False, server_default="human"),
        sa.Column("reason", sa.Text()),
        sa.Column("from_assignee", sa.String(255)),
        sa.Column("to_assignee", sa.String(255)),
        sa.Column("created_at", TIMESTAMPTZ, server_default=sa.text("now()")),
        sa.CheckConstraint(f"to_state IN {THREAD_STATES}", name="chk_thread_events_to_state"),
        sa.CheckConstraint(
            f"from_state IS NULL OR from_state IN {THREAD_STATES}",
            name="chk_thread_events_from_state",
        ),
        sa.CheckConstraint(
            "actor_kind IN ('human', 'system')", name="chk_thread_events_actor_kind"
        ),
    )
    op.create_index(
        "ix_thread_events_escalation_created",
        "support_thread_events",
        ["escalation_id", "created_at"],
    )
    op.execute(
        """
        INSERT INTO support_thread_events
            (id, escalation_id, ticket_id, from_state, to_state, actor, actor_kind,
             reason, to_assignee, created_at)
        SELECT gen_random_uuid(), e.id, e.ticket_id, NULL, e.state, 'system', 'system',
               'Backfilled by migration a5b6c7d8e9f0 — this thread predates the audit trail.',
               e.assigned_to, COALESCE(e.created_at, now())
        FROM escalations e
        """
    )

    op.add_column("messages", sa.Column("sentiment_label", sa.String(20), nullable=True))
    op.add_column("messages", sa.Column("sentiment_score", sa.Float(), nullable=True))
    op.add_column("messages", sa.Column("sentiment_confidence", sa.Float(), nullable=True))
    op.add_column("messages", sa.Column("sentiment_source", sa.String(20), nullable=True))
    op.add_column("messages", sa.Column("sentiment_at", TIMESTAMPTZ, nullable=True))
    op.create_check_constraint(
        "chk_messages_sentiment_label",
        "messages",
        f"sentiment_label IS NULL OR sentiment_label IN {SENTIMENT_LABELS}",
    )
    op.create_check_constraint(
        "chk_messages_sentiment_score",
        "messages",
        "sentiment_score IS NULL OR (sentiment_score BETWEEN -1 AND 1)",
    )
    op.create_check_constraint(
        "chk_messages_sentiment_confidence",
        "messages",
        "sentiment_confidence IS NULL OR (sentiment_confidence BETWEEN 0 AND 1)",
    )
    op.create_check_constraint(
        "chk_messages_sentiment_scored",
        "messages",
        "(sentiment_label IS NULL) = (sentiment_at IS NULL)",
    )
    op.create_index(
        "ix_messages_unscored_sentiment", "messages", ["conversation_id", "created_at"]
    )

    op.execute(
        "COMMENT ON COLUMN messages.sentiment_label IS "
        "'NULL = never scored; ''unknown'' = scored, no reading available; "
        "''neutral'' = a model judged this neutral. The three are different facts.'"
    )


def _status_case_sql() -> str:
    branches = "\n".join(
        f"                    WHEN '{state}' THEN '{status}'"
        for state, status in STATE_TO_STATUS.items()
    )
    return f"(CASE NEW.state\n{branches}\n                    ELSE NEW.status END)"


def downgrade() -> None:
    op.execute(_LOCK_SQL)

    op.drop_index("ix_messages_unscored_sentiment", table_name="messages")
    for name in (
        "chk_messages_sentiment_scored",
        "chk_messages_sentiment_confidence",
        "chk_messages_sentiment_score",
        "chk_messages_sentiment_label",
    ):
        op.drop_constraint(name, "messages", type_="check")
    for column in (
        "sentiment_at",
        "sentiment_source",
        "sentiment_confidence",
        "sentiment_score",
        "sentiment_label",
    ):
        op.drop_column("messages", column)

    op.drop_index("ix_thread_events_escalation_created", table_name="support_thread_events")
    op.drop_table("support_thread_events")

    op.execute("DROP TRIGGER IF EXISTS trg_conversations_thread_consistency ON conversations")
    op.execute("DROP FUNCTION IF EXISTS enforce_conversation_thread_consistency()")
    op.execute("DROP TRIGGER IF EXISTS trg_escalations_sync_conversation ON escalations")
    op.execute("DROP FUNCTION IF EXISTS sync_conversation_from_threads()")
    op.execute("DROP TRIGGER IF EXISTS trg_escalations_state_status ON escalations")
    op.execute("DROP FUNCTION IF EXISTS sync_thread_state_status()")
    op.execute("DROP TRIGGER IF EXISTS trg_escalations_sla ON escalations")
    op.execute("DROP FUNCTION IF EXISTS set_thread_sla()")
    op.execute("DROP TRIGGER IF EXISTS trg_escalations_updated_at ON escalations")

    op.drop_index("ix_escalations_queue_state", table_name="escalations")
    op.drop_index("ix_escalations_state_priority", table_name="escalations")
    for name in (
        "chk_escalations_sentiment_trend",
        "chk_escalations_sentiment_override",
        "chk_escalations_sentiment_current",
        "chk_escalations_state_resolution",
        "chk_escalations_state_status",
        "chk_escalations_state",
    ):
        op.drop_constraint(name, "escalations", type_="check")

    for column in (
        "sentiment_priority_bumped",
        "sentiment_override_by",
        "sentiment_override",
        "sentiment_updated_at",
        "sentiment_confidence",
        "sentiment_trend",
        "sentiment_current",
        "sla_resolution_due_at",
        "sla_first_response_due_at",
        "first_response_at",
        "updated_at",
        "resolved_by",
        "queue",
        "reason_code",
        "state",
    ):
        op.drop_column("escalations", column)
