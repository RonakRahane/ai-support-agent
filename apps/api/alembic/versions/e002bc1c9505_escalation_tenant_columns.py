"""Adds user_id and agent_id to escalations so the inbox queue reads one merchant's rows.

Revision ID: e002bc1c9505
Revises: b7e3c9a1d5f4
Create Date: 2026-09-27
"""

from alembic import op

revision = "e002bc1c9505"
down_revision = "b7e3c9a1d5f4"
branch_labels = None
depends_on = None

QUEUE_RANK = (
    "(CASE escalations.priority "
    "WHEN 'critical' THEN 0 "
    "WHEN 'high' THEN 1 "
    "WHEN 'medium' THEN 2 "
    "WHEN 'low' THEN 3 "
    "ELSE 4 END)"
)

OPEN_STATES = "('ESCALATED', 'ASSIGNED', 'IN_PROGRESS', 'WAITING_FOR_CUSTOMER')"

INDEXES = {
    "ix_escalations_user_open_queue": (
        f"(user_id, {QUEUE_RANK}, created_at) WHERE state IN {OPEN_STATES}"
    ),
    "ix_escalations_agent_open_queue": (
        f"(agent_id, {QUEUE_RANK}, created_at) WHERE state IN {OPEN_STATES}"
    ),
    "ix_escalations_user_created": "(user_id, created_at DESC)",
    "ix_escalations_agent_created": "(agent_id, created_at DESC)",
    "ix_escalations_user_all_queue": f"(user_id, {QUEUE_RANK}, created_at)",
    "ix_escalations_agent_all_queue": f"(agent_id, {QUEUE_RANK}, created_at)",
}

PLATFORM_QUEUE_INDEX = "ix_escalations_open_queue_order"

SET_THREAD_TENANT = """
CREATE OR REPLACE FUNCTION set_thread_tenant() RETURNS trigger AS $$
DECLARE
    owner_user  varchar(100);
    owner_agent varchar(100);
BEGIN
    SELECT c.user_id, c.agent_id INTO owner_user, owner_agent
    FROM conversations c
    WHERE c.id = NEW.conversation_id;

    IF NOT FOUND THEN
        -- The foreign key on conversation_id refuses this row as well, but only
        -- at the end of the statement, after NOT NULL has already refused it
        -- with a message about the wrong column.
        RAISE EXCEPTION
            'escalation_conversation_missing: conversation % does not exist',
            NEW.conversation_id
            USING ERRCODE = '23503';
    END IF;

    -- What the writer left out is the conversation's.
    NEW.user_id := COALESCE(NEW.user_id, owner_user);
    NEW.agent_id := COALESCE(NEW.agent_id, owner_agent);

    -- What it named has to be the conversation's. Refused, not overwritten:
    -- see the revision docstring.
    IF NEW.user_id <> owner_user OR NEW.agent_id <> owner_agent THEN
        RAISE EXCEPTION
            'escalation_tenant_conflict: thread % does not belong to the tenant that owns conversation %',
            NEW.ticket_id, NEW.conversation_id
            USING ERRCODE = '23514';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql
"""


def upgrade() -> None:
    op.execute(
        "ALTER TABLE escalations "
        "ADD COLUMN user_id varchar(100), ADD COLUMN agent_id varchar(100)"
    )

    op.execute("ALTER TABLE escalations DISABLE TRIGGER trg_escalations_updated_at")
    op.execute(
        """
        UPDATE escalations e
        SET user_id = c.user_id, agent_id = c.agent_id
        FROM conversations c
        WHERE c.id = e.conversation_id
        """
    )
    op.execute("ALTER TABLE escalations ENABLE TRIGGER trg_escalations_updated_at")

    op.execute(
        "ALTER TABLE escalations "
        "ALTER COLUMN user_id SET NOT NULL, ALTER COLUMN agent_id SET NOT NULL"
    )
    op.execute(
        """
        ALTER TABLE escalations
            ADD CONSTRAINT fk_escalations_user_id
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            ADD CONSTRAINT fk_escalations_agent_id
                FOREIGN KEY (agent_id) REFERENCES agents (id) ON DELETE CASCADE
        """
    )

    op.execute(SET_THREAD_TENANT)
    op.execute(
        """
        CREATE TRIGGER trg_escalations_tenant
        BEFORE INSERT OR UPDATE OF conversation_id, user_id, agent_id ON escalations
        FOR EACH ROW EXECUTE FUNCTION set_thread_tenant()
        """
    )

    for name, definition in INDEXES.items():
        op.execute(f"CREATE INDEX {name} ON escalations {definition}")
    op.execute(f"DROP INDEX IF EXISTS {PLATFORM_QUEUE_INDEX}")


def downgrade() -> None:
    op.execute(
        f"CREATE INDEX IF NOT EXISTS {PLATFORM_QUEUE_INDEX} ON escalations "
        f"({QUEUE_RANK}, created_at) WHERE state IN {OPEN_STATES}"
    )
    for name in INDEXES:
        op.execute(f"DROP INDEX IF EXISTS {name}")

    op.execute("DROP TRIGGER IF EXISTS trg_escalations_tenant ON escalations")
    op.execute("DROP FUNCTION IF EXISTS set_thread_tenant()")

    op.execute(
        "ALTER TABLE escalations DROP COLUMN IF EXISTS agent_id, "
        "DROP COLUMN IF EXISTS user_id"
    )
