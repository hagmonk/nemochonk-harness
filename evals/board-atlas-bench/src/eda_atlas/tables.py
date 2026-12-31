"""Measured, unboxed comparison and capability tables for caller-owned regions.

Plans contain no page headers, footers or pagination policy. Matrix cells never
wrap or silently shrink. Capability rows retain source spans and move together
with their qualifications when a caller supplies a second region.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from decimal import Decimal

from reportlab.pdfbase import pdfmetrics

from .families import family_info
from .flow import FlowLine, FlowUnit, board_units
from .render import C, LayoutError


@dataclass(frozen=True)
class Column:
    key: str
    title: str
    width: float
    align: str = "left"
    formatter: Callable[[dict], object] | None = None


@dataclass(frozen=True)
class TableText:
    x: float
    y: float
    text: str
    width: float
    size: float = 9
    font: str = "Body"
    align: str = "left"
    muted: bool = False
    board_id: str | None = None
    key: str = ""


@dataclass(frozen=True)
class TableDot:
    x: float
    y: float
    filled: bool
    board_id: str
    key: str
    radius: float = 1.65


@dataclass(frozen=True)
class TableRule:
    x1: float
    y: float
    x2: float
    width: float = 0.35


@dataclass(frozen=True)
class TablePlan:
    texts: tuple[TableText, ...]
    dots: tuple[TableDot, ...]
    rules: tuple[TableRule, ...]
    used_height: float
    bottom: float
    board_ids: tuple[str, ...]


@dataclass(frozen=True)
class CapabilityRow:
    key: str
    label: str
    group: str
    units: tuple[FlowUnit, ...]


@dataclass(frozen=True)
class CapabilityPlan:
    placements: tuple[FlowLine, ...]
    rows: tuple[CapabilityRow, ...]
    next_row: int | None
    used_height: float
    bottom: float
    rules: tuple[TableRule, ...]


_GROUPS = (
    ("Radio", ("wifi", "bluetooth", "radio_802154")),
    ("Compute", ("cpu", "ram", "flash")),
    ("I/O", ("usb", "adc", "display", "extras")),
    ("Power", ("battery",)),
)
_GROUP_BY_FIELD = {key: group for group, keys in _GROUPS for key in keys}


def _region(region):
    values = (region.x, region.top, region.width, region.bottom)
    if not all(math.isfinite(v) for v in values) or region.width <= 0:
        raise LayoutError("Table requires a finite positive-width region")
    if region.top <= region.bottom:
        raise LayoutError("Table region must have positive height")


def _measure(text, font, size):
    return pdfmetrics.stringWidth(text, font, size)


def _single(text, width, font, size, context):
    if "\n" in text or _measure(text, font, size) > width + 0.01:
        raise LayoutError(f"{context}: no-wrap table cell does not fit {width:g} pt: {text!r}")


def _cell(board, column):
    if column.formatter is not None:
        return column.formatter(board)
    if column.key == "title":
        return board["title"]
    return board["capabilities"]["compact"].get(column.key)


def plan_matrix(
    renderer,
    boards,
    columns,
    region,
    *,
    chapter_numbers=None,
    exceptions=None,
    size=9,
    row_height=14,
    family_width=100,
    family_labels=True,
    family_gap=7,
):
    """Lay out one matrix; preserve input/book order and fail on any overflow.

    ``None``/``"None"`` is a light en dash, while ``"Unvalidated"`` stays
    explicit. Booleans draw filled/empty vector dots. The reserved ``page``
    column accepts only positive integers from ``chapter_numbers``; status
    markers occupy a separate ``exception`` column. A repeated family after
    another family is an ordering error rather than silently re-sorting rows.
    """
    del renderer  # Measurement is independent of canvas and typography mutation.
    _region(region)
    boards, columns = tuple(boards), tuple(columns)
    if size <= 0 or row_height < size or family_gap < 0:
        raise LayoutError("Matrix requires positive font size and sufficient row height")
    if not family_labels:
        family_width = 0
    if (
        not math.isfinite(family_width)
        or family_width < 0
        or any(not math.isfinite(c.width) or c.width <= 6 for c in columns)
    ):
        raise LayoutError("Matrix column widths must be positive")
    if len({c.key for c in columns}) != len(columns):
        raise LayoutError("Matrix column keys must be unique")
    if any(c.align not in {"left", "right", "center"} for c in columns):
        raise LayoutError("Matrix column alignment must be left, right or center")
    width = family_width + sum(c.width for c in columns)
    if width > region.width + 0.01:
        raise LayoutError(f"Matrix columns need {width:g} pt; region has {region.width:g} pt")
    texts, dots, rules = [], [], []
    chapter_numbers, exceptions = chapter_numbers or {}, exceptions or {}
    header_y = region.top - size
    x = region.x + family_width
    for column in columns:
        _single(column.title, column.width - 6, "Bold", size, column.key + " header")
        align = "right" if column.key == "page" else column.align
        anchor = x + {"left": 0, "right": column.width - 6, "center": (column.width - 6) / 2}[align]
        texts.append(
            TableText(
                anchor,
                header_y,
                column.title,
                column.width - 6,
                size,
                "Bold",
                align,
                key=column.key,
            )
        )
        x += column.width
    rules.append(TableRule(region.x, header_y - 5, region.x + width, 0.5))
    y = header_y - 5 - row_height
    previous = object()
    seen = set()
    identities = []
    for board in boards:
        identity = board["id"]
        if identity in identities:
            raise LayoutError(f"Matrix contains duplicate board {identity!r}")
        identities.append(identity)
        family = board.get("family")
        if family != previous:
            if family in seen:
                raise LayoutError(f"Matrix family {family!r} is not contiguous in book order")
            seen.add(family)
            if len(identities) > 1:
                y -= family_gap
                rules.append(TableRule(region.x, y + size + 1, region.x + width))
            if family_labels:
                label = family_info(family)[1]
                _single(label, family_width - 7, "Body", size, "family")
                texts.append(
                    TableText(region.x, y, label, family_width - 7, size, muted=True, key="family")
                )
            previous = family
        if y - size * 0.25 < region.bottom:
            raise LayoutError(
                f"Matrix overflow before {identity}; paginate rows without truncation"
            )
        x = region.x + family_width
        for column in columns:
            available = column.width - 6
            align = "right" if column.key == "page" else column.align
            anchor = x + {"left": 0, "right": available, "center": available / 2}[align]
            if column.key == "page":
                value = chapter_numbers.get(identity)
                if value is not None and (type(value) is not int or value <= 0):
                    raise LayoutError(f"{identity}: matrix page must be a positive integer")
            elif column.key == "exception":
                value = exceptions.get(identity)
            else:
                value = _cell(board, column)
            if isinstance(value, bool):
                dots.append(
                    TableDot(x + available / 2, y + size * 0.3, value, identity, column.key)
                )
            elif value is not None or column.key != "exception":
                missing = value is None or value == "None"
                text = "–" if missing else "?" if value == "Unvalidated" else str(value)
                _single(text, available, "Body", size, f"{identity}/{column.key}")
                texts.append(
                    TableText(
                        anchor,
                        y,
                        text,
                        available,
                        size,
                        align=align,
                        muted=missing,
                        board_id=identity,
                        key=column.key,
                    )
                )
            x += column.width
        y -= row_height
    bottom = y + row_height - size * 0.25 if boards else header_y - 5
    return TablePlan(
        tuple(texts), tuple(dots), tuple(rules), region.top - bottom, bottom, tuple(identities)
    )


def _draw_text(canvas, mark):
    # Bypass Renderer.clean: the null en dash must remain an en dash.
    canvas.setFont(mark.font, mark.size)
    canvas.setFillColor(C["muted"] if mark.muted else C["ink"])
    method = {"left": "drawString", "right": "drawRightString", "center": "drawCentredString"}[
        mark.align
    ]
    getattr(canvas, method)(mark.x, mark.y, mark.text)


def draw_table(renderer, plan):
    """Draw a measured matrix without boxes, zebra fills or page furniture."""
    canvas = renderer.c
    canvas.saveState()
    for rule in plan.rules:
        canvas.setStrokeColor(C["muted"])
        canvas.setLineWidth(rule.width)
        canvas.line(rule.x1, rule.y, rule.x2, rule.y)
    for mark in plan.texts:
        _draw_text(canvas, mark)
        if mark.board_id and mark.key in {"title", "page"}:
            actual = _measure(mark.text, mark.font, mark.size)
            left = mark.x - (
                actual if mark.align == "right" else actual / 2 if mark.align == "center" else 0
            )
            canvas.linkRect(
                "",
                "chapter:" + mark.board_id,
                (left, mark.y - 2, left + actual, mark.y + mark.size),
                relative=1,
                thickness=0,
            )
    canvas.setStrokeColor(C["ink"])
    canvas.setFillColor(C["ink"])
    canvas.setLineWidth(0.55)
    for dot in plan.dots:
        canvas.circle(dot.x, dot.y, dot.radius, stroke=1, fill=int(dot.filled))
    canvas.restoreState()


def numeric_value(value, unit):
    """Strip an explicitly matching unit; never infer or convert memory units.

    Compound banks or mismatching units require another column or an explicit
    exception, rather than discarding the non-primary capacity.
    """
    if value in (None, "None", "Unvalidated"):
        return value
    match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)\s+" + re.escape(unit), str(value))
    if not match:
        raise LayoutError(f"Expected one numeric capacity in {unit}, got {value!r}")
    return match.group(1)


_SI_BYTES = {
    "B": Decimal(1),
    "KB": Decimal(1000),
    "MB": Decimal(1000000),
    "GB": Decimal(1000000000),
}
MEMORY_UNITS_NOTE = (
    "Capacity columns use decimal kB (1,000 B) and MB (1,000,000 B); "
    "named secondary banks remain separate. Source quantities are retained in each chapter."
)


def memory_cells(board):
    """Separate every compact memory bank and normalize its explicit SI unit.

    No installed eMMC, omitted secondary bank, or EEPROM capacity is inferred.
    A missing bank is a null cell, not a zero-byte estimate.
    """
    compact = board["capabilities"]["compact"]
    result = dict.fromkeys(
        (
            "ram_kb",
            "psram_kb",
            "coprocessor_kb",
            "bram_kb",
            "flash_mb",
            "coprocessor_mb",
            "storage_kind",
        )
    )
    for field, destination in (("ram", "ram_kb"), ("flash", "flash_mb")):
        value = compact.get(field)
        related = (
            ("ram_kb", "psram_kb", "coprocessor_kb", "bram_kb")
            if field == "ram"
            else ("flash_mb", "coprocessor_mb", "storage_kind")
        )
        if value in (None, "Unvalidated"):
            result.update(dict.fromkeys(related, "Unvalidated"))
            continue
        if value == "None":
            continue
        if field == "flash" and value in {"Boot EEPROM", "Removable"}:
            result["storage_kind"] = value
            continue
        for index, component in enumerate(value.split(" + ")):
            match = re.fullmatch(
                r"([0-9]+(?:\.[0-9]+)?) (B|KB|MB|GB)(?: (PSRAM|coprocessor|BRAM|config))?",
                component,
            )
            if not match:
                raise LayoutError(f"{board['id']}: cannot separate {field} capacity {component!r}")
            number, unit, bank = match.groups()
            if index == 0:
                if bank not in (None, "config") or bank == "config" and field != "flash":
                    raise LayoutError(f"{board['id']}: unexpected primary {field} bank {bank!r}")
                key = destination
            else:
                allowed = (
                    {"PSRAM": "psram_kb", "coprocessor": "coprocessor_kb", "BRAM": "bram_kb"}
                    if field == "ram"
                    else {"coprocessor": "coprocessor_mb"}
                )
                if bank not in allowed:
                    raise LayoutError(
                        f"{board['id']}: unnamed or unsupported secondary {field} bank"
                    )
                key = allowed[bank]
            if result[key] is not None:
                raise LayoutError(f"{board['id']}: duplicate capacity bank {key}")
            target = _SI_BYTES["KB" if field == "ram" else "MB"]
            normalized = Decimal(number) * _SI_BYTES[unit] / target
            number_text = format(normalized, ",f")
            result[key] = number_text.rstrip("0").rstrip(".") if "." in number_text else number_text
            if field == "flash" and index == 0:
                result["storage_kind"] = "Config flash" if bank == "config" else "Flash"
    return result


def comparison_columns(kind, boards, *, width=690, size=9, family_width=100):
    """Size no-wrap columns from actual rows; split wide sets instead of shrink.

    ``processing`` retains compound capacities with their units. Callers wanting
    unit headers can supply narrower, typed scalar columns via ``numeric_value``.
    """
    definitions = {
        "connectivity": (
            ("wifi", "Wi-Fi"),
            ("bluetooth", "Bluetooth"),
            ("radio_802154", "802.15.4"),
            ("usb", "USB"),
            ("adc", "ADC"),
            ("battery", "Battery"),
        ),
        "processing": (
            ("cpu", "Processor"),
            ("ram", "RAM"),
            ("flash", "Flash"),
            ("display", "Display"),
        ),
        "compute": (("cpu", "Processor"), ("display", "Display")),
        "memory": (
            ("ram_kb", "RAM (kB)"),
            ("psram_kb", "PSRAM (kB)"),
            ("coprocessor_kb", "Co-RAM (kB)"),
            ("bram_kb", "BRAM (kB)"),
            ("flash_mb", "Flash (MB)"),
            ("coprocessor_mb", "Co-flash (MB)"),
            ("storage_kind", "Storage"),
        ),
        "storage": (("flash", "Flash"), ("display", "Display")),
    }
    if kind not in definitions:
        raise LayoutError(f"Unknown comparison table {kind!r}")
    boards = tuple(boards)
    columns = []
    for key, title in (("title", "Board"), ("page", "Page"), ("exception", ""), *definitions[kind]):
        formatter = None
        if kind == "memory" and key not in {"title", "page", "exception"}:
            formatter = lambda b, k=key: memory_cells(b)[k]
        values = [
            formatter(b)
            if formatter
            else b["title"]
            if key == "title"
            else b["capabilities"]["compact"].get(key)
            for b in boards
        ]
        if key == "page":
            values = ["999"]
        if key == "exception":
            values = ["*"]
        extent = max(
            [_measure(title, "Bold", size)]
            + [
                _measure(
                    "–" if v in (None, "None") else "?" if v == "Unvalidated" else str(v),
                    "Body",
                    size,
                )
                for v in values
            ]
        )
        if key == "radio_802154":
            formatter = lambda b: {"Yes": True, "None": False}.get(
                b["capabilities"]["compact"]["radio_802154"], "Unvalidated"
            )
        columns.append(
            Column(
                key,
                title,
                extent + 9,
                "right"
                if key in {"page", "ram", "flash"} or key.endswith(("_kb", "_mb"))
                else "center"
                if key == "radio_802154"
                else "left",
                formatter,
            )
        )
    required = family_width + sum(c.width for c in columns)
    if required > width + 0.01:
        raise LayoutError(
            f"{kind} comparison needs {required:.1f} pt at {size:g} pt; split columns or provide a wider region ({width:g} available)"
        )
    return tuple(columns)


def overview_value(board, key):
    """Derive a dot only from a supported, explicit compact capability value."""
    compact = board["capabilities"]["compact"]
    field = {
        "le": "bluetooth",
        "classic": "bluetooth",
        "charger": "battery",
        "battery_input": "battery",
        "rtc": "battery",
    }.get(key, key)
    value = compact.get(field)
    if value in (None, "Unvalidated"):
        return "Unvalidated"
    if value == "None":
        return False
    if key == "wifi" and re.fullmatch(r"Wi-Fi [4-7] · (2\.4|2\.4/5|2\.4/5/6) GHz", value):
        return True
    if key in {"le", "classic"} and re.fullmatch(r"\d+\.\d+ LE( \+ Classic)?", value):
        return key == "le" or "+ Classic" in value
    if key == "radio_802154" and value == "Yes":
        return True
    if key in {"charger", "battery_input", "rtc"} and value in {
        "Charger",
        "Input only",
        "RTC only",
    }:
        return {
            "charger": value == "Charger",
            "battery_input": value in {"Charger", "Input only"},
            "rtc": value == "RTC only",
        }[key]
    raise LayoutError(f"{board['id']}: cannot infer overview {key} from {value!r}")


def plan_overview(
    renderer,
    boards,
    region,
    *,
    chapter_numbers=None,
    exceptions=None,
    size=9,
    row_height=10.5,
    family_width=100,
):
    """One compact presence matrix, subject to the same measured overflow check.

    Battery input includes boards with chargers; RTC backup has its own column.
    Question mark means unvalidated, empty dot confirmed absent, filled dot present.
    """
    boards = tuple(boards)
    title_width = (
        max(
            [_measure("Board", "Bold", size)] + [_measure(b["title"], "Body", size) for b in boards]
        )
        + 10
    )
    columns = [
        Column("title", "Board", title_width),
        Column("page", "Page", 30, "right"),
        Column("exception", "", 12),
    ]
    headings = (
        ("wifi", "Wi-Fi"),
        ("le", "LE"),
        ("classic", "Classic"),
        ("radio_802154", "802.15.4"),
        ("charger", "Charger"),
        ("battery_input", "Cell input"),
        ("rtc", "RTC"),
    )
    remaining = region.width - family_width - sum(c.width for c in columns)
    for key, title in headings:
        columns.append(
            Column(
                key,
                title,
                remaining / len(headings),
                "center",
                lambda b, k=key: overview_value(b, k),
            )
        )
    return plan_matrix(
        renderer,
        boards,
        columns,
        region,
        chapter_numbers=chapter_numbers,
        exceptions=exceptions,
        size=size,
        row_height=row_height,
        family_width=family_width,
        family_gap=4,
    )


def capability_rows(renderer, board):
    """Return complete canonical fields and attached qualifications exactly once.

    Sources are intentionally caller-owned, extracted separately with
    ``board_units(..., ('sources',))``. Unscoped legacy notes remain explicit
    I/O rows; this function neither drops nor invents source facts.
    """
    units = [
        u
        for u in board_units(renderer, board, ("capabilities", "sources"))
        if u.section == "capabilities"
    ]
    groups = {}
    for unit in units:
        groups.setdefault(unit.group_id or unit.unit_id, []).append(unit)
    result = []
    for identity, members in groups.items():
        primary = members[0]
        key = identity.rsplit("/", 1)[-1]
        label = primary.context_label or "Notes"
        result.append(CapabilityRow(key, label, _GROUP_BY_FIELD.get(key, "I/O"), tuple(members)))
    order = {name: index for index, (name, _) in enumerate(_GROUPS)}
    return tuple(sorted(result, key=lambda row: order[row.group]))


def _segments(text, width, font, size, *, start=0):
    """Return exact source slices; bounded width/75-character prose measure."""
    result = []
    position = start
    while position < len(text):
        while position < len(text) and text[position].isspace():
            position += 1
        if position >= len(text):
            break
        stop = position
        while (
            stop < len(text)
            and text[stop] != "\n"
            and stop - position < 75
            and _measure(text[position : stop + 1], font, size) <= width + 0.01
        ):
            stop += 1
        if stop == position:
            raise LayoutError(f"Capability column cannot fit one character: {text[position]!r}")
        if stop < len(text) and not text[stop].isspace():
            word = max(text.rfind(" ", position, stop), text.rfind("\t", position, stop))
            if word > position:
                stop = word
        end = stop
        while end > position and text[end - 1].isspace():
            end -= 1
        result.append((position, end))
        position = stop
    return result


def _row_lines(row, region, label_width, size, qualification_size, leading):
    lines = []
    value_x = region.x + label_width
    value_width = region.width - label_width
    offset = 0.0

    def add(unit, text_start, text_end, x, width, font, point_size, role, dy):
        lines.append(
            FlowLine(
                x,
                -dy,
                width,
                unit.text[text_start:text_end],
                font,
                point_size,
                unit.unit_id,
                unit.board_id,
                unit.section,
                unit.contact_id,
                unit.url,
                role,
                text_start,
                text_end,
                0,
                unit.group_id,
                unit.context_label,
            )
        )

    for index, unit in enumerate(row.units):
        prefix = row.label + ": "
        is_primary = index == 0 and unit.text.startswith(prefix) and unit.kind != "qualification"
        if is_primary:
            _single(row.label, label_width - 9, "Body", size, f"{unit.unit_id} label")
            # The colon/space remain in source spans even though the label is
            # visually a separate fixed-width column.
            add(unit, 0, len(prefix), region.x, label_width - 6, "Body", size, "label", offset)
            segments = _segments(unit.text, value_width, "Body", size, start=len(prefix))
            for line_index, (start, end) in enumerate(segments):
                add(
                    unit,
                    start,
                    end,
                    value_x,
                    value_width,
                    "Body",
                    size,
                    "body",
                    offset + line_index * leading,
                )
            offset += max(1, len(segments)) * leading
        else:
            q_leading = qualification_size * 1.3
            q_x = value_x + 8
            q_width = value_width - 8
            segments = _segments(unit.text, q_width, "Body", qualification_size)
            for line_index, (start, end) in enumerate(segments):
                add(
                    unit,
                    start,
                    end,
                    q_x,
                    q_width,
                    "Body",
                    qualification_size,
                    "body",
                    offset + line_index * q_leading,
                )
            offset += len(segments) * q_leading + 2
    return tuple(lines), offset + 3


def plan_capabilities(
    renderer,
    board_or_rows,
    region,
    *,
    label_width=90,
    size=10,
    qualification_size=8,
    leading=13,
    cursor=0,
):
    """Measure whole capability rows; ``next_row`` explicitly reports overflow.

    Pass the same ``rows`` with ``cursor=previous.next_row`` for another region.
    No field or qualification is split or repeated. An individually oversized
    row raises LayoutError so the caller must provide a wider/taller region.
    """
    _region(region)
    if min(size, qualification_size) <= 0 or leading < size:
        raise LayoutError("Capability typography requires positive size and sufficient leading")
    if label_width <= 9 or region.width - label_width <= 8:
        raise LayoutError("Capability table requires positive label and value columns")
    rows = (
        capability_rows(renderer, board_or_rows)
        if isinstance(board_or_rows, dict)
        else tuple(board_or_rows)
    )
    if type(cursor) is not int or not 0 <= cursor <= len(rows):
        raise LayoutError("Capability cursor must reference an existing row boundary")
    placements, rules = [], []
    y = region.top - size
    previous_group = None
    next_row = None
    for index in range(cursor, len(rows)):
        row = rows[index]
        lines, height = _row_lines(row, region, label_width, size, qualification_size, leading)
        group_height = 17 if row.group != previous_group else 0
        needed = height + group_height
        if y - needed + leading - size * 0.25 < region.bottom:
            next_row = index
            if not placements and needed > region.top - region.bottom:
                raise LayoutError(
                    f"Capability field {row.key!r} and its qualifications need {needed:.1f} pt; region has {region.top - region.bottom:g} pt"
                )
            break
        if group_height:
            unit = row.units[0]
            placements.append(
                FlowLine(
                    region.x,
                    y,
                    region.width,
                    row.group,
                    "Bold",
                    size,
                    unit.unit_id,
                    unit.board_id,
                    "capabilities",
                    None,
                    None,
                    "group",
                    None,
                    None,
                    0,
                )
            )
            if previous_group is not None:
                rules.append(TableRule(region.x, y + size + 1, region.x + region.width))
            y -= group_height
        placements.extend(replace(line, y=y + line.y) for line in lines)
        y -= height
        previous_group = row.group
    bottom = y + leading - size * 0.25 if placements else region.top
    return CapabilityPlan(
        tuple(placements), rows, next_row, region.top - bottom, bottom, tuple(rules)
    )


def draw_capabilities(renderer, plan):
    """Draw a measured two-column sans table with Roman qualifiers."""
    renderer.c.saveState()
    for rule in plan.rules:
        renderer.c.setStrokeColor(C["line"])
        renderer.c.setLineWidth(rule.width)
        renderer.c.line(rule.x1, rule.y, rule.x2, rule.y)
    for line in plan.placements:
        _draw_text(
            renderer.c, TableText(line.x, line.y, line.text, line.width, line.size, line.font)
        )
    renderer.c.restoreState()
