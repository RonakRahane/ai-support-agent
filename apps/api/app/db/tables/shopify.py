import uuid

from sqlalchemy import (
    Column,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.core.time import utc_now
from app.db.base import Base
from app.db.tables.common import TIMESTAMPTZ


class ShopifyConnection(Base):
    __tablename__ = "shopify_connections"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Nullable: the OAuth connection belongs to the account and exists before an agent is chosen.
    agent_id = Column(
        String(100), ForeignKey("agents.id", ondelete="CASCADE"), index=True, nullable=True
    )
    shop_domain = Column(String(255), nullable=False)
    access_token_encrypted = Column(Text, nullable=False)
    scopes = Column(Text, nullable=False, default="")
    status = Column(String(30), nullable=False, default="active")
    shop_name = Column(String(255))
    last_error = Column(Text)
    last_verified_at = Column(TIMESTAMPTZ)
    installed_at = Column(TIMESTAMPTZ, default=utc_now)
    updated_at = Column(TIMESTAMPTZ, default=utc_now, onupdate=utc_now)

    agent = relationship("Agent", back_populates="shopify_connections")

    __table_args__ = (
        UniqueConstraint("user_id", "shop_domain", name="uq_shopify_user_shop"),
        Index("ix_shopify_user_status", "user_id", "status"),
    )


class ShopifyWebhookEvent(Base):
    __tablename__ = "shopify_webhook_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id = Column(String(255), nullable=False, unique=True, index=True)
    topic = Column(String(100), nullable=False)
    shop_domain = Column(String(255), nullable=False, index=True)
    payload = Column(JSONB)
    processed_at = Column(TIMESTAMPTZ)
    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)
