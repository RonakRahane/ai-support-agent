"""Fixes the thread state trigger so an INSERT keeps the caller's status.

Revision ID: e9f0a1b2c3d4
Revises: d8e9f0a1b2c3
Create Date: 2026-08-23
"""

from alembic import op

revision = "e9f0a1b2c3d4"
down_revision = "d8e9f0a1b2c3"
branch_labels = None
depends_on = None


STATE_TO_STATUS = {
    "ESCALATED": "pending",
    "ASSIGNED": "assigned",
    "IN_PROGRESS": "assigned",
    "WAITING_FOR_CUSTOMER": "assigned",
    "RESOLVED": "resolved",
    "CLOSED": "closed",
}


def _status_from_state() -> str:
    branches = "\n".join(
        f"                WHEN '{state}' THEN '{status}'"
        for state, status in STATE_TO_STATUS.items()
    )
    return f"(CASE NEW.state\n{branches}\n                ELSE NEW.status END)"


_STATE_FROM_STATUS = """(CASE NEW.status
                WHEN 'assigned' THEN 'ASSIGNED'
                WHEN 'resolved' THEN 'RESOLVED'
                WHEN 'closed'   THEN 'CLOSED'
                ELSE 'ESCALATED' END)"""


def upgrade() -> None:
    op.execute("LOCK TABLE escalations, conversations IN ACCESS EXCLUSIVE MODE")

    op.execute("ALTER TABLE escalations ALTER COLUMN state DROP DEFAULT")

    op.execute(
        f"""
        CREATE OR REPLACE FUNCTION sync_thread_state_status() RETURNS trigger AS $$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                IF NEW.state IS NULL AND NEW.status IS NULL THEN
                    -- Neither named: a new escalation, which is what a thread is
                    -- when it comes into existence.
                    NEW.state := 'ESCALATED';
                    NEW.status := 'pending';
                ELSIF NEW.state IS NULL THEN
                    -- The legacy writer. Its status stands and the state follows.
                    NEW.state := {_STATE_FROM_STATUS};
                ELSIF NEW.status IS NULL THEN
                    NEW.status := {_status_from_state()};
                END IF;
                -- Both named: neither is touched. If they disagree,
                -- chk_escalations_state_status refuses the row rather than this
                -- function choosing which half of the caller's intention to keep.
                RETURN NEW;
            END IF;

            IF NEW.state IS DISTINCT FROM OLD.state THEN
                -- The state moved: the legacy spelling follows it.
                NEW.status := {_status_from_state()};
            ELSIF NEW.status IS DISTINCT FROM OLD.status THEN
                -- Only the legacy spelling moved: derive the state from it,
                -- unless the state already maps to this status (ASSIGNED,
                -- IN_PROGRESS and WAITING_FOR_CUSTOMER all read 'assigned',
                -- and a write of 'assigned' must not demote IN_PROGRESS).
                IF {_status_from_state()} IS DISTINCT FROM NEW.status THEN
                    NEW.state := {_STATE_FROM_STATUS};
                END IF;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )

    op.execute("ALTER TABLE escalations DROP CONSTRAINT IF EXISTS chk_escalations_resolution")


def downgrade() -> None:
    op.execute("LOCK TABLE escalations, conversations IN ACCESS EXCLUSIVE MODE")

    op.execute(
        """
        ALTER TABLE escalations ADD CONSTRAINT chk_escalations_resolution
        CHECK (status <> 'resolved' OR resolved_at IS NOT NULL)
        """
    )

    op.execute(
        f"""
        CREATE OR REPLACE FUNCTION sync_thread_state_status() RETURNS trigger AS $$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                IF NEW.state IS NULL THEN
                    NEW.state := {_STATE_FROM_STATUS};
                END IF;
                NEW.status := {_status_from_state()};
                RETURN NEW;
            END IF;

            IF NEW.state IS DISTINCT FROM OLD.state THEN
                NEW.status := {_status_from_state()};
            ELSIF NEW.status IS DISTINCT FROM OLD.status THEN
                IF {_status_from_state()} IS DISTINCT FROM NEW.status THEN
                    NEW.state := {_STATE_FROM_STATUS};
                END IF;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )

    op.execute("ALTER TABLE escalations ALTER COLUMN state SET DEFAULT 'ESCALATED'")
