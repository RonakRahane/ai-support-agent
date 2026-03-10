from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

_ANSWER_OPENS = re.compile(r'"answer"\s*:\s*"')

_PLAIN = re.compile(r'[^"\\]+')

# Only answers stream; a question or a hand-off reason is never shown being typed.
DRAFT_TOOL = "submit_answer"


def answer_prefix(arguments: str) -> str | None:
    reader = AnswerReader()
    return reader.text() if reader.read(arguments) else None


@dataclass
class AnswerReader:
    """Decodes only what is new: re-reading the whole prefix per chunk is quadratic on the shared event loop."""

    opened: bool = False
    closed: bool = False
    length: int = 0
    _pos: int = 0
    _pieces: list[str] = field(default_factory=list)

    def read(self, arguments: str) -> bool:
        if not self.opened:
            opened = _ANSWER_OPENS.search(arguments)
            if not opened:
                return False
            self.opened = True
            self._pos = opened.end()
        raw = arguments
        i = self._pos
        n = len(raw)
        out = self._pieces
        while i < n and not self.closed:
            plain = _PLAIN.match(raw, i)
            if plain:
                out.append(plain.group())
                self.length += plain.end() - i
                i = plain.end()
                continue
            if raw[i] == '"':
                self.closed = True
                break
            if i + 1 >= n:
                break
            nxt = raw[i + 1]
            if nxt == "u":
                if i + 6 > n:
                    break
                try:
                    decoded = json.loads(f'"{raw[i:i + 6]}"')
                    out.append(decoded)
                    self.length += len(decoded)
                except ValueError:
                    pass
                i += 6
                continue
            try:
                decoded = json.loads(f'"\\{nxt}"')
                out.append(decoded)
                self.length += len(decoded)
            except ValueError:
                pass
            i += 2
        self._pos = i
        return True

    def text(self) -> str:
        if len(self._pieces) > 1:
            self._pieces[:] = ["".join(self._pieces)]
        return self._pieces[0] if self._pieces else ""


@dataclass
class StreamedCall:
    id: str = ""
    name: str = ""
    arguments: str = ""
    answer: AnswerReader = field(default_factory=AnswerReader, repr=False, compare=False)


@dataclass
class StreamAccumulator:
    on_draft: Any = None
    min_delta: int = 12
    content: list[str] = field(default_factory=list)
    calls: dict[int, StreamedCall] = field(default_factory=dict)
    finish_reason: str | None = None
    usage: Any = None
    provider: Any = None
    _last_draft_len: int = 0

    def feed(self, chunk: Any) -> None:
        provider = getattr(chunk, "provider", None) or (getattr(chunk, "model_extra", None) or {}).get("provider")
        if provider:
            self.provider = provider
        usage = getattr(chunk, "usage", None)
        if usage is not None:
            self.usage = usage
        choices = getattr(chunk, "choices", None) or []
        if not choices:
            return
        choice = choices[0]
        if getattr(choice, "finish_reason", None):
            self.finish_reason = choice.finish_reason
        delta = getattr(choice, "delta", None)
        if delta is None:
            return
        if getattr(delta, "content", None):
            self.content.append(delta.content)
        for piece in getattr(delta, "tool_calls", None) or []:
            index = getattr(piece, "index", 0) or 0
            call = self.calls.setdefault(index, StreamedCall())
            if getattr(piece, "id", None):
                call.id = piece.id
            function = getattr(piece, "function", None)
            if function is not None:
                if getattr(function, "name", None):
                    call.name = function.name
                if getattr(function, "arguments", None):
                    call.arguments += function.arguments
                    self._maybe_draft(call, final=False)

    def _maybe_draft(self, call: StreamedCall, *, final: bool) -> None:
        if self.on_draft is None or call.name != DRAFT_TOOL:
            return
        if not call.answer.read(call.arguments):
            return
        grown = call.answer.length - self._last_draft_len
        if final or grown >= self.min_delta:
            self._last_draft_len = call.answer.length
            self.on_draft(call.answer.text())

    def finish(self) -> None:
        for call in self.calls.values():
            self._maybe_draft(call, final=True)

    def tool_calls(self) -> list[dict]:
        return [
            {"id": call.id, "function": {"name": call.name, "arguments": call.arguments}}
            for _, call in sorted(self.calls.items())
            if call.name
        ]

    def text(self) -> str | None:
        return "".join(self.content) or None
