from __future__ import annotations

import logging
from html.parser import HTMLParser

from app.integrations.shopify.schemas import ShopifyCatalogueEntry

logger = logging.getLogger(__name__)


class _PolicyTextExtractor(HTMLParser):
    _DROP = {"script", "style", "head", "meta", "noscript", "svg", "title"}
    _BLOCK = {
        "p", "div", "section", "article", "ul", "ol", "table", "tr",
        "blockquote", "header", "footer", "br", "hr",
    }
    _HEADING = {"h1": "#", "h2": "##", "h3": "###", "h4": "####",
                "h5": "####", "h6": "####"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._drop_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: ANN001
        if tag in self._DROP:
            self._drop_depth += 1
            return
        if tag in self._HEADING:
            self._parts.append(f"\n\n{self._HEADING[tag]} ")
        elif tag == "li":
            self._parts.append("\n- ")
        elif tag in self._BLOCK:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._DROP:
            self._drop_depth = max(0, self._drop_depth - 1)
            return
        if tag in self._HEADING or tag in self._BLOCK:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._drop_depth:
            return
        text = data.strip()
        if text:
            self._parts.append(text + " ")

    def text(self) -> str:
        joined = "".join(self._parts)
        lines = [line.strip() for line in joined.splitlines()]
        out: list[str] = []
        for line in lines:
            if line or (out and out[-1]):
                out.append(line)
        return "\n".join(out).strip()


def policy_to_text(html: str) -> str:
    parser = _PolicyTextExtractor()
    try:
        parser.feed(html or "")
        parser.close()
    except Exception:  # noqa: BLE001
        logger.warning("Could not parse a Shopify policy body; indexing it raw.")
        return (html or "").strip()
    return parser.text()


def catalogue_to_text(products: list[ShopifyCatalogueEntry]) -> str:
    blocks: list[str] = []
    for product in products:
        if not product.has_content():
            continue
        lines = [f"## {product.title.strip()}"]
        facts = [
            f"Type: {product.product_type}" if product.product_type else "",
            f"Brand: {product.vendor}" if product.vendor else "",
            f"Tags: {', '.join(product.tags)}" if product.tags else "",
        ]
        facts = [f for f in facts if f]
        if facts:
            lines.append(" · ".join(facts))
        lines.append(product.description.strip())
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)
