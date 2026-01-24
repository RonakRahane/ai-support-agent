import uuid

from sqlalchemy import (
    Boolean,
    Column,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.core.time import utc_now
from app.db.base import Base
from app.db.tables.common import TIMESTAMPTZ


class KnowledgeGap(Base):
    __tablename__ = "knowledge_gaps"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    agent_id = Column(String(100), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)

    question_text = Column(Text, nullable=False)
    cluster_key = Column(String(200), nullable=False)
    cluster_terms = Column(JSONB)

    occurrence_count = Column(Integer, nullable=False, default=1)
    first_seen_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)
    last_seen_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)

    sample_run_ids = Column(JSONB, nullable=False, default=list)
    failure_mode = Column(String(30), nullable=False, default="no_results")
    conflicting_sources = Column(JSONB, nullable=False, default=list)

    status = Column(String(20), nullable=False, default="open")
    suggested_content = Column(Text)

    resolved_by_document_id = Column(
        UUID(as_uuid=True), ForeignKey("documents.id", ondelete="SET NULL")
    )
    resolved_by = Column(String(100))
    resolved_at = Column(TIMESTAMPTZ)
    verified_at = Column(TIMESTAMPTZ)
    verification_passed = Column(Boolean)
    verification_note = Column(Text)

    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)
    updated_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now, onupdate=utc_now)


class GapSuppression(Base):
    """A deleted gap's question group: sweeps skip it until the question fails again after deleted_at."""

    __tablename__ = "gap_suppressions"

    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    agent_id = Column(String(100), ForeignKey("agents.id", ondelete="CASCADE"), primary_key=True)
    cluster_key = Column(String(200), primary_key=True)
    deleted_at = Column(TIMESTAMPTZ, nullable=False)


class AnswerFeedback(Base):
    __tablename__ = "answer_feedback"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    agent_id = Column(String(100), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)
    agent_run_id = Column(
        UUID(as_uuid=True), ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False
    )
    conversation_id = Column(
        UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE")
    )

    rating = Column(String(10), nullable=False)
    comment = Column(Text)
    source = Column(String(20), nullable=False, default="widget")

    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)


class ImprovementSuggestion(Base):
    __tablename__ = "improvement_suggestions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    agent_id = Column(String(100), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)

    kind = Column(String(20), nullable=False)
    status = Column(String(20), nullable=False, default="draft")

    gap_id = Column(UUID(as_uuid=True), ForeignKey("knowledge_gaps.id", ondelete="SET NULL"))
    cluster_key = Column(String(200), nullable=False)
    question = Column(Text, nullable=False)
    proposed_answer = Column(Text)
    memory_id = Column(UUID(as_uuid=True), ForeignKey("agent_memories.id", ondelete="SET NULL"))

    evidence = Column(JSONB, nullable=False, default=dict)
    provenance = Column(String(200), nullable=False)

    edited_by = Column(String(100))
    edited_at = Column(TIMESTAMPTZ)
    test_result = Column(JSONB)
    tested_at = Column(TIMESTAMPTZ)
    applied_by = Column(String(100))
    applied_at = Column(TIMESTAMPTZ)
    applied_ref = Column(String(100))
    impact = Column(JSONB)
    impact_measured_at = Column(TIMESTAMPTZ)

    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)
    updated_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now, onupdate=utc_now)
