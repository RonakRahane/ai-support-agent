import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.core.time import utc_now
from app.db.base import Base
from app.db.tables.common import TIMESTAMPTZ


class Plan(Base):
    __tablename__ = "plans"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug = Column(String(50), nullable=False, unique=True, index=True)
    name = Column(String(100), nullable=False)
    kind = Column(String(10), nullable=False, server_default="plan")
    price_usd_month = Column(Float, default=0.0)
    price_usd = Column(Float)
    credits = Column(Integer)
    polar_product_id = Column(String(255))
    # NULL falls back to the code default (billing/plans.resolve_limit), never to unlimited; unlimited is -1.
    max_conversations_month = Column(Integer, default=50)
    max_documents = Column(Integer, default=25)
    max_stores = Column(Integer, default=1)
    trace_retention_days = Column(Integer, default=7)
    max_crawl_pages = Column(Integer)
    max_agents = Column(Integer)
    max_memory_entries = Column(Integer)
    max_domains = Column(Integer)
    max_note_chars = Column(Integer)
    max_storage_mb = Column(Integer)
    self_improvement = Column(Boolean)
    powered_by_badge = Column(Boolean)
    sort_order = Column(Integer)
    is_active = Column(Boolean, default=True)
    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)
    updated_at = Column(TIMESTAMPTZ)


class BillingCustomer(Base):
    __tablename__ = "billing_customers"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    polar_customer_id = Column(String(255), index=True)
    email = Column(String(255))
    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)
    updated_at = Column(TIMESTAMPTZ, default=utc_now, onupdate=utc_now)

    user = relationship("User", back_populates="billing_customers")


class BillingSubscription(Base):
    __tablename__ = "billing_subscriptions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    plan_slug = Column(String(50), nullable=False, default="free")
    polar_subscription_id = Column(String(255), index=True)
    status = Column(String(50), nullable=False, default="active")
    current_period_start = Column(TIMESTAMPTZ)
    current_period_end = Column(TIMESTAMPTZ)
    cancel_at_period_end = Column(Boolean, default=False)
    # Newest Polar event applied; older events are skipped so a late retry cannot undo a revocation.
    polar_modified_at = Column(TIMESTAMPTZ)
    polar_product_id = Column(String(255))
    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)
    updated_at = Column(TIMESTAMPTZ, default=utc_now, onupdate=utc_now)

    user = relationship("User", back_populates="billing_subscriptions")


class BillingEvent(Base):
    __tablename__ = "billing_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id = Column(String(255), nullable=False, unique=True, index=True)
    event_type = Column(String(100), nullable=False)
    user_id = Column(String(100), index=True)
    payload = Column(JSONB)
    processed_at = Column(TIMESTAMPTZ)
    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)


class UsageCounter(Base):
    """Unused monthly counter; quota comes from the credit ledger (check_quota)."""

    __tablename__ = "usage_counters"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    agent_id = Column(String(100), ForeignKey("agents.id", ondelete="CASCADE"), index=True, nullable=False)
    period = Column(String(7), nullable=False)
    feature = Column(String(50), nullable=False)
    count = Column(Integer, nullable=False, default=0)
    updated_at = Column(TIMESTAMPTZ, default=utc_now, onupdate=utc_now)

    agent = relationship("Agent", back_populates="usage_counters")

    __table_args__ = (
        UniqueConstraint("user_id", "period", "feature", name="uq_usage_user_period_feature"),
        Index("ix_usage_counters_user_period", "user_id", "period"),
    )


class CreditPrice(Base):
    """What knowledge work costs in credits, set by the platform admin (core/billing/pricing.py)."""

    __tablename__ = "credit_prices"

    operation = Column(String(40), primary_key=True)
    credits = Column(Numeric(10, 4), nullable=False)
    updated_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now, onupdate=utc_now, server_default=text("now()"))

    __table_args__ = (CheckConstraint("credits >= 0", name="chk_credit_prices_non_negative"),)
