"""Adds human replies (message role 'agent') and the answer_feedback table.

Revision ID: b4c5d6e7f8a9
Revises: a3b4c5d6e7f8
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "b4c5d6e7f8a9"
down_revision = "a3b4c5d6e7f8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("chk_messages_role", "messages", type_="check")
    op.create_check_constraint(
        "chk_messages_role",
        "messages",
        "role IN ('user', 'assistant', 'agent')",
    )
    op.add_column("messages", sa.Column("author_id", sa.String(100)))
    op.execute("""
        COMMENT ON COLUMN messages.author_id IS
        'Who wrote this message. NULL means the AI did — the absence is the fact, '
        'not a missing value. Set for role=''agent'' so a transcript can say which '
        'person replied.'
    """)

    op.create_check_constraint(
        "chk_messages_agent_has_author",
        "messages",
        "role <> 'agent' OR author_id IS NOT NULL",
    )

    op.create_table(
        "answer_feedback",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.String(100),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_id", sa.String(100),
                  sa.ForeignKey("agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_run_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("conversations.id", ondelete="CASCADE")),
        sa.Column("rating", sa.String(10), nullable=False),
        sa.Column("comment", sa.Text),
        sa.Column("source", sa.String(20), nullable=False, server_default="widget"),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True),
                  nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("rating IN ('up', 'down')", name="ck_feedback_rating"),
        sa.CheckConstraint(
            "source IN ('widget', 'playground', 'inbox')", name="ck_feedback_source",
        ),
        sa.UniqueConstraint("agent_run_id", "source", name="uq_feedback_run_source"),
    )
    op.create_index("ix_feedback_agent", "answer_feedback", ["agent_id", "rating"])
    op.create_index("ix_feedback_run", "answer_feedback", ["agent_run_id"])

    op.execute("""
        COMMENT ON TABLE answer_feedback IS
        'Thumbs on a specific answer, joined to agent_runs so a thumbs-down is '
        'traceable to the retrieval and reasoning that produced it.'
    """)


def downgrade() -> None:
    op.drop_index("ix_feedback_run", table_name="answer_feedback")
    op.drop_index("ix_feedback_agent", table_name="answer_feedback")
    op.drop_table("answer_feedback")

    op.drop_constraint("chk_messages_agent_has_author", "messages", type_="check")
    op.execute("DELETE FROM messages WHERE role = 'agent'")
    op.drop_column("messages", "author_id")
    op.drop_constraint("chk_messages_role", "messages", type_="check")
    op.create_check_constraint(
        "chk_messages_role", "messages", "role IN ('user', 'assistant')",
    )
