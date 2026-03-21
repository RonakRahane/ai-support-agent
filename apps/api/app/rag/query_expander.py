"""
Multi-query expansion for higher recall.

Generates multiple query variations to catch different phrasings:
1. Original query
2. Keyword extraction (entity-focused)
3. LLM-rephrased version

Each variation gets its own search pass → all results merged via RRF.
"""

import re


def expand_query(query: str) -> list[str]:
    """
    Generate multiple query variations for broader retrieval.

    Returns 2-3 queries:
    - Original query
    - Keyword-focused version (entities + key terms)
    - Simplified version (for semantic search)
    """
    queries = [query]

    # Extract keyword version
    keyword_query = _extract_keywords(query)
    if keyword_query and keyword_query != query.lower():
        queries.append(keyword_query)

    # Create simplified version
    simplified = _simplify_query(query)
    if simplified and simplified not in queries:
        queries.append(simplified)

    return queries


def _extract_keywords(query: str) -> str:
    """
    Extract key entities and terms from a query.

    "What is the starting price of NF-Move Pro?" → "NF-Move Pro starting price"
    "How much does international shipping take?" → "international shipping duration"
    """
    # Remove question words and filler
    stop_words = {
        "what", "is", "the", "a", "an", "of", "for", "in", "on", "to", "do",
        "does", "did", "how", "much", "many", "which", "who", "where", "when",
        "why", "can", "could", "would", "should", "will", "are", "was", "were",
        "be", "been", "being", "have", "has", "had", "that", "this", "these",
        "those", "it", "its", "my", "your", "our", "their", "i", "you", "we",
        "they", "me", "him", "her", "us", "them", "if", "and", "or", "but",
        "about", "tell", "know", "need", "want", "get", "give", "take",
        "also", "just", "than", "there", "here", "with", "from", "by",
    }

    # Preserve product names (mixed case with hyphens/numbers)
    product_names = re.findall(r'NF-\w+[\s\w]*|NovaOS|NovaForge', query, re.IGNORECASE)

    # Tokenize and filter
    words = re.findall(r'\b[\w-]+\b', query)
    keywords = []

    for word in words:
        # Keep product names as-is
        if any(word.lower() in pn.lower() for pn in product_names):
            keywords.append(word)
        elif word.lower() not in stop_words and len(word) > 2:
            keywords.append(word.lower())

    return " ".join(keywords) if keywords else ""


def _simplify_query(query: str) -> str:
    """
    Create a simplified, direct version of the query.

    "What is the starting price of NF-Move Pro?" → "NF-Move Pro price"
    "Can I return a robot after installation?" → "return robot after installation"
    """
    # Remove question marks and common question prefixes
    simplified = query.strip().rstrip("?").strip()

    prefixes_to_remove = [
        r"^what is\b",
        r"^what are\b",
        r"^what's\b",
        r"^how much\b",
        r"^how long\b",
        r"^how do\b",
        r"^how can\b",
        r"^can I\b",
        r"^can you\b",
        r"^do you\b",
        r"^does\b",
        r"^is there\b",
        r"^are there\b",
        r"^tell me about\b",
        r"^tell me\b",
        r"^I want to know\b",
        r"^I need\b",
    ]

    for prefix in prefixes_to_remove:
        simplified = re.sub(prefix, "", simplified, flags=re.IGNORECASE).strip()

    return simplified if len(simplified) > 5 else ""
