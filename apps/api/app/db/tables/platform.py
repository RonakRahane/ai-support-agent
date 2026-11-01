import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Float,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.core.time import utc_now
from app.db.base import Base
from app.db.tables.common import TIMESTAMPTZ


class LLMModel(Base):
    __tablename__ = "llm_models"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    model_id = Column(String(255), nullable=False, unique=True, index=True)
    display_name = Column(String(255), nullable=False)
    provider = Column(String(50), nullable=False)
    description = Column(Text)
    input_cost_per_1m = Column(Float, default=0.0)
    output_cost_per_1m = Column(Float, default=0.0)
    is_enabled = Column(Boolean, default=True)
    is_default = Column(Boolean, default=False)
    sort_order = Column(Integer, default=0)
    # Set by the platform admin: the label merchants see and the credits one answered message on this model costs.
    tier = Column(String(10), nullable=False, default="basic", server_default="basic")
    credits_per_message = Column(Integer, nullable=False, default=2, server_default="2")
    # Plan slugs that may answer on this model; NULL is every plan. The internal plan is never refused.
    allowed_plans = Column(JSONB(none_as_null=True))
    # Reasoning effort sent verbatim to OpenRouter: "none", "low", "medium", "high", "xhigh", "max",
    # or any provider-specific string. NULL = fall back to the LLM_REASONING_EFFORT env default.
    reasoning_effort = Column(String(50), nullable=True)
    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)
    updated_at = Column(TIMESTAMPTZ, default=utc_now, onupdate=utc_now)

    __table_args__ = (
        CheckConstraint("tier IN ('basic', 'pro')", name="chk_llm_models_tier"),
        CheckConstraint(
            "credits_per_message >= 0", name="chk_llm_models_credits_per_message_non_negative",
        ),
    )


class PlatformNotice(Base):
    __tablename__ = "platform_notices"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    message = Column(Text, nullable=False)
    level = Column(String(16), nullable=False, default="info")
    is_active = Column(Boolean, nullable=False, default=True)
    starts_at = Column(TIMESTAMPTZ)
    ends_at = Column(TIMESTAMPTZ)
    created_by = Column(String(255), nullable=False)
    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)
    updated_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now, onupdate=utc_now)
