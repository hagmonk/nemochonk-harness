"""A deterministic, deduplicated source index with compact printed references."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import unquote, urlsplit

from .catalog import Page
from .render import LayoutError


@dataclass(frozen=True)
class Citation:
    number: int
    title: str
    url: str


class CitationIndex:
    def __init__(self, catalog):
        self.entries = []
        self.by_url = {}
        self.references = {}
        self.assets = getattr(catalog, "assets", {}).get("assets", {})
        for board in catalog.boards:
            self.references[board["id"]] = self.collect(board)
        for record in catalog.connectors:
            self.references[record["id"]] = self.collect(record)
        for family, record in catalog.family_notes.get("families", {}).items():
            self.references["family:" + family] = self.collect(record)

    def collect(self, record):
        numbers = []

        def add(title, url):
            if not url:
                return
            if url not in self.by_url:
                n = len(self.entries) + 1
                self.by_url[url] = n
                self.entries.append(Citation(n, title, url))
            n = self.by_url[url]
            if n not in numbers:
                numbers.append(n)

        def walk(value):
            if isinstance(value, dict):
                if value.get("url"):
                    title = value.get("title") or value.get("credit") or value.get("description")
                    if not title:
                        title = unquote(urlsplit(value["url"]).path.rsplit("/", 1)[-1])
                    add(title or "Reference", value["url"])
                asset_ids = [value["asset_id"]] if value.get("asset_id") else []
                asset_ids.extend(a for a in value.get("source_assets", []) if isinstance(a, str))
                for asset_id in asset_ids:
                    asset = self.assets.get(asset_id)
                    if asset is not None:
                        add(
                            asset.get("filename") or asset.get("original_filename") or asset_id,
                            asset["url"],
                        )
                for child in value.values():
                    if isinstance(child, (dict, list)):
                        walk(child)
            elif isinstance(value, list):
                for child in value:
                    walk(child)

        walk(record)
        return tuple(numbers)

    def for_record(self, record):
        identity = record.get("id", "").split(":part", 1)[0]
        return self.references.get(identity, self.references.get(record.get("board_id", ""), ()))


def _url_lines(renderer, url, width):
    """Break long URL components at measured characters, preserving every byte."""
    text = url.removeprefix("https://").removeprefix("http://")
    from reportlab.pdfbase import pdfmetrics

    result, line = [], ""
    for char in text:
        if line and pdfmetrics.stringWidth(line + char, "Body", 8) > width:
            cut = max(line.rfind("/"), line.rfind("?"), line.rfind("&")) + 1
            if cut > len(line) // 2:
                result.append(line[:cut])
                line = line[cut:]
            else:
                result.append(line)
                line = ""
        line += char
    if line:
        result.append(line)
    return result


def plan_citations(renderer, index):
    pages, entries = [], []
    x, y, column = 30, 515, 0
    for citation in index.entries:
        title = renderer.wrap(citation.title, 307, 10, "Body")
        urls = _url_lines(renderer, citation.url, 307)
        height = len(title) * 13 + len(urls) * 10 + 10
        if height > 440:
            raise LayoutError("Citation exceeds an index column")
        if y - height < 65:
            if column == 0:
                column, x, y = 1, 385, 515
            else:
                pages.append(
                    Page(
                        f"citations:{len(pages) + 1}",
                        "citations",
                        "Citations",
                        {"entries": tuple(entries)},
                    )
                )
                entries, column, x, y = [], 0, 30, 515
        entries.append((citation, x, y, tuple(title), tuple(urls)))
        y -= height
    if entries:
        pages.append(
            Page(
                f"citations:{len(pages) + 1}", "citations", "Citations", {"entries": tuple(entries)}
            )
        )
    return pages


def draw_citations(renderer, page, number, total):
    renderer.header({"title": "Citations"})
    for citation, x, y, title, urls in page.data["entries"]:
        renderer.c.bookmarkPage(f"source:{citation.number}")
        renderer.tx(x, y, f"[{citation.number}]", 9, "Bold")
        for line in title:
            renderer.tx(x + 28, y, line, 10, "Body", maxw=307)
            y -= 13
        for line in urls:
            renderer.tx(x + 28, y, line, 8, "Body", "muted", maxw=307)
            renderer.c.linkURL(
                citation.url, (x + 28, y - 2, x + 335, y + 9), relative=1, thickness=0
            )
            y -= 10
    renderer.footer(number, total)
    renderer.c.showPage()
