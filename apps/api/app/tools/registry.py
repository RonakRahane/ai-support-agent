from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from pydantic import ValidationError

from app.core.resilience.circuit_breaker import ProviderUnavailableError
from app.tools.base import (
    BaseTool, ToolContext, ToolResult, is_live_data_tool, json_schema_of, live_source_id,
)

logger = logging.getLogger(__name__)


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        if tool.name in self._tools:
            raise ValueError(
                f"Tool '{tool.name}' is already registered. "
                f"Tool names must be unique."
            )
        self._tools[tool.name] = tool
        logger.debug("Registered tool: %s", tool.name)

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def list_names(self) -> list[str]:
        return list(self._tools.keys())

    def list_schemas(self) -> list[dict]:
        return [tool.to_llm_schema() for tool in self._tools.values()]

    def list_terminal_schemas(self) -> list[dict]:
        """Only the loop-ending tools, offered alone on the final turn so the model cannot search again."""
        return [tool.to_llm_schema() for tool in self._tools.values() if tool.is_terminal]

    def list_descriptions(self) -> str:
        lines = []
        for tool in self._tools.values():
            schema = json_schema_of(tool.input_schema)
            params = ", ".join(schema.get("properties", {}).keys())
            lines.append(f"- {tool.name}({params}): {tool.description}")
        return "\n".join(lines)

    def __len__(self) -> int:
        return len(self._tools)

    def __contains__(self, name: str) -> bool:
        return name in self._tools


class ToolExecutor:
    def __init__(self, registry: ToolRegistry) -> None:
        self._registry = registry

    async def execute(
        self,
        tool_name: str,
        raw_args: dict[str, Any],
        context: ToolContext,
    ) -> ToolResult:
        t_start = time.time()

        tool = self._registry.get(tool_name)
        if tool is None:
            available = ", ".join(self._registry.list_names())
            return ToolResult(
                success=False,
                error=f"Unknown tool '{tool_name}'. Available tools: {available}",
                tool_name=tool_name,
                duration_ms=0,
            )

        try:
            validated_input = tool.input_schema(**raw_args)
        except ValidationError as exc:
            error_details = _format_validation_error(exc)
            logger.warning(
                "Tool '%s' input validation failed: %s",
                tool_name, error_details,
            )
            return ToolResult(
                success=False,
                error=f"Invalid arguments for '{tool_name}': {error_details}",
                tool_name=tool_name,
                duration_ms=0,
            )

        if tool.requires_db and context.db is None:
            return ToolResult(
                success=False,
                error=f"Tool '{tool_name}' requires a database session but none was provided.",
                tool_name=tool_name,
                duration_ms=0,
            )

        try:
            result = await asyncio.wait_for(
                tool.execute(validated_input, context),
                timeout=tool.timeout_seconds,
            )

            elapsed_ms = int((time.time() - t_start) * 1000)
            result.tool_name = tool_name
            result.duration_ms = elapsed_ms
            result.is_terminal = tool.is_terminal
            if result.success and is_live_data_tool(tool_name) and isinstance(result.data, dict):
                result.data.setdefault("source_id", live_source_id(tool_name))

            logger.info(
                "Tool '%s' executed in %dms (success=%s, terminal=%s)",
                tool_name, elapsed_ms, result.success, result.is_terminal,
            )
            return result

        except asyncio.TimeoutError:
            elapsed_ms = int((time.time() - t_start) * 1000)
            logger.error(
                "Tool '%s' timed out after %ds",
                tool_name, tool.timeout_seconds,
            )
            return ToolResult(
                success=False,
                error=(
                    f"Tool '{tool_name}' timed out after {tool.timeout_seconds}s. "
                    f"Try a simpler query or escalate to a human."
                ),
                tool_name=tool_name,
                duration_ms=elapsed_ms,
            )

        except ProviderUnavailableError as exc:
            # Same result as below, logged at INFO without a traceback: whoever raised it already logged a WARNING.
            elapsed_ms = int((time.time() - t_start) * 1000)
            logger.info(
                "Tool '%s' failed in %dms — provider unavailable (%s).",
                tool_name, elapsed_ms, exc,
            )
            return ToolResult(
                success=False,
                error=f"Tool '{tool_name}' encountered an internal error. Try a different approach or escalate.",
                tool_name=tool_name,
                duration_ms=elapsed_ms,
            )

        except Exception:
            elapsed_ms = int((time.time() - t_start) * 1000)
            logger.exception("Tool '%s' raised an unexpected error", tool_name)
            return ToolResult(
                success=False,
                error=f"Tool '{tool_name}' encountered an internal error. Try a different approach or escalate.",
                tool_name=tool_name,
                duration_ms=elapsed_ms,
            )


def _format_validation_error(exc: ValidationError) -> str:
    parts = []
    for error in exc.errors():
        field = " -> ".join(str(loc) for loc in error["loc"])
        msg = error["msg"]
        parts.append(f"field '{field}' {msg}")
    return "; ".join(parts)

