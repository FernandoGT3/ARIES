"""Bounded offline extraction of a reviewed HTML subtree; no network or crawler."""

from html.parser import HTMLParser
from typing import Any

from aries.contracts import ContractError

VERSION = "reviewed-editorial-subtree-v1"
VOID = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}


class Page(HTMLParser):
    def __init__(self, payload: bytes) -> None:
        super().__init__(convert_charrefs=True)
        if len(payload) > 2_000_000:
            raise ContractError("EDITORIAL_RESPONSE_TOO_LARGE")
        self.root: dict[str, Any] = {"tag": "root", "attrs": {}, "children": []}
        self.stack = [self.root]
        self.feed(payload.decode("utf-8-sig"))
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = {"tag": tag, "attrs": dict(attrs), "children": []}
        self.stack[-1]["children"].append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i]["tag"] == tag:
                del self.stack[i:]
                return

    def handle_data(self, data: str) -> None:
        self.stack[-1]["children"].append(data)

    def nodes(self, node: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        node = self.root if node is None else node
        return [node] + [n for c in node["children"] if isinstance(c, dict) for n in self.nodes(c)]

    def select(self, attribute: str, value: str) -> dict[str, Any]:
        found = [n for n in self.nodes() if value in (n["attrs"].get(attribute) or "").split()]
        if len(found) != 1:
            raise ContractError("EDITORIAL_SCOPE_NOT_UNIQUE")
        return found[0]


def text(node: dict[str, Any]) -> str:
    if node["tag"] in {"script", "style", "img", "svg", "iframe", "figure", "video", "audio"}:
        return ""
    value = "".join(c if isinstance(c, str) else text(c) for c in node["children"])
    return value + (
        "\n"
        if node["tag"] in {"p", "li", "h1", "h2", "h3", "div", "section", "br", "blockquote"}
        else ""
    )


def extract(payload: bytes, attribute: str, value: str) -> dict[str, Any]:
    page = Page(payload)
    content = "\n".join(
        line.strip() for line in text(page.select(attribute, value)).splitlines() if line.strip()
    )
    if not content:
        raise ContractError("EDITORIAL_CONTENT_EMPTY")
    return {
        "rule": VERSION,
        "selector": {attribute: value},
        "text": content,
        "transformations": [
            "HTML entities decoded",
            "block boundaries preserved as newline",
            "outer whitespace stripped",
            "non-text media excluded",
        ],
    }
