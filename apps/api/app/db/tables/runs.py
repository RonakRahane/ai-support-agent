import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.core.time import utc_now
from app.db.base import Base
from app.db.tables.common import TIMESTAMPTZ


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trace_id = Column(String(100), nullable=False, unique=True, index=True)
    conversation_id = Column(
        UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False
    )
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    agent_id = Column(String(100), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)

    runtime_type = Column(String(30), nullable=False, server_default="agentic")
    source = Column(String(20))
    status = Column(String(20), nullable=False, server_default="running")
    outcome = Column(String(50))
    escalation_reason = Column(String(50))

    tool_call_count = Column(Integer, nullable=False, server_default="0")
    prompt_tokens = Column(Integer, nullable=False, server_default="0")
    completion_tokens = Column(Integer, nullable=False, server_default="0")
    total_cost_usd = Column(Float, nullable=False, server_default="0")
    wall_time_ms = Column(Integer, nullable=False, server_default="0")
    # Model and credits per message, stamped at run start: metering charges these, not the agent's current model.
    model = Column(String(255))
    credit_cost = Column(Integer)

    confidence_score = Column(Float)
    verification_passed = Column(Boolean)
    query_category = Column(String(100))
    query_intent = Column(String(255))

    trace_log = Column(JSONB)
    rag_stages = Column(JSONB)
    verification = Column(JSONB(none_as_null=True))

    created_at = Column(TIMESTAMPTZ, default=utc_now, nullable=False)
    completed_at = Column(TIMESTAMPTZ)

    conversation = relationship("Conversation", back_populates="agent_runs")

    __table_args__ = (
        CheckConstraint(
            "(status = 'running' AND outcome IS NULL AND completed_at IS NULL) "
            "OR (status IN ('completed', 'failed') AND outcome IS NOT NULL)",
            name="chk_agent_runs_completed_state",
        ),
        CheckConstraint("tool_call_count >= 0", name="chk_agent_runs_tool_calls_non_negative"),
        CheckConstraint("prompt_tokens >= 0", name="chk_agent_runs_prompt_tokens_non_negative"),
        CheckConstraint(
            "completion_tokens >= 0", name="chk_agent_runs_completion_tokens_non_negative"
        ),
        CheckConstraint("total_cost_usd >= 0", name="chk_agent_runs_cost_non_negative"),
        CheckConstraint("wall_time_ms >= 0", name="chk_agent_runs_wall_time_non_negative"),
        CheckConstraint(
            "credit_cost IS NULL OR credit_cost >= 0", name="chk_agent_runs_credit_cost_non_negative",
        ),
        CheckConstraint(
            "confidence_score IS NULL OR (confidence_score >= 0 AND confidence_score <= 1)",
            name="chk_agent_runs_confidence_range",
        ),
        Index("ix_agent_runs_user_created", "user_id", "created_at"),
        Index("ix_agent_runs_agent_created", "agent_id", "created_at"),
        Index("ix_agent_runs_conversation", "conversation_id", "created_at"),
        Index("ix_agent_runs_created", "created_at"),
    )


class DecisionTrace(Base):
    __tablename__ = "decision_traces"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trace_id = Column(String(100), nullable=False, index=True)
    conversation_id = Column(UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    action = Column(String(50), nullable=False)
    reasoning = Column(Text)
    input_data = Column(JSONB)
    output_data = Column(JSONB)
    confidence_score = Column(Float)
    confidence_factors = Column(JSONB)
    policy_applied = Column(String(100))
    llm_tokens_used = Column(Integer, default=0)
    duration_ms = Column(Integer, default=0)
    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)

    conversation = relationship("Conversation", back_populates="decision_traces")

    __table_args__ = (
        Index("ix_traces_conversation_created", "conversation_id", "created_at"),
    )


class InteractionMetric(Base):
    __tablename__ = "interaction_metrics"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    conversation_id = Column(UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    agent_id = Column(String(100), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)
    outcome = Column(String(50), nullable=False)
    confidence_score = Column(Float)
    resolution_time_ms = Column(Integer)
    tokens_used = Column(Integer, default=0)
    cost_usd = Column(Float, default=0.0)
    query_category = Column(String(100))
    query_intent = Column(String(255))
    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)

    agent = relationship("Agent", back_populates="interaction_metrics")

    __table_args__ = (
        Index("ix_metrics_user_date", "user_id", "created_at"),
        Index("ix_metrics_outcome", "outcome", "created_at"),
    )


class UsageLog(Base):
    __tablename__ = "usage_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    agent_id = Column(String(100), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)
    action = Column(String(50), nullable=False)
    tokens_used = Column(Integer, default=0)
    model = Column(String(50))
    cost_usd = Column(Float, default=0.0)
    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)

    agent = relationship("Agent", back_populates="usage_logs")

    __table_args__ = (
        Index("ix_usage_user_date", "user_id", "created_at"),
    )


class ToolCall(Base):
    __tablename__ = "tool_calls"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trace_id = Column(String(100), nullable=False, index=True)
    conversation_id = Column(
        UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False
    )
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    agent_id = Column(String(100), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)
    tool_name = Column(String(100), nullable=False)
    iteration = Column(Integer, default=0)
    arguments = Column(JSONB)
    result_summary = Column(JSONB)
    success = Column(Boolean, default=True)
    error = Column(Text)
    is_terminal = Column(Boolean, default=False)
    duration_ms = Column(Integer, default=0)
    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)

    agent = relationship("Agent", back_populates="tool_calls")

    __table_args__ = (
        Index("ix_tool_calls_conversation_created", "conversation_id", "created_at"),
        Index("ix_tool_calls_user_tool", "user_id", "tool_name"),
        Index("ix_tool_calls_created", "created_at"),
    )
