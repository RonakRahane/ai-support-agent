import json
import logging
import time
from collections import OrderedDict

import redis.asyncio as aioredis

from app.config import get_settings

logger = logging.getLogger(__name__)


_pool: aioredis.Redis | None = None


def _get_redis() -> aioredis.Redis:
    """Blocking pool: callers wait for a free connection, since an error under load reads as an outage."""
    global _pool
    if _pool is None:
        settings = get_settings()
        connection_pool = aioredis.BlockingConnectionPool.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            max_connections=max(1, int(settings.REDIS_MAX_CONNECTIONS)),
            timeout=float(settings.REDIS_POOL_TIMEOUT_SECONDS),
            socket_timeout=float(settings.REDIS_SOCKET_TIMEOUT_SECONDS),
            socket_connect_timeout=min(2.0, float(settings.REDIS_SOCKET_TIMEOUT_SECONDS)),
        )
        _pool = aioredis.Redis.from_pool(connection_pool)
    return _pool


def _conv_key(conversation_id: str) -> str:
    return f"conv:{conversation_id}:messages"


def _usage_key(user_id: str, action: str) -> str:
    return f"usage:{user_id}:{action}"


CONVERSATION_TTL = 48 * 60 * 60


FALLBACK_MAX_CONVERSATIONS = 500

_memory_fallback: OrderedDict[str, tuple[float, list[dict]]] = OrderedDict()


def _fallback_put(conversation_id: str, messages: list[dict]) -> None:
    _memory_fallback[conversation_id] = (time.monotonic(), messages)
    _memory_fallback.move_to_end(conversation_id)
    while len(_memory_fallback) > FALLBACK_MAX_CONVERSATIONS:
        _memory_fallback.popitem(last=False)


def _fallback_get(conversation_id: str) -> list[dict]:
    entry = _memory_fallback.get(conversation_id)
    if entry is None:
        return []
    stored_at, messages = entry
    if time.monotonic() - stored_at > CONVERSATION_TTL:
        del _memory_fallback[conversation_id]
        return []
    _memory_fallback.move_to_end(conversation_id)
    return messages


_redis_healthy = True


def _note_redis_failure(operation: str, exc: Exception) -> None:
    global _redis_healthy
    if _redis_healthy:
        _redis_healthy = False
        logger.warning(
            "Redis is unreachable (%s: %s). Conversation buffers are falling back "
            "to this process's memory: context survives on this instance and is "
            "not visible to any other.",
            operation, exc,
        )


def _note_redis_ok() -> None:
    global _redis_healthy
    if not _redis_healthy:
        _redis_healthy = True
        logger.info("Redis is reachable again; conversation buffers are shared once more.")


class ShortTermMemory:
    def __init__(self):
        try:
            self.redis = _get_redis()
        except Exception as exc:  # noqa: BLE001
            _note_redis_failure("connect", exc)
            self.redis = None

    async def get_messages(self, conversation_id: str) -> list[dict]:
        try:
            if self.redis:
                raw = await self.redis.get(_conv_key(conversation_id))
                _note_redis_ok()
                if raw is not None:
                    return json.loads(raw)
                return []
        except Exception as exc:  # noqa: BLE001
            _note_redis_failure("get_messages", exc)
        return _fallback_get(conversation_id)

    async def save_messages(self, conversation_id: str, messages: list[dict]) -> None:
        """Also writes the in-process fallback on every save, so it is already warm when Redis fails."""
        _fallback_put(conversation_id, messages)
        try:
            if self.redis:
                key = _conv_key(conversation_id)
                await self.redis.set(key, json.dumps(messages), ex=CONVERSATION_TTL)
                _note_redis_ok()
        except Exception as exc:  # noqa: BLE001
            _note_redis_failure("save_messages", exc)

    async def append_message(self, conversation_id: str, message: dict) -> None:
        messages = await self.get_messages(conversation_id)
        messages.append(message)
        await self.save_messages(conversation_id, messages)

    async def replace_prefix(
        self, conversation_id: str, prefix: list[dict], replacement: list[dict],
    ) -> bool:
        """Atomic swap via WATCH/MULTI: a message appended during after-response compression must survive."""
        try:
            if self.redis:
                key = _conv_key(conversation_id)
                async with self.redis.pipeline(transaction=True) as pipe:
                    for _ in range(5):
                        try:
                            await pipe.watch(key)
                            raw = await pipe.get(key)
                            current = json.loads(raw) if raw is not None else []
                            if current[: len(prefix)] != prefix:
                                await pipe.unwatch()
                                return False
                            merged = replacement + current[len(prefix):]
                            pipe.multi()
                            pipe.set(key, json.dumps(merged), ex=CONVERSATION_TTL)
                            await pipe.execute()
                        except aioredis.WatchError:
                            continue
                        _fallback_put(conversation_id, merged)
                        _note_redis_ok()
                        return True
                return False
        except Exception as exc:  # noqa: BLE001
            _note_redis_failure("replace_prefix", exc)
        current = _fallback_get(conversation_id)
        if current[: len(prefix)] != prefix:
            return False
        _fallback_put(conversation_id, replacement + current[len(prefix):])
        return True

    async def clear(self, conversation_id: str) -> None:
        _memory_fallback.pop(conversation_id, None)
        try:
            if self.redis:
                await self.redis.delete(_conv_key(conversation_id))
        except Exception:
            pass

    async def clear_many(self, conversation_ids: list[str]) -> int:
        if not conversation_ids:
            return 0
        for conversation_id in conversation_ids:
            _memory_fallback.pop(conversation_id, None)
        try:
            if self.redis:
                keys = [_conv_key(i) for i in conversation_ids]
                return int(await self.redis.delete(*keys))
        except Exception:
            pass
        return 0

    async def increment_usage(self, user_id: str, action: str) -> int:
        try:
            if self.redis:
                key = _usage_key(user_id, action)
                pipe = self.redis.pipeline()
                pipe.incr(key)
                pipe.expire(key, 86400)
                results = await pipe.execute()
                return results[0]
        except Exception:
            pass
        return 1

    async def get_usage(self, user_id: str, action: str) -> int:
        try:
            if self.redis:
                val = await self.redis.get(_usage_key(user_id, action))
                return int(val) if val else 0
        except Exception:
            pass
        return 0
