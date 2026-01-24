import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    FetchedValue,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.core.time import utc_now
from app.db.base import Base
from app.db.tables.common import SENTIMENT_LABELS, TIMESTAMPTZ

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


SENTIMENT_TRENDS = ("improving", "stable", "declining", "insufficient_data")


class Escalation(Base):
    __tablename__ = "escalations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conversation_id = Column(UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    # Filled from the conversation by trigger trg_escalations_tenant, which also refuses mismatches.
    # FetchedValue makes INSERT return the trigger's value; a lazy load would fail under asyncio.
    user_id = Column(
        String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False,
        server_default=FetchedValue(),
    )
    agent_id = Column(
        String(100), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False,
        server_default=FetchedValue(),
    )
    ticket_id = Column(String(100), unique=True, nullable=False, index=True)

    status = Column(String(50), nullable=False)
    # No server default: a NULL on INSERT tells the sync trigger which of state or status the caller set.
    state = Column(String(24), nullable=False)

    priority = Column(String(20), nullable=False)
    reason = Column(Text, nullable=False)
    reason_code = Column(String(40))
    context = Column(JSONB, nullable=False)

    assigned_to = Column(String(255))
    queue = Column(String(60), nullable=False, server_default="unassigned")

    resolution_notes = Column(Text)
    resolved_by = Column(String(100))

    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)
    updated_at = Column(TIMESTAMPTZ, default=utc_now, onupdate=utc_now)
    resolved_at = Column(TIMESTAMPTZ)
    first_response_at = Column(TIMESTAMPTZ)
    sla_first_response_due_at = Column(TIMESTAMPTZ)
    sla_resolution_due_at = Column(TIMESTAMPTZ)

    sentiment_current = Column(String(20))
    sentiment_trend = Column(String(20))
    sentiment_confidence = Column(Float)
    sentiment_updated_at = Column(TIMESTAMPTZ)
    sentiment_override = Column(String(20))
    sentiment_override_by = Column(String(100))
    sentiment_priority_bumped = Column(Boolean, nullable=False, server_default="false")

    conversation = relationship("Conversation", back_populates="escalations")
    events = relationship(
        "SupportThreadEvent",
        back_populates="thread",
        order_by="SupportThreadEvent.created_at",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_escalations_status_priority", "status", "priority"),
        Index("ix_escalations_state_priority", "state", "priority"),
        Index("ix_escalations_queue_state", "queue", "state"),
        Index("ix_escalations_user_created", "user_id", created_at.desc()),
        Index("ix_escalations_agent_created", "agent_id", created_at.desc()),
        CheckConstraint("state IN " + str(THREAD_STATES), name="chk_escalations_state"),
        CheckConstraint(
            " OR ".join(
                f"(state = '{state}' AND status = '{status}')"
                for state, status in STATE_TO_STATUS.items()
            ),
            name="chk_escalations_state_status",
        ),
        CheckConstraint(
            "state NOT IN ('RESOLVED', 'CLOSED') OR resolved_at IS NOT NULL",
            name="chk_escalations_state_resolution",
        ),
        CheckConstraint(
            "sentiment_current IS NULL OR sentiment_current IN " + str(SENTIMENT_LABELS),
            name="chk_escalations_sentiment_current",
        ),
        CheckConstraint(
            "sentiment_override IS NULL OR sentiment_override IN " + str(SENTIMENT_LABELS),
            name="chk_escalations_sentiment_override",
        ),
        CheckConstraint(
            "sentiment_trend IS NULL OR sentiment_trend IN " + str(SENTIMENT_TRENDS),
            name="chk_escalations_sentiment_trend",
        ),
    )


class SupportThreadEvent(Base):
    __tablename__ = "support_thread_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    escalation_id = Column(
        UUID(as_uuid=True),
        ForeignKey("escalations.id", ondelete="CASCADE"),
        nullable=False,
    )
    ticket_id = Column(String(100), nullable=False)

    from_state = Column(String(24))
    to_state = Column(String(24), nullable=False)

    actor = Column(String(100), nullable=False)
    actor_kind = Column(String(16), nullable=False, server_default="human")
    reason = Column(Text)

    from_assignee = Column(String(255))
    to_assignee = Column(String(255))

    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)

    thread = relationship("Escalation", back_populates="events")

    __table_args__ = (
        Index("ix_thread_events_escalation_created", "escalation_id", "created_at"),
        CheckConstraint(
            "to_state IN " + str(THREAD_STATES), name="chk_thread_events_to_state"
        ),
        CheckConstraint(
            "from_state IS NULL OR from_state IN " + str(THREAD_STATES),
            name="chk_thread_events_from_state",
        ),
        CheckConstraint(
            "actor_kind IN ('human', 'system')", name="chk_thread_events_actor_kind"
        ),
    )
