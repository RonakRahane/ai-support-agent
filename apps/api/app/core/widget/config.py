"""Mirrors packages/widget-core/src/config.ts; tests on both sides check the same limits and defaults."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

LAYOUTS = ("bubble", "search-bar")
POSITIONS = ("bottom-right", "bottom-left")
THEMES = ("light", "dark")
# Panel background: solid theme colours, or translucent over a blur of the page.
PANEL_SURFACES = ("solid", "glass")

MAX_GREETING = 400
MAX_PLACEHOLDER = 120
MAX_TOKEN = 32
MIN_SIZE, MAX_SIZE = 36, 160
MIN_OFFSET, MAX_OFFSET = 0, 120
MAX_SUGGESTION, MAX_SUGGESTIONS = 120, 3
MIN_BAR_WIDTH, MAX_BAR_WIDTH = 320, 900
MIN_BAR_HEIGHT, MAX_BAR_HEIGHT = 44, 72
MIN_PANEL_HEIGHT, MAX_PANEL_HEIGHT = 360, 1200
MAX_PRIVACY_URL = 300

HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
# The privacy note links here, so only a full http(s) address is kept.
URL = re.compile(r"^https?://[^\s\"'<>]+$", re.IGNORECASE)

DESIGN_DEFAULTS: dict[str, Any] = {
    "layout": "bubble",
    "style": "gradient",
    "theme": "light",
    "barTheme": "light",
    "panelSurface": "solid",
    "shape": "circle",
    "color1": "#6366f1",
    "color2": "#8b5cf6",
    "icon": "chat",
    "iconColor": "#ffffff",
    "size": 64,
    "shadow": True,
    "rings": False,
    "greeting": "Hi there 👋 How can I help you today?",
    "placeholder": "Ask a question",
    "position": "bottom-right",
    "offset": 20,
    "suggestions": [
        "What can I ask you about?",
        "How do returns work?",
        "How long does delivery take?",
    ],
    "showSuggestions": True,
    "showSources": True,
    "showActivity": True,
    "barWidth": 520,
    "barHeight": 54,
    "panelHeight": 520,
    "privacyUrl": "",
}

DESIGN_FIELDS = tuple(DESIGN_DEFAULTS)


def _hex_colour(value: str) -> str:
    candidate = value.strip()
    if not HEX.match(candidate):
        raise ValueError(
            f"{candidate!r} is not a hex colour. Use #rgb or #rrggbb — the widget "
            "writes this straight into CSS on the merchant's page, so a name or a "
            "function would be silently dropped by the browser."
        )
    return candidate.lower()


class WidgetDesignModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    layout: Literal["bubble", "search-bar"] = "bubble"
    style: str = Field(default="gradient", max_length=MAX_TOKEN, min_length=1)
    theme: Literal["light", "dark"] = "light"
    # The search bar's own theme; None keeps it in the card's theme.
    barTheme: Literal["light", "dark"] | None = Field(default=None, alias="bar_theme")
    panelSurface: Literal["solid", "glass"] = Field(default="solid", alias="panel_surface")
    shape: str = Field(default="circle", max_length=MAX_TOKEN, min_length=1)
    color1: str = DESIGN_DEFAULTS["color1"]
    color2: str = DESIGN_DEFAULTS["color2"]
    icon: str = Field(default="chat", max_length=MAX_TOKEN, min_length=1)
    iconColor: str = Field(default="#ffffff", alias="icon_color")
    size: int = Field(default=64, ge=MIN_SIZE, le=MAX_SIZE)
    shadow: bool = True
    rings: bool = False
    greeting: str = Field(default=DESIGN_DEFAULTS["greeting"], max_length=MAX_GREETING)
    placeholder: str = Field(
        default=DESIGN_DEFAULTS["placeholder"], max_length=MAX_PLACEHOLDER
    )
    position: Literal["bottom-right", "bottom-left"] = "bottom-right"
    offset: int = Field(default=20, ge=MIN_OFFSET, le=MAX_OFFSET)
    suggestions: list[str] = Field(default_factory=list, max_length=MAX_SUGGESTIONS)
    showSuggestions: bool = Field(default=True, alias="show_suggestions")
    showSources: bool = Field(default=True, alias="show_sources")
    showActivity: bool = Field(default=True, alias="show_activity")
    barWidth: int = Field(default=520, ge=MIN_BAR_WIDTH, le=MAX_BAR_WIDTH, alias="bar_width")
    barHeight: int = Field(default=54, ge=MIN_BAR_HEIGHT, le=MAX_BAR_HEIGHT, alias="bar_height")
    panelHeight: int = Field(
        default=520, ge=MIN_PANEL_HEIGHT, le=MAX_PANEL_HEIGHT, alias="panel_height"
    )
    privacyUrl: str = Field(default="", max_length=MAX_PRIVACY_URL, alias="privacy_url")

    @field_validator("suggestions")
    @classmethod
    def _clean_suggestions(cls, value: list[str]) -> list[str]:
        return [
            entry.strip()[:MAX_SUGGESTION] for entry in value if entry and entry.strip()
        ][:MAX_SUGGESTIONS]

    @field_validator("color1", "color2", "iconColor")
    @classmethod
    def _validate_colour(cls, value: str) -> str:
        return _hex_colour(value)

    @field_validator("privacyUrl")
    @classmethod
    def _validate_privacy_url(cls, value: str) -> str:
        url = value.strip()
        if url and not URL.match(url):
            raise ValueError(
                "Use a full link that starts with https:// — the widget links to it from "
                "its privacy note, so anything else would be a broken link."
            )
        return url

    def stored(self) -> dict[str, Any]:
        return self.model_dump(by_alias=False)


# Readers coerce and never raise: an old stored design may lack a field, so one bad value falls back alone.
# Only WidgetDesignModel rejects input.


def _text(value: Any, cap: int, fallback: str) -> str:
    if not isinstance(value, str):
        return fallback
    trimmed = value.strip()
    return trimmed[:cap] if trimmed else fallback


def _greeting(value: Any) -> str:
    """A design that never set a greeting gets the default; one cleared on purpose has none."""
    if not isinstance(value, str):
        return DESIGN_DEFAULTS["greeting"]
    return value.strip()[:MAX_GREETING]


def _bool(value: Any, fallback: bool) -> bool:
    if isinstance(value, bool):
        return value
    if value == "true":
        return True
    if value == "false":
        return False
    return fallback


def _bounded(value: Any, low: int, high: int, fallback: int) -> int:
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError):
        return fallback
    return max(low, min(high, number))


def _colour(value: Any, fallback: str) -> str:
    if isinstance(value, str) and HEX.match(value.strip()):
        return value.strip().lower()
    return fallback


def _url(value: Any) -> str:
    url = value.strip() if isinstance(value, str) else ""
    return url if len(url) <= MAX_PRIVACY_URL and URL.match(url) else ""


def read_design(raw: dict[str, Any] | None) -> dict[str, Any]:
    source = raw or {}

    def pick(field: str) -> Any:
        if source.get(field) is not None:
            return source[field]
        snake = re.sub(r"(?<!^)(?=[A-Z])", "_", field).lower()
        return source.get(snake)

    d = DESIGN_DEFAULTS
    theme = pick("theme") if pick("theme") in THEMES else d["theme"]
    return {
        "layout": pick("layout") if pick("layout") in LAYOUTS else d["layout"],
        "style": _text(pick("style"), MAX_TOKEN, d["style"]),
        "theme": theme,
        # A design with no bar theme keeps the bar in the card's theme.
        "barTheme": pick("barTheme") if pick("barTheme") in THEMES else theme,
        "panelSurface": (
            pick("panelSurface") if pick("panelSurface") in PANEL_SURFACES else d["panelSurface"]
        ),
        "shape": _text(pick("shape"), MAX_TOKEN, d["shape"]),
        "color1": _colour(pick("color1"), d["color1"]),
        "color2": _colour(pick("color2"), d["color2"]),
        "icon": _text(pick("icon"), MAX_TOKEN, d["icon"]),
        "iconColor": _colour(pick("iconColor"), d["iconColor"]),
        "size": _bounded(pick("size"), MIN_SIZE, MAX_SIZE, d["size"]),
        "shadow": _bool(pick("shadow"), d["shadow"]),
        "showSuggestions": _bool(pick("showSuggestions"), d["showSuggestions"]),
        "showSources": _bool(pick("showSources"), d["showSources"]),
        "showActivity": _bool(pick("showActivity"), d["showActivity"]),
        "rings": _bool(pick("rings"), d["rings"]),
        "greeting": _greeting(pick("greeting")),
        "placeholder": _text(pick("placeholder"), MAX_PLACEHOLDER, d["placeholder"]),
        "position": pick("position") if pick("position") in POSITIONS else d["position"],
        "offset": _bounded(pick("offset"), MIN_OFFSET, MAX_OFFSET, d["offset"]),
        "suggestions": _suggestions(pick("suggestions")),
        "barWidth": _bounded(
            pick("barWidth"), MIN_BAR_WIDTH, MAX_BAR_WIDTH, d["barWidth"]
        ),
        "barHeight": _bounded(
            pick("barHeight"), MIN_BAR_HEIGHT, MAX_BAR_HEIGHT, d["barHeight"]
        ),
        "panelHeight": _bounded(
            pick("panelHeight"), MIN_PANEL_HEIGHT, MAX_PANEL_HEIGHT, d["panelHeight"]
        ),
        "privacyUrl": _url(pick("privacyUrl")),
    }


def _suggestions(value: Any) -> list[str]:
    cleaned = [
        entry.strip()[:MAX_SUGGESTION]
        for entry in (value if isinstance(value, list) else [])
        if isinstance(entry, str) and entry.strip()
    ][:MAX_SUGGESTIONS]
    return cleaned or list(DESIGN_DEFAULTS["suggestions"])


def published_design(config: dict[str, Any] | None) -> dict[str, Any]:
    return read_design(config or {})
