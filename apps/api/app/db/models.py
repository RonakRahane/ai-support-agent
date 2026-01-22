"""Raw-SQL objects (credit_ledger, documents.content_tsv, the HNSW index) are not declared in the models."""

from app.db.tables.accounts import Agent, Policy, User
from app.db.tables.billing import (
    BillingCustomer,
    BillingEvent,
    BillingSubscription,
    CreditPrice,
    Plan,
    UsageCounter,
)
from app.db.tables.conversations import Conversation, Message, UnansweredQuery
from app.db.tables.improvement import (
    AnswerFeedback,
    GapSuppression,
    ImprovementSuggestion,
    KnowledgeGap,
)
from app.db.tables.inbox import Escalation, SupportThreadEvent
from app.db.tables.knowledge import Document, KnowledgeSource, QAPair
from app.db.tables.memory import AgentMemory, AgentMemoryVersion, AgentNote, AgentNoteVersion
from app.db.tables.platform import LLMModel, PlatformNotice
from app.db.tables.runs import AgentRun, DecisionTrace, InteractionMetric, ToolCall, UsageLog
from app.db.tables.shopify import ShopifyConnection, ShopifyWebhookEvent

__all__ = [
    "Agent",
    "AgentMemory",
    "AgentMemoryVersion",
    "AgentNote",
    "AgentNoteVersion",
    "AgentRun",
    "AnswerFeedback",
    "BillingCustomer",
    "BillingEvent",
    "BillingSubscription",
    "Conversation",
    "CreditPrice",
    "DecisionTrace",
    "Document",
    "Escalation",
    "GapSuppression",
    "ImprovementSuggestion",
    "InteractionMetric",
    "KnowledgeGap",
    "KnowledgeSource",
    "LLMModel",
    "Message",
    "Plan",
    "PlatformNotice",
    "Policy",
    "QAPair",
    "ShopifyConnection",
    "ShopifyWebhookEvent",
    "SupportThreadEvent",
    "ToolCall",
    "UnansweredQuery",
    "UsageCounter",
    "UsageLog",
    "User",
]
