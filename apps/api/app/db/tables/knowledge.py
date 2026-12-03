import uuid

from pgvector.sqlalchemy import HALFVEC
from sqlalchemy import (
    BigInteger,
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

from app.config import get_settings
from app.core.time import utc_now
from app.db.base import Base
from app.db.tables.common import TIMESTAMPTZ

SOURCE_STATUSES = (
    "UPLOADED",
    "VALIDATING",
    "EXTRACTING",
    "EXTRACTED",
    "CHUNKING",
    "EMBEDDING",
    "INDEXING",
    "READY",
    "FAILED",
)

SOURCE_TYPES = ("pdf", "text", "url", "qa", "shopify", "note")

# One per agent, created by the platform rather than uploaded: they index approved Q&A and the agent's notes.
SYSTEM_SOURCE_TYPES = ("qa", "note")


class KnowledgeSource(Base):
    __tablename__ = "knowledge_sources"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    agent_id = Column(
        String(100), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False
    )

    title = Column(String(500), nullable=False)
    source_type = Column(String(50), nullable=False)

    original_uri = Column(String(2000))
    checksum = Column(String(64))

    page_count = Column(Integer)
    chunk_count = Column(Integer, nullable=False, server_default="0")
    # Counted against the plan's storage: an upload's file size, otherwise the size of its text.
    size_bytes = Column(BigInteger, nullable=False, server_default="0")

    page_diagnostics = Column(JSONB)

    crawl_scope = Column(String(16), nullable=False, server_default="page")
    crawl_max_pages = Column(Integer)
    crawl_max_depth = Column(Integer)
    crawl_stats = Column(JSONB)

    embed_cursor = Column(Integer, nullable=False, server_default="0")
    embed_plan = Column(String(64))
    embedded_tokens = Column(Integer, nullable=False, server_default="0")
    embedding_cost_usd = Column(Float, nullable=False, server_default="0")

    status = Column(String(20), nullable=False, server_default="UPLOADED")
    failure_reason = Column(Text)

    created_at = Column(TIMESTAMPTZ, default=utc_now, nullable=False)
    updated_at = Column(TIMESTAMPTZ, default=utc_now, onupdate=utc_now, nullable=False)
    indexed_at = Column(TIMESTAMPTZ)

    agent = relationship("Agent", back_populates="knowledge_sources")
    chunks = relationship(
        "Document",
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    __table_args__ = (
        CheckConstraint(
            "status IN " + str(SOURCE_STATUSES), name="chk_knowledge_sources_status"
        ),
        CheckConstraint(
            "source_type IN " + str(SOURCE_TYPES), name="chk_knowledge_sources_type"
        ),
        CheckConstraint(
            "status <> 'FAILED' OR failure_reason IS NOT NULL",
            name="chk_knowledge_sources_failure_has_reason",
        ),
        CheckConstraint("chunk_count >= 0", name="chk_knowledge_sources_chunk_count"),
        CheckConstraint("embed_cursor >= 0", name="chk_knowledge_sources_embed_cursor"),
        CheckConstraint(
            "embedded_tokens >= 0 AND embedding_cost_usd >= 0",
            name="chk_knowledge_sources_embedding_cost",
        ),
        Index("ix_knowledge_sources_agent_created", "agent_id", "created_at"),
        Index("ix_knowledge_sources_user_status", "user_id", "status"),
    )


class Document(Base):
    __tablename__ = "documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_id = Column(String(100), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(500), nullable=False)
    content = Column(Text, nullable=False)
    source_type = Column(String(50), nullable=False)
    source_url = Column(String(2000))
    chunk_index = Column(Integer, default=0)
    parent_doc_id = Column(
        UUID(as_uuid=True),
        ForeignKey("knowledge_sources.id", ondelete="CASCADE"),
        index=True,
    )
    embedding = Column(HALFVEC(get_settings().EMBEDDING_DIMENSION))
    metadata_ = Column("metadata", JSONB)
    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)

    agent = relationship("Agent", back_populates="documents")
    source = relationship("KnowledgeSource", back_populates="chunks")

    __table_args__ = (
        Index("ix_documents_user_parent", "user_id", "parent_doc_id"),
    )


QA_STATUSES = ("draft", "approved", "rejected", "stale")


class QAPair(Base):
    __tablename__ = "qa_pairs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    agent_id = Column(String(100), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)
    source_id = Column(
        UUID(as_uuid=True),
        ForeignKey("knowledge_sources.id", ondelete="CASCADE"),
        nullable=True,
    )
    origin = Column(String(20), nullable=False, default="document", server_default="document")

    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)

    citations = Column(JSONB, nullable=False, server_default="[]")

    page = Column(Integer)
    heading_path = Column(String(500))

    confidence = Column(Float, nullable=False, server_default="0")
    status = Column(String(20), nullable=False, server_default="draft")

    question_embedding = Column(HALFVEC(get_settings().EMBEDDING_DIMENSION))

    review_note = Column(Text)
    stale_reason = Column(Text)
    stale_from = Column(String(20))

    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)
    updated_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now, onupdate=utc_now)
    approved_at = Column(TIMESTAMPTZ)
    approved_by = Column(String(100))

    __table_args__ = (
        CheckConstraint("status IN " + str(QA_STATUSES), name="chk_qa_pairs_status"),
        CheckConstraint(
            "status <> 'approved' OR approved_by IS NOT NULL",
            name="chk_qa_pairs_approval_requires_human",
        ),
        CheckConstraint(
            "status <> 'approved' OR approved_at IS NOT NULL",
            name="chk_qa_pairs_approval_has_timestamp",
        ),
        CheckConstraint(
            "jsonb_typeof(citations) = 'array' AND jsonb_array_length(citations) > 0",
            name="chk_qa_pairs_citations_present",
        ),
        CheckConstraint(
            "confidence >= 0 AND confidence <= 1", name="chk_qa_pairs_confidence",
        ),
        CheckConstraint(
            "char_length(btrim(question)) > 0 AND char_length(btrim(answer)) > 0",
            name="chk_qa_pairs_not_empty",
        ),
        CheckConstraint("origin IN ('document', 'team')", name="chk_qa_pairs_origin"),
        CheckConstraint(
            "origin <> 'document' OR source_id IS NOT NULL",
            name="chk_qa_pairs_document_has_source",
        ),
        Index("ix_qa_pairs_agent_status", "agent_id", "status"),
        Index("ix_qa_pairs_source", "source_id"),
        Index("ix_qa_pairs_user", "user_id"),
    )
