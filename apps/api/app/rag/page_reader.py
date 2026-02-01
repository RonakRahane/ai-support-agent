from __future__ import annotations

import re
from html.parser import HTMLParser

_SKIP_TAGS = frozenset({"script", "style", "noscript", "svg", "template", "iframe", "canvas"})

_HIDDEN_STYLE = re.compile(
    r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0(?:\.0+)?)\s*(?:;|$)",
    re.IGNORECASE,
)


# Five doubled letters, not four: four alters real words (subbookkeeper); a per-letter crossfade doubles every letter.
_DOUBLED_RUN = re.compile(r"(?:([A-Za-z])\1){5,}")


def collapse_doubled_glyphs(text: str) -> str:
    if not text:
        return text
    return _DOUBLED_RUN.sub(lambda m: m.group(0)[::2], text)


def _is_hidden(attributes: dict[str, str | None]) -> bool:
    if "hidden" in attributes:
        return True
    if (attributes.get("aria-hidden") or "").strip().lower() == "true":
        return True
    style = attributes.get("style") or ""
    return bool(_HIDDEN_STYLE.search(style))
_BOILERPLATE_TAGS = frozenset({"nav", "header", "footer", "aside", "form", "button", "dialog"})
_VOID_TAGS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
    "param", "source", "track", "wbr",
})
_CONTENT_TAGS = frozenset({"main", "article"})
_BLOCK_TAGS = frozenset({
    "p", "div", "section", "article", "main", "li", "ul", "ol", "table", "tr",
    "td", "th", "h1", "h2", "h3", "h4", "h5", "h6", "br", "hr", "blockquote",
    "pre", "dd", "dt", "dl", "figcaption", "summary", "details",
})


class PageReader(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[str] = []
        self.title_parts: list[str] = []
        self.h1_parts: list[str] = []
        self._body: list[str] = []
        self._content: list[str] = []
        self._skip_depth = 0
        self._hidden_depth = 0
        self._boiler_depth = 0
        self._content_depth = 0
        self._in_title = False
        self._in_h1 = False
        self.noindex = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "a":
            href = attributes.get("href")
            if href:
                self.links.append(href)
        elif tag == "meta":
            name = (attributes.get("name") or "").lower()
            content = (attributes.get("content") or "").lower()
            if name == "robots" and "noindex" in content:
                self.noindex = True
        elif tag == "base" and attributes.get("href"):
            self.links.append(f"__base__:{attributes['href']}")

        if tag in _SKIP_TAGS:
            self._skip_depth += 1
        elif tag in _BOILERPLATE_TAGS:
            self._boiler_depth += 1
        if tag not in _VOID_TAGS and (self._hidden_depth or _is_hidden(attributes)):
            self._hidden_depth += 1
        if tag in _CONTENT_TAGS:
            self._content_depth += 1
        if tag == "title":
            self._in_title = True
        if tag == "h1":
            self._in_h1 = True
        if tag in _BLOCK_TAGS:
            self._emit("\n")

    def handle_endtag(self, tag: str) -> None:
        if self._hidden_depth and tag not in _VOID_TAGS:
            self._hidden_depth -= 1
        if tag in _SKIP_TAGS and self._skip_depth:
            self._skip_depth -= 1
        elif tag in _BOILERPLATE_TAGS and self._boiler_depth:
            self._boiler_depth -= 1
        if tag in _CONTENT_TAGS and self._content_depth:
            self._content_depth -= 1
        if tag == "title":
            self._in_title = False
        if tag == "h1":
            self._in_h1 = False
        if tag in _BLOCK_TAGS:
            self._emit("\n")

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)
            return
        if self._skip_depth or self._hidden_depth:
            return
        if self._in_h1:
            self.h1_parts.append(data)
        self._emit(data)

    def _emit(self, text: str) -> None:
        if self._skip_depth or self._hidden_depth:
            return
        if self._content_depth:
            self._content.append(text)
        elif not self._boiler_depth:
            self._body.append(text)

    @property
    def title(self) -> str:
        return _squash(" ".join(self.title_parts)) or _squash(" ".join(self.h1_parts))

    @property
    def text(self) -> str:
        chosen = self._content if _squash("".join(self._content)) else self._body
        return collapse_doubled_glyphs(_paragraphs("".join(chosen)))

    @property
    def base_href(self) -> str | None:
        for link in self.links:
            if link.startswith("__base__:"):
                return link[len("__base__:"):]
        return None

    @property
    def hrefs(self) -> list[str]:
        return [link for link in self.links if not link.startswith("__base__:")]


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _paragraphs(text: str) -> str:
    lines = [_squash(line) for line in text.split("\n")]
    out: list[str] = []
    for line in lines:
        if line:
            out.append(line)
        elif out and out[-1] != "":
            out.append("")
    return "\n".join(out).strip()


def read_page(html: str) -> PageReader:
    reader = PageReader()
    reader.feed(html)
    reader.close()
    return reader
