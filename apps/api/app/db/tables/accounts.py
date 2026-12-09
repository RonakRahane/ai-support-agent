import uuid

from sqlalchemy import (
    Boolean,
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

from app.core.account.roles import ADMIN, ROLES
from app.core.time import utc_now
from app.db.base import Base
from app.db.tables.common import TIMESTAMPTZ


class User(Base):
    __tablename__ = "users"

    id = Column(String(100), primary_key=True)
    email = Column(String(255), unique=True, index=True)
    # Admin grants need a verified email: anyone can type an allowlisted address into a sign-up form.
    email_verified = Column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)

    display_timezone = Column(String(64), nullable=False, server_default="UTC")
    workspace_name = Column(String(80))

    # Set only by app/core/account/roles.py from the signed Clerk sync, so no other path can mint a super_admin.
    role = Column(String(32), nullable=False, server_default=ADMIN)

    __table_args__ = (
        CheckConstraint(
            "role IN (" + ", ".join(f"'{role}'" for role in ROLES) + ")",
            name="ck_users_role",
        ),
    )

    agents = relationship("Agent", back_populates="user", cascade="all, delete-orphan")
    billing_customers = relationship("BillingCustomer", back_populates="user", cascade="all, delete-orphan")
    billing_subscriptions = relationship("BillingSubscription", back_populates="user", cascade="all, delete-orphan")


def _first_public_key() -> str:
    from app.core.security.public_auth import new_public_key

    return new_public_key()


class Agent(Base):
    __tablename__ = "agents"

    id = Column(String(100), primary_key=True)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    system_prompt = Column(Text)
    model = Column(String(100), nullable=False, default="gpt-4o", server_default=text("'gpt-4o'"))
    avatar = Column(String(500))
    is_active = Column(Boolean, nullable=False, default=True, server_default=text("true"))
    config = Column(JSONB)
    guardrails = Column(JSONB)
    temperature = Column(Float)
    escalation_threshold = Column(Float)

    # NULL public_key_rotated_at keeps the old agent_id handshake; after a rotation it is refused so old snippets stop.
    public_key = Column(String(64), unique=True, index=True, default=_first_public_key)
    public_key_rotated_at = Column(TIMESTAMPTZ)

    support_available = Column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    support_available_at = Column(TIMESTAMPTZ)
    escalation_alerts_enabled = Column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    escalation_email = Column(String(255))

    widget_first_seen_at = Column(TIMESTAMPTZ)
    widget_last_seen_at = Column(TIMESTAMPTZ)
    widget_last_origin = Column(String(255))

    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)
    updated_at = Column(TIMESTAMPTZ, default=utc_now, onupdate=utc_now)

    __table_args__ = (
        CheckConstraint(
            "temperature IS NULL OR (temperature >= 0 AND temperature <= 1)",
            name="chk_agents_temperature_range",
        ),
        CheckConstraint(
            "escalation_threshold IS NULL "
            "OR (escalation_threshold >= 0.20 AND escalation_threshold <= 0.90)",
            name="chk_agents_escalation_threshold_range",
        ),
    )

    user = relationship("User", back_populates="agents")
    conversations = relationship("Conversation", back_populates="agent", cascade="all, delete-orphan")
    documents = relationship("Document", back_populates="agent", cascade="all, delete-orphan")
    knowledge_sources = relationship("KnowledgeSource", back_populates="agent", cascade="all, delete-orphan")
    interaction_metrics = relationship("InteractionMetric", back_populates="agent", cascade="all, delete-orphan")
    policies = relationship("Policy", back_populates="agent", cascade="all, delete-orphan")
    shopify_connections = relationship("ShopifyConnection", back_populates="agent", cascade="all, delete-orphan")
    tool_calls = relationship("ToolCall", back_populates="agent", cascade="all, delete-orphan")
    unanswered_queries = relationship("UnansweredQuery", back_populates="agent", cascade="all, delete-orphan")
    usage_counters = relationship("UsageCounter", back_populates="agent", cascade="all, delete-orphan")
    usage_logs = relationship("UsageLog", back_populates="agent", cascade="all, delete-orphan")


class Policy(Base):
    __tablename__ = "policies"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    agent_id = Column(String(100), ForeignKey("agents.id", ondelete="CASCADE"), index=True, nullable=False)
    name = Column(String(100), nullable=False)
    policy_type = Column(String(50), nullable=False)
    pattern = Column(String(500))
    config = Column(JSONB)
    refusal_message = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)

    agent = relationship("Agent", back_populates="policies")

    __table_args__ = (
        Index("ix_policies_user_active", "user_id", "is_active"),
    )
