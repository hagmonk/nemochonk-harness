"""Measured auxiliary connector sheets on the atlas print type scale.

Planning and drawing share measurements. Overflow creates real continuation
records; text and contacts are never shortened or reduced to fit.
"""

from __future__ import annotations

from copy import deepcopy
from math import ceil

from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics

from .fonts import BODY, LEADING, PILL, SECTION
from .render import C, LayoutError

LEFT, RIGHT, TOP, BOTTOM = 30, 720, 522.5, 65
GAP, COLUMN = 30, 330


def _lines(renderer, text, width, font="Text", size=BODY):
    lines = renderer.wrap(text, width, size, font)
    for line in lines:
        if pdfmetrics.stringWidth(renderer.clean(line), font, size) > width + 0.01:
            raise LayoutError(f"Auxiliary text exceeds {width:g} pt: {line!r}")
    return lines


def _text(renderer, x, y, text, width, font="Text", size=BODY, color="ink"):
    for line in _lines(renderer, text, width, font, size):
        renderer.tx(x, y, line, size, font, color)
        y -= LEADING
    return y


def _paragraph_height(renderer, text, width, font="Text", size=BODY):
    return LEADING * len(_lines(renderer, text, width, font, size))


def _contacts(record):
    if record["kind"] == "panels":
        for index, connector in enumerate(record["connectors"]):
            for pin in connector["pins"]:
                yield (index, pin["contact_id"]), pin
    else:
        for pin in record.get("pins", record.get("test_pads", [])):
            yield (None, pin["contact_id"]), pin


def _annotations(record):
    pins = list(_contacts(record))
    first = tuple(
        key
        for key, pin in pins
        if str(pin.get("pin", "")) == "1" or pin["contact_id"] in record.get("pin1_contacts", [])
    )
    high = [
        (key, pin)
        for key, pin in pins
        if any((pin.get(k) or 0) >= 5 for k in ("voltage_max", "voltage_nominal"))
    ]
    result = []
    if first:
        result.append(("pin1", "Pin 1", first))
    if high:
        limits = []
        for _, pin in high:
            limit = (
                f"≤{pin['voltage_max']:g} V"
                if pin.get("voltage_max")
                else f"{pin['voltage_nominal']:g} V"
            )
            label = pin.get("gpio", pin.get("label", "Supply")) + ": " + limit
            if label not in limits:
                limits.append(label)
        result.append(("supply", "; ".join(limits) + ". Not for GPIO.", tuple(k for k, _ in high)))
    return result


def _content_top(renderer, record):
    annotations = _annotations(record)
    if not annotations:
        return TOP
    height = max(_paragraph_height(renderer, text, COLUMN, "Body") for _, text, _ in annotations)
    return TOP - height - 25


def _draw_annotations(renderer, record, anchors):
    for kind, text, keys in _annotations(record):
        x = LEFT if kind == "pin1" else LEFT + COLUMN + GAP
        end = _text(renderer, x, TOP, text, COLUMN, "Body")
        renderer.c.setStrokeColor(C["muted"])
        renderer.c.setLineWidth(0.5)
        for key in keys:
            ax, ay = anchors[key]
            # Connector-local IDs are scoped by panel. Leader tracks stay
            # outside the text columns and terminate at numbered contacts.
            track = ax - (6 if kind == "pin1" else 10)
            route_y = end - (5 if kind == "pin1" else 9)
            path = renderer.c.beginPath()
            path.moveTo(x + 5, end + 3)
            path.lineTo(x + 5, route_y)
            path.lineTo(track, route_y)
            path.lineTo(track, ay)
            path.lineTo(ax, ay)
            renderer.c.drawPath(path)
            renderer.c.setFillColor(C["gold"] if kind == "pin1" else C["ink"])
            if kind == "pin1":
                renderer.c.rect(ax - 2, ay - 2, 4, 4, fill=1, stroke=0)
            else:
                renderer.c.circle(ax, ay, 1.5, fill=1, stroke=0)


def _row_height(renderer, pin, width, *, coordinate=False):
    if coordinate:
        text = pin["function"]
        available = width - 180
    else:
        text = pin.get("functions", "")
        label_width = 76 if len(str(pin["pin"])) > 5 else 30
        available = width - label_width - 108
    return max(20, _paragraph_height(renderer, text, available, "Body"))


def _panel_height(renderer, connector, width):
    height = _paragraph_height(renderer, connector["name"], width, "Bold", SECTION) + 10
    height += _paragraph_height(renderer, connector.get("orientation", ""), width, "Italic")
    height += 10 + sum(_row_height(renderer, pin, width) for pin in connector.get("pins", []))
    for note in connector.get("notes", []):
        height += _paragraph_height(renderer, note, width) + 7.5
    return height + 10


def _panel_plan(renderer, record):
    """Keep each complete connector together, then place its single illustration."""
    pending = list(record["connectors"])
    groups = []
    capacity = _content_top(renderer, record) - BOTTOM - 20
    current, used, row_height = [], 0, 0
    for connector in pending:
        height = _panel_height(renderer, connector, COLUMN - 15)
        if height > capacity:
            raise LayoutError(f"Connector requires a dedicated wider layout: {connector['name']}")
        if len(current) % 2 == 0:
            if current and used + height + 15 > capacity:
                groups.append(current)
                current, used = [], 0
            row_height = height
            used += height + (15 if current else 0)
        else:
            increase = max(0, height - row_height)
            if used + increase > capacity:
                groups.append(current)
                current, used, row_height = [], height, height
            else:
                used += increase
                row_height = max(row_height, height)
        current.append(connector)
    if current:
        groups.append(current)
    if not groups:
        groups = [[]]
    out = []
    for index, group in enumerate(groups):
        part = deepcopy(record)
        part["connectors"] = group
        part.pop("illustration", None)
        part["sources"] = []
        part["_aux"] = {"mode": "panels"}
        if index:
            part.pop("orientation", None)
        out.append(part)
    last = out[-1]
    last["sources"] = deepcopy(record.get("sources", []))
    if record.get("illustration"):
        last["illustration"] = deepcopy(record["illustration"])
        if _panel_image_box(renderer, last) is None:
            last.pop("illustration")
            last["sources"] = []
            image_part = deepcopy(record)
            image_part["connectors"] = []
            image_part.pop("orientation", None)
            image_part["_aux"] = {"mode": "panels"}
            out.append(image_part)
    return out


def _panel_bottom(renderer, record):
    y = _content_top(renderer, record)
    connectors = record["connectors"]
    for start in range(0, len(connectors), 2):
        height = max(_panel_height(renderer, c, COLUMN - 15) for c in connectors[start : start + 2])
        y -= height + 15
    return y


def _panel_image_layout(renderer, record):
    item = record.get("illustration")
    if not item:
        return None
    top = _content_top(renderer, record)
    if len(record["connectors"]) == 1:
        x, width = LEFT + COLUMN + GAP, COLUMN
    else:
        top = _panel_bottom(renderer, record) - 5
        x, width = LEFT, RIGHT - LEFT
    floor = BOTTOM + 20
    maximum = min(285, top - floor)
    # A portrait source can fit a wide allocation but yield a narrow caption.
    # Measure the actual rotated/cropped width at every candidate allocation.
    while maximum >= 125:
        box = _fitted_box(renderer, item, (x, top - maximum, width, maximum))
        try:
            height = _paragraph_height(renderer, item.get("caption", ""), box[2], "Italic")
        except LayoutError:
            return None
        caption_y = box[1] - 15
        if caption_y - height >= floor:
            return box, caption_y
        maximum -= max(1, ceil(floor - (caption_y - height)))
    return None


def _panel_image_box(renderer, record):
    layout = _panel_image_layout(renderer, record)
    return layout[0] if layout else None


def _fitted_box(renderer, item, box):
    """Align captions with the contained image, excluding layout letterboxing."""
    iw, ih = ImageReader(str(renderer.store.path(item["asset_id"], verify=False))).getSize()
    left, top, right, bottom = item.get("viewport", (0, 0, iw, ih))
    width, height = right - left, bottom - top
    if item.get("rotate", 0) % 180:
        width, height = height, width
    x, y, maximum_width, maximum_height = box
    scale = min(maximum_width / width, maximum_height / height)
    width, height = width * scale, height * scale
    return (x + (maximum_width - width) / 2, y + (maximum_height - height) / 2, width, height)


def _pad_image_layout(renderer, record):
    """Reserve the complete caption before allocating the source image area."""
    caption_height = _paragraph_height(renderer, record["view_note"], RIGHT - LEFT, "Italic")
    caption_y = BOTTOM + caption_height
    image_bottom = caption_y + 20
    image_height = TOP - image_bottom
    if image_height < 125:
        raise LayoutError(f"Pad illustration and caption exceed page: {record['id']}")
    return (LEFT, image_bottom, RIGHT - LEFT, image_height), caption_y


def plan_auxiliary(renderer, record):
    """Return measured, nonduplicated records for chapter planning.

    Record kinds and contact IDs remain unchanged. Continuations get stable
    suffixed record IDs. Sources and illustrations are emitted once per input.
    """
    record = deepcopy(record)
    kind = record["kind"]
    if kind == "panels":
        parts = _panel_plan(renderer, record)
    elif kind == "test_pads":
        # The complete labelled manufacturer image needs its own readable page.
        image = deepcopy(record)
        image["test_pads"] = []
        image["sources"] = []
        image["notes"] = []
        image["_aux"] = {"mode": "pad_image"}
        _pad_image_layout(renderer, image)
        table = deepcopy(record)
        table.pop("illustration")
        table.pop("view_note", None)
        table["_aux"] = {"mode": "pad_table"}
        parts = [image, table]
    elif kind in {"ribbon", "overview"}:
        record["_aux"] = {"mode": kind}
        parts = [record]
    else:
        raise LayoutError(f"Unsupported auxiliary kind: {kind!r}")
    for index, part in enumerate(parts):
        if index:
            part["id"] = record["id"] + f":part{index + 1}"
            part["title"] = record["title"] + f" (continued {index + 1})"
    return parts


def _draw_rows(renderer, pins, x, y, width, *, coordinate=False, anchors=None, group=None):
    for pin in pins:
        height = _row_height(renderer, pin, width, coordinate=coordinate)
        if anchors is not None:
            anchors[(group, pin["contact_id"])] = (x, y + 3.5)
        if coordinate:
            label = pin["label"]
            renderer.contact_pill(pin, x, y - 4, 82.5, 15, label, renderer.category(label), PILL)
            renderer.tx(x + 92.5, y, f"{pin['x_mm']:.2f} / {pin['y_mm']:.2f}", BODY, "Body")
            _text(renderer, x + 180, y, pin["function"], width - 180, "Body")
        else:
            label = str(pin["pin"])
            label_width = 76 if len(label) > 5 else 30
            renderer.pill(x, y - 4, label_width, 15, label, "digital", PILL)
            renderer.contact_pill(
                pin,
                x + label_width + 8,
                y - 4,
                90,
                15,
                pin["gpio"],
                renderer.category(pin["gpio"]),
                PILL,
            )
            _text(
                renderer,
                x + label_width + 108,
                y,
                pin.get("functions", ""),
                width - label_width - 108,
                "Body",
            )
        y -= height
    return y


def _draw_panel(renderer, connector, x, y, width, anchors, group):
    y = _text(renderer, x, y, connector["name"], width, "Bold", SECTION) - 10
    y = _text(renderer, x, y, connector.get("orientation", ""), width, "Italic", color="muted") - 10
    y = _draw_rows(renderer, connector.get("pins", []), x, y, width, anchors=anchors, group=group)
    for note in connector.get("notes", []):
        y = _text(renderer, x, y, note, width) - 7.5
    return y - 10


def _draw_panels(renderer, record):
    anchors = {}
    y = _content_top(renderer, record)
    connectors = record["connectors"]
    for start in range(0, len(connectors), 2):
        row = connectors[start : start + 2]
        for column, connector in enumerate(row):
            _draw_panel(
                renderer,
                connector,
                LEFT + column * (COLUMN + GAP),
                y,
                COLUMN - 15,
                anchors,
                start + column,
            )
        y -= max(_panel_height(renderer, c, COLUMN - 15) for c in row) + 15
    if record.get("illustration"):
        layout = _panel_image_layout(renderer, record)
        if layout is None:
            raise LayoutError(f"Auxiliary illustration does not fit: {record['id']}")
        item = record["illustration"]
        box, caption_y = layout
        renderer.picture(
            str(renderer.store.path(item["asset_id"], verify=False)), *box, metadata=item
        )
        _text(renderer, box[0], caption_y, item.get("caption", ""), box[2], "Italic")
    elif y < BOTTOM + 15:
        raise LayoutError(f"Auxiliary panels exceed page: {record['id']}")
    _draw_annotations(renderer, record, anchors)


def _draw_ribbon(renderer, record):
    table_width, sidebar_x, sidebar_width = 396, 456, 264
    top = _content_top(renderer, record)
    anchors = {}
    for x, label in ((LEFT, "Contact"), (LEFT + 38, "Signal"), (LEFT + 138, "Function")):
        renderer.tx(x, top, label, BODY, "Bold", "muted")
    y = top - 22.5
    for pin in record["pins"]:
        anchors[(None, pin["contact_id"])] = (LEFT, y + 3.25)
        height = max(
            17.5, _paragraph_height(renderer, pin.get("functions", ""), table_width - 138, "Body")
        )
        renderer.pill(LEFT, y - 3, 30, 12.5, pin["pin"], "digital", PILL)
        renderer.contact_pill(
            pin, LEFT + 38, y - 3, 90, 12.5, pin["gpio"], renderer.category(pin["gpio"]), PILL
        )
        _text(renderer, LEFT + 138, y, pin.get("functions", ""), table_width - 138, "Body")
        y -= height
    if y < BOTTOM:
        raise LayoutError(f"Ribbon contacts exceed page: {record['id']}")
    y = (
        _text(
            renderer, sidebar_x, top, record["orientation"], sidebar_width, "Italic", color="muted"
        )
        - 15
    )
    for note in record.get("notes", []):
        y = _text(renderer, sidebar_x, y, note, sidebar_width) - 10
    y -= 5
    if y < BOTTOM:
        raise LayoutError(f"Ribbon qualifications exceed page: {record['id']} ({y:g})")
    _draw_annotations(renderer, record, anchors)


def _draw_pad_image(renderer, record):
    item = record["illustration"]
    box, caption_y = _pad_image_layout(renderer, record)
    renderer.picture(
        str(renderer.store.path(item["asset_id"], verify=False)),
        *box,
        metadata=item,
    )
    y = _text(renderer, LEFT, caption_y, record["view_note"], RIGHT - LEFT, "Italic")
    if y < BOTTOM:
        raise LayoutError(f"Pad illustration caption exceeds page: {record['id']}")


def _draw_pad_table(renderer, record):
    anchors = {}
    y = (
        _text(
            renderer,
            LEFT,
            _content_top(renderer, record),
            record["orientation"],
            RIGHT - LEFT,
            "Italic",
        )
        - 15
    )
    pins = record["test_pads"]
    boundary = ceil(len(pins) / 2)
    for column, rows in enumerate((pins[:boundary], pins[boundary:])):
        x = LEFT + column * (COLUMN + GAP)
        for dx, label in ((0, "Pad"), (92.5, "X / Y (mm)"), (180, "Function")):
            renderer.tx(x + dx, y, label, BODY, "Bold", "muted")
        bottom = _draw_rows(renderer, rows, x, y - 25, COLUMN, coordinate=True, anchors=anchors)
        if column == 0:
            lower = bottom
        else:
            lower = min(lower, bottom)
    lower -= 10
    for note in record.get("notes", []):
        lower = _text(renderer, LEFT, lower, note, RIGHT - LEFT) - 7.5
    if lower < BOTTOM + 15:
        raise LayoutError(f"Test-pad table exceeds page: {record['id']}")
    _draw_annotations(renderer, record, anchors)


def _draw_overview(renderer, record):
    item = record["illustration"]
    source_floor = BOTTOM + 20
    caption_height = _paragraph_height(renderer, item.get("caption", ""), COLUMN, "Italic")
    image_bottom = source_floor + caption_height + 15
    renderer.picture(
        str(renderer.store.path(item["asset_id"], verify=False)),
        LEFT,
        image_bottom,
        COLUMN,
        TOP - image_bottom,
        metadata=item,
    )
    _text(renderer, LEFT, image_bottom - 15, item.get("caption", ""), COLUMN, "Italic")
    x, y = LEFT + COLUMN + GAP, TOP
    for note in record.get("notes", []):
        y = _text(renderer, x, y, note, COLUMN) - 10
    if y < source_floor:
        raise LayoutError(f"Overview notes overlap sources: {record['id']}")


def draw_auxiliary(renderer, page_or_record, n, total):
    """Draw one already planned auxiliary Page or record, including furniture."""
    record = getattr(page_or_record, "data", page_or_record)
    if "_aux" not in record:
        planned = plan_auxiliary(renderer, record)
        if len(planned) != 1:
            raise LayoutError(f"Auxiliary record requires planning into {len(planned)} pages")
        record = planned[0]
    renderer.header(record)
    mode = record["_aux"]["mode"]
    {
        "panels": _draw_panels,
        "ribbon": _draw_ribbon,
        "pad_image": _draw_pad_image,
        "pad_table": _draw_pad_table,
        "overview": _draw_overview,
    }[mode](renderer, record)
    if hasattr(renderer, "reference_line"):
        renderer.reference_line(record)
    renderer.footer(n, total)
    renderer.c.showPage()
