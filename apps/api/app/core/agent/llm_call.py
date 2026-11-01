from __future__ import annotations

import asyncio
import logging
import re
import time
from typing import Any

from app.config import get_settings
from app.core.agent.hedge import _plain_hedged, _stream_hedged
from app.core.agent.phases import current_recorder
from app.core.resilience import CircuitBreakerError, get_breaker
from app.llm.client import describe_call, get_async_llm_client, request_options
from app.llm.completion import _prepare_messages

logger = logging.getLogger(__name__)


# The largest valid reply is under 1,700 tokens, so this stops a runaway repeat without cutting a real answer.
COMPLETION_TOKEN_CAP = 2048

LLM_RETRY_ATTEMPTS = 2
LLM_RETRY_BACKOFF_SECONDS = 1.0


async def _call_llm_with_tools(
    messages: list[dict],
    tools: list[dict],
    timeout_seconds: float,
    temperature: float | None = None,
    model: str = "",
    tool_choice: str | dict = "auto",
    reasoning_effort: str | None = None,
) -> dict:
    """The timeout sits inside the breaker so a stalled provider trips it; failures return an error response."""
    client, deployment_model = get_async_llm_client()
    model = (model or "").strip() or deployment_model
    processed = _prepare_messages(messages, model)
    breaker = get_breaker("llm")
    sampling = (
        get_settings().AGENT_TOOL_CHOICE_TEMPERATURE
        if temperature is None else temperature
    )

    recorder = current_recorder()
    stream_drafts = bool(
        get_settings().AGENT_STREAM_DRAFTS
        and recorder is not None
        and recorder.streams_drafts
    )

    def _request() -> dict:
        return dict(
            model=model,
            messages=processed,
            tools=tools,
            tool_choice=tool_choice,
            temperature=sampling,
            max_tokens=COMPLETION_TOKEN_CAP,
            **request_options(reasoning_effort),
        )

    async def _plain_call() -> dict:
        started = time.perf_counter()
        response = await client.chat.completions.create(**_request())
        describe_call(response, model, started, "agent loop")
        choice = response.choices[0]
        usage = getattr(response, "usage", None)

        return {
            "content": choice.message.content,
            "tool_calls": [
                {
                    "id": tc.id,
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in (choice.message.tool_calls or [])
            ],
            "finish_reason": choice.finish_reason,
            "prompt_tokens": getattr(usage, "prompt_tokens", 0) or 0,
            "completion_tokens": getattr(usage, "completion_tokens", 0) or 0,
            "tokens_used": getattr(usage, "total_tokens", 0) or 0,
        }

    async def _invoke() -> dict:
        # wait_for wraps the semaphore so the timeout also covers the wait for a slot.
        async def _attempt() -> dict:
            async with _in_flight():
                if stream_drafts:
                    return await _stream_hedged(
                        client, _request(), model=model, recorder=recorder
                    )
                return await _plain_call()

        return await asyncio.wait_for(_attempt(), timeout=timeout_seconds)

    # Not retried: an open breaker (retrying is what it prevents) or a timeout (the budget is spent).
    last_error: Exception | None = None
    for attempt in range(1, LLM_RETRY_ATTEMPTS + 1):
        try:
            return await breaker.call(_invoke)
        except CircuitBreakerError:
            logger.error("LLM circuit breaker is open — skipping call.")
            return _llm_error_response()
        except (asyncio.TimeoutError, TimeoutError):
            logger.error("LLM call exceeded the %.1fs budget.", timeout_seconds)
            return _llm_error_response()
        except Exception as exc:
            configuration = _configuration_failure(exc)
            if configuration:
                logger.error(
                    "PLATFORM ALERT: the LLM provider refused the call for model %r "
                    "(%s): %s. A configuration failure, not a transient one — every "
                    "answer is escalating until it is fixed.",
                    model, configuration, exc,
                    extra={"alert": "llm_provider_refused", "failure": configuration, "model": model},
                )
                return _llm_error_response(failure=configuration, model=model)
            last_error = exc
            if attempt >= LLM_RETRY_ATTEMPTS:
                break
            backoff = LLM_RETRY_BACKOFF_SECONDS * attempt
            logger.warning(
                "LLM tool call failed (attempt %d/%d): %s: %s — retrying in %.1fs.",
                attempt, LLM_RETRY_ATTEMPTS, type(exc).__name__, exc, backoff,
            )
            await asyncio.sleep(backoff)

    logger.error(
        "LLM tool call failed after %d attempts: %s: %s",
        LLM_RETRY_ATTEMPTS, type(last_error).__name__, last_error,
    )
    return _llm_error_response()


ANSWERS = "answers"
CHECKS = "checks"

_semaphores: dict[tuple[int, str], asyncio.Semaphore] = {}


def _in_flight(pool: str = ANSWERS) -> asyncio.Semaphore:
    """Per-loop slots; answers and short checks use separate pools so a check never queues behind long answers."""
    key = (id(asyncio.get_running_loop()), pool)
    semaphore = _semaphores.get(key)
    if semaphore is None:
        settings = get_settings()
        size = settings.LLM_CHECK_CONCURRENCY if pool == CHECKS else settings.LLM_MAX_CONCURRENCY
        semaphore = asyncio.Semaphore(max(1, int(size)))
        _semaphores[key] = semaphore
    return semaphore


async def complete_hedged(
    messages: list[dict], *, temperature: float, max_tokens: int, purpose: str,
) -> str:
    import openai

    from app.llm.completion import _rejects_max_tokens, _strip_thinking_tags

    client, model = get_async_llm_client()
    request = dict(
        model=model,
        messages=_prepare_messages(messages, model),
        temperature=temperature,
        max_tokens=max_tokens,
        **request_options(),
    )

    async def _one(request: dict, label: str) -> Any:
        started = time.perf_counter()
        async with _in_flight(CHECKS):
            try:
                response = await client.chat.completions.create(**request)
            except openai.BadRequestError as exc:
                # Some providers reject max_tokens and want max_completion_tokens; retry once under the other name.
                if not _rejects_max_tokens(exc):
                    raise
                request_renamed = {key: value for key, value in request.items() if key != "max_tokens"}
                response = await client.chat.completions.create(max_completion_tokens=max_tokens, **request_renamed)
        describe_call(response, model, started, f"{purpose}, {label}")
        return response

    response = await _plain_hedged(_one, request, purpose=purpose)
    choice = response.choices[0]
    raw = choice.message.content or ""
    if choice.finish_reason == "length":
        logger.warning(
            "LLM response truncated at max_tokens=%s (%d chars) — the answer is incomplete.",
            max_tokens, len(raw),
        )
    return _strip_thinking_tags(raw)


# Reasoning tokens count against max_tokens and are stripped from the reply, so room is added on top.
REASONING_ROOM = {"none": 0, "low": 512, "medium": 2048, "high": 4096}
UNSET_REASONING_ROOM = 2048  # no effort sent: the provider's own default applies


def with_reasoning_room(max_tokens: int) -> int:
    effort = (get_settings().LLM_REASONING_EFFORT or "").strip().lower()
    return max_tokens + REASONING_ROOM.get(effort, UNSET_REASONING_ROOM)


async def short_completion(messages: list[dict], *, max_tokens: int, purpose: str) -> str:
    """Hedged on OpenAI-compatible providers, plain on Anthropic; reasoning room is added on top of max_tokens."""
    max_tokens = with_reasoning_room(max_tokens)
    if get_settings().LLM_PROVIDER.lower() == "anthropic":
        from app.llm.completion import async_chat_completion

        return await async_chat_completion(messages=messages, temperature=0.0, max_tokens=max_tokens)
    return await complete_hedged(messages, temperature=0.0, max_tokens=max_tokens, purpose=purpose)


# Read from the HTTP status, not the message: OpenRouter words a withdrawn model several ways.
# 401, 402 and 403 concern the key or account, never the model.
FAILURE_MODEL = "model"
FAILURE_CREDENTIALS = "credentials"
FAILURE_CONTEXT = "context"

_CONFIGURATION_STATUSES = {
    404: FAILURE_MODEL,
    401: FAILURE_CREDENTIALS,
    402: FAILURE_CREDENTIALS,
    403: FAILURE_CREDENTIALS,
}

_MODEL_REJECTED = re.compile(r"not a valid model|model not found|no endpoints|unknown model|invalid model", re.I)
_CONTEXT_OVERFLOW = re.compile(r"context length|maximum context|too many tokens|token limit|context window|prompt is too long", re.I)


def _configuration_failure(exc: Exception) -> str:
    status = getattr(exc, "status_code", None) or getattr(
        getattr(exc, "response", None), "status_code", None
    )
    if status == 400:
        message = str(exc)
        if _CONTEXT_OVERFLOW.search(message):
            return FAILURE_CONTEXT
        if _MODEL_REJECTED.search(message):
            return FAILURE_MODEL
        return ""
    return _CONFIGURATION_STATUSES.get(status, "")


def _llm_error_response(*, failure: str = "", model: str = "") -> dict:
    return {
        "content": None,
        "tool_calls": [],
        "finish_reason": "error",
        "failure": failure,
        "model": model,
        "tokens_used": 0,
        "prompt_tokens": 0,
        "completion_tokens": 0,
    }
