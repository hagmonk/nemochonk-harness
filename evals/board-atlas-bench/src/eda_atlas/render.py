"""Vector PDF layouts; all board identities, contacts and capabilities come from data."""

from __future__ import annotations

import math
import re

from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics

from .matrix import status

W, H = 792, 612
C = {
    k: HexColor(v)
    for k, v in {
        "ink": "#172F3D",
        "muted": "#526978",
        "line": "#DDE5E9",
        "pale": "#F3F6F7",
        "pcb": "#193F38",
        "gold": "#D0A851",
        "digital": "#256BA8",
        "gpio": "#537F30",
        "analog": "#BE522B",
        "i2c": "#007C74",
        "uart": "#586C80",
        "spi": "#7651AA",
        "ground": "#252D32",
        "power": "#C4373D",
        "control": "#6B6675",
        "nc": "#9AABB4",
        "other": "#526978",
    }.items()
}
LEGEND = (
    ("digital", "Pin identifier", 68),
    ("gpio", "GPIO", 46),
    ("analog", "Analog", 52),
    ("i2c", "I2C", 40),
    ("uart", "UART", 48),
    ("spi", "SPI", 37),
    ("ground", "GND", 46),
    ("power", "Power", 54),
    ("control", "Control", 59),
    ("other", "Other signal/function", 98),
    ("nc", "NC", 38),
)


class LayoutError(ValueError):
    """A record cannot fit the verified print layout without loss."""


class Renderer:
    def clean(self, v):
        s = str(v or "")
        for a, b in {
            "→": "->",
            "µ": "u",
            "×": "x",
            "Ω": "ohm",
            "‑": "-",
            "’": "'",
            "“": '"',
            "”": '"',
            "²": "2",
            "⁺": "+",
            "−": "-",
            "…": "...",
        }.items():
            s = s.replace(a, b)
        return s

    def tx(self, x, y, s, size=9, font="Body", col="ink", align="left", maxw=None):
        s = self.clean(s)
        if maxw:
            while pdfmetrics.stringWidth(s, font, size) > maxw and size > 6.2:
                size -= 0.2
            if pdfmetrics.stringWidth(s, font, size) >= maxw + 0.5:
                raise LayoutError(f"Text does not fit: {s!r} in {maxw} pt")
        self.c.setFont(font, size)
        self.c.setFillColor(C.get(col, col))
        getattr(
            self.c,
            {"left": "drawString", "center": "drawCentredString", "right": "drawRightString"}[
                align
            ],
        )(x, y, s)

    def wrap(self, s, width, size=8, font="Body"):
        out = []
        for para in self.clean(s).split("\n"):
            buf = ""
            for w in para.split():
                q = (buf + " " + w).strip()
                if pdfmetrics.stringWidth(q, font, size) > width and buf:
                    out.append(buf)
                    buf = w
                else:
                    buf = q
            if buf:
                out.append(buf)
        return out

    def paragraph(self, x, y, s, width, size=8, leading=10.5, col="ink"):
        for line in self.wrap(s, width, size):
            self.tx(x, y, line, size, col=col)
            y -= leading
        return y

    def category(self, g):
        s = self.clean(g).upper().replace(" ", "")
        if "GND" in s or s in ("VSS", "AGND"):
            return "ground"
        if s in ("NC", "N/C", "NOTCONNECTED", "-"):
            return "nc"
        if re.search("EN$|RESET|RUN|BOOT|RST|SWD|SWCLK|AREF|REF|REC|SWITCH", s):
            return "control"
        if re.search(
            "VBUS|VDD|VCC|VSYS|VBAT|BAT\\+|1V8|^CORE$|3V3|3V$|3\\.3V|5V|5\\.0V|^RAW$|^VIN$|^BAT$", s
        ):
            return "power"
        if s.startswith(("SDA", "SCL")):
            return "i2c"
        if s in ("TX", "RX"):
            return "uart"
        if s.startswith(("GPIO", "GP", "P0.", "P1.", "PA", "PB", "PD")):
            return "gpio"
        if "ADC" in s:
            return "analog"
        return "other"

    def funccat(self, s):
        u = s.upper()
        if "ADC" in u or "AIN" in u or re.match("A\\d", u):
            return "analog"
        if "I2C" in u or u.startswith(("SDA", "SCL")):
            return "i2c"
        if "SPI" in u or u in ["MOSI", "MISO", "SCK", "CS"]:
            return "spi"
        if "UART" in u or u in ["TX", "RX"]:
            return "uart"
        if "BOOT" in u or "RESET" in u or "STRAP" in u:
            return "control"
        return "other"

    def pill(self, x, y, w, h, s, col, size=8):
        if col not in {item[0] for item in LEGEND}:
            raise LayoutError(f"Pill category has no legend: {col}")
        self.used_categories = getattr(self, "used_categories", set()) | {col}
        self.c.setFillColor(white if col == "other" else C[col])
        self.c.setStrokeColor(C[col])
        self.c.setLineWidth(0.6)
        self.c.roundRect(x, y, w, h, 3, fill=1, stroke=int(col == "other"))
        text_color = "ink" if col in ("other", "nc") else white
        self.tx(
            x + w / 2, y + (h - size) / 2 + 1.2, s, size, "Bold", text_color, "center", maxw=w - 7
        )

    def funcs(self, p, limit=2):
        s = self.clean(p.get("functions", "")).replace("Digital I/O", "").replace("digital I/O", "")
        s = s.replace("Comparator AIN", "AIN").replace("Timer1 capture ICP1", "ICP1").strip(" ·|")
        s = (
            s.replace("ADC1_CH", "ADC1.")
            .replace("ADC2_CH", "ADC2.")
            .replace("ADC1 CH", "ADC1.")
            .replace("ADC2 CH", "ADC2.")
            .replace("GPIO", "IO")
        )
        parts = [v.strip() for v in s.split("/") if v.strip()]
        parts = [
            x
            for x in parts
            if not any(
                k in x.lower()
                for k in [
                    "regulated",
                    "regulator",
                    "ground",
                    "supply",
                    "output",
                    "input",
                    "rail",
                    "maximum",
                    "default enabled",
                    "reset:",
                ]
            )
        ]
        return parts[:limit]

    def contact_pill(self, p, x, y, w, h, s, col, size=8):
        """Keep a visible route from a condensed contact to its complete record."""
        self.pill(x, y, w, h, s, col, size)
        if self.high_voltage(p):
            self.page_has_high_voltage = True
            self.supply_outline(x, y, w, h)
        board = getattr(self, "current_board", None)
        if not board:
            return
        ref = getattr(self, "pin_detail_refs", {}).get(board["id"], {}).get(p["contact_id"])
        if ref:
            self.tx(x + w + 1, y + h / 2 - 1.5, "+", 7, "Bold")
            self.c.linkRect("", ref["key"], (x, y, x + w + 6, y + h), relative=1, thickness=0)

    @staticmethod
    def high_voltage(contact):
        return any((contact.get(key) or 0) >= 5 for key in ("voltage_nominal", "voltage_max"))

    def supply_outline(self, x, y, w, h):
        """A black outer rectangle survives monochrome printing of the rail cue."""
        self.c.saveState()
        self.c.setStrokeColor(C["ink"])
        self.c.setLineWidth(1.2)
        self.c.rect(x - 1.5, y - 1.5, w + 3, h + 3, stroke=1, fill=0)
        self.c.restoreState()

    def pin_references(self, board):
        refs = getattr(self, "pin_detail_refs", {}).get(board["id"], {})
        if not refs:
            return
        pages = sorted({number for ref in refs.values() for number in ref["pages"]})
        label = "+ Full pin functions and qualifications: p. " + ", ".join(map(str, pages))
        self.tx(30, 78, label, 7, col="muted", maxw=528)

    def footer(self, n, total, section):
        self.c.setStrokeColor(C["line"])
        self.c.setLineWidth(0.6)
        self.c.line(30, 29, 762, 29)
        edition = self.catalog.metadata["as_of"]
        self.tx(
            30, 16, f"BOARD PINOUT ATLAS  /  {edition}  /  {section.upper()}", 7, "Bold", "muted"
        )
        self.tx(762, 16, f"{n:02d} / {total:02d}", 8, "Bold", "muted", "right")

    def legend(self, x=30, y=55, width=528, categories=None, show_contacts=True, show_voltage=True):
        start = x
        entries = [item for item in LEGEND if categories is None or item[0] in categories]
        self.legend_categories = {item[0] for item in entries}
        if show_contacts:
            entries.append(("contacts", "Pad / square pin 1", 112))
        if show_voltage:
            entries.append(("voltage", "5 V+ domain", 78))
        for name, label, span in entries:
            if x + span > start + width:
                x, y = start, y - 14
            self.c.setLineWidth(0.6)
            if name == "contacts":
                self.c.setFillColor(C["gold"])
                self.c.circle(x + 4, y + 4, 4, fill=1, stroke=0)
                self.c.rect(x + 13, y, 8, 8, fill=1, stroke=0)
                text_x = x + 25
            else:
                color = "power" if name == "voltage" else name
                self.c.setFillColor(white if color == "other" else C[color])
                self.c.setStrokeColor(C[color])
                self.c.roundRect(x, y, 8, 8, 2, fill=1, stroke=int(color == "other"))
                if name == "voltage":
                    self.supply_outline(x, y, 8, 8)
                text_x = x + 12
            self.tx(text_x, y, label, 6.7, col="muted")
            x += span

    def photo_panel(self, b, x=584, y=317, w=178, h=140):
        m = self.photos.get(b["id"])
        self.tx(x, y + h + 8, "BOARD IDENTIFICATION", 8, "Bold", "muted")
        self.c.setFillColor(white)
        self.c.setStrokeColor(C["line"])
        self.c.roundRect(x, y, w, h, 5, fill=1, stroke=1)
        if not m:
            self.tx(x + w / 2, y + h / 2, "Photograph unavailable", 9, col="muted", align="center")
            return y - 28
        self.picture(m["path"], x + 6, y + 7.5, w - 12, h - 15, metadata=m)
        cap = m.get("caption", m.get("credit", "Manufacturer photograph"))
        cap = cap.replace("manufacturer", "Manufacturer")
        return self.paragraph(x, y - 12, cap, w, 6.7, 8.5, col="muted") - 12

    def picture(self, path, x, y, w, h, metadata=None):
        """Place an original-pixel crop, then rotate clockwise and contain-fit it."""
        m = metadata or {}
        im = ImageReader(path)
        iw, ih = im.getSize()
        box = m.get("viewport", [0, 0, iw, ih])
        l, t, r, bt = box
        if not (0 <= l < r <= iw and 0 <= t < bt <= ih):
            raise LayoutError("Photograph viewport outside image bounds")
        vw, vh = (r - l, bt - t)
        rotation = m.get("rotate", 0)
        if rotation not in (0, 90, 180, 270):
            raise LayoutError("Photograph rotation must be 0, 90, 180 or 270 clockwise degrees")
        rw, rh = (vh, vw) if rotation % 180 else (vw, vh)
        scale = min(w / rw, h / rh)
        dw, dh = (rw * scale, rh * scale)
        xx = x + (w - dw) / 2
        yy = y + (h - dh) / 2
        self.c.saveState()
        clip = self.c.beginPath()
        clip.rect(xx, yy, dw, dh)
        self.c.clipPath(clip, stroke=0, fill=0)
        self.c.translate(xx + dw / 2, yy + dh / 2)
        self.c.rotate(-rotation)
        self.c.drawImage(
            im,
            -(l + vw / 2) * scale,
            -(ih - bt + vh / 2) * scale,
            iw * scale,
            ih * scale,
            mask="auto",
        )
        self.c.restoreState()

    def side_notes(self, b, y):
        x = 584
        width = 178
        sources = b.get("sources", [])
        source_y = 43 + len(sources) * 9 + 24
        chunks = [
            ("WIRING & BOOT", list(b.get("notes", []))),
            ("OTHER CONNECTIONS", list(b.get("extras", []))),
        ]

        leading, size = 10.1, 7.8
        full_height = sum(
            16 + sum(len(self.wrap(text, width, size)) * leading + 5 for text in values)
            for _, values in chunks
            if values
        )
        # Reserve continuation space only when content really needs another page.
        floor = source_y + 16
        needs_continuation = full_height > y - floor
        floor += 22 if needs_continuation else 0
        removed, topics = [], []
        stopped = False
        for label, values in chunks:
            if not values:
                continue
            first_lines = len(self.wrap(values[0], width, size))
            minimum_lines = first_lines if first_lines <= 3 else 2
            if not stopped and y - floor >= 16 + minimum_lines * leading + 5:
                self.tx(x, y, label, 8, "Bold", "muted")
                y -= 16
            else:
                stopped = True
            for value in values:
                lines = self.wrap(value, width, size)
                count = 0 if stopped else max(0, int((y - floor - 5 + 1e-6) / leading))
                if count >= len(lines):
                    y = self.paragraph(x, y, value, width, size, leading) - 5
                    continue
                # A partial paragraph uses the spare space while retaining source
                # order. Avoid a single orphan line on either side of the split.
                if count >= 2 and len(lines) >= 4:
                    count = min(count, len(lines) - 2)
                    for line in lines[:count]:
                        self.tx(x, y, line, size)
                        y -= leading
                    y -= 5
                else:
                    count = 0
                removed.append(" ".join(lines[count:]))
                topics.append(label)
                stopped = True
        if removed:
            self.overflow[b["id"]] = {"title": b["title"], "notes": removed}
            ref = getattr(self, "note_detail_refs", {}).get(b["id"])
            if not getattr(self, "planning", True) and ref is None:
                raise LayoutError(f"{b['id']}: missing board-note continuation reference")
            number = ref["page"] if ref else "00"
            subject = "Wiring & connections" if "WIRING & BOOT" in topics else "Other connections"
            remainder = (
                "1 note continues" if len(removed) == 1 else f"{len(removed)} notes continue"
            )
            text = f"{subject}: {remainder} on p. {number}."
            self.paragraph(x, y, text, width, 7, 9)
            if ref:
                self.c.linkRect(
                    "", ref["key"], (x, y - 18, x + width, y + 8), relative=1, thickness=0
                )
        else:
            self.overflow.pop(b["id"], None)
        sy = source_y
        self.record_review(b, x, sy, width)
        sy -= 12
        self.tx(x, sy, "PINOUT SOURCES", 6.8, "Bold", "muted")
        sy -= 12
        for i, src in enumerate(sources, 1):
            label = self.short_label(src.get("short", src["title"]), width - 14, 6.4)
            self.tx(x, sy, f"{i}. {label}", 6.4, col="muted")
            self.c.linkURL(src["url"], (x, sy - 2, x + width, sy + 7), relative=1, thickness=0)
            sy -= 9
        photo = self.photos[b["id"]]
        self.tx(x, sy, "Photo source", 6.4, col="muted")
        self.c.linkURL(photo["url"], (x, sy - 2, x + width, sy + 7), relative=1, thickness=0)

    def header(self, b):
        self.current_board = b if b.get("capabilities") else None
        self.used_categories = set()
        self.page_has_high_voltage = False
        self.c.setFillColor(C["ink"])
        self.c.rect(0, 602, W, 10, fill=1, stroke=0)
        self.tx(30, 576, b["title"], 26, "Title", maxw=732)
        self.tx(30, 557, b.get("subtitle", ""), 9, col="muted", maxw=732)
        self.c.setStrokeColor(C["line"])
        self.c.line(30, 544, 762, 544)
        if b.get("capabilities"):
            cap = b["capabilities"]["compact"]
            fields = [
                ("wifi", "Wi-Fi gen"),
                ("bluetooth", "Bluetooth"),
                ("radio_802154", "802.15.4"),
                ("usb", "USB"),
                ("adc", "ADC access"),
                ("battery", "Battery"),
            ]
            for i, (key, label) in enumerate(fields):
                x = 30 + i % 3 * 244
                y = 532 - i // 3 * 14
                self.tx(x, y, label, 7.5, "Bold", col="muted")
                value = cap[key] or "Unvalidated"
                if key == "wifi" and "/" in value:
                    value += " GHz"
                self.tx(x + 58, y, value, 7.9, maxw=179)
            self.c.line(30, 508, 762, 508)
            self.tx(
                30,
                495,
                b.get("electrical", {}).get(
                    "statement", "GPIO logic voltage and 5 V tolerance: Unvalidated."
                ),
                7.4,
                "Bold",
                maxw=732,
            )
            return self.paragraph(30, 481, b.get("orientation", ""), 528, 7.6, 9.5, col="muted")
        return self.paragraph(30, 530, b.get("orientation", ""), 732, 8, 10, col="muted")

    def diagram(self, b, top=428):
        self.current_board = b
        L, R = (b.get("left", []), b.get("right", []))
        offset = b.get("right_offset", 0)
        n = max(len(L), len(R) + offset)
        compact = b.get("layout") == "header"
        if b.get("top"):
            top = 388
            self.top_strip(
                b["top"], 30, 430, 528, "Top edge · left to right", b.get("pin1_contacts", [])
            )
        minbottom = 97
        if b.get("bottom"):
            minbottom = 257
        dy = min(28, (top - minbottom) / max(1, n - 1))
        if dy < 14:
            raise LayoutError(f"{b['id']}: too many contacts for a readable board sheet")
        if compact:
            bx, bw = (276, 36)
            leftedge = 282
            rightedge = 306
        else:
            bx, bw = (241, 106)
            leftedge = bx
            rightedge = bx + bw
        by = top - (n - 1) * dy - 15
        h = (n - 1) * dy + 36
        self.c.setFillColor(C["ground"] if compact else C["pcb"])
        self.c.roundRect(bx, by, bw, h, 5, fill=1, stroke=0)
        if not compact:
            if not b.get("top"):
                tag = b.get("connector", "")
                if not tag:
                    o = b.get("orientation", "").upper()
                    tag = (
                        "ANT"
                        if "ANTENNA AT TOP" in o
                        else "USB"
                        if "USB" in o
                        else "NOTCH"
                        if "NOTCH" in o
                        else "TOP"
                    )
                if tag in ("USB", "USB-C"):
                    self.c.setFillColor(HexColor("#E4E7E8"))
                    self.c.roundRect(bx + 30, top + 7, bw - 60, 21, 3, fill=1, stroke=0)
                    self.tx(bx + bw / 2, top + 14, tag, 7, "Bold", "muted", "center")
                elif tag == "NOTCH":
                    self.c.setFillColor(white)
                    self.c.circle(bx + bw / 2, by + h, 8, fill=1, stroke=0)
                else:
                    self.tx(
                        bx + bw / 2,
                        top + 9,
                        {"TOP": "Top", "ANT": "Antenna"}.get(tag, tag),
                        7,
                        "Bold",
                        white,
                        "center",
                    )
            self.c.setFillColor(HexColor("#26312F"))
            self.c.roundRect(bx + 16, by + h / 2 - 31, bw - 32, 62, 3, fill=1, stroke=0)
            self.tx(bx + bw / 2, by + h / 2 + 6, "Pin layout", 8, "Bold", white, "center")
            view = b["orientation"].split(";", 1)[0].split(".", 1)[0]
            self.tx(bx + bw / 2, by + h / 2 - 8, view, 7, "Bold", white, "center", maxw=bw - 12)
            self.tx(bx + bw / 2, by + h / 2 - 20, "not to scale", 6.5, "Body", white, "center")
        for side, pins in [("left", L), ("right", R)]:
            for i, p in enumerate(pins):
                yy = top - (i + (offset if side == "right" else 0)) * dy
                edge = leftedge if side == "left" else rightedge
                g = self.clean(p["gpio"])
                pin = self.clean(p["pin"]).replace(" / ", "/")
                col = self.category(g)
                self.c.setFillColor(C["gold"])
                if p["contact_id"] in b.get("pin1_contacts", []):
                    self.c.rect(edge - 4.4, yy - 4.4, 8.8, 8.8, fill=1, stroke=0)
                else:
                    self.c.circle(edge, yy, 4.4, fill=1, stroke=0)
                self.c.setFillColor(C["ground"])
                self.c.circle(edge, yy, 2, fill=1, stroke=0)
                if compact:
                    if side == "left":
                        px, gx, fx = (240, 169, 30)
                    else:
                        px, gx, fx = (323, 365, 438)
                    fw = 127 if side == "left" else 120
                else:
                    if side == "left":
                        px, gx, fx = (194, 125, 30)
                    else:
                        px, gx, fx = (361, 403, 472)
                    fw = 88 if side == "left" else 86
                ph = min(16, dy - 3)
                self.pill(px, yy - ph / 2, 35, ph, pin, "digital", 8)
                self.contact_pill(p, gx, yy - ph / 2, 63, ph, g, col, 8)
                ff = self.funcs(p, 3 if dy >= 28 else 2)
                if ff:
                    if len(ff) == 3:
                        for j, f in enumerate(ff):
                            self.pill(fx, yy + 4.5 - j * 9, fw, 8.3, f, self.funccat(f), 6.2)
                    elif len(ff) == 2:
                        if all(pdfmetrics.stringWidth(f, "Bold", 6.7) < fw / 2 - 7 for f in ff):
                            for j, f in enumerate(ff):
                                self.pill(
                                    fx + j * (fw / 2 + 0.5),
                                    yy - ph / 2,
                                    fw / 2 - 0.5,
                                    ph,
                                    f,
                                    self.funccat(f),
                                    6.7,
                                )
                        else:
                            tall = min(dy - 4, 24)
                            hh = (tall - 1) / 2
                            fs = 7 if hh > 10 else 6.2
                            for j, f in enumerate(ff):
                                self.pill(
                                    fx,
                                    yy - tall / 2 + (1 - j) * (hh + 1),
                                    fw,
                                    hh,
                                    f,
                                    self.funccat(f),
                                    fs,
                                )
                    else:
                        self.pill(fx, yy - ph / 2, fw, ph, ff[0], self.funccat(ff[0]), 7)
                self.c.setStrokeColor(C["line"])
                self.c.setLineWidth(0.6)
                if side == "left":
                    self.c.line(px + 35, yy, edge - 5, yy)
                else:
                    self.c.line(edge + 5, yy, px, yy)
        if compact:
            self.tx(
                294,
                by - 15,
                f"2 × {len(L)} header · pairs share a row",
                7,
                "Bold",
                "muted",
                "center",
            )
        if b.get("bottom"):
            self.table_grid(
                b["bottom"],
                30,
                230,
                528,
                b.get("bottom_title", "Bottom edge · read down each column"),
                rowh=24,
            )
        return by

    def top_strip(self, pins, x, y, w, title, pin1_contacts=()):
        self.tx(x, y + 17, title, 7.5, "Bold", "muted")
        cw = w / len(pins)
        for i, p in enumerate(pins):
            xx = x + i * cw
            self.contact_pill(
                p,
                xx,
                y - 23,
                cw - 8,
                21,
                str(p["pin"]) + " " + p["gpio"],
                self.category(p["gpio"]),
                7,
            )
            if p["contact_id"] in pin1_contacts:
                self.c.setFillColor(C["gold"])
                self.c.rect(xx + cw / 2 - 3, y + 1, 6, 6, fill=1, stroke=0)

    def table_grid(self, pins, x, y, w, title, cols=None, rowh=24):
        # Full function text must remain above the references and legend. Add
        # columns when needed; never silently remove functions to gain space.
        available_rows = int((y - 18 - 9 - 90) / rowh) + 1
        if available_rows < 1:
            raise LayoutError("Bottom contacts leave no room above the reference zone")
        if cols is None:
            cols = max(2, math.ceil(len(pins) / available_rows))
        self.tx(x, y, title, 9, "Bold")
        y -= 18
        per = math.ceil(len(pins) / cols)
        cw = w / cols
        for i, p in enumerate(pins):
            xx = x + i // per * cw
            yy = y - i % per * rowh
            self.contact_pill(p, xx, yy - 3, 28, 15, p["pin"], "digital", 8)
            self.tx(xx + 35, yy + 1, p["gpio"], 8.3, "Bold", maxw=cw - 40)
            if p.get("functions"):
                if yy - 9 < 90:
                    raise LayoutError("Bottom-contact function overlaps the reference zone")
                self.tx(xx + 35, yy - 9, p["functions"], 6.7, col="muted", maxw=cw - 40)
        return y - per * rowh

    def connectors_page(self, b):
        conns = b["connectors"]
        w = (528 - 16) / 2
        for k, conn in enumerate(conns):
            x = 30 + k % 2 * (w + 16)
            y = 448 - k // 2 * 200
            self.tx(x, y, conn.get("name", ""), 10, "Bold", maxw=w)
            y -= 24
            if conn.get("orientation"):
                y = self.paragraph(x, y, conn["orientation"], w, 7, 9) - 8
            L, R = (conn.get("left", []), conn.get("right", []))
            if R:
                self.tx(x, y, "LEFT", 7, "Bold", "muted")
                self.tx(x + w / 2 + 5, y, "RIGHT", 7, "Bold", "muted")
                y -= 18
                for i in range(max(len(L), len(R))):
                    for ps, xx in [(L, x), (R, x + w / 2 + 5)]:
                        if i >= len(ps):
                            continue
                        p = ps[i]
                        yy = y - i * 25
                        self.pill(xx, yy - 3, 27, 17, p["pin"], "digital", 8)
                        self.contact_pill(
                            p,
                            xx + 33,
                            yy - 3,
                            w / 2 - 40,
                            17,
                            p["gpio"],
                            self.category(p["gpio"]),
                            8,
                        )
            else:
                for i, p in enumerate(L):
                    yy = y - i * 38
                    self.pill(x, yy - 2, 30, 18, p["pin"], "digital", 8)
                    self.contact_pill(
                        p, x + 36, yy - 2, 76, 18, p["gpio"], self.category(p["gpio"]), 8
                    )
                    self.tx(x, yy - 14, p.get("functions", ""), 7.5, col="muted", maxw=w)

    def pads_page(self, b):
        diagram = b["pad_diagram"]
        x0, y0 = diagram["origin"]
        width, height = diagram["size"]
        scale = diagram["scale"]
        center = x0 + width / 2
        labels = diagram["labels"]
        self.c.setFillColor(C["pcb"])
        self.c.roundRect(x0, y0, width, height, 10, fill=1, stroke=0)
        self.tx(
            center,
            y0 + height - 12,
            diagram["orientation_title"],
            10,
            "Bold",
            white,
            "center",
            maxw=width - 16,
        )
        if connector := diagram.get("connector"):
            self.c.setFillColor(HexColor("#E4E7E8"))
            self.c.roundRect(*connector["box"], 4, fill=1, stroke=0)
            self.tx(
                *connector["label_position"],
                connector["label"],
                8,
                "Bold",
                "muted",
                "center",
                maxw=connector["box"][2] - 8,
            )
        for p in b["pads"]:
            x = x0 + p["x"] * scale
            y = y0 + p["y"] * scale
            self.c.setFillColor(C["gold"])
            self.c.circle(x, y, 5, fill=1, stroke=0)
            side = "right" if p["x"] * scale > diagram["label_split"] else "left"
            xx = labels[f"{side}_x"]
            self.contact_pill(
                p,
                xx,
                y - labels["height"] / 2,
                labels["width"],
                labels["height"],
                p["pin"] + "  " + p["gpio"],
                self.category(p["gpio"]),
                9,
            )
            self.c.setStrokeColor(C["line"])
            self.c.line(x, y, xx if side == "right" else xx + labels["width"], y)
        self.tx(
            center,
            y0 - 14,
            diagram["caption"],
            8,
            col="muted",
            align="center",
            maxw=2 * min(center - 30, 558 - center),
        )

    def board_page(self, b, n, total):
        self.current_board = b
        self.header(b)
        if b["layout"] == "connectors":
            self.connectors_page(b)
        elif b["layout"] == "pads":
            self.pads_page(b)
        else:
            self.diagram(b)
        y = self.photo_panel(b)
        self.side_notes(b, y)
        self.pin_references(b)
        self.legend()
        self.footer(n, total, "SBC" if b.get("layout") == "header" else "MCU")
        self.c.showPage()

    def record_review(self, record, x, y, width):
        board = next((b for b in self.catalog.boards if b["id"] == record.get("board_id")), record)
        cap = board.get("capabilities", {})
        state = (
            "Valid" if cap.get("pinout_validity", cap.get("status")) == "valid" else "Unvalidated"
        )
        self.tx(
            x,
            y,
            f"Record review: {cap.get('verified', 'Unvalidated')} | {state}",
            6.4,
            col="muted",
            maxw=width,
        )

    def source_links(self, sources, y=45, x=30, width=732, record=None):
        if record:
            self.record_review(record, x, y + 12, width)
        for i, src in enumerate(sources):
            col = i % 2
            row = i // 2
            xx = x + col * (width / 2 + 8)
            yy = y - row * 9
            self.tx(xx, yy, src["title"], 6.8, col="muted", maxw=width / 2 - 10)
            self.c.linkURL(
                src["url"], (xx, yy - 2, xx + width / 2 - 10, yy + 7), relative=1, thickness=0
            )

    def connector_panel(self, conn, x, y, w, height):
        self.c.setStrokeColor(C["line"])
        self.c.setFillColor(C["pale"])
        self.c.roundRect(x - 9, y - height, w + 18, height + 13, 5, fill=1, stroke=1)
        self.tx(x, y, conn["name"], 12, "Title", maxw=w)
        yy = y - 15
        yy = self.paragraph(x, yy, conn.get("orientation", ""), w, 7.5, 9.2, col="muted") - 6
        pins = conn.get("pins", [])
        for pin in pins:
            label = self.clean(pin["pin"])
            g = pin["gpio"]
            f = pin.get("functions", "")
            labelw = 76 if len(label) > 5 else 28
            self.tx(x, yy, label, 7.4, "Bold", maxw=labelw)
            self.contact_pill(pin, x + labelw + 6, yy - 4, 103, 14, g, self.category(g), 7.5)
            self.tx(x + labelw + 115, yy, f, 7.2, col="muted", maxw=w - labelw - 115)
            yy -= 19
        for note in conn.get("notes", []):
            yy = self.paragraph(x, yy - 2, note, w, 7.6, 9.8) - 4
        if yy < y - height + 2:
            self.errors.append((conn["name"], "connector panel overflow", yy, y - height + 2))

    def ribbon_page(self, b, n, total):
        self.header(
            {
                "title": b["title"],
                "subtitle": b["subtitle"],
                "orientation": "Numbered contact reference. Use the orientation instructions before matching a physical connector.",
            }
        )
        self.tx(30, 500, "CONTACT", 8, "Bold", "muted")
        self.tx(91, 500, "SIGNAL", 8, "Bold", "muted")
        self.tx(267, 500, "FUNCTION", 8, "Bold", "muted")
        dy = 19
        for i, p in enumerate(b["pins"]):
            yy = 479 - i * dy
            self.pill(30, yy - 4, 41, 16, p["pin"], "digital", 8.5)
            self.contact_pill(p, 83, yy - 4, 169, 16, p["gpio"], self.category(p["gpio"]), 9)
            self.tx(266, yy, p.get("functions", ""), 8.5, maxw=264)
            self.c.setStrokeColor(C["line"])
            self.c.line(30, yy - 8, 529, yy - 8)
        x = 563
        y = 498
        w = 199
        self.tx(x, y, "ORIENTATION", 8, "Bold", "muted")
        y = self.paragraph(x, y - 18, b["orientation"], w, 9, 12) - 18
        self.tx(x, y, "CONNECTION NOTES", 8, "Bold", "muted")
        y -= 19
        for note in b["notes"]:
            y = self.paragraph(x, y, note, w, 8.5, 11.5) - 12
        if y < 91:
            self.errors.append((b["id"], "ribbon sidebar overflow", y))
        sy = 68
        self.record_review(b, x, sy + 12, w)
        for src in b["sources"]:
            label = self.short_label(src["title"], w, 6.7)
            self.tx(x, sy, label, 6.7, col="muted", maxw=w)
            self.c.linkURL(src["url"], (x, sy - 2, x + w, sy + 7), relative=1, thickness=0)
            sy -= 9
        self.legend(
            y=57,
            width=499,
            categories=self.used_categories,
            show_contacts=False,
            show_voltage=self.page_has_high_voltage,
        )
        self.footer(n, total, "Ribbon connectors")
        self.c.showPage()

    def short_label(self, value, width, size=7):
        text = self.clean(value)
        if pdfmetrics.stringWidth(text, "Body", size) <= width:
            return text
        while text and pdfmetrics.stringWidth(text + "...", "Body", size) > width:
            text = text.rsplit(" ", 1)[0] if " " in text else text[:-1]
        return text + "..."

    def aux_page(self, page, n, total):
        self.header(page)
        cons = page["connectors"]
        step = 139 if len(cons) > 4 else 218
        for i, conn in enumerate(cons):
            self.connector_panel(conn, 39 + i % 2 * 376, 498 - i // 2 * step, 338, step - 19)
        if page.get("illustration"):
            item = page["illustration"]
            box = item["box"]
            self.picture(str(self.store.path(item["asset_id"], verify=False)), *box)
            self.tx(
                item.get("caption_x", 396),
                item.get("caption_y", 68),
                item.get("caption", ""),
                7,
                col="muted",
                align="center",
            )
        self.legend(
            y=80,
            width=732,
            categories=self.used_categories,
            show_contacts=False,
            show_voltage=self.page_has_high_voltage,
        )
        self.source_links(page["sources"], y=53 if len(page["sources"]) > 2 else 43, record=page)
        self.footer(n, total, "Auxiliary connectors")
        self.c.showPage()

    def test_pads_page(self, page, n, total):
        self.header(page)
        self.picture(
            str(self.store.path(page["illustration"]["asset_id"], verify=False)), 30, 146, 474, 336
        )
        self.paragraph(30, 124, page["view_note"], 460, 9, 12)
        self.paragraph(30, 77, page["notes"][0], 460, 8.5, 11)
        self.tx(526, 500, "PAD", 8, "Bold", "muted")
        self.tx(625, 500, "X / Y (mm)", 8, "Bold", "muted")
        for i, p in enumerate(page["test_pads"]):
            yy = 475 - i * 17
            self.contact_pill(p, 526, yy - 4, 87, 14, p["label"], self.category(p["label"]), 7.4)
            self.tx(622, yy, f"{p['x_mm']:.2f} / {p['y_mm']:.2f}", 7.6, "Bold")
            self.tx(622, yy - 8, p["function"], 6.2, col="muted", maxw=140)
        self.legend(
            x=526,
            y=74,
            width=236,
            categories=self.used_categories,
            show_contacts=False,
            show_voltage=self.page_has_high_voltage,
        )
        self.source_links(page["sources"], record=page)
        self.footer(n, total, "Auxiliary connectors")
        self.c.showPage()

    def overview_page(self, page, n, total):
        self.header(page)
        self.picture(
            str(self.store.path(page["illustration"]["asset_id"], verify=False)),
            30,
            64,
            461,
            435,
            metadata=page["illustration"],
        )
        x = 528
        y = 490
        self.tx(x, y, "AUXILIARY INTERFACES", 9, "Bold", "muted")
        y -= 24
        for note in page["notes"]:
            y = self.paragraph(x, y, note, 230, 9, 12) - 16
        self.tx(30, 47, page["illustration"]["caption"], 7, col="muted")
        self.record_review(page, x, 78, 230)
        for i, src in enumerate(page["sources"]):
            yy = 66 - i * 10
            self.tx(x, yy, self.short_label(src["title"], 230), 7, col="muted")
            self.c.linkURL(src["url"], (x, yy - 2, 762, yy + 7), relative=1, thickness=0)
        self.footer(n, total, "Connection notes")
        self.c.showPage()

    def matrix_page(self, page, n, total):
        table = page.data["table"]
        boards = page.data["boards"]
        self.header(
            {
                "title": page.title,
                "subtitle": page.data.get(
                    "range_title", "Inventory records | hardware capabilities"
                ),
                "orientation": "Ready: click the board name for its pinout. Pinout pending: identity validated. Identity unvalidated: match the physical board first.",
            }
        )
        if table == "connectivity":
            columns = [
                ("title", "Board", 172),
                ("status", "Reference status", 82),
                ("wifi", "", 62),
                ("bluetooth", "", 80),
                ("radio_802154", "", 59),
                ("usb", "", 115),
                ("adc", "", 75),
                ("battery", "", 87),
            ]
        else:
            columns = [
                ("title", "Board", 172),
                ("status", "Reference status", 82),
                ("cpu", "", 145),
                ("ram", "", 119),
                ("flash", "", 100),
                ("display", "", 114),
            ]
        x = 30
        for key, label, width in columns:
            label = label or self.catalog.metadata["matrix_columns"][key]["title"]
            for j, line in enumerate(self.wrap(label.upper(), width - 8, 7.1, "Bold")):
                self.tx(x + 4, 506 - j * 8, line, 7.1, "Bold", "muted")
            x += width
        rowh = 17.5
        for i, board in enumerate(boards):
            y = 477 - i * rowh
            if i % 2 == 0:
                self.c.setFillColor(C["pale"])
                self.c.rect(30, y - 7, 732, rowh, fill=1, stroke=0)
            x = 30
            for key, label, width in columns:
                value = (
                    board.get("matrix_title", board["title"])
                    if key == "title"
                    else status(board)
                    if key == "status"
                    else board["capabilities"]["compact"][key] or "Unvalidated"
                )
                font = "Bold" if key == "title" else "Body"
                size = 7.1
                lines = self.wrap(value, width - 8, size, font)
                if len(lines) > 2:
                    raise LayoutError(f"Matrix cell too long: {board['id']} {key}")
                for j, line in enumerate(lines):
                    self.tx(x + 4, y + 3 - j * 7.6, line, size, font, maxw=width - 8)
                if key == "title" and board["status"] == "mapped":
                    self.c.linkRect(
                        "", board["id"], (x, y - 6, x + width, y + 10), relative=1, thickness=0
                    )
                x += width
        y = 73
        notes = self.catalog.metadata["matrix_notes"]
        text = "  ".join(notes[:3] if table == "connectivity" else notes[3:])
        self.paragraph(30, y, text, 732, 7.1, 9)
        self.footer(n, total, "Board selection")
        self.c.showPage()

    def identity_page(self, page, n, total):
        self.header(
            {
                "title": page.title,
                "subtitle": "Inventory records that do not establish a unique physical layout",
                "orientation": "Match PCB markings, USB connectors and header counts before choosing a pinout.",
            }
        )
        y = 486
        for item in page.data["items"]:
            self.tx(30, y, item["title"], 14, "Title", maxw=720)
            y -= 23
            y = self.paragraph(30, y, item["detail"], 720, 9.3, 12.3) - 23
            if item.get("url"):
                self.c.linkURL(item["url"], (30, y + 23, 750, y + 45), relative=1, thickness=0)
        if y < 55:
            self.errors.append(("identity", "page overflow", y))
        self.footer(n, total, "Identification")
        self.c.showPage()

    def contents_page(self, entries, n, total):
        self.c.setFillColor(C["ink"])
        self.c.rect(0, 491, W, 121, fill=1, stroke=0)
        self.tx(30, 572, "BOARD PINOUT ATLAS", 12, "Bold", white)
        count = min(getattr(self, "page_numbers", {}).values(), default=2) - 1
        self.tx(30, 525, f"Contents {n} of {count}", 28, "Title", white, maxw=732)
        self.tx(
            30,
            470,
            "Pinouts  /  Board photographs  /  Capabilities  /  Selection matrices",
            10,
            col="muted",
        )
        per = math.ceil(len(entries) / 2)
        dy = min(18.2, 310 / max(1, per - 1))
        for i, (page, num) in enumerate(entries):
            x = 30 + i // per * 379
            y = 443 - i % per * dy
            self.tx(x, y, page.data.get("contents_title", page.title), 8.5, "Bold", maxw=323)
            self.tx(x + 348, y, str(num), 8.5, col="muted", align="right")
            self.c.setStrokeColor(C["line"])
            self.c.line(x, y - 5, x + 348, y - 5)
            self.c.linkRect("", page.key, (x, y - 4, x + 349, y + 10), relative=1, thickness=0)
        self.tx(
            30,
            102,
            "Use the stated view and pin-1 marker. Photographs identify the product; pin diagrams are not to scale.",
            8,
            col="muted",
        )
        self.tx(
            30,
            87,
            "Capabilities describe board hardware; firmware, pinmux and population can restrict what is available.",
            8,
            col="muted",
        )
        self.legend()
        self.footer(n, total, "Contents")
        self.c.showPage()
