import uuid
from datetime import datetime

from sqlalchemy import Column, String, Text, Float, Integer, DateTime, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector

from app.db.base import Base


class User(Base):
    """Synchronized user profile from Clerk."""

    __tablename__ = "users"

    id = Column(String(100), primary_key=True)  # Clerk string ID (e.g., user_...)
    email = Column(String(255), unique=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    documents = relationship("Document", back_populates="user", cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="user", cascade="all, delete-orphan")


class Document(Base):
    """Knowledge base document chunk with vector embedding."""

    __tablename__ = "documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(500), nullable=False)
    content = Column(Text, nullable=False)
    source_type = Column(String(50), nullable=False)  # 'pdf' | 'text' | 'qa'
    source_url = Column(String(2000))
    chunk_index = Column(Integer, default=0)
    parent_doc_id = Column(UUID(as_uuid=True), index=True)  # links chunks to parent upload
    embedding = Column(Vector(1024))  # Cohere embed-english-v3.0
    metadata_ = Column("metadata", JSONB)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="documents")

    # Composite index for fast user-scoped queries
    __table_args__ = (
        Index("ix_documents_user_parent", "user_id", "parent_doc_id"),
    )


class Conversation(Base):
    """Chat conversation session."""

    __tablename__ = "conversations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_activity = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", order_by="Message.created_at", cascade="all, delete-orphan")


class Message(Base):
    """Individual message in a conversation."""

    __tablename__ = "messages"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conversation_id = Column(UUID(as_uuid=True), ForeignKey("conversations.id"), nullable=False)
    role = Column(String(20), nullable=False)  # 'user' | 'assistant'
    content = Column(Text, nullable=False)
    sources = Column(JSONB)  # [{title, content_preview, relevance_score}]
    confidence_score = Column(Float)
    faithfulness_verdict = Column(String(30))  # FAITHFUL | PARTIALLY_FAITHFUL | UNFAITHFUL
    created_at = Column(DateTime, default=datetime.utcnow)

    conversation = relationship("Conversation", back_populates="messages")
