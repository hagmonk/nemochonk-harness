"""A bound reference book: page furniture and board-owned spreads."""

from __future__ import annotations

from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics

from .families import family_index, family_info
from .figures import draw_callouts, draw_dual, record_functions
from .flow import Region
from .fonts import BODY, PILL, SECTION, TITLE
from .matrix import status
from .photography import Landmark, layout_callouts, photo_frame, scale_bar, validate_photo
from .render import LEGEND, C, LayoutError, Renderer
from .tables import (
    MEMORY_UNITS_NOTE,
    comparison_columns,
    draw_capabilities,
    draw_table,
    plan_matrix,
    plan_overview,
)

# Twelve by nine inches gives the unchanged wiring diagrams a binding gutter
# and an independent fore-edge navigation zone. Coordinates within a page keep
# the existing 792 x 612 drawing grid; no diagram is scaled down.
TRIM_W, TRIM_H, BLEED = 864, 648, 9
MEDIA_W, MEDIA_H = TRIM_W + 2 * BLEED, TRIM_H + 2 * BLEED
TAB_W, TAB_H = 90, 80


class BookRenderer(Renderer):
    def wrap(self, text, width, size=BODY, font="Body"):
        result = []
        for paragraph in self.clean(text).split("\n"):
            line = ""
            for word in paragraph.split():
                candidate = (line + " " + word).strip()
                if line and (
                    len(candidate) > 75 or pdfmetrics.stringWidth(candidate, font, size) > width
                ):
                    result.append(line)
                    line = ""
                while pdfmetrics.stringWidth(word, font, size) > width:
                    end = 1
                    while (
                        end < len(word)
                        and pdfmetrics.stringWidth(word[: end + 1], font, size) <= width
                    ):
                        end += 1
                    split = max(word.rfind("-", 0, end), word.rfind("/", 0, end)) + 1
                    if split < end // 2:
                        split = end
                    result.append(word[:split])
                    word = word[split:]
                line = (line + " " + word).strip()
            if line:
                result.append(line)
        return result

    def tx(self, x, y, text, size=BODY, font="Body", col="ink", align="left", maxw=None):
        text = self.clean(text)
        if maxw and pdfmetrics.stringWidth(text, font, size) > maxw + 0.1:
            raise LayoutError(f"Text does not fit at its print type size: {text!r} ({size} pt)")
        super().tx(x, y, text, size, font, col, align)

    def pill(self, x, y, w, h, text, color, size=PILL):
        super().pill(x, y, w, h, text, color, max(7, size))

    def start_page(self, page, number):
        self.active_page = page
        self.active_number = number
        identity = page.data.get("board_id")
        self.active_board = next((b for b in self.catalog.boards if b["id"] == identity), None)
        self.current_board = self.active_board
        self.diagram_mode = False
        if self.active_board:
            self.thumb_tab(self.active_board, number)
        # Inner margin 54 pt; outer margin 120 pt (90 pt tab + 30 pt clearance).
        self.page_dx = BLEED + (24 if number % 2 else 90)
        self.page_dy = BLEED + 18
        self.c.translate(self.page_dx, self.page_dy)

    def thumb_tab(self, board, number):
        family, name, tint = family_info(board.get("family"))
        index = min(family_index(family), 6)
        uncertain = board["capabilities"].get("identity_validity") != "valid"
        x = BLEED + (TRIM_W - TAB_W if number % 2 else 0)
        y = BLEED + TRIM_H - 40 - (index + 1) * TAB_H
        self.c.saveState()
        self.c.setFillColor(HexColor("#E1E1E1" if uncertain else tint))
        self.c.setStrokeColor(C["muted"])
        self.c.setDash(2, 2) if uncertain else self.c.setDash()
        self.c.rect(
            x - (BLEED if not number % 2 else 0),
            y,
            TAB_W + BLEED,
            TAB_H,
            fill=1,
            stroke=int(uncertain),
        )
        lines = [(line, "Bold", 8.5) for line in self.wrap(board["title"], TAB_W - 12, 8.5, "Bold")]
        lines += [(line, "Body", 8) for line in self.wrap(name, TAB_W - 12, 8, "Body")]
        if uncertain:
            lines.append(("Unvalidated", "Body", 8))
        if len(lines) * 9.5 > TAB_H - 10:
            raise LayoutError(f"Horizontal tab name exceeds margin: {board['id']}")
        for row, (line, font, size) in enumerate(lines):
            self.tx(x + 6, y + TAB_H - 13 - row * 9.5, line, size, font, maxw=TAB_W - 12)
        self.c.restoreState()
        self.tab_report.append(
            {
                "board_id": board["id"],
                "page": number,
                "side": "right" if number % 2 else "left",
                "index": index,
                "unvalidated": uncertain,
                "horizontal": True,
                "font_min": 8,
                "trim_edge": True,
                "box": [x, y, TAB_W, TAB_H],
            }
        )

    def header(self, record):
        self.current_board = self.active_board if hasattr(self, "active_board") else record
        self.used_categories = set()
        self.page_has_high_voltage = False
        self.tx(30, 575, record["title"], TITLE, "Title", maxw=690)
        if record.get("subtitle"):
            self.tx(30, 552.5, record["subtitle"], BODY, "Body", "muted", maxw=690)
        self.c.setStrokeColor(C["line"])
        self.c.line(30, 537.5, 720, 537.5)

    def footer(self, number, total, section=None):
        board = getattr(self, "active_board", None)
        label = (
            family_info(board.get("family"))[1] + " · " + board["title"]
            if board
            else self.catalog.metadata["title"]
        )
        self.c.setStrokeColor(C["line"])
        self.c.line(30, 27.5, 720, 27.5)
        self.tx(30, 12.5, label, BODY, "Body", "muted", maxw=540)
        self.tx(
            720,
            12.5,
            f"{self.catalog.metadata['as_of']} · {number}",
            BODY,
            "Body",
            "muted",
            "right",
        )

    def legend(self, *args, **kwargs):
        self.legend_categories = {item[0] for item in LEGEND}
        if getattr(self, "active_page", None) and self.active_page.kind == "how_read":
            super().legend(*args, **kwargs)

    def reference_line(self, record):
        numbers = self.citations.for_record(record)
        x = 30
        if numbers:
            self.tx(x, 42.5, "References", 8, "Body", "muted")
            x += 43
        for number in numbers:
            label = f"[{number}]"
            width = pdfmetrics.stringWidth(label, "Body", 8) + 5
            self.tx(x, 42.5, label, 8, "Body", "muted")
            self.c.linkRect("", f"source:{number}", (x, 40, x + width, 52), relative=1, thickness=0)
            x += width
        if x > 720:
            raise LayoutError("Reference numbers exceed the footer")

    def pin_references(self, board):
        pass

    def draw_flow(self, placements):
        for line in placements:
            self.tx(line.x, line.y, line.text, line.size, line.font, maxw=line.width)
            if line.url:
                self.c.linkURL(
                    line.url,
                    (line.x, line.y - 2, line.x + line.width, line.y + line.size),
                    relative=1,
                    thickness=0,
                )

    def opener_page(self, page, number, total):
        board = page.data["board"]
        self.header(
            {
                "title": board["title"],
                "subtitle": status(board)
                if page.data.get("pending")
                else board.get("subtitle", ""),
            }
        )
        photo = self.photos.get(board["id"])
        box = page.data.get("photo_box", (30, 325, 350, 187.5))
        if photo:
            image_panel = box
            if photo.get("identity_disclosure"):
                image_panel = (box[0], box[1] + 20, box[2], box[3] - 20)
                self.tx(
                    box[0],
                    box[1] + 5,
                    photo["identity_disclosure"],
                    BODY,
                    "Italic",
                    "muted",
                    maxw=box[2],
                )
            frame = photo_frame(photo, image_panel)
            validate_photo(photo, ImageReader(photo["path"]).getSize(), frame)
            self.picture(photo["path"], *frame, metadata=photo)
            self.photo_annotations(photo, image_panel)
            credit = photo.get("credit") or "Manufacturer photograph"
            self.tx(box[0], box[1] - 12, credit, 8, "Body", "muted", maxw=box[2])
            if photo.get("url"):
                self.c.linkURL(
                    photo["url"],
                    (box[0], box[1] - 14, box[0] + box[2], box[1]),
                    relative=1,
                    thickness=0,
                )
        else:
            self.c.setStrokeColor(C["line"])
            self.c.rect(*box, fill=0, stroke=1)
            self.tx(
                box[0] + box[2] / 2,
                box[1] + box[3] / 2,
                "Photograph board markings and both faces",
                BODY,
                "Body",
                "muted",
                "center",
            )
        self.draw_flow(page.data.get("notes_placements", ()))
        for plan in page.data.get("capability_plans", ()):
            draw_capabilities(self, plan)
        self.reference_line(board)
        self.footer(number, total)
        self.c.showPage()

    def photo_annotations(self, photo, box):
        if not photo.get("landmarks") and not photo.get("pixels_per_mm"):
            return
        transform = validate_photo(
            photo, ImageReader(photo["path"]).getSize(), photo_frame(photo, box)
        )
        landmarks = [Landmark(**item) for item in photo.get("landmarks", [])]
        calls = layout_callouts(
            transform,
            landmarks,
            panel=box,
            measure_text=lambda text: pdfmetrics.stringWidth(text, "Body", PILL),
            font_size=PILL,
        )
        for call in calls:
            self.c.setStrokeColor(C["ink"])
            self.c.setFillColor(C["gold"] if call.kind == "pin1" else C["ink"])
            ax, ay = call.anchor
            if call.kind == "pin1":
                self.c.rect(ax - 3, ay - 3, 6, 6, fill=1, stroke=1)
            else:
                self.c.circle(ax, ay, 2, fill=1, stroke=0)
            for start, end in zip(call.leader, call.leader[1:]):
                self.c.line(*start, *end)
            x, y, w, h = call.label_box
            self.tx(x, y + (h - PILL) / 2, call.label, PILL, maxw=w)
        if photo.get("pixels_per_mm"):
            bar = scale_bar(
                transform,
                photo["pixels_per_mm"],
                photo.get("scale_length_mm", 10),
                (box[0], box[1] + 5),
                box,
            )
            self.c.line(*bar.start, *bar.end)
            self.tx(bar.start[0], bar.start[1] + 5, f"{bar.length_mm:g} mm", PILL)

    def board_page(self, board, number, total):
        record = board.get("board", board)
        self.header(record)
        self.current_board = record
        lines = self.wrap(record.get("orientation", ""), 690, 9, "Body")
        if len(lines) > 2:
            raise LayoutError("Orientation exceeds figure heading")
        for row, line in enumerate(lines):
            self.tx(30, 526 - row * 11, line, 9, "Body", "muted", maxw=690)
        if record["layout"] in {"dual", "header"}:
            draw_dual(self, record)
        elif record["layout"] == "connectors":
            self.connectors_page(record)
        else:
            self.pads_page(record)
        self.reference_line(record)
        self.footer(number, total)
        self.c.showPage()

    def pads_page(self, board):
        diagram = board["pad_diagram"]
        self.c.saveState()
        self.c.translate(80, 0)
        super().pads_page(board | {"pad_diagram": diagram | {"caption": ""}})
        self.c.restoreState()
        anchors = {
            p["contact_id"]: (
                80 + diagram["origin"][0] + p["x"] * diagram["scale"],
                diagram["origin"][1] + p["y"] * diagram["scale"],
            )
            for p in board["pads"]
        }
        for i, pin in enumerate(board["pads"]):
            if pin.get("functions"):
                y = 135 - i * 13
                if y < 65:
                    raise LayoutError("Pad function list exceeds its reserved region")
                self.tx(30, y, pin["pin"] + " · " + pin["functions"], 9, "Body", maxw=690)
            record_functions(self, board, pin)
        draw_callouts(self, board, anchors, center=(560, 440, 160, 160))

    def connectors_page(self, board):
        """Measured connector headings and orientation above unchanged contact pills."""
        width = 330
        anchors = {}
        routes = {}
        for index, connector in enumerate(board["connectors"]):
            x = 30 + index % 2 * 360
            y = 447.5 - index // 2 * 200
            self.diagram_mode = False
            for line in self.wrap(connector["name"], width, 12, "Bold"):
                self.tx(x, y, line, 12, "Bold")
                y -= 16
            if connector.get("orientation"):
                for line in self.wrap(connector["orientation"], width, 8, "Body"):
                    self.tx(x, y, line, 8, "Body", "muted")
                    y -= 11
            y -= 10
            left, right = connector.get("left", []), connector.get("right", [])
            if right:
                self.tx(x, y, "Left", BODY, "Bold", "muted")
                self.tx(x + width / 2 + 5, y, "Right", BODY, "Bold", "muted")
                y -= 20
                for row in range(max(len(left), len(right))):
                    for pins, xx in ((left, x), (right, x + width / 2 + 5)):
                        if row >= len(pins):
                            continue
                        pin = pins[row]
                        yy = y - row * 29
                        if yy < 80:
                            raise LayoutError("Connector contacts exceed diagram region")
                        anchors[pin["contact_id"]] = (xx + 13.5, yy + 14)
                        routes[pin["contact_id"]] = xx - 7
                        self.pill(xx, yy - 3, 27, 17, pin["pin"], "digital")
                        self.contact_pill(
                            pin,
                            xx + 33,
                            yy - 3,
                            width / 2 - 40,
                            17,
                            pin["gpio"],
                            self.category(pin["gpio"]),
                            PILL,
                        )
                        lines = self.wrap(pin.get("functions", ""), width / 2 - 5, 7.5, "Body")
                        if len(lines) > 1:
                            raise LayoutError("Paired connector function exceeds row")
                        for line in lines:
                            self.tx(xx, yy - 12, line, 7.5, "Body", maxw=width / 2 - 5)
                        record_functions(self, board, pin)
            else:
                for row, pin in enumerate(left):
                    yy = y - row * 45
                    if yy < 100:
                        raise LayoutError("Connector contacts exceed diagram region")
                    anchors[pin["contact_id"]] = (x + 15, yy + 16)
                    routes[pin["contact_id"]] = x - 7
                    self.pill(x, yy - 2, 30, 18, pin["pin"], "digital")
                    self.contact_pill(
                        pin, x + 36, yy - 2, 76, 18, pin["gpio"], self.category(pin["gpio"]), PILL
                    )
                    self.tx(x, yy - 17.5, pin.get("functions", ""), BODY, maxw=width)
                    record_functions(self, board, pin)
        draw_callouts(self, board, anchors, center=(560, 160, 160, 65), routes=routes)
        self.diagram_mode = False

    def chapter_details(self, page, number, total):
        self.header({"title": page.title, "subtitle": page.data["board"].get("subtitle", "")})
        if page.kind == "pending":
            self.tx(30, 520, status(page.data["board"]), SECTION, "Bold")
        self.draw_flow(page.data.get("placements", ()))
        self.footer(number, total)
        self.c.showPage()

    def record_review(self, record, x, y, width):
        board = self.active_board or record
        cap = board.get("capabilities", {})
        state = (
            "Valid" if cap.get("pinout_validity", cap.get("status")) == "valid" else "Unvalidated"
        )
        self.tx(
            x,
            y,
            f"Record review: {cap.get('verified', 'Unvalidated')} · {state}",
            BODY,
            "Body",
            "muted",
            maxw=width,
        )

    def reading_page(self, page, number, total):
        self.header({"title": "How to read this atlas"})
        blocks = [
            (
                "Navigation",
                [
                    "Contents and matrix page numbers link to board chapters. Reference numbers link to the citations index.",
                    "P: pinout pending. I: identity unvalidated. A pending map contains known board facts without inferred contacts.",
                ],
            ),
            (
                "Contacts",
                [
                    "Pin 1 is marked by a square pad and leader. Contact numbers and GPIO names are separate identifiers.",
                    "Outlined supplies can carry 5 V or more. Their figure callout states the limit; GPIO limits are independent.",
                    "Pin diagrams are not to scale. Photograph views and connector landmarks identify orientation.",
                ],
            ),
            (
                "Comparison key",
                [
                    "An en dash means absent; ? means unvalidated. Filled and empty dots mean present and absent. Radio columns describe hardware support.",
                    "USB: FS = 12 Mbit/s; HS = 480 Mbit/s; SS = SuperSpeed. OTG supports host and device. Serial/JTAG and UART bridges have fixed roles.",
                    "ADC values give exposed input count, resolution and measurement range. Qualifications state shared connections and operating conditions.",
                ],
            ),
            (
                "Power and memory",
                [
                    "Charger means a fitted rechargeable-cell charger; cell input is a supply connection; RTC is clock backup only.",
                    MEMORY_UNITS_NOTE,
                ],
            ),
        ]
        for col, groups in enumerate((blocks[:2], blocks[2:])):
            x, y = 30 + col * 355, 510
            for heading, paragraphs in groups:
                self.tx(x, y, heading, SECTION, "Bold")
                y -= 25
                for paragraph in paragraphs:
                    for line in self.wrap(paragraph, 335, BODY, "Text"):
                        self.tx(x, y, line, BODY, "Text")
                        y -= 15
                    y -= 10
                y -= 10
                if y < 90:
                    raise LayoutError("Reading key exceeds its text region")
        self.show_chapter_legend = True
        self.legend(x=30, y=65, width=690)
        self.show_chapter_legend = False
        self.footer(number, total)
        self.c.showPage()

    def chapter_contents(self, page, number, total):
        entries = list(self.chapter_report)
        source_pages = [
            (key, value) for key, value in self.page_numbers.items() if key.startswith("citations:")
        ]
        if source_pages:
            source_pages.sort(key=lambda item: item[1])
            entries.append(
                {
                    "title": "Citations",
                    "start": source_pages[0][1],
                    "end": source_pages[-1][1],
                    "key": source_pages[0][0],
                }
            )
        rows = max(1, (len(entries) + 1) // 2)
        pitch = min(22.5, ((510 - 65) / max(1, rows - 1)) // 2.5 * 2.5)
        if pitch < 15:
            raise LayoutError("Contents exceed two columns at the minimum body leading")
        self.header({"title": "Contents", "subtitle": self.catalog.metadata["title"]})
        for i, chapter in enumerate(entries):
            col, row = divmod(i, rows)
            x, y = 30 + col * 355, 510 - row * pitch
            title = chapter["title"]
            page_range = (
                str(chapter["start"])
                if chapter["start"] == chapter["end"]
                else f"{chapter['start']}–{chapter['end']}"
            )
            range_width = pdfmetrics.stringWidth(page_range, "Bold", BODY)
            self.tx(x, y, title, BODY, "Body", maxw=335 - range_width - 12)
            self.tx(x + 335, y, page_range, BODY, "Bold", align="right")
            self.c.linkRect(
                "", chapter["key"], (x, y - 4, x + 335, y + 12), relative=1, thickness=0
            )
        self.footer(number, total)
        self.c.showPage()

    def family_page(self, page, number, total):
        """Measured photographic member index with separately grouped family facts."""
        from math import ceil

        family = page.data["family"]
        members = [item for item in self.chapter_report if item["family"] == family]
        facts = page.data.get("facts", ())
        full_width = len(facts) <= 1
        gallery_x, gallery_width = 30, 690 if full_width else 315
        gallery_top, gallery_bottom = 515, 65
        fact_lines = []
        if full_width:
            for fact in facts:
                lines = self.wrap(fact["text"], 680, 10, "Text")
                for text in lines:
                    fact_lines.append((40, gallery_top, text, 680))
                    gallery_top -= 14
                gallery_top -= 12
        else:
            fact_lines = [
                (line.x, line.y, line.text, line.width) for line in page.data["placements"]
            ]
        columns = min(3, max(1, len(members))) if full_width else (2 if len(members) > 5 else 1)
        rows = max(1, ceil(len(members) / columns))
        gap = 12
        card_width = (gallery_width - (columns - 1) * gap) / columns
        card_height = (gallery_top - gallery_bottom - (rows - 1) * gap) / rows
        if card_height < 76:
            raise LayoutError("Family member photographs and names exceed the divider panel")
        cards = []
        for index, member in enumerate(members):
            col, row = index % columns, index // columns
            x = gallery_x + col * (card_width + gap)
            top = gallery_top - row * (card_height + gap)
            photo = self.photos.get(member["board_id"])
            title_lines = self.wrap(member["title"], card_width - 30, 9, "Body")
            credit = photo.get("credit") or "Manufacturer photograph" if photo else ""
            credit_lines = self.wrap(credit, card_width, 8, "Body") if credit else []
            disclosure = photo.get("identity_disclosure", "") if photo else ""
            disclosure_lines = self.wrap(disclosure, card_width, 8, "Body") if disclosure else []
            label_height = (
                len(title_lines) * 11 + (len(credit_lines) + len(disclosure_lines)) * 10 + 8
            )
            image_height = card_height - label_height
            if len(title_lines) > 3 or image_height < 32:
                raise LayoutError("Family member name and photo do not fit the divider card")
            for text in title_lines:
                if pdfmetrics.stringWidth(text, "Body", 9) > card_width - 30:
                    raise LayoutError("Family member name does not fit at the print type size")
            cards.append(
                (member, photo, x, top, image_height, title_lines, credit_lines, disclosure_lines)
            )
        self.header({"title": family_info(family)[1]})
        for x, y, text, width in fact_lines:
            self.tx(x, y, text, 10, "Text", maxw=width)
        if not full_width:
            seen = set()
            for line in page.data["placements"]:
                if line.unit_id not in seen:
                    self.tx(line.x - 10, line.y, "•", 10, "Body")
                    seen.add(line.unit_id)
        for (
            member,
            photo,
            x,
            top,
            image_height,
            title_lines,
            credit_lines,
            disclosure_lines,
        ) in cards:
            image_box = (x, top - image_height, card_width, image_height)
            if photo:
                frame = photo_frame(photo, image_box)
                validate_photo(photo, ImageReader(photo["path"]).getSize(), frame)
                self.picture(photo["path"], *frame, metadata=photo)
            else:
                self.tx(
                    x + card_width / 2,
                    top - image_height / 2,
                    "Photo unavailable",
                    8,
                    "Body",
                    "muted",
                    "center",
                )
            y = top - image_height - 11
            for index, text in enumerate(title_lines):
                self.tx(x, y, text, 9, "Body", maxw=card_width - 30)
                if index == 0:
                    self.tx(x + card_width, y, str(member["start"]), 9, "Bold", align="right")
                y -= 11
            for text in credit_lines + disclosure_lines:
                self.tx(x, y, text, 8, "Body", "muted", maxw=card_width)
                y -= 10
            self.c.linkRect(
                "",
                member["key"],
                (x, top - card_height, x + card_width, top),
                relative=1,
                thickness=0,
            )
        self.reference_line({"id": "family:" + str(family)})
        self.footer(number, total)
        self.c.showPage()

    def matrix_page(self, page, number, total):
        self.header({"title": page.title})
        boards = page.data["boards"]
        exceptions = {
            b["id"]: (
                ""
                if b["status"] == "mapped"
                else "P"
                if b["capabilities"]["identity_validity"] == "valid"
                else "I"
            )
            for b in boards
        }
        region = Region(30, 520, 690, 50)
        if page.data["table"] == "overview":
            plan = plan_overview(
                self,
                boards,
                region,
                chapter_numbers=self.chapter_numbers,
                exceptions=exceptions,
                size=9,
                row_height=11,
            )
        else:
            columns = comparison_columns(page.data["table"], boards, width=690)
            plan = plan_matrix(
                self,
                boards,
                columns,
                region,
                chapter_numbers=self.chapter_numbers,
                exceptions=exceptions,
                size=9,
                row_height=11,
                family_width=100,
                family_gap=4,
            )
        draw_table(self, plan)
        self.footer(number, total)
        self.c.showPage()
