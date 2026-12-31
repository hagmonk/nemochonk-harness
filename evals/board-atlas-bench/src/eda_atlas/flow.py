"""Immutable board facts and measured flow through caller-owned print regions."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from reportlab.pdfbase import pdfmetrics

from .details import _FIELDS, _pin_entries, _text
from .render import LayoutError


@dataclass(frozen=True)
class FlowUnit:
    unit_id: str
    board_id: str
    section: str
    text: str
    label: str = ""
    contact_id: str | None = None
    url: str | None = None
    kind: str = "prose"
    group_id: str | None = None
    context_label: str = ""


@dataclass(frozen=True)
class Region:
    x: float
    top: float
    width: float
    bottom: float


@dataclass(frozen=True)
class FlowStyle:
    body_font: str = "Body"
    label_font: str = "Bold"
    size: float = 10
    leading: float = 15
    gap: float = 5


@dataclass(frozen=True)
class FlowCursor:
    unit_index: int = 0
    text_offset: int = 0


@dataclass(frozen=True)
class FlowLine:
    x: float
    y: float
    width: float
    text: str
    font: str
    size: float
    unit_id: str
    board_id: str
    section: str
    contact_id: str | None
    url: str | None
    role: str
    text_start: int | None
    text_end: int | None
    region_index: int
    group_id: str | None = None
    context_label: str = ""


@dataclass(frozen=True)
class FlowResult:
    placements: tuple[FlowLine, ...]
    cursor: FlowCursor | None


def board_units(renderer, board, sections=("capabilities", "notes", "pin_functions")):
    """Extract one board, retaining source identity independently of pagination.

    ``sources`` is an optional separate section; capability sources remain with
    capabilities by default. No extraction depends on catalog or page ordering.
    """
    result = []
    identity = board["id"]

    def add(section, key, text, **metadata):
        result.append(
            FlowUnit(
                f"{identity}/{section}/{key}",
                identity,
                section,
                renderer.clean(_text(text)),
                **metadata,
            )
        )

    for section in sections:
        if section == "capabilities":
            caps = board["capabilities"]
            represented = set()
            metadata = getattr(getattr(renderer, "catalog", None), "metadata", {}) or {}
            field_metadata = metadata.get("capability_fields", {})
            qualifications = caps.get("qualifications", [])
            field_qualifications = qualifications if isinstance(qualifications, dict) else {}
            qualified_fields = set()

            def qualify(
                key,
                canonical,
                title,
                field_qualifications=field_qualifications,
                section=section,
                represented=represented,
                qualified_fields=qualified_fields,
            ):
                values = field_qualifications.get(key, [])
                for index, value in enumerate(
                    values if isinstance(values, (list, tuple)) else [values]
                ):
                    value = _text(value)
                    if value != canonical:
                        add(
                            section,
                            f"qualifications/{key}/{index}",
                            value,
                            kind="qualification",
                            group_id=f"{identity}/{section}/{key}",
                            context_label=title,
                        )
                        represented.add(value)
                qualified_fields.add(key)

            for key, title in _FIELDS:
                title = field_metadata.get(key, {}).get("title", title)
                value = _text(caps.get(key))
                add(
                    section,
                    key,
                    f"{title}: {value}",
                    group_id=f"{identity}/{section}/{key}",
                    context_label=title,
                )
                represented.update((value, f"{title}: {value}"))
                qualify(key, value, title)
            excluded = {key for key, _ in _FIELDS} | {
                "compact",
                "record_notes",
                "qualifications",
                "sources",
                "verified",
                "status",
                "title",
                "readiness",
                "identity_status",
                "identity_validity",
                "pinout_validity",
                "capability_status",
                "notes",
            }
            for key, value in caps.items():
                if key not in excluded:
                    title = field_metadata.get(key, {}).get(
                        "title", key.replace("_", " ").capitalize()
                    )
                    add(
                        section,
                        key,
                        f"{title}: {_text(value)}",
                        group_id=f"{identity}/{section}/{key}",
                        context_label=title,
                    )
                    represented.add(_text(value))
                    qualify(key, _text(value), title)
            for key in field_qualifications:
                if key in qualified_fields:
                    continue
                # Preserve newly introduced field-local facts even before a
                # canonical field value is available to this renderer.
                title = field_metadata.get(key, {}).get("title", key.replace("_", " ").capitalize())
                add(
                    section,
                    f"qualification_field/{key}",
                    title,
                    group_id=f"{identity}/{section}/{key}",
                    context_label=title,
                )
                qualify(key, None, title)
            for field in ("record_notes", "qualifications", "notes"):
                if field == "qualifications" and isinstance(qualifications, dict):
                    continue
                notes = caps.get(field, [])
                for index, value in enumerate(notes if isinstance(notes, list) else [notes]):
                    value = _text(value)
                    if value not in represented:
                        add(section, f"{field}/{index}", value, kind="qualification")
                        represented.add(value)
            if "sources" not in sections:
                for index, source in enumerate(caps.get("sources", [])):
                    add(
                        section,
                        f"source/{index}",
                        "Source: " + source["title"],
                        url=source["url"],
                        kind="source",
                    )
        elif section == "notes":
            for field in ("notes", "extras"):
                for index, text in enumerate(board.get(field, [])):
                    add(section, f"{field}/{index}", text)
        elif section == "pin_functions":
            for entry in _pin_entries(renderer, board):
                label = f"{entry['group']} | pin {entry['pin']} | {entry['gpio']}"
                add(
                    section,
                    entry["contact_id"],
                    entry["functions"],
                    label=renderer.clean(label),
                    contact_id=entry["contact_id"],
                    kind="contact",
                )
        elif section == "sources":
            seen = set()
            for source in [
                *board.get("sources", []),
                *board.get("capabilities", {}).get("sources", []),
            ]:
                pair = (source["title"], source["url"])
                if pair not in seen:
                    add(section, len(seen), "Source: " + pair[0], url=pair[1], kind="source")
                    seen.add(pair)
        else:
            raise ValueError(f"Unknown board detail section: {section}")
    ids = [unit.unit_id for unit in result]
    if len(ids) != len(set(ids)):
        raise ValueError("Board detail unit identities must be unique")
    return tuple(result)


def _segments(text, offset, width, font, size):
    """Return measured lines with original character spans, including long words."""
    character_limit = 75 if font in {"Text", "Italic"} and size >= 10 else None
    lines = []
    pos = offset
    while pos < len(text):
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos == len(text):
            break
        start, end = pos, pos
        paragraph_end = text.find("\n", pos)
        paragraph = text[pos : paragraph_end if paragraph_end >= 0 else len(text)]
        for match in re.finditer(r"\S+", paragraph):
            candidate_end = pos + match.end()
            if (
                character_limit is None or candidate_end - start <= character_limit
            ) and pdfmetrics.stringWidth(text[start:candidate_end], font, size) <= width:
                end = candidate_end
            else:
                break
        if end == start:
            end = start + 1
            if pdfmetrics.stringWidth(text[start:end], font, size) > width:
                raise LayoutError("Flow region cannot fit one character")
            while (
                end < len(text)
                and (character_limit is None or end - start < character_limit)
                and not text[end].isspace()
                and (pdfmetrics.stringWidth(text[start : end + 1], font, size) <= width)
            ):
                end += 1
        lines.append((text[start:end], start, end))
        pos = end
    return lines


def pack_units(
    renderer, units, regions, cursor=None, style=None, *, keep_whole=(), keep_groups=False
):
    """Pack complete facts into regions; the returned cursor reflows at any width.

    Region top/bottom bound the line boxes. Each baseline is ``top - size``;
    subsequent baselines follow ``leading``. The caller draws these placements
    and owns section headings, page boundaries, links and navigation.
    """
    del renderer  # Kept in the API beside board_units; measurement uses font metrics.
    style = style or FlowStyle()
    if (
        not all(math.isfinite(v) for v in (style.size, style.leading, style.gap))
        or style.size < 7
        or style.leading < style.size
        or style.gap < 0
    ):
        raise LayoutError("Flow requires finite type >=7 pt, adequate leading and nonnegative gap")
    units = tuple(units)
    state = cursor or FlowCursor()
    if not 0 <= state.unit_index <= len(units) or state.text_offset < 0:
        raise ValueError("Invalid flow cursor")
    if state.unit_index == len(units):
        if state.text_offset:
            raise ValueError("Completed flow cursor has a text offset")
        return FlowResult((), None)
    if state.text_offset > len(units[state.unit_index].text):
        raise ValueError("Flow cursor is beyond its source text")
    placements = []
    index, offset = state.unit_index, state.text_offset
    for region_index, region in enumerate(regions):
        if (
            not all(math.isfinite(v) for v in (region.x, region.top, region.width, region.bottom))
            or region.width <= 0
            or region.top <= region.bottom
        ):
            raise LayoutError("Flow requires a finite positive region")
        y = region.top
        visible_groups = set()
        while index < len(units):
            unit = units[index]
            indent = 7.5 if unit.kind == "qualification" else 0
            width = region.width - indent
            body_font = (
                "Italic"
                if unit.kind == "qualification" and style.body_font == "Text"
                else style.body_font
            )
            body = _segments(unit.text, offset, width, body_font, style.size)
            if not body:
                index, offset = index + 1, 0
                continue
            label = _segments(unit.label, 0, width, style.label_font, style.size)
            if (
                unit.group_id
                and unit.context_label
                and unit.group_id not in visible_groups
                and (unit.kind == "qualification" or offset > 0)
            ):
                label = (
                    _segments(
                        unit.context_label + " (continued)", 0, width, style.label_font, style.size
                    )
                    + label
                )
            available = math.floor((y - region.bottom + 1e-7) / style.leading)
            capacity = math.floor((region.top - region.bottom + 1e-7) / style.leading)
            needed = len(label) + len(body)
            if unit.group_id and offset == 0 and unit.group_id not in visible_groups:
                group_height = needed * style.leading
                for following in units[index + 1 :]:
                    if following.group_id != unit.group_id:
                        break
                    following_width = region.width - (
                        7.5 if following.kind == "qualification" else 0
                    )
                    following_font = (
                        "Italic"
                        if following.kind == "qualification" and style.body_font == "Text"
                        else style.body_font
                    )
                    count = len(
                        _segments(following.text, 0, following_width, following_font, style.size)
                    ) + len(
                        _segments(following.label, 0, following_width, style.label_font, style.size)
                    )
                    group_height += style.gap + count * style.leading
                if group_height > y - region.bottom + 1e-7 and (
                    keep_groups or group_height <= region.top - region.bottom + 1e-7
                ):
                    break
            if available <= len(label):
                break
            if (
                offset == 0
                and needed > available
                and (needed <= capacity or unit.kind in keep_whole)
            ):
                break
            selected = body[: available - len(label)]
            for role, lines, font in (
                ("label", label, style.label_font),
                ("body", selected, body_font),
            ):
                for text, start, end in lines:
                    placements.append(
                        FlowLine(
                            region.x + indent,
                            y - style.size,
                            width,
                            text,
                            font,
                            style.size,
                            unit.unit_id,
                            unit.board_id,
                            unit.section,
                            unit.contact_id,
                            unit.url,
                            role,
                            start if role == "body" else None,
                            end if role == "body" else None,
                            region_index,
                            unit.group_id,
                            unit.context_label,
                        )
                    )
                    y -= style.leading
            if unit.group_id:
                visible_groups.add(unit.group_id)
            offset = selected[-1][2]
            if len(selected) < len(body):
                break
            index, offset = index + 1, 0
            y -= style.gap
        if index == len(units):
            return FlowResult(tuple(placements), None)
    return FlowResult(tuple(placements), FlowCursor(index, offset))
