"""Full-measure pin figures and contact-anchored electrical callouts."""

from __future__ import annotations

import re
from dataclasses import dataclass
from math import ceil

from reportlab.lib.colors import white
from reportlab.pdfbase import pdfmetrics

from .render import C, LayoutError


@dataclass(frozen=True)
class FigureCallout:
    identity: str
    kind: str
    text: str
    contacts: tuple[str, ...]


def contacts(board):
    for edge in ("left", "right", "top", "bottom", "pads"):
        yield from board.get(edge, [])
    for connector in board.get("connectors", []):
        yield from connector.get("left", [])
        yield from connector.get("right", [])


def callouts(board):
    result = []
    if board.get("pin1_contacts"):
        result.append(FigureCallout("pin1", "pin1", "Pin 1", tuple(board["pin1_contacts"])))
    high = [
        p
        for p in contacts(board)
        if any((p.get(k) or 0) >= 5 for k in ("voltage_nominal", "voltage_max"))
    ]
    if high:
        limits = []
        for p in high:
            limit = (
                f"≤{p['voltage_max']:g} V"
                if p.get("voltage_max")
                else f"{p['voltage_nominal']:g} V"
            )
            text = p["gpio"] + ": " + limit
            if text not in limits:
                limits.append(text)
        electrical = board.get("electrical", {})
        suffix = (
            " Not for GPIO."
            if electrical.get("logic_voltage", 5) < 5 or electrical.get("gpio_5v_tolerant") is False
            else ""
        )
        result.append(
            FigureCallout(
                "supply",
                "supply",
                "; ".join(limits) + "." + suffix,
                tuple(p["contact_id"] for p in high),
            )
        )
    if board.get("electrical", {}).get("statement"):
        result.append(FigureCallout("logic", "logic", board["electrical"]["statement"], ()))
    result.extend(
        FigureCallout(p["id"], p["kind"], p["text"], tuple(p["contacts"]))
        for p in board.get("callouts", [])
    )
    return tuple(result)


def _tags(renderer, pin):
    return [part.strip() for part in re.split(r"\s+/\s+", pin.get("functions", "")) if part.strip()]


def record_functions(renderer, board, pin):
    if not hasattr(renderer, "function_report"):
        renderer.function_report = []
    renderer.function_report.append(
        {
            "board_id": board["id"],
            "contact_id": pin["contact_id"],
            "functions": _tags(renderer, pin),
        }
    )


def _tag_rows(renderer, texts, width, size=7.5):
    rows, row, used = [], [], 0
    for text in texts:
        w = pdfmetrics.stringWidth(renderer.clean(text), "Bold", size) + 8
        if w > width:
            if row:
                rows.append(row)
                row = []
                used = 0
            for line in renderer.wrap(text, width - 8, size, "Bold"):
                rows.append(
                    [(line, pdfmetrics.stringWidth(renderer.clean(line), "Bold", size) + 8)]
                )
            continue
        if row and used + w + 2 > width:
            rows.append(row)
            row = []
            used = 0
        row.append((text, w))
        used += w + 2
    if row:
        rows.append(row)
    return rows


def _pin(renderer, pin, side, y, pitch, anchor_x, anchors):
    if side == "left":
        px, gx, fx = 265, 193, 30
    else:
        px, gx, fx = 449, 495, 563
    anchors[pin["contact_id"]] = (anchor_x, y)
    renderer.c.setFillColor(C["gold"])
    if pin["contact_id"] in renderer.current_board.get("pin1_contacts", []):
        renderer.c.rect(anchor_x - 4, y - 4, 8, 8, fill=1, stroke=0)
    else:
        renderer.c.circle(anchor_x, y, 4, fill=1, stroke=0)
    renderer.c.setStrokeColor(C["muted"])
    renderer.c.setLineWidth(0.4)
    renderer.c.line(px + 40 if side == "left" else px, y, anchor_x, y)
    renderer.pill(px, y - 7, 40, 14, pin["pin"], "digital", 8.5)
    renderer.contact_pill(pin, gx, y - 7, 62, 14, pin["gpio"], renderer.category(pin["gpio"]), 8.5)
    rows = _tag_rows(renderer, _tags(renderer, pin), 157)
    if len(rows) * 9.5 > pitch + 0.2:
        raise LayoutError(
            f"{renderer.current_board['id']} {pin['contact_id']}: function rows exceed pitch"
        )
    for i, row in enumerate(rows):
        x = fx + (157 - sum(w + 2 for _, w in row) + 2 if side == "left" else 0)
        yy = y + (len(rows) - 1) * 4.75 - i * 9.5 - 4.5
        for text, width in row:
            renderer.pill(x, yy, width, 9, text, renderer.funccat(text), 7.5)
            x += width + 2
    record_functions(renderer, renderer.current_board, pin)


def draw_dual(renderer, board):
    left, right = board.get("left", []), board.get("right", [])
    offset = board.get("right_offset", 0)
    n = max(len(left), len(right) + offset)
    top = 440 if not board.get("top") else 390
    bottom = 80 if not board.get("bottom") else 235
    pitch = min(30, (top - bottom) / max(1, n - 1))
    if pitch < 15:
        raise LayoutError(f"{board['id']}: contact pitch below15pt")
    bx, bw = (357, 36) if board["layout"] == "header" else (309, 132)
    by = top - (n - 1) * pitch - 13
    renderer.c.setFillColor(C["ground"] if board["layout"] == "header" else C["pcb"])
    renderer.c.roundRect(bx, by, bw, top - by + 25, 4, fill=1, stroke=0)
    anchors = {}
    edge_routes = {}
    for side, pins in (("left", left), ("right", right)):
        for i, pin in enumerate(pins):
            _pin(
                renderer,
                pin,
                side,
                top - (i + (offset if side == "right" else 0)) * pitch,
                pitch,
                bx if side == "left" else bx + bw,
                anchors,
            )
    connector = board.get("connector", "")
    if connector:
        renderer.tx(375, top + 17, connector, 9, "Bold", white, align="center")
    if board.get("top"):
        pins = board["top"]
        cw = 690 / len(pins)
        renderer.tx(30, 456, "Top edge · left to right", 9, "Body", "muted")
        for i, pin in enumerate(pins):
            x = 30 + i * cw
            renderer.contact_pill(
                pin,
                x,
                428,
                cw - 5,
                18,
                pin["pin"] + " " + pin["gpio"],
                renderer.category(pin["gpio"]),
                8,
            )
            lines = renderer.wrap(pin.get("functions", ""), cw - 5, 7.5, "Body")
            if len(lines) > 3:
                raise LayoutError(f"{board['id']}: top-edge functions exceed reserved region")
            for row, line in enumerate(lines):
                renderer.tx(x, 417 - row * 9, line, 7.5, "Body", maxw=cw - 5)
            anchors[pin["contact_id"]] = (x, 436)
            edge_routes[pin["contact_id"]] = ("top", x - 2.5, 0)
            record_functions(renderer, board, pin)
    if board.get("bottom"):
        pins = board["bottom"]
        cols = 3
        rows = ceil(len(pins) / cols)
        renderer.tx(30, 215, board.get("bottom_title", "Bottom edge"), 10, "Bold")
        pitch = 27
        for i, pin in enumerate(pins):
            x = 30 + (i // rows) * 235
            y = 192 - (i % rows) * pitch
            renderer.contact_pill(pin, x, y - 3, 32, 16, pin["pin"], "digital", 8)
            renderer.tx(x + 39, y + 1, pin["gpio"], 9, "Bold")
            lines = renderer.wrap(pin.get("functions", ""), 220, 7.5, "Body")
            if len(lines) > 1 or y - 11 < 65:
                raise LayoutError(f"{board['id']}: bottom functions exceed contact region")
            for line in lines:
                renderer.tx(x, y - 14, line, 7.5, "Body", maxw=220)
            anchors[pin["contact_id"]] = (x, y + 5)
            edge_routes[pin["contact_id"]] = ("bottom", x - 7, by - 10)
            record_functions(renderer, board, pin)
    if board.get("bottom_connector"):
        renderer.tx(375, by - 16, board["bottom_connector"], 9, "Bold", "muted", align="center")
    draw_callouts(
        renderer,
        board,
        anchors,
        center=(319, top - 10, 112, max(by + 10, 70)),
        edge_routes=edge_routes,
    )
    return anchors


def draw_callouts(renderer, board, anchors, center=None, routes=None, edge_routes=None):
    declared = callouts(board)
    known = {p["contact_id"] for p in contacts(board)}
    for item in declared:
        missing = set(item.contacts) - known
        if missing:
            raise LayoutError(f"{board['id']}: unknown callout anchors {missing}")
        missing = set(item.contacts) - set(anchors)
        if missing:
            raise LayoutError(f"{board['id']}: callout not drawn {missing}")
    internal = [c for c in declared if c.kind not in ("pin1", "supply", "logic")]
    placements = []
    for item in declared:
        if item.kind == "pin1":
            placements.append((item, 30, 497, 165))
        elif item.kind == "supply":
            placements.append((item, 455, 497, 265))
        elif item.kind == "logic":
            placements.append((item, 210, 497, 220))
    if internal and board.get("layout") == "header":
        if len(internal) > 1:
            raise LayoutError(f"{board['id']}: header needs additional callout space")
        if len(renderer.wrap(internal[0].text, 400, 8, "Body")) > 2:
            raise LayoutError("Header callout exceeds lower figure edge")
        placements.append((internal[0], 30, 65, 400))
    elif internal:
        if center is None:
            raise LayoutError(f"{board['id']}: no free region for callouts")
        x, top, width, bottom = center
        sizes = [(item, renderer.wrap(item.text, width, 8, "Body")) for item in internal]
        sizes.sort(
            key=lambda pair: sum(anchors[c][1] for c in pair[0].contacts) / len(pair[0].contacts),
            reverse=True,
        )
        required = sum(len(lines) * 10 + 22 for _, lines in sizes)
        if required > top - bottom:
            raise LayoutError(
                f"{board['id']}: figure callouts need {required:g}pt, have {top - bottom:g}"
            )
        y = top
        remaining = required
        for item, lines in sizes:
            height = len(lines) * 10 + 22
            preferred = (
                sum(anchors[c][1] for c in item.contacts) / len(item.contacts) + len(lines) * 5
            )
            yy = min(y, max(bottom + remaining - 22, preferred))
            placements.append((item, x, yy, width))
            y = yy - height
            remaining -= height
    for item, x, y, width in placements:
        lines = renderer.wrap(item.text, width, 8, "Body")
        h = len(lines) * 10
        renderer.c.saveState()
        renderer.c.setFillColor(white)
        renderer.c.rect(x - 3, y - h + 6, width + 6, h + 5, fill=1, stroke=0)
        renderer.c.setStrokeColor(C["muted"])
        renderer.c.setLineWidth(0.4)
        for identity in item.contacts:
            ax, ay = anchors[identity]
            if item.kind in ("pin1", "supply"):
                lane = (routes or {}).get(identity, ax + (-7 if ax < 375 else 7))
                edge_y = 472 if not board.get("top") else 463
                renderer.c.lines(
                    [
                        (ax, ay, lane, ay),
                        (lane, ay, lane, edge_y),
                        (lane, edge_y, x + 5, edge_y),
                        (x + 5, edge_y, x + 5, y - h + 4),
                    ]
                )
            else:
                end = x - 2 if ax < x + width / 2 else x + width + 2
                target_y = y - min(h / 2, 10)
                edge = (edge_routes or {}).get(identity)
                if edge and edge[0] == "top":
                    lane = edge[1]
                    end_x = x + width / 2
                    renderer.c.lines(
                        [
                            (ax, ay, lane, ay),
                            (lane, ay, lane, y + 18),
                            (lane, y + 18, end_x, y + 18),
                            (end_x, y + 18, end_x, y + 12),
                        ]
                    )
                elif edge and edge[0] == "bottom":
                    lane, clear_y = edge[1:]
                    renderer.c.lines(
                        [
                            (ax, ay, lane, ay),
                            (lane, ay, lane, clear_y),
                            (lane, clear_y, 436, clear_y),
                            (436, clear_y, 436, target_y),
                            (436, target_y, x + width + 2, target_y),
                        ]
                    )
                elif board.get("layout") == "header":
                    lane = ax + (-7 if ax < 375 else 7)
                    renderer.c.lines(
                        [
                            (ax, ay, lane, ay),
                            (lane, ay, lane, 53),
                            (lane, 53, x + 5, 53),
                            (x + 5, 53, x + 5, y - h + 4),
                        ]
                    )
                else:
                    renderer.c.line(ax, ay, end, target_y)
            renderer.c.setFillColor(C["ink"])
            if item.kind == "pin1":
                renderer.c.rect(ax - 2.5, ay - 2.5, 5, 5, fill=1, stroke=0)
            else:
                renderer.c.circle(ax, ay, 1.3, fill=1, stroke=0)
        renderer.c.restoreState()
        if item.kind == "supply":
            renderer.c.setStrokeColor(C["ink"])
            renderer.c.setLineWidth(0.6)
            triangle = renderer.c.beginPath()
            triangle.moveTo(x - 14, y - 3)
            triangle.lineTo(x - 3, y - 3)
            triangle.lineTo(x - 8.5, y + 7)
            triangle.close()
            renderer.c.drawPath(triangle, stroke=1, fill=0)
            renderer.tx(x - 8.5, y - 1, "!", 7, "Bold", align="center")
        elif item.kind not in ("pin1", "logic"):
            ordinal = internal.index(item) + 1
            renderer.c.setFillColor(white)
            renderer.c.setStrokeColor(C["ink"])
            renderer.c.setLineWidth(0.5)
            renderer.c.circle(x + 5, y + 10, 5, fill=1, stroke=1)
            renderer.tx(x + 5, y + 7.5, str(ordinal), 7, "Bold", align="center")
        for i, line in enumerate(lines):
            renderer.tx(x, y - i * 10, line, 8, "Body", maxw=width)
        renderer.callout_report.append(
            {
                "board_id": board["id"],
                "id": item.identity,
                "contacts": list(item.contacts),
                "size": 8,
                "text": item.text,
            }
        )
