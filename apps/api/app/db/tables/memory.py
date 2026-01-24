import uuid

from sqlalchemy import (
    CheckConstraint,
    Column,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID

from app.core.time import utc_now
from app.db.base import Base
from app.db.tables.common import TIMESTAMPTZ


class AgentMemory(Base):
    """Agent memory (vocabulary, playbooks, corrections): guidance only, never a citable source of facts."""

    __tablename__ = "agent_memories"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    agent_id = Column(String(100), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)

    section = Column(String(20), nullable=False)
    title = Column(String(200), nullable=False)
    summary = Column(Text, nullable=False)
    details_md = Column(Text, nullable=False, default="")

    status = Column(String(20), nullable=False, default="proposed")
    confidence = Column(Float, nullable=False, default=0.0)

    source_thread_id = Column(String(100), nullable=False)
    source_run_id = Column(String(100), nullable=False)

    token_estimate = Column(Integer, nullable=False, default=0)
    used_count = Column(Integer, nullable=False, default=0)
    last_used_at = Column(TIMESTAMPTZ)

    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)
    updated_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now, onupdate=utc_now)
    activated_at = Column(TIMESTAMPTZ)
    activated_by = Column(String(100))


class AgentMemoryVersion(Base):
    __tablename__ = "agent_memory_versions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    memory_id = Column(
        UUID(as_uuid=True), ForeignKey("agent_memories.id", ondelete="CASCADE"),
        nullable=False,
    )
    version = Column(Integer, nullable=False)
    details_md = Column(Text, nullable=False)
    changed_by = Column(String(100), nullable=False)
    change_reason = Column(Text)
    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)


class AgentNote(Base):
    """One markdown notes document per agent, written only by a person and indexed as the agent's 'note' source."""

    __tablename__ = "agent_notes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    agent_id = Column(String(100), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)

    content_md = Column(Text, nullable=False, default="")
    version = Column(Integer, nullable=False, default=0)
    updated_by = Column(String(100), nullable=False)

    created_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now)
    updated_at = Column(TIMESTAMPTZ, nullable=False, default=utc_now, onupdate=utc_now)

    __table_args__ = (
        CheckConstraint("version >= 0", name="chk_agent_notes_version"),
        Index("ix_agent_notes_agent", "agent_id", unique=True),
        Index("ix_agent_notes_user", "user_id"),
    )


class AgentNoteVersion(Base):
    __tablename__ = "agent_note_versions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    note_id = Column(
        UUID(as_uuid=True), ForeignKey("agent_notes.id", ondelete="CASCADE"), nullable=False,
    )
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    agent_id = Column(String(100), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)

    version = Column(Integer, nullable=False)
    content_md = Column(Text, nullable=False)
    changed_by = Column(String(100), nullable=False)
    changed_at = Column(TIMESTAMPTZ, nullable=False)

    __table_args__ = (
        Index("ix_agent_note_versions_note", "note_id", "version", unique=True),
        Index("ix_agent_note_versions_user", "user_id"),
        Index("ix_agent_note_versions_agent", "agent_id"),
    )
