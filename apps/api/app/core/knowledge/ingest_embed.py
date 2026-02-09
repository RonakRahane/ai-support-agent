from __future__ import annotations

import hashlib
import logging
import uuid

import httpx
from cohere.core.api_error import ApiError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import TTL_EMBEDDING, cached_batch, embedding_key
from app.core.cache.layer import CACHE_VERSION
from app.core.knowledge.ingest_extract import CHUNK_OVERLAP, CHUNK_SIZE
from app.core.memory.short_term import _get_redis
from app.db.models import KnowledgeSource
from app.rag.embeddings import embed_texts

logger = logging.getLogger(__name__)


EMBED_BATCH_SIZE = 96

PIPELINE_VERSION = "2"

EMBED_USD_PER_1M_TOKENS = 0.10
EMBED_CHARS_PER_TOKEN = 4


def _embedding_plan(chunks: list[dict]) -> str:
    from app.config import get_settings

    settings = get_settings()
    digest = hashlib.sha256()
    digest.update(
        "|".join(
            [
                PIPELINE_VERSION,
                settings.COHERE_MODEL,
                str(settings.EMBEDDING_DIMENSION),
                str(CHUNK_SIZE),
                str(CHUNK_OVERLAP),
                str(len(chunks)),
            ]
        ).encode("utf-8")
    )
    for chunk in chunks:
        digest.update(b"\x00")
        digest.update(chunk["text"].encode("utf-8"))
    return digest.hexdigest()


def _adopt_plan(source: KnowledgeSource, plan: str) -> None:
    if source.embed_plan == plan:
        return

    if source.embed_cursor:
        logger.warning(
            "Source %s carries a cursor at chunk %d from a different chunking; "
            "discarding it and embedding from the start.",
            source.id, source.embed_cursor,
        )

    source.embed_plan = plan
    source.embed_cursor = 0


async def _embed_with_resume(
    db: AsyncSession, source: KnowledgeSource, chunks: list[dict]
) -> list[list[float]]:
    resume_from = min(source.embed_cursor or 0, len(chunks))
    if resume_from:
        logger.info(
            "Resuming embedding for source %s at chunk %d of %d.",
            source.id, resume_from, len(chunks),
        )

    vectors: list[list[float]] = []
    for start in range(0, len(chunks), EMBED_BATCH_SIZE):
        batch = [c["text"] for c in chunks[start : start + EMBED_BATCH_SIZE]]
        batch_vectors, sent = await _embed_batch(batch)
        vectors.extend(batch_vectors)
        _add_embedding_spend(source, sent)

        source.embed_cursor = max(source.embed_cursor or 0, start + len(batch))
        await db.commit()

    return vectors


def _add_embedding_spend(source: KnowledgeSource, sent: list[str]) -> None:
    if not sent:
        return
    tokens = sum(-(-len(text) // EMBED_CHARS_PER_TOKEN) for text in sent)
    source.embedded_tokens = (source.embedded_tokens or 0) + tokens
    source.embedding_cost_usd = round(
        (source.embedding_cost_usd or 0.0)
        + tokens / 1_000_000 * EMBED_USD_PER_1M_TOKENS,
        6,
    )


async def _embed_batch(texts: list[str]) -> tuple[list[list[float]], list[str]]:
    sent: list[str] = []

    async def compute(indices: list[int]) -> list[list[float]]:
        missing = [texts[i] for i in indices]
        sent.extend(missing)
        return await embed_texts(missing)

    vectors = await cached_batch(
        [embedding_key(text, "search_document") for text in texts],
        TTL_EMBEDDING,
        compute,
    )

    # cached_batch can leave None gaps; stored, they would be NULL embeddings search never finds, so a gap raises.
    if len(vectors) != len(texts) or any(vector is None for vector in vectors):
        raise RuntimeError(
            f"Embedder returned {sum(v is not None for v in vectors)} usable vectors "
            f"for a batch of {len(texts)}."
        )

    return vectors, sent


_QUOTA = "quota"
_UNAVAILABLE = "unavailable"
_REJECTED = "rejected"

_REJECTED_STATUSES = frozenset({401, 403, 498})
_TRANSPORT_FAILURES = (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError)

MAX_EMBED_ATTEMPTS = 5

EMBED_ATTEMPTS_TTL_SECONDS = 7 * 24 * 3600
_EMBED_ATTEMPTS_PREFIX = f"{CACHE_VERSION}:ingest:embed-attempts:"


def _embed_failure_kind(exc: BaseException) -> str | None:
    if isinstance(exc, ApiError):
        status = exc.status_code
        if status == 429:
            return _QUOTA
        if status in _REJECTED_STATUSES:
            return _REJECTED
        if status is not None and ((status >= 500 and status != 501) or status == 408):
            return _UNAVAILABLE
        return None
    if isinstance(exc, _TRANSPORT_FAILURES):
        return _UNAVAILABLE
    return None


def _describe_failure(exc: BaseException) -> str:
    if isinstance(exc, ApiError):
        verb = "refused" if exc.status_code == 429 else "failed"
        return f"{verb} with HTTP {exc.status_code}"
    if isinstance(exc, httpx.TimeoutException):
        return f"timed out ({type(exc).__name__})"
    return f"hit a connection error ({type(exc).__name__})"


async def _record_refused_attempt(source_id: uuid.UUID) -> int | None:
    key = f"{_EMBED_ATTEMPTS_PREFIX}{source_id}"
    try:
        redis = _get_redis()
        count = int(await redis.incr(key) or 1)
        await redis.expire(key, EMBED_ATTEMPTS_TTL_SECONDS)
        return count
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not count embedding attempts for source %s: %s", source_id, exc)
        return None


async def reset_refused_attempts(source_id: uuid.UUID) -> None:
    try:
        await _get_redis().delete(f"{_EMBED_ATTEMPTS_PREFIX}{source_id}")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not reset embedding attempts for source %s: %s", source_id, exc)
