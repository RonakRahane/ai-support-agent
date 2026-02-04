"""variants[0] is always the original question."""

import hashlib
import logging
import re

from app.core.cache import TTL_EMBEDDING, cached_json

from app.core.cache import layer as cache_layer
from app.rag.query_rewrites import _extract_keywords, _fix_possessives, _normalize_typos, _simplify_query

logger = logging.getLogger(__name__)

TTL_EXPANSION = TTL_EMBEDDING


class _ExpansionDegraded(Exception):
    """Carries the regex-fallback variants; raised from compute so a degraded list is never cached."""

    def __init__(self, variants: list[str]) -> None:
        super().__init__("query expansion degraded to the regex fallback")
        self.variants = variants


def expansion_key(query: str) -> str:
    """Cache key from a hashed query; no tenant part, as variants derive from the question alone."""
    digest = hashlib.sha256(query.encode("utf-8")).hexdigest()[:32]
    return f"{cache_layer.CACHE_VERSION}:qexp:{digest}"


async def cached_expand_query(query: str) -> tuple[list[str], bool]:
    computed = False

    async def _compute() -> list[str]:
        nonlocal computed
        computed = True
        try:
            return await expand_query_async(query)
        except Exception as exc:  # noqa: BLE001 - degrade, do not fail the search
            logger.warning("Async query expansion failed; using regex fallback: %s", exc)
            raise _ExpansionDegraded(expand_query(query)) from exc

    try:
        variants = await cached_json(expansion_key(query), TTL_EXPANSION, _compute)
    except _ExpansionDegraded as degraded:
        return degraded.variants, False

    if not isinstance(variants, list) or not variants or variants[0] != query:
        logger.warning("Cached expansion for a query had an unexpected shape; recomputing.")
        return await expand_query_async(query), False

    return [str(v) for v in variants], not computed


def expand_query(query: str) -> list[str]:
    normalized = _fix_possessives(query)
    corrected = _normalize_typos(normalized)

    queries = [query]
    if corrected != query and corrected.lower() not in [q.lower() for q in queries]:
        queries.append(corrected)

    sub_questions = _regex_decompose(corrected)
    if len(sub_questions) >= 2:
        for sub in sub_questions:
            if sub.lower() not in [q.lower() for q in queries]:
                queries.append(sub)

    keyword_query = _extract_keywords(corrected)
    if keyword_query and keyword_query != query.lower() and keyword_query not in queries:
        queries.append(keyword_query)

    simplified = _simplify_query(corrected)
    if simplified and simplified not in queries:
        queries.append(simplified)

    return queries


async def expand_query_async(query: str) -> list[str]:
    normalized = _fix_possessives(query)
    corrected = _normalize_typos(normalized)

    queries = [query]
    if corrected != query and corrected.lower() not in [q.lower() for q in queries]:
        queries.append(corrected)

    sub_questions = _regex_decompose(corrected)
    if len(sub_questions) >= 2:
        for sub in sub_questions:
            if sub.lower() not in [q.lower() for q in queries]:
                queries.append(sub)

    if len(queries) < 3 and _looks_compound(corrected):
        try:
            llm_sub_queries = await _llm_decompose(corrected)
            if llm_sub_queries and len(llm_sub_queries) >= 2:
                for sub in llm_sub_queries:
                    if sub.lower() not in [q.lower() for q in queries]:
                        queries.append(sub)
        except Exception as exc:
            logger.warning("LLM decomposition skipped/failed: %s", exc)

    keyword_query = _extract_keywords(corrected)
    if keyword_query and keyword_query != query.lower() and keyword_query not in queries:
        queries.append(keyword_query)

    simplified = _simplify_query(corrected)
    if simplified and simplified not in queries:
        queries.append(simplified)

    return queries


def _looks_compound(query: str) -> bool:
    indicators = [
        r'\balso\b', r'\badditionally\b', r'\bplus\b', r'\bas well as\b',
        r'\band\s+(?:what|which|how|where|who|when|why)\b',
        r'\?.*\b(?:what|which|how|where|who|when|why)\b',
    ]
    count = sum(1 for pat in indicators if re.search(pat, query, re.IGNORECASE))
    question_words = len(re.findall(
        r'\b(?:what|which|how|where|who|when|why)\b', query, re.IGNORECASE
    ))
    return count >= 1 or question_words >= 2


def _regex_decompose(query: str) -> list[str]:
    pattern = (
        r'\b(?:also|additionally|plus|as well as)\b'
        r'|;+\s*'
        r'|\band\s+(?=(?:what|which|how|where|who|when|why|is\s+(?:his|her|the|there))\b)'
    )
    raw_parts = re.split(pattern, query, flags=re.IGNORECASE)
    parts = [p.strip().strip('?.,!') for p in raw_parts if len(p.strip()) > 5]

    seen = set()
    clean = []
    for p in parts:
        lower_p = p.lower()
        if lower_p not in seen:
            seen.add(lower_p)
            clean.append(p)

    return clean


async def _llm_decompose(query: str) -> list[str]:
    from app.llm.completion import async_chat_completion

    prompt = f"""Break the following compound question into separate, independent sub-questions.
Each sub-question should be self-contained and searchable on its own.
Return ONLY a numbered list, one sub-question per line. No explanations.

Question: {query}

Sub-questions:"""

    result = await async_chat_completion(
        messages=[
            {"role": "system", "content": "You decompose compound questions into atomic sub-questions. Return only a numbered list."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.0,
        max_tokens=300,
    )

    sub_queries = []
    for line in result.strip().split('\n'):
        line = line.strip()
        cleaned = re.sub(r'^[\d]+[.)]\s*|^[-•]\s*', '', line).strip()
        if cleaned and len(cleaned) > 5:
            sub_queries.append(cleaned)

    return sub_queries
