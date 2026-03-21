"""Postgres holds every reply; Redis only sends wake-up hints, so a lost hint never loses a message."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from typing import Any

from app.config import get_settings
from app.core.memory.short_term import _get_redis

logger = logging.getLogger(__name__)


HINT_CHANNEL = "inbox:replies"

PRESENCE_PREFIX = "inbox:live:"
PRESENCE_TTL_SECONDS = 45
PRESENCE_REFRESH_SECONDS = 15

MAX_CHANNEL_SECONDS = 300

HEARTBEAT_SECONDS = 15

SAFETY_POLL_SECONDS = 10

DEGRADED_POLL_SECONDS = 2

MAX_OPEN_CHANNELS = int(get_settings().LIVE_MAX_CHANNELS_PER_WORKER)

MAX_CHANNELS_PER_CONVERSATION = 3

MAX_CHANNELS_PER_AGENT = int(get_settings().LIVE_MAX_CHANNELS_PER_AGENT)


_HUB_READ_TIMEOUT = 5.0
_HUB_MAX_BACKOFF = 30.0


class ChannelFull(RuntimeError):
    """This worker already holds as many channels as it will."""


_listeners: dict[str, set[asyncio.Event]] = {}

_by_agent: dict[str, int] = {}
_open_channels = 0
_subscriber: asyncio.Task | None = None
_bus_healthy = False


def stats() -> dict[str, Any]:
    return {
        "open_channels": _open_channels,
        "conversations_listening": len(_listeners),
        "agents_listening": len(_by_agent),
        "busiest_agent_channels": max(_by_agent.values(), default=0),
        "bus_healthy": _bus_healthy,
        "subscriber_running": _subscriber is not None and not _subscriber.done(),
    }


def at_capacity(conversation_id: str, agent_id: str) -> bool:
    return (
        _open_channels >= MAX_OPEN_CHANNELS
        or len(_listeners.get(conversation_id, ())) >= MAX_CHANNELS_PER_CONVERSATION
        or _by_agent.get(agent_id, 0) >= MAX_CHANNELS_PER_AGENT
    )


def wake_local(conversation_id: str) -> int:
    events = _listeners.get(conversation_id)
    if not events:
        return 0
    for event in events:
        event.set()
    return len(events)


def _fan_out(conversation_id: str) -> None:
    woken = wake_local(conversation_id)
    if woken:
        logger.debug("Reply hint for conversation %s woke %d channel(s).", conversation_id, woken)


async def _subscribe_forever() -> None:
    global _bus_healthy
    backoff = 1.0
    while True:
        pubsub = None
        try:
            pubsub = _get_redis().pubsub()
            await pubsub.subscribe(HINT_CHANNEL)
            _bus_healthy = True
            backoff = 1.0
            logger.info("Reply hint subscriber connected to %s.", HINT_CHANNEL)
            while True:
                message = await pubsub.get_message(
                    ignore_subscribe_messages=True, timeout=_HUB_READ_TIMEOUT
                )
                if message and message.get("type") == "message":
                    data = message.get("data")
                    _fan_out(data.decode() if isinstance(data, bytes) else str(data))
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - any bus failure is the same failure
            _bus_healthy = False
            logger.warning(
                "Reply hint subscriber lost the bus (%s); channels fall back to polling "
                "every %ss. Retrying in %.0fs.", exc, DEGRADED_POLL_SECONDS, backoff,
            )
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, _HUB_MAX_BACKOFF)
        finally:
            if pubsub is not None:
                with contextlib.suppress(Exception):
                    await pubsub.aclose()


def _ensure_subscriber() -> None:
    global _subscriber
    if _subscriber is None or _subscriber.done():
        _subscriber = asyncio.create_task(_subscribe_forever())


async def shutdown() -> None:
    global _subscriber, _bus_healthy
    task, _subscriber = _subscriber, None
    _bus_healthy = False
    if task is not None and not task.done():
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task


async def publish(conversation_id: str) -> bool:
    """Publishes only the conversation id, never the message: Redis has no tenant boundary or retention."""
    wake_local(conversation_id)
    try:
        await _get_redis().publish(HINT_CHANNEL, conversation_id)
        return True
    except Exception as exc:  # noqa: BLE001
        logger.info(
            "Could not publish a reply hint for conversation %s (%s). The reply is "
            "stored; open channels will pick it up on their next poll.",
            conversation_id, exc,
        )
        return False


def _presence_key(conversation_id: str) -> str:
    return f"{PRESENCE_PREFIX}{conversation_id}"


async def is_listening(conversation_id: str) -> bool:
    """Unknown counts as absent: with Redis down the thread reads waiting-for-customer, never falsely live."""
    if _listeners.get(conversation_id):
        return True
    try:
        return bool(await _get_redis().exists(_presence_key(conversation_id)))
    except Exception:  # noqa: BLE001
        return False


async def _mark_present(conversation_id: str) -> None:
    with contextlib.suppress(Exception):
        await _get_redis().set(_presence_key(conversation_id), "1", ex=PRESENCE_TTL_SECONDS)


async def _clear_present(conversation_id: str) -> None:
    if _listeners.get(conversation_id):
        return
    with contextlib.suppress(Exception):
        await _get_redis().delete(_presence_key(conversation_id))


class Channel:
    def __init__(self, conversation_id: str) -> None:
        self.conversation_id = conversation_id
        self._event = asyncio.Event()
        self._refresher: asyncio.Task | None = None

    async def wait(self, timeout: float) -> bool:
        """Clears the event after waiting, never before: clearing first drops a hint that arrived mid-read."""
        try:
            await asyncio.wait_for(self._event.wait(), timeout=timeout)
            return True
        except (TimeoutError, asyncio.TimeoutError):
            return False
        finally:
            self._event.clear()

    async def _refresh_presence(self) -> None:
        while True:
            await _mark_present(self.conversation_id)
            await asyncio.sleep(PRESENCE_REFRESH_SECONDS)


@contextlib.asynccontextmanager
async def open_channel(conversation_id: str, agent_id: str) -> AsyncIterator[Channel]:
    global _open_channels

    if at_capacity(conversation_id, agent_id):
        raise ChannelFull(
            f"This worker is holding {_open_channels} channels "
            f"({len(_listeners.get(conversation_id, ()))} for this conversation, "
            f"{_by_agent.get(agent_id, 0)} for this agent)."
        )

    channel = Channel(conversation_id)
    _listeners.setdefault(conversation_id, set()).add(channel._event)
    _by_agent[agent_id] = _by_agent.get(agent_id, 0) + 1
    _open_channels += 1
    _ensure_subscriber()
    await _mark_present(conversation_id)
    channel._refresher = asyncio.create_task(channel._refresh_presence())

    try:
        yield channel
    finally:
        _open_channels -= 1
        remaining = _by_agent.get(agent_id, 1) - 1
        if remaining > 0:
            _by_agent[agent_id] = remaining
        else:
            _by_agent.pop(agent_id, None)
        events = _listeners.get(conversation_id)
        if events is not None:
            events.discard(channel._event)
            if not events:
                _listeners.pop(conversation_id, None)
        if channel._refresher is not None:
            channel._refresher.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await channel._refresher
        await _clear_present(conversation_id)
