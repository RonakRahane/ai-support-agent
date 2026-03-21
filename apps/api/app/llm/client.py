"""
Unified LLM client factory — sync + async support.

Switch between providers by setting LLM_PROVIDER in .env:
  - openai       → OpenAI API
  - openrouter   → OpenRouter (any model)
  - gemini       → Google Gemini (free tier available)
  - anthropic    → Anthropic Claude
  - ollama       → Local Ollama (zero cost, no rate limits)
"""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from functools import partial

from openai import OpenAI

from app.config import get_settings


# Provider configurations: base_url + which env var holds the API key
PROVIDERS = {
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "key_field": "OPENAI_API_KEY",
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "key_field": "OPENROUTER_API_KEY",
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "key_field": "GEMINI_API_KEY",
    },
    "ollama": {
        "base_url": "http://localhost:11434/v1",
        "key_field": None,  # Ollama doesn't need a key
    },
    "anthropic": {
        "base_url": None,  # Uses native Anthropic SDK
        "key_field": "ANTHROPIC_API_KEY",
    },
}

# Cached client instance
_client = None
_client_provider = None
_client_model = None

# Thread pool for running sync LLM calls without blocking the event loop
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="llm")


def get_llm_client():
    """
    Get the LLM client for the configured provider.

    Returns (client, model_name) tuple.
    All providers except Anthropic return an OpenAI-compatible client.
    """
    global _client, _client_provider, _client_model
    settings = get_settings()
    provider = settings.LLM_PROVIDER.lower()
    model = settings.LLM_MODEL

    # Return cached client if same provider AND same model
    if _client is not None and _client_provider == provider and _client_model == model:
        return _client, model

    if provider not in PROVIDERS:
        raise ValueError(
            f"Unknown LLM_PROVIDER: '{provider}'. "
            f"Valid options: {', '.join(PROVIDERS.keys())}"
        )

    config = PROVIDERS[provider]

    # Anthropic uses its own SDK
    if provider == "anthropic":
        _client = _create_anthropic_client(settings)
        _client_provider = provider
        _client_model = model
        print(f"🤖 LLM: anthropic / {model}")
        return _client, model

    # All others use OpenAI SDK with different base_url
    api_key = "ollama"  # Default dummy key for Ollama
    if config["key_field"]:
        api_key = getattr(settings, config["key_field"], "")
        if not api_key:
            raise ValueError(
                f"LLM_PROVIDER is '{provider}' but {config['key_field']} is not set in .env"
            )

    _client = OpenAI(
        base_url=config["base_url"],
        api_key=api_key,
    )
    _client_provider = provider
    _client_model = model

    print(f"🤖 LLM: {provider} / {model}")
    return _client, model


def _create_anthropic_client(settings):
    """Create Anthropic client using their native SDK."""
    try:
        import anthropic
    except ImportError:
        raise ImportError(
            "LLM_PROVIDER is 'anthropic' but the anthropic package is not installed.\n"
            "Run: pip install anthropic"
        )

    api_key = settings.ANTHROPIC_API_KEY
    if not api_key:
        raise ValueError("LLM_PROVIDER is 'anthropic' but ANTHROPIC_API_KEY is not set in .env")

    return anthropic.Anthropic(api_key=api_key)


def _should_disable_thinking(model: str) -> bool:
    """Check if the model uses internal thinking that should be suppressed for speed."""
    thinking_models = ["qwen3", "qwq", "deepseek-r1"]
    return any(tm in model.lower() for tm in thinking_models)


def chat_completion(
    messages: list[dict],
    model: str | None = None,
    temperature: float = 0.3,
    max_tokens: int = 600,
) -> str:
    """
    Universal chat completion — works with any configured provider.
    This is the SYNCHRONOUS version. Prefer async_chat_completion() in async code.

    Args:
        messages: List of {"role": ..., "content": ...} dicts
        model: Override the model (uses LLM_MODEL from .env if None)
        temperature: Sampling temperature
        max_tokens: Max tokens to generate

    Returns:
        The assistant's response text
    """
    client, default_model = get_llm_client()
    model = model or default_model
    settings = get_settings()
    provider = settings.LLM_PROVIDER.lower()

    if provider == "anthropic":
        return _anthropic_chat(client, messages, model, temperature, max_tokens)

    # For thinking models (qwen3, deepseek-r1), add /no_think instruction
    # to prevent wasting 1-3 minutes on internal CoT reasoning
    processed_messages = _prepare_messages(messages, model)

    # OpenAI-compatible providers (openai, openrouter, gemini, ollama)
    try:
        response = client.chat.completions.create(
            model=model,
            messages=processed_messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
    except Exception:
        # Some providers need max_completion_tokens instead of max_tokens
        response = client.chat.completions.create(
            model=model,
            messages=processed_messages,
            temperature=temperature,
        )

    raw = response.choices[0].message.content or ""
    finish_reason = response.choices[0].finish_reason

    # Log truncation warnings
    if finish_reason == "length":
        print(f"⚠️  LLM response was TRUNCATED (hit max_tokens={max_tokens}). Raw length: {len(raw)} chars")
    elif finish_reason and finish_reason != "stop":
        print(f"⚠️  LLM finish_reason: {finish_reason}")

    # Strip any residual <think>...</think> tags from thinking models
    return _strip_thinking_tags(raw)


async def async_chat_completion(
    messages: list[dict],
    model: str | None = None,
    temperature: float = 0.3,
    max_tokens: int = 600,
) -> str:
    """
    Async version of chat_completion — runs LLM in thread pool so it
    doesn't block the FastAPI event loop. Use this in async endpoints.
    """
    loop = asyncio.get_event_loop()
    fn = partial(
        chat_completion,
        messages=messages,
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return await loop.run_in_executor(_executor, fn)


async def stream_chat_completion(
    messages: list[dict],
    model: str | None = None,
    temperature: float = 0.3,
    max_tokens: int = 4096,
):
    """
    Async generator that yields LLM tokens in real-time.
    Uses OpenAI streaming API via a background thread + asyncio queue.
    """
    import queue as sync_queue

    client, default_model = get_llm_client()
    model = model or default_model
    settings = get_settings()
    provider = settings.LLM_PROVIDER.lower()

    processed_messages = _prepare_messages(messages, model)
    token_queue = sync_queue.Queue()

    def _run_stream():
        """Run the streaming call in a thread (sync context)."""
        try:
            stream = client.chat.completions.create(
                model=model,
                messages=processed_messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
            )
            for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    token_queue.put(chunk.choices[0].delta.content)
            token_queue.put(None)  # Signal end
        except Exception as e:
            token_queue.put(None)
            print(f"⚠️  Stream error: {e}")

    # Start streaming in background thread
    loop = asyncio.get_event_loop()
    loop.run_in_executor(_executor, _run_stream)

    # Yield tokens as they arrive
    in_think_block = False
    while True:
        try:
            token = await asyncio.wait_for(
                loop.run_in_executor(None, token_queue.get, True, 0.1),
                timeout=120,
            )
        except (asyncio.TimeoutError, Exception):
            continue

        if token is None:
            break

        # Filter out <think>...</think> blocks from thinking models
        if "<think>" in token:
            in_think_block = True
            continue
        if "</think>" in token:
            in_think_block = False
            continue
        if in_think_block:
            continue

        yield token


def _prepare_messages(messages: list[dict], model: str) -> list[dict]:
    """
    Prepare messages for the LLM call. For thinking models like qwen3,
    prepend /no_think to the last user message to suppress CoT reasoning.
    """
    if not _should_disable_thinking(model):
        return messages

    # Clone and modify the last user message to suppress thinking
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


def _strip_thinking_tags(text: str) -> str:
    """Remove <think>...</think> blocks from model output."""
    import re
    # Remove thinking blocks (can be multi-line)
    cleaned = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL)
    return cleaned.strip()


def _anthropic_chat(
    client, messages: list[dict], model: str, temperature: float, max_tokens: int
) -> str:
    """Handle Anthropic's different message format."""
    # Anthropic separates system from messages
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
    return response.content[0].text
