"""Every cache error counts as a miss, so Redis trouble never fails a request."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import logging
from typing import Any, Awaitable, Callable

from app.core.memory.short_term import _get_redis

logger = logging.getLogger(__name__)

# Bump to retire every cached value at once, e.g. when a value's shape changes.
CACHE_VERSION = "v1"

TTL_EMBEDDING = 86_400
TTL_RERANK = 1800
TTL_ANSWER = 1800
TTL_PROFILE = 600

SINGLE_FLIGHT_TIMEOUT = 15.0

_stats = {"hits": 0, "misses": 0, "errors": 0}

class _Flight:
    __slots__ = ("lock", "refs")

    def __init__(self) -> None:
        self.lock = asyncio.Lock()
        self.refs = 0


_locks: dict[str, _Flight] = {}


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]


def normalised_query(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().rstrip("?!. ").casefold()


def embedding_key(text: str, input_type: str) -> str:
    """Keyed on input_type too (Cohere embeds queries and documents differently); no tenant scope needed."""
    keyed = normalised_query(text) if input_type == "search_query" else text
    return f"{CACHE_VERSION}:emb:{input_type}:{_digest(keyed)}"


def rerank_key(query: str, agent_id: str, candidate_ids: list[str]) -> str:
    """Keyed on the candidate ids too: a rerank scores a specific set, so a changed pool must miss."""
    fingerprint = _digest(query + "|" + ",".join(sorted(candidate_ids)))
    return f"{CACHE_VERSION}:rerank:{agent_id}:{fingerprint}"


def judge_key(model: str, prompt: str) -> str:
    return f"{CACHE_VERSION}:judge:{_digest(model + chr(0) + prompt)}"


def screen_key(model: str, prompt: str) -> str:
    return f"{CACHE_VERSION}:screen:{_digest(model + chr(0) + prompt)}"


def answer_key(query: str, agent_id: str) -> str:
    return f"{CACHE_VERSION}:answer:{agent_id}:{_digest(query)}"


def profile_key(user_id: str, agent_id: str) -> str:
    return f"{CACHE_VERSION}:profile:{agent_id}:{user_id}"


def commerce_key(user_id: str) -> str:
    return f"{CACHE_VERSION}:commerce:{user_id}"


def policies_key(user_id: str) -> str:
    return f"{CACHE_VERSION}:policies:{user_id}"


def guidance_key(agent_id: str) -> str:
    return f"{CACHE_VERSION}:guidance:{agent_id}"


def timezone_key(user_id: str) -> str:
    return f"{CACHE_VERSION}:timezone:{user_id}"


async def forget(key: str) -> None:
    try:
        await _get_redis().delete(key)
    except Exception as exc:  # noqa: BLE001
        _stats["errors"] += 1
        logger.warning("Cache delete failed for %s: %s", key, exc)


def stats() -> dict:
    total = _stats["hits"] + _stats["misses"]
    return {
        **_stats,
        "hit_rate": round(_stats["hits"] / total, 3) if total else 0.0,
    }


async def cached_json(
    key: str,
    ttl: int,
    compute: Callable[[], Awaitable[Any]],
) -> Any:
    hit = await _get(key)
    if hit is not None:
        _stats["hits"] += 1
        return hit

    # No await between lookup and ref increment, so the event loop cannot switch: that is the guard.
    # An entry is dropped only at zero refs, so a newcomer never makes a second lock beside a waiter.
    flight = _locks.get(key)
    if flight is None:
        flight = _locks[key] = _Flight()
    flight.refs += 1
    lock = flight.lock

    try:
        if lock.locked():
            try:
                async with asyncio.timeout(SINGLE_FLIGHT_TIMEOUT):
                    async with lock:
                        pass
            except (TimeoutError, asyncio.TimeoutError):
                logger.warning("Single-flight wait timed out for %s; computing directly.", key)
                _stats["misses"] += 1
                value = await compute()
                await _set(key, value, ttl)
                return value
            else:
                second = await _get(key)
                if second is not None:
                    _stats["hits"] += 1
                    return second

        async with lock:
            third = await _get(key)
            if third is not None:
                _stats["hits"] += 1
                return third

            _stats["misses"] += 1
            value = await compute()
            await _set(key, value, ttl)
            return value
    finally:
        flight.refs -= 1
        if flight.refs == 0 and _locks.get(key) is flight:
            del _locks[key]


async def cached_batch(
    keys: list[str],
    ttl: int,
    compute_missing: Callable[[list[int]], Awaitable[list[Any]]],
) -> list[Any]:
    if not keys:
        return []

    cached = await _get_many(keys)
    missing = [i for i, value in enumerate(cached) if value is None]

    _stats["hits"] += len(keys) - len(missing)
    _stats["misses"] += len(missing)

    if not missing:
        return cached

    computed = await compute_missing(missing)
    if len(computed) != len(missing):
        logger.warning(
            "Batch compute returned %d values for %d misses; not caching.",
            len(computed), len(missing),
        )
        result = list(cached)
        for index, value in zip(missing, computed):
            result[index] = value
        return result

    result = list(cached)
    for index, value in zip(missing, computed):
        result[index] = value
        await _set(keys[index], value, ttl)

    return result


async def _get_many(keys: list[str]) -> list[Any]:
    try:
        raws = await _get_redis().mget(keys)
    except Exception as exc:  # noqa: BLE001
        _stats["errors"] += 1
        logger.warning("Cache batch read failed (%d keys): %s", len(keys), exc)
        return [None] * len(keys)

    values: list[Any] = []
    for raw in raws:
        if raw is None:
            values.append(None)
            continue
        try:
            values.append(json.loads(raw))
        except (TypeError, ValueError):
            values.append(None)
    return values


async def get_json(key: str) -> Any:
    value = await _get(key)
    if value is None:
        _stats["misses"] += 1
    else:
        _stats["hits"] += 1
    return value


async def set_json(key: str, value: Any, ttl: int) -> None:
    await _set(key, value, ttl)


async def _get(key: str) -> Any:
    try:
        raw = await _get_redis().get(key)
    except Exception as exc:  # noqa: BLE001 - any cache failure is non-fatal
        _stats["errors"] += 1
        logger.warning("Cache read failed for %s: %s", key, exc)
        return None

    if raw is None:
        return None

    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        _stats["errors"] += 1
        logger.warning("Cache value for %s is not valid JSON; treating as a miss.", key)
        return None


async def _set(key: str, value: Any, ttl: int) -> None:
    try:
        await _get_redis().set(key, json.dumps(value), ex=ttl)
    except (TypeError, ValueError) as exc:
        logger.warning("Value for %s is not JSON-serialisable; not cached: %s", key, exc)
    except Exception as exc:  # noqa: BLE001
        _stats["errors"] += 1
        logger.warning("Cache write failed for %s: %s", key, exc)


def _agent_knowledge_patterns(agent_id: str) -> tuple[str, ...]:
    return (
        f"{CACHE_VERSION}:rerank:{agent_id}:*",
        f"{CACHE_VERSION}:answer:{agent_id}:*",
    )


def agent_key_patterns(agent_id: str) -> tuple[str, ...]:
    return (*_agent_knowledge_patterns(agent_id), f"{CACHE_VERSION}:profile:{agent_id}:*")


async def delete_keys(patterns: tuple[str, ...] = (), exact: tuple[str, ...] = ()) -> int:
    redis = _get_redis()
    removed = 0
    for key in exact:
        removed += int(await redis.delete(key) or 0)
    for pattern in patterns:
        async for key in redis.scan_iter(match=pattern, count=100):
            await redis.delete(key)
            removed += 1
    return removed


async def invalidate_agent_knowledge(agent_id: str) -> int:
    removed = 0
    try:
        removed = await delete_keys(_agent_knowledge_patterns(agent_id))
    except Exception as exc:  # noqa: BLE001
        _stats["errors"] += 1
        logger.warning("Cache invalidation failed for agent %s: %s", agent_id, exc)

    if removed:
        logger.info("Invalidated %d cached entries for agent %s.", removed, agent_id)
    return removed
