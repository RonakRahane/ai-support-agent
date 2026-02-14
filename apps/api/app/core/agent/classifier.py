import logging
import json
import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.llm.completion import async_chat_completion

logger = logging.getLogger(__name__)


KNOWN_PATTERNS = [
    ("hi", "general", "greeting", 1.0),
    ("hello", "general", "greeting", 1.0),
    ("hey", "general", "greeting", 1.0),
    ("good morning", "general", "greeting", 1.0),
    ("good afternoon", "general", "greeting", 1.0),

    ("what is the price", "billing", "pricing_query", 0.9),
    ("how much does it cost", "billing", "pricing_query", 0.9),
    ("pricing plans", "billing", "pricing_query", 0.9),
    ("refund", "billing", "refund_request", 0.8),
    ("cancel subscription", "billing", "cancellation", 0.8),
    ("billing issue", "billing", "billing_dispute", 0.8),
    ("payment method", "billing", "payment_query", 0.9),
    ("invoice", "billing", "invoice_query", 0.9),

    ("api error", "technical", "api_issue", 0.8),
    ("not working", "technical", "bug_report", 0.7),
    ("doesn't work", "technical", "bug_report", 0.8),
    ("is broken", "technical", "bug_report", 0.8),
    ("stopped working", "technical", "bug_report", 0.8),
    ("how to integrate", "technical", "integration_help", 0.8),
    ("installation guide", "technical", "setup_help", 0.9),
    ("sdk documentation", "technical", "docs_query", 0.9),

    ("reset password", "account", "password_reset", 0.9),
    ("locked out", "account", "access_issue", 0.8),
    ("delete account", "account", "account_deletion", 0.8),
    ("change email", "account", "account_update", 0.9),

    ("features", "product", "feature_query", 0.8),
    ("how does it work", "product", "product_explanation", 0.7),
    ("compare plans", "product", "comparison_query", 0.8),
    ("what can it do", "product", "capability_query", 0.7),
    ("specifications", "product", "spec_query", 0.9),
    ("warranty", "product", "warranty_query", 0.9),
    ("shipping", "product", "shipping_query", 0.9),
    ("delivery time", "product", "shipping_query", 0.9),
    ("return policy", "product", "return_query", 0.8),
]

_pattern_texts = [p[0] for p in KNOWN_PATTERNS]
_vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
_pattern_matrix = _vectorizer.fit_transform(_pattern_texts)

TFIDF_THRESHOLD = 0.45


def _classify_tfidf(query: str) -> dict | None:
    query_vec = _vectorizer.transform([query.lower()])
    similarities = cosine_similarity(query_vec, _pattern_matrix)[0]

    best_idx = similarities.argmax()
    best_score = similarities[best_idx]

    if best_score < TFIDF_THRESHOLD:
        return None

    _, category, intent, clarity = KNOWN_PATTERNS[best_idx]

    return {
        "is_support_related": True,
        "category": category,
        "intent": intent,
        "clarity_score": round(float(clarity * best_score), 2),
        "sentiment": "neutral",
        "entities": [],
        "classifier": "tfidf",
        "tfidf_score": round(float(best_score), 3),
    }


CLASSIFY_PROMPT = """You are a support query classifier. Analyze the query and respond with ONLY valid JSON.

Query: {query}

Conversation context (last 2 messages):
{context}

Respond with this exact JSON structure:
{{
    "is_support_related": true,
    "category": "billing" | "technical" | "account" | "product" | "general" | "other",
    "intent": "brief description of what user wants",
    "clarity_score": 0.0-1.0,
    "sentiment": "positive" | "neutral" | "negative" | "frustrated",
    "entities": ["entity1", "entity2"]
}}"""


async def _classify_llm(query: str, context: str = "") -> dict:
    prompt = CLASSIFY_PROMPT.format(query=query, context=context or "No prior context.")

    try:
        raw = await async_chat_completion(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=1500,
        )

        json_match = re.search(r'\{[^{}]*\}', raw, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            result["classifier"] = "llm"
            return result

    except (json.JSONDecodeError, Exception) as e:
        logger.warning("LLM classifier failed (%s) — falling back to defaults.", e)

    return {
        "is_support_related": True,
        "category": "general",
        "intent": "unknown",
        "clarity_score": 0.5,
        "sentiment": "neutral",
        "entities": [],
        "classifier": "fallback",
    }


async def classify_query(query: str, context: str = "") -> dict:
    tfidf_result = _classify_tfidf(query)
    if tfidf_result is not None:
        return tfidf_result

    return await _classify_llm(query, context)
