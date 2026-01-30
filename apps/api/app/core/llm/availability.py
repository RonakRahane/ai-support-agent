"""probe_model never raises."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from app.llm.client import get_llm_client, request_options
from app.llm.completion import _executor as _llm_executor
from app.llm.completion import _prepare_messages


_PROBE_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "report_ready",
        "description": "Call this to confirm you can use tools.",
        "parameters": {
            "type": "object",
            "properties": {"ok": {"type": "boolean", "description": "Always true."}},
            "required": ["ok"],
        },
    },
}

_PROBE_MESSAGES = [
    {"role": "system", "content": "Call the report_ready tool with ok=true. Say nothing else."},
    {"role": "user", "content": "Ready?"},
]

PROBE_TIMEOUT_SECONDS = 30.0


@dataclass(frozen=True)
class Availability:
    model_id: str
    reachable: bool
    supports_tools: bool
    detail: str

    @property
    def usable(self) -> bool:
        return self.reachable and self.supports_tools


def _classify(exc: Exception) -> tuple[bool, str]:
    """Only a 400 or 404 condemns a model; other errors (timeouts, rate limits) mean it could not be checked."""
    text = str(exc)
    status = getattr(exc, "status_code", None) or getattr(
        getattr(exc, "response", None), "status_code", None
    )
    if status in (400, 404):
        return False, text[:400]
    return False, f"could not be checked ({type(exc).__name__}): {text[:300]}"


def _permanent(detail: str) -> bool:
    return not detail.startswith("could not be checked")


async def probe_model(model_id: str) -> Availability:
    client, _ = get_llm_client()
    messages = _prepare_messages(list(_PROBE_MESSAGES), model_id)

    def _call() -> Any:
        return client.chat.completions.create(
            model=model_id,
            messages=messages,
            tools=[_PROBE_TOOL],
            tool_choice="auto",
            temperature=0,
            max_tokens=64,
            **request_options(),
        )

    try:
        loop = asyncio.get_running_loop()
        response = await asyncio.wait_for(
            loop.run_in_executor(_llm_executor, _call), timeout=PROBE_TIMEOUT_SECONDS
        )
    except (asyncio.TimeoutError, TimeoutError):
        return Availability(
            model_id, False, False,
            f"could not be checked (timeout): no answer within {PROBE_TIMEOUT_SECONDS:.0f}s",
        )
    except Exception as exc:  # noqa: BLE001 — every provider error is a result here
        reachable, detail = _classify(exc)
        return Availability(model_id, reachable, False, detail)

    # OpenRouter can answer 200 with an error body and no choices for a withdrawn model; the SDK does not raise.
    choices = getattr(response, "choices", None) or []
    if not choices or getattr(choices[0], "message", None) is None:
        provider_error = getattr(response, "error", None)
        return Availability(
            model_id, False, False,
            "could not be checked (empty completion): the provider returned "
            "no choices"
            + (f" — {str(provider_error)[:300]}" if provider_error else ""),
        )

    choice = choices[0]
    calls = choice.message.tool_calls or []
    if calls:
        return Availability(model_id, True, True, f"called {calls[0].function.name}")

    said = (choice.message.content or "").strip()[:200]
    return Availability(
        model_id, True, False,
        f"answered in prose instead of calling the tool: {said!r}" if said
        else "returned neither a tool call nor any text",
    )


async def probe_models(model_ids: list[str]) -> list[Availability]:
    return list(await asyncio.gather(*(probe_model(m) for m in model_ids)))


def is_permanent_failure(availability: Availability) -> bool:
    return not availability.reachable and _permanent(availability.detail)
