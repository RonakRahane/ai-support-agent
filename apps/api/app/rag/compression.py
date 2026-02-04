from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Callable, Awaitable

from app.config import get_settings
from app.core.cache import TTL_RERANK, get_json, set_json
from app.core.cache import layer as _cache_layer

logger = logging.getLogger(__name__)

LLMFunction = Callable[..., Awaitable[str]]

MIN_CHUNK_LENGTH = 200

TTL_COMPRESSION = TTL_RERANK

COMPRESSION_PROMPT = """You are a precise information extractor. Your job is to extract ONLY the sentences from the document that directly help answer the user's question.

Rules:
- Copy sentences exactly as they appear. Do not rephrase.
- Do not add any information that is not in the document.
- Do not add introductions, summaries, or commentary.
- If no sentences are relevant, respond with exactly: NO_RELEVANT_CONTENT
- Keep the extracted sentences in their original order.

User question: {query}

Document:
{chunk_text}

Relevant sentences:"""


@dataclass(frozen=True)
class _Outcome:
    text: str
    from_model: bool


def compression_key(chunk_id: str, query: str) -> str:
    """Key by chunk and hashed query (PII); no agent_id is needed as chunk_id is a unique row key."""
    return f"{_cache_layer.CACHE_VERSION}:compress:{chunk_id}:{_cache_layer._digest(query)}"


async def _compress_uncached(
    query: str,
    chunk_text: str,
    llm_fn: LLMFunction,
    timeout: float,
) -> _Outcome:
    if not chunk_text or len(chunk_text) < MIN_CHUNK_LENGTH:
        return _Outcome(chunk_text, from_model=False)

    if timeout <= 0:
        logger.info("Compression budget exhausted; using original chunk.")
        return _Outcome(chunk_text, from_model=False)

    from app.tools.base import fence_document_text

    # Fenced against prompt injection: this output replaces the chunk the agent and verifier read.
    prompt = COMPRESSION_PROMPT.format(
        query=query, chunk_text=fence_document_text(chunk_text)
    )
    messages = [{"role": "user", "content": prompt}]

    try:
        async with asyncio.timeout(timeout):
            # Timeout passed into the call too: asyncio.timeout frees this coroutine, not the worker thread's slot.
            compressed = await llm_fn(
                messages=messages, temperature=0.0, max_tokens=400, timeout=timeout,
            )
    except (TimeoutError, asyncio.TimeoutError):
        logger.warning(
            "Compression timed out after %.1fs, using original chunk.", timeout
        )
        return _Outcome(chunk_text, from_model=False)
    except Exception as exc:  # noqa: BLE001 - compression is never load-bearing
        logger.warning("Compression failed, using original chunk: %s", exc)
        return _Outcome(chunk_text, from_model=False)

    compressed = (compressed or "").strip()

    if compressed == "NO_RELEVANT_CONTENT" or not compressed:
        return _Outcome("", from_model=True)

    if len(compressed) > len(chunk_text):
        logger.warning(
            "Compression expanded text (%d > %d chars), using original",
            len(compressed), len(chunk_text),
        )
        return _Outcome(chunk_text, from_model=False)

    return _Outcome(compressed, from_model=True)


async def _compress_cached(
    query: str,
    chunk_text: str,
    chunk_id: str,
    llm_fn: LLMFunction,
    timeout: float,
) -> _Outcome:
    if not chunk_id:
        return await _compress_uncached(query, chunk_text, llm_fn, timeout)

    key = compression_key(chunk_id, query)

    cached = await get_json(key)
    if isinstance(cached, str):
        return _Outcome(cached, from_model=True)
    if cached is not None:
        logger.warning("Cached compression for %s is not a string; recomputing.", key)

    outcome = await _compress_uncached(query, chunk_text, llm_fn, timeout)
    if outcome.from_model:
        await set_json(key, outcome.text, TTL_COMPRESSION)
    return outcome


async def compress_chunk(
    query: str,
    chunk_text: str,
    llm_fn: LLMFunction,
    timeout: float | None = None,
) -> str:
    if timeout is None:
        timeout = get_settings().RAG_COMPRESSION_TIMEOUT_SECONDS
    outcome = await _compress_uncached(query, chunk_text, llm_fn, timeout)
    return outcome.text


async def compress_chunks(
    query: str,
    chunks: list[dict],
    llm_fn: LLMFunction,
    max_concurrent: int = 3,
) -> list[dict]:
    if not chunks:
        return []

    settings = get_settings()
    per_chunk_timeout = settings.RAG_COMPRESSION_TIMEOUT_SECONDS
    deadline = time.monotonic() + settings.RAG_COMPRESSION_BUDGET_SECONDS

    semaphore = asyncio.Semaphore(max_concurrent)
    degraded = 0

    async def _compress_one(chunk: dict) -> dict | None:
        nonlocal degraded
        async with semaphore:
            original_text = chunk.get("content", "")

            budget = min(per_chunk_timeout, deadline - time.monotonic())

            outcome = await _compress_cached(
                query=query,
                chunk_text=original_text,
                chunk_id=str(chunk.get("id") or ""),
                llm_fn=llm_fn,
                timeout=budget,
            )

            if not outcome.from_model and original_text:
                degraded += 1

            if not outcome.text:
                return None

            result = dict(chunk)
            result["content_original"] = original_text
            result["content"] = outcome.text
            return result

    results = await asyncio.gather(*[_compress_one(c) for c in chunks])

    if degraded:
        logger.info(
            "Compression: %d of %d chunks passed through uncompressed.",
            degraded, len(chunks),
        )

    return [r for r in results if r is not None]
