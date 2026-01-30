import asyncio
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from dataclasses import dataclass
from functools import partial

import openai

from app.config import get_settings
from app.llm.client import describe_call, get_llm_client, request_options

logger = logging.getLogger(__name__)


@dataclass
class ChatResult:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

_executor = ThreadPoolExecutor(
    max_workers=get_settings().LLM_MAX_CONCURRENCY,
    thread_name_prefix="llm",
)


def _should_disable_thinking(model: str) -> bool:
    thinking_models = ["qwen3", "qwq", "deepseek-r1"]
    return any(tm in model.lower() for tm in thinking_models)


def _rejects_max_tokens(exc: "openai.BadRequestError") -> bool:
    if getattr(exc, "param", None) == "max_tokens":
        return True
    text = str(getattr(exc, "message", "") or exc).lower()
    return "max_tokens" in text and (
        "max_completion_tokens" in text or "unsupported" in text or "not supported" in text
    )


def _call_openai_compatible(
    client, messages: list[dict], model: str, temperature: float, max_tokens: int,
    timeout: float | None = None,
):
    processed_messages = _prepare_messages(messages, model)
    started = time.perf_counter()
    options = dict(request_options())
    if timeout is not None and timeout > 0:
        options["timeout"] = timeout
    try:
        response = client.chat.completions.create(
            model=model,
            messages=processed_messages,
            temperature=temperature,
            max_tokens=max_tokens,
            **options,
        )
    except openai.BadRequestError as exc:
        # Retry only a rejected max_tokens (as max_completion_tokens); a blind retry would bill a second request.
        if not _rejects_max_tokens(exc):
            raise
        response = client.chat.completions.create(
            model=model,
            messages=processed_messages,
            temperature=temperature,
            max_completion_tokens=max_tokens,
            **options,
        )
    describe_call(response, model, started, "completion")
    return response


def _extract_usage(response) -> tuple[int, int, int]:
    usage = getattr(response, "usage", None)
    if usage:
        return (
            getattr(usage, "prompt_tokens", 0) or 0,
            getattr(usage, "completion_tokens", 0) or 0,
            getattr(usage, "total_tokens", 0) or 0,
        )
    return (0, 0, 0)


def chat_completion_with_usage(
    messages: list[dict],
    model: str | None = None,
    temperature: float = 0.3,
    max_tokens: int = 4096,
    timeout: float | None = None,
) -> ChatResult:
    client, default_model = get_llm_client()
    model = model or default_model
    provider = get_settings().LLM_PROVIDER.lower()

    if provider == "anthropic":
        return _anthropic_chat(client, messages, model, temperature, max_tokens)

    response = _call_openai_compatible(
        client, messages, model, temperature, max_tokens, timeout=timeout
    )

    raw = response.choices[0].message.content or ""
    finish_reason = response.choices[0].finish_reason

    if finish_reason == "length":
        logger.warning("LLM response truncated at max_tokens=%s (%d chars) — the answer is incomplete.", max_tokens, len(raw))
    elif finish_reason and finish_reason != "stop":
        logger.warning("LLM finish_reason=%s", finish_reason)

    p_tok, c_tok, t_tok = _extract_usage(response)
    text = _strip_thinking_tags(raw)
    return ChatResult(text=text, prompt_tokens=p_tok, completion_tokens=c_tok, total_tokens=t_tok)


async def async_chat_completion(
    messages: list[dict],
    model: str | None = None,
    temperature: float = 0.3,
    max_tokens: int = 4096,
    timeout: float | None = None,
) -> str:
    result = await async_chat_completion_with_usage(
        messages, model, temperature, max_tokens, timeout=timeout
    )
    return result.text


async def async_chat_completion_with_usage(
    messages: list[dict],
    model: str | None = None,
    temperature: float = 0.3,
    max_tokens: int = 4096,
    timeout: float | None = None,
) -> ChatResult:
    loop = asyncio.get_event_loop()
    fn = partial(
        chat_completion_with_usage,
        messages=messages,
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        timeout=timeout,
    )
    context = copy_context()
    return await loop.run_in_executor(_executor, lambda: context.run(fn))


def _prepare_messages(messages: list[dict], model: str) -> list[dict]:
    if not _should_disable_thinking(model):
        return messages

    result = []
    for i, msg in enumerate(messages):
        if i == len(messages) - 1 and msg["role"] == "user":
            result.append({
                "role": "user",
                "content": "/no_think\n" + msg["content"],
            })
        else:
            result.append(msg)
    return result


def strip_thought_tags(text: str) -> tuple[str, str | None]:
    if not text:
        return "", None

    pattern = r"<(?:thought|think)>(.*?)</(?:thought|think)>"
    match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
    thought_content = match.group(1).strip() if match else None

    clean_text = re.sub(pattern, "", text, flags=re.DOTALL | re.IGNORECASE).strip()

    lowered = clean_text.lower()
    if "<thought>" in lowered or "<think>" in lowered or "</thought>" in lowered or "</think>" in lowered:
        clean_text = re.sub(r"</?(?:thought|think)>", "", clean_text, flags=re.IGNORECASE).strip()

    return clean_text, thought_content


def _strip_thinking_tags(text: str) -> str:
    return strip_thought_tags(text)[0]


def _anthropic_chat(
    client, messages: list[dict], model: str, temperature: float, max_tokens: int
) -> ChatResult:
    system_text = ""
    user_messages = []

    for msg in messages:
        if msg["role"] == "system":
            system_text += msg["content"] + "\n"
        else:
            user_messages.append(msg)

    kwargs = {
        "model": model,
        "messages": user_messages or [{"role": "user", "content": "Hello"}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if system_text:
        kwargs["system"] = system_text.strip()

    response = client.messages.create(**kwargs)
    text = response.content[0].text
    usage = getattr(response, "usage", None)
    p_tok = getattr(usage, "input_tokens", 0) or 0 if usage else 0
    c_tok = getattr(usage, "output_tokens", 0) or 0 if usage else 0
    return ChatResult(text=text, prompt_tokens=p_tok, completion_tokens=c_tok, total_tokens=p_tok + c_tok)
