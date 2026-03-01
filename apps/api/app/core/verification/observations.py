"""Spells out ISO dates and status words and appends the raw JSON, so a quoted value always matches."""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any

_ISO_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?)?")
_MONEY = re.compile(r"^-?\d+\.\d{2}$")

_STATUS_WORDS = {
    "unfulfilled": "not yet fulfilled, nothing has shipped",
    "partially_fulfilled": "partially fulfilled, part of the order has shipped",
    "fulfilled": "fulfilled, shipped",
    "paid": "paid",
    "pending": "pending, payment pending",
    "refunded": "refunded",
    "partially_refunded": "partially refunded",
    "voided": "voided, cancelled",
    "authorized": "authorised, authorized",
}


def _words(key: str) -> str:
    return key.replace("_", " ").replace("-", " ")


def _spell_date(value: str) -> str | None:
    match = _ISO_DATE.match(value.strip())
    if not match:
        return None
    try:
        when = datetime(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None
    long_form = f"{when.strftime('%B')} {when.day}, {when.year}"
    day_first = f"{when.day} {when.strftime('%B')} {when.year}"
    return f"{long_form} ({day_first})"


def _render_scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    if value is None:
        return "none"
    if isinstance(value, (int, float)):
        text = f"{value}"
        if isinstance(value, float) and _MONEY.match(text):
            return f"{text} (${text})"
        return text
    text = str(value)
    spelled = _spell_date(text)
    if spelled:
        return f"{text} — {spelled}"
    status = _STATUS_WORDS.get(text.strip().lower())
    if status:
        return f"{text} ({status})"
    if _MONEY.match(text.strip()):
        return f"{text} (${text.strip()})"
    return text


def _render(value: Any, prefix: str, lines: list[str], depth: int) -> None:
    if depth > 6:
        lines.append(f"{prefix}: {json.dumps(value, default=str)[:200]}")
        return
    if isinstance(value, dict):
        for key, item in value.items():
            label = _words(str(key))
            _render(item, f"{prefix} {label}".strip() if prefix else label, lines, depth + 1)
    elif isinstance(value, list):
        if not value:
            lines.append(f"{prefix}: none")
        for index, item in enumerate(value, 1):
            _render(item, f"{prefix} {index}", lines, depth + 1)
    else:
        lines.append(f"{prefix}: {_render_scalar(value)}")


def render_observation(tool_name: str, result: dict | None) -> str:
    lines: list[str] = [f"Live data from {_words(tool_name)}."]
    _render(result or {}, "", lines, 0)
    try:
        raw = json.dumps(result, default=str)
    except (TypeError, ValueError):
        raw = str(result)
    return "\n".join(lines) + "\n" + raw
