"""Offline page planning and deterministic PDF compilation."""

import io

from pypdf import PdfReader
from reportlab.pdfgen import canvas

from .auxiliary import draw_auxiliary
from .book import BLEED, MEDIA_H, MEDIA_W, TRIM_H, TRIM_W, BookRenderer
from .chapters import plan_book
from .citations import CitationIndex, draw_citations
from .fonts import register_fonts
from .render import LayoutError
from .sourcecheck import audit_catalog


class Atlas(BookRenderer):
    def __init__(self, catalog, store):
        self.catalog = catalog
        self.store = store
        self.photos = {}
        for board in catalog.boards:
            if not board.get("photo"):
                continue
            photo = dict(board["photo"])
            photo["path"] = str(store.path(photo["asset_id"], verify=False))
            if "url" not in photo:
                photo["url"] = catalog.assets["assets"][photo["asset_id"]]["url"]
            self.photos[board["id"]] = photo
        self.citations = CitationIndex(catalog)
        self.callout_report = []
        self.function_report = []
        register_fonts()
        self.overflow = {}
        self.planning = True
        self.pin_detail_refs = {}
        self.note_detail_refs = {}
        self.page_numbers = {}
        self.errors = []
        self.c = None
        self.tab_report = []
        self.active_board = None
        self.chapter_report = []
        self.chapter_numbers = {}

    def _canvas(self):
        buffer = io.BytesIO()
        trim = (BLEED, BLEED, BLEED + TRIM_W, BLEED + TRIM_H)
        self.c = canvas.Canvas(
            buffer,
            pagesize=(MEDIA_W, MEDIA_H),
            invariant=1,
            pageCompression=1,
            initialFontName="Body",
            initialFontSize=10,
            trimBox=trim,
            bleedBox=(0, 0, MEDIA_W, MEDIA_H),
            cropBox=trim,
        )
        self.c.setTitle(self.catalog.metadata["title"])
        self.c.setAuthor("EDA Atlas")
        self.c.setSubject("Board pinouts and capabilities; catalog " + self.catalog.digest)
        return buffer

    def _dispatch(self, page, number, total):
        self.start_page(page, number)
        self.c.bookmarkPage(page.key)
        if page.kind == "family":
            level = 0
        elif page.kind == "opener":
            level = 1
        elif page.data.get("board_id"):
            level = 2
        else:
            level = 0
        self.c.addOutlineEntry(page.title, page.key, level)
        if page.kind == "citations":
            draw_citations(self, page, number, total)
        elif page.kind == "board":
            self.board_page(page.data, number, total)
        elif page.kind in {"panels", "ribbon", "test_pads", "overview"}:
            draw_auxiliary(self, page, number, total)
        else:
            {
                "matrix": self.matrix_page,
                "opener": self.opener_page,
                "chapter_details": self.chapter_details,
                "pending": self.chapter_details,
                "family": self.family_page,
                "contents": self.chapter_contents,
                "how_read": self.reading_page,
            }[page.kind](page, number, total)

    def build(self):
        """Return PDF bytes and a build report; never performs network I/O."""
        self.overflow = {}
        self.errors = []
        self.planning = True
        self.pin_detail_refs = {}
        self.note_detail_refs = {}
        self.page_numbers = {}
        self.store.validate()
        audited = audit_catalog(self.catalog, self.store)
        pages = plan_book(self, self.catalog)
        keys = [page.key for page in pages]
        if len(keys) != len(set(keys)):
            raise LayoutError("Board IDs collide with generated page identifiers")
        total = len(pages)
        buffer = self._canvas()
        self.errors = []
        entries = [(page, i + 1) for i, page in enumerate(pages)]
        self.page_numbers = {page.key: number for page, number in entries}
        self.chapter_report = []
        for page, number in entries:
            if page.kind == "opener":
                board = page.data["board"]
                self.chapter_report.append(
                    {
                        "board_id": board["id"],
                        "title": board["title"],
                        "family": board.get("family"),
                        "key": page.key,
                        "start": number,
                        "end": page.data["chapter_end"],
                    }
                )
        self.chapter_numbers = {c["board_id"]: c["start"] for c in self.chapter_report}
        self.pin_detail_refs = {}
        for page, number in entries:
            for line in page.data.get("placements", ()):
                if not line.contact_id:
                    continue
                ref = self.pin_detail_refs.setdefault(line.board_id, {}).setdefault(
                    line.contact_id, {"page": number, "key": page.key, "pages": []}
                )
                if number not in ref["pages"]:
                    ref["pages"].append(number)
        self.planning = False
        self.tab_report = []
        self.callout_report = []
        self.function_report = []
        for page, number in entries:
            self._dispatch(page, number, total)
        if self.errors:
            raise LayoutError(str(self.errors))
        self.c.save()
        result = buffer.getvalue()
        if len(PdfReader(io.BytesIO(result)).pages) != total:
            raise LayoutError("Generated page count differs from the plan")
        return result, {
            "pages": total,
            "mapped_boards": len(self.catalog.mapped_boards),
            "catalog_boards": len(self.catalog.boards),
            "catalog_sha256": self.catalog.digest,
            "source_checks": audited,
            "page_index": {page.key: number for page, number in entries},
            "pin_detail_refs": self.pin_detail_refs,
            "note_detail_refs": self.note_detail_refs,
            "chapters": self.chapter_report,
            "tabs": self.tab_report,
            "callouts": self.callout_report,
            "functions": self.function_report,
            "citations": len(self.citations.entries),
            "page_plan": [
                {
                    "key": p.key,
                    "kind": p.kind,
                    "board_id": p.data.get("board_id"),
                    "family": p.data.get("family"),
                    "number": n,
                }
                for p, n in entries
            ],
        }
