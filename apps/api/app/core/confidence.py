"""
Multi-factor confidence scorer for RAG responses.

Weights:
  - Source relevance (40%): How relevant are the top reranked docs?
  - Query clarity (25%): Is the query clear and specific?
  - Coverage (20%): Do we have enough relevant sources?
  - Source agreement (15%): Do multiple sources reinforce each other?
"""


def calculate_confidence(
    query: str,
    retrieved_docs: list[dict],
    min_docs: int = 1,
) -> dict:
    """
    Calculate a multi-factor confidence score for a RAG query.

    Args:
        query: The user's question
        retrieved_docs: List of docs from hybrid search (each has rerank_score, similarity, rrf_score)
        min_docs: Minimum docs needed for an answer

    Returns:
        {
            "score": float (0.0 - 1.0),
            "action": "answer" | "clarify" | "escalate",
            "factors": {source_relevance, query_clarity, coverage, source_agreement},
            "reasoning": str
        }
    """
    if not retrieved_docs:
        return {
            "score": 0.0,
            "action": "escalate",
            "factors": _zero_factors(),
            "reasoning": "No relevant documents found in knowledge base.",
        }

    # Factor 1: Source Relevance (40%) — use the BEST available score
    relevance_scores = []
    for doc in retrieved_docs:
        # Prefer rerank_score (Cohere cross-encoder), fall back to similarity, then rrf_score
        score = doc.get("rerank_score", doc.get("similarity", doc.get("rrf_score", 0.0)))
        relevance_scores.append(score)

    top_scores = sorted(relevance_scores, reverse=True)[:3]
    source_relevance = sum(top_scores) / len(top_scores) if top_scores else 0.0

    # Factor 2: Query Clarity (25%) — heuristic based on query length and specificity
    query_clarity = _assess_query_clarity(query)

    # Factor 3: Coverage (20%) — do we have enough relevant docs?
    # Use a lower threshold since rerank scores are on a different scale
    relevant_count = sum(1 for s in relevance_scores if s > 0.05)
    coverage = min(relevant_count / max(min_docs, 2), 1.0)

    # Factor 4: Source Agreement (15%) — do multiple chunks reinforce the answer?
    # When docs come from the same source but different sections, that's GOOD — they agree
    unique_contexts = set()
    for doc in retrieved_docs[:5]:
        # Count unique contextual sections, not just file names
        metadata = doc.get("metadata", {})
        if isinstance(metadata, dict):
            context = metadata.get("context", "")
            header = metadata.get("header", "")
            unique_contexts.add(context or header or doc.get("title", ""))
        else:
            unique_contexts.add(doc.get("title", ""))

    # Multiple relevant sections from same doc = high agreement
    section_count = len(unique_contexts)
    if section_count >= 3:
        source_agreement = 1.0
    elif section_count >= 2:
        source_agreement = 0.85
    else:
        source_agreement = 0.6

    # Weighted score
    score = (
        source_relevance * 0.40
        + query_clarity * 0.25
        + coverage * 0.20
        + source_agreement * 0.15
    )

    # Clamp to [0, 1]
    score = max(0.0, min(1.0, score))

    # Determine action based on thresholds
    if score >= 0.55:
        action = "answer"
        reasoning = f"High confidence ({score:.2f}). Top source relevance: {top_scores[0]:.2f}. {section_count} relevant sections found."
    elif score >= 0.30:
        action = "clarify"
        reasoning = f"Medium confidence ({score:.2f}). Sources partially relevant. May need clarification."
    else:
        action = "escalate"
        reasoning = f"Low confidence ({score:.2f}). Sources not relevant enough to answer reliably."

    return {
        "score": round(score, 3),
        "action": action,
        "factors": {
            "source_relevance": round(source_relevance, 3),
            "query_clarity": round(query_clarity, 3),
            "coverage": round(coverage, 3),
            "source_agreement": round(source_agreement, 3),
        },
        "reasoning": reasoning,
    }


def _assess_query_clarity(query: str) -> float:
    """Heuristic scoring of query clarity."""
    score = 0.5  # base

    words = query.split()
    word_count = len(words)

    # Too short = vague
    if word_count < 3:
        score -= 0.2
    # Good length
    elif 5 <= word_count <= 25:
        score += 0.2
    # Too long = rambling
    elif word_count > 40:
        score -= 0.1

    # Has question mark = explicit question
    if "?" in query:
        score += 0.15

    # Has specific keywords that suggest clarity
    specific_terms = [
        "how", "what", "when", "where", "why", "which",
        "does", "can", "will", "is", "are",
        "price", "cost", "plan", "product", "refund", "cancel",
        "warranty", "support", "install", "ship", "deliver",
    ]
    matched_terms = sum(1 for term in specific_terms if term in query.lower())
    if matched_terms >= 3:
        score += 0.2
    elif matched_terms >= 1:
        score += 0.1

    # Very vague queries
    vague_terms = ["stuff", "thing", "help", "hi", "hello", "hey"]
    if query.lower().strip() in vague_terms:
        score = 0.1

    return max(0.0, min(1.0, score))


def _zero_factors() -> dict:
    return {
        "source_relevance": 0.0,
        "query_clarity": 0.0,
        "coverage": 0.0,
        "source_agreement": 0.0,
    }
