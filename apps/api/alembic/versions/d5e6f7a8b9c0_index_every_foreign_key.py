"""Indexes the six foreign keys that had none.

Revision ID: d5e6f7a8b9c0
Revises: c4d5e6f7a8b9
Create Date: 2026-08-23
"""

from __future__ import annotations

from alembic import op

revision = "d5e6f7a8b9c0"
down_revision = "c4d5e6f7a8b9"
branch_labels = None
depends_on = None


INDEXES = [
    ("ix_answer_feedback_conversation_id", "answer_feedback", "conversation_id"),
    ("ix_answer_feedback_user_id", "answer_feedback", "user_id"),
    ("ix_escalations_conversation_id", "escalations", "conversation_id"),
    ("ix_interaction_metrics_conversation_id", "interaction_metrics", "conversation_id"),
    ("ix_knowledge_gaps_resolved_by_document_id", "knowledge_gaps", "resolved_by_document_id"),
    ("ix_prompt_candidates_user_id", "prompt_candidates", "user_id"),
]


def upgrade() -> None:
    for name, table, column in INDEXES:
        op.create_index(name, table, [column])


def downgrade() -> None:
    for name, table, _ in reversed(INDEXES):
        op.drop_index(name, table_name=table)
