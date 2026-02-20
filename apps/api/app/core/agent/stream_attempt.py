from __future__ import annotations

import asyncio
import json
import logging
import time
from types import SimpleNamespace
from typing import Any

from app.core.agent.draft_stream import StreamAccumulator
from app.llm.client import describe_call

logger = logging.getLogger(__name__)


class _StreamAttempt:
    def __init__(self, loop: asyncio.AbstractEventLoop, client: Any, request: dict, *,
                 model: str, recorder: Any, label: str) -> None:
        self.label = label
        self.first_token = asyncio.Event()
        self.active = True
        self.cancelled = False
        self.accumulator = StreamAccumulator(on_draft=self._draft)
        self._recorder = recorder
        self._stream: Any = None
        self.future = loop.create_task(self._run(client, request, model))

    def _draft(self, text: str) -> None:
        if self.active and self._recorder is not None:
            self._recorder.draft_threadsafe(text)

    async def cancel(self) -> None:
        self.cancelled = True
        self.active = False
        stream = self._stream
        if stream is not None:
            close = getattr(stream, "close", None)
            if close is not None:
                try:
                    result = close()
                    if asyncio.iscoroutine(result):
                        await result
                except Exception:  # noqa: BLE001 — closing a losing stream must not raise
                    logger.debug("Closing the losing stream (%s) raised; ignored.", self.label)

    async def _run(self, client: Any, request: dict, model: str) -> dict:
        started = time.perf_counter()
        try:
            raw = getattr(client.chat.completions, "with_streaming_response", None)
            if raw is None:
                self._stream = await client.chat.completions.create(
                    stream=True, stream_options={"include_usage": True}, **request,
                )
                await self._consume(self._stream)
            else:
                async with raw.create(
                    stream=True, stream_options={"include_usage": True}, **request,
                ) as response:
                    self._stream = response
                    await self._consume(_sse_chunks(response))
        except Exception:
            # cancel() closes the socket mid-read and httpx raises ReadError; swallow it only for a cancelled attempt.
            if not self.cancelled:
                raise
        if self.cancelled:
            logger.info("LLM stream (%s) closed after %.1fs — the other attempt won.", self.label, time.perf_counter() - started)
            return {}
        self.accumulator.finish()
        acc = self.accumulator
        response = SimpleNamespace(
            usage=acc.usage, provider=acc.provider,
            choices=[SimpleNamespace(finish_reason=acc.finish_reason)],
        )
        describe_call(response, model, started, f"agent loop, streamed, {self.label}")
        usage = acc.usage
        return {
            "content": acc.text(),
            "tool_calls": acc.tool_calls(),
            "finish_reason": acc.finish_reason,
            "prompt_tokens": getattr(usage, "prompt_tokens", 0) or 0,
            "completion_tokens": getattr(usage, "completion_tokens", 0) or 0,
            "tokens_used": getattr(usage, "total_tokens", 0) or 0,
        }

    async def _consume(self, chunks: Any) -> None:
        signalled = False
        async for chunk in chunks:
            if self.cancelled:
                break
            self.accumulator.feed(chunk)
            if not signalled and _has_output(chunk):
                signalled = True
                self.first_token.set()


def _namespace(value: Any) -> Any:
    if isinstance(value, dict):
        return SimpleNamespace(**{key: _namespace(item) for key, item in value.items()})
    if isinstance(value, list):
        return [_namespace(item) for item in value]
    return value


async def _sse_chunks(response: Any):
    from openai import APIError

    def dispatch(data: str):
        payload = json.loads(data)
        if isinstance(payload, dict) and payload.get("error"):
            error = payload["error"]
            message = error.get("message") if isinstance(error, dict) else None
            if not message or not isinstance(message, str):
                message = "An error occurred during streaming"
            raise APIError(message=message, request=response.http_request, body=error)
        return _namespace(payload)

    data_lines: list[str] = []
    async for line in response.iter_lines():
        if line:
            if line.startswith("data:"):
                value = line[5:]
                data_lines.append(value[1:] if value.startswith(" ") else value)
            continue
        if not data_lines:
            continue
        data, data_lines = "\n".join(data_lines), []
        if data.startswith("[DONE]"):
            return
        yield dispatch(data)
    if data_lines:
        data = "\n".join(data_lines)
        if not data.startswith("[DONE]"):
            yield dispatch(data)


def _has_output(chunk: Any) -> bool:
    """Skips the opening role packet, which has no content and would defeat the hedge timer; a finish counts."""
    for choice in getattr(chunk, "choices", None) or []:
        if getattr(choice, "finish_reason", None):
            return True
        delta = getattr(choice, "delta", None)
        if delta is not None and (getattr(delta, "content", None) or getattr(delta, "tool_calls", None)):
            return True
    return False
