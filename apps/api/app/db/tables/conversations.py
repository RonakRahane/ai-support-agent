import uuid

from sqlalchemy import (
    CheckConstraint,
    Column,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.core.time import utc_now
from app.db.base import Base
from app.db.tables.common import SENTIMENT_LABELS, TIMESTAMPTZ


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_id = Column(String(100), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)
    status = Column(
        String(50), nullable=False, server_default="active", default="active",
    )
    # 'widget' = customers, 'dashboard' = the merchant testing (left out of analytics); NULL counts as a customer.
    source = Column(String(20))
    # Browser id from the signed widget session: widget reads are scoped by it, and NULL rows cannot be resumed.
    visitor_id = Column(String(100))
    summary = Column(Text)
    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)
    last_activity = Column(TIMESTAMPTZ, default=utc_now, onupdate=utc_now)

    agent = relationship("Agent", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", order_by="Message.created_at", cascade="all, delete-orphan")
    decision_traces = relationship("DecisionTrace", back_populates="conversation", cascade="all, delete-orphan")
    agent_runs = relationship("AgentRun", back_populates="conversation", cascade="all, delete-orphan")
    escalations = relationship("Escalation", back_populates="conversation", cascade="all, delete-orphan")


class Message(Base):
    __tablename__ = "messages"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conversation_id = Column(
        UUID(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    # 'user' | 'assistant' | 'agent' (a human): the AI must never read a person's promise as its own answer.
    role = Column(String(20), nullable=False)
    author_id = Column(String(100))
    content = Column(Text, nullable=False)
    sources = Column(JSONB)
    confidence_score = Column(Float)
    faithfulness_verdict = Column(String(30))
    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)

    delivered_at = Column(TIMESTAMPTZ)

    # NULL = never scored, 'unknown' = no reading, 'neutral' = judged neutral; trends count only real readings.
    sentiment_label = Column(String(20))
    sentiment_score = Column(Float)
    sentiment_confidence = Column(Float)
    sentiment_source = Column(String(20))
    sentiment_at = Column(TIMESTAMPTZ)

    conversation = relationship("Conversation", back_populates="messages")

    __table_args__ = (
        Index("ix_messages_unscored_sentiment", "conversation_id", "created_at"),
        Index(
            "ix_messages_undelivered_agent",
            "conversation_id",
            "created_at",
            postgresql_where=text("role = 'agent' AND delivered_at IS NULL"),
        ),
        CheckConstraint(
            "sentiment_label IS NULL OR sentiment_label IN " + str(SENTIMENT_LABELS),
            name="chk_messages_sentiment_label",
        ),
        CheckConstraint(
            "sentiment_score IS NULL OR (sentiment_score BETWEEN -1 AND 1)",
            name="chk_messages_sentiment_score",
        ),
        CheckConstraint(
            "sentiment_confidence IS NULL OR (sentiment_confidence BETWEEN 0 AND 1)",
            name="chk_messages_sentiment_confidence",
        ),
        CheckConstraint(
            "(sentiment_label IS NULL) = (sentiment_at IS NULL)",
            name="chk_messages_sentiment_scored",
        ),
    )


class UnansweredQuery(Base):
    __tablename__ = "unanswered_queries"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_id = Column(String(100), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)
    query = Column(Text, nullable=False)
    intent = Column(String(255))
    category = Column(String(100))
    reason = Column(String(255))
    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)

    agent = relationship("Agent", back_populates="unanswered_queries")

    __table_args__ = (
        Index("ix_unanswered_category_created", "category", "created_at"),
    )
