"""Compact board chapters; pagination never manufactures capability content."""

from __future__ import annotations

from dataclasses import replace
from itertools import groupby

from .auxiliary import plan_auxiliary
from .catalog import Page
from .citations import CitationIndex, plan_citations
from .families import board_order, family_info
from .flow import FlowStyle, FlowUnit, Region, board_units, pack_units
from .render import LayoutError
from .tables import capability_rows, plan_capabilities

TEXT_STYLE = FlowStyle(body_font="Text", size=10, leading=14, gap=6)
PIN_STYLE = FlowStyle(size=8, leading=11, gap=5)
DETAIL_REGIONS = (Region(30, 510, 315, 60), Region(365, 510, 355, 60))


def _identity_items(catalog):
    result = {b["id"]: [] for b in catalog.boards}
    for item in catalog.unresolved:
        result[item["board_id"]].append(item)
    return result


def _opener(renderer, board, identity_items):
    identity = board["id"]
    notes = list(board_units(renderer, board, ("notes",)))
    if board["status"] != "mapped":
        seen = {u.text for u in notes}
        for i, item in enumerate(identity_items):
            text = renderer.clean(item["detail"])
            if text not in seen:
                notes.append(FlowUnit(f"{identity}/identity/{i}", identity, "identity", text))
                seen.add(text)
    # Reserve photo height after measuring actual board-specific notes. The
    # photo and notes share a column; neither receives a fixed clipping budget.
    height = sum(len(renderer.wrap(u.text, 315, 10, "Text")) * 14 + 6 for u in notes)
    photo_height = min(270, max(145, 430 - height))
    note_top = 520 - photo_height - 25
    packed = pack_units(renderer, notes, [Region(30, note_top, 315, 60)], style=TEXT_STYLE)
    if packed.cursor is not None:
        raise LayoutError(f"{identity}: board-specific notes exceed opener column")
    rows = capability_rows(renderer, board)
    plan = plan_capabilities(renderer, rows, Region(365, 520, 355, 60))
    plans = [plan]
    if plan.next_row is not None:
        top = min((p.y - 8 for p in packed.placements), default=note_top)
        if top <= 60:
            raise LayoutError(f"{identity}: no space for remaining capability rows")
        tail = plan_capabilities(renderer, rows, Region(30, top, 315, 60), cursor=plan.next_row)
        if tail.next_row is not None:
            raise LayoutError(f"{identity}: capabilities exceed opening page")
        plans.append(tail)
    cap_lines = tuple(line for plan in plans for line in plan.placements)
    return Page(
        f"chapter:{identity}",
        "opener",
        board["title"],
        {
            "board_id": identity,
            "board": board,
            "photo_box": (30, 520 - photo_height, 315, photo_height),
            "notes_placements": packed.placements,
            "capability_placements": cap_lines,
            "capability_plans": tuple(plans),
            "placements": packed.placements + cap_lines,
            "sections": ("notes", "capabilities", "identity"),
            "pending": board["status"] != "mapped",
        },
    )


def _family_page(renderer, catalog, family, boards):
    facts = catalog.family_notes.get("families", {}).get(family, {}).get("facts", [])
    units = tuple(
        FlowUnit(f"family:{family}/{fact['id']}", "", "family", renderer.clean(fact["text"]))
        for fact in facts
    )
    result = pack_units(
        renderer, units, [Region(365, 510, 355, 65)], style=replace(TEXT_STYLE, gap=12)
    )
    if result.cursor is not None:
        raise LayoutError(f"Family {family}: facts exceed divider")
    return Page(
        f"family:{family}",
        "family",
        family_info(family)[1],
        {"family": family, "boards": boards, "placements": result.placements, "facts": facts},
    )


def _matrix_fits(boards):
    """Apply the production matrix's vertical geometry without reading cells."""
    y = 520 - 9 - 5 - 11
    previous = object()
    for index, board in enumerate(boards):
        family = board.get("family")
        if family != previous:
            if index:
                y -= 4
            previous = family
        if y - 9 * 0.25 < 50:
            return False
        y -= 11
    return True


def plan_matrix_pages(renderer, boards, table, title):
    """Paginate complete matrix rows without dropping facts or shrinking type."""
    del renderer  # Pagination uses the same fixed geometry as matrix_page.
    boards = tuple(boards)
    chunks = []
    current = []
    for board in boards:
        candidate = [*current, board]
        if _matrix_fits(candidate):
            current = candidate
            continue
        if not current or not _matrix_fits([board]):
            raise LayoutError(f"{table}: one matrix row exceeds the print region")
        chunks.append(current)
        current = [board]
    if current:
        chunks.append(current)
    total = len(chunks)
    return [
        Page(
            "matrix-" + table + ("" if index == 0 else f"-{index + 1}"),
            "matrix",
            title if total == 1 else f"{title} ({index + 1}/{total})",
            {"table": table, "boards": chunk},
        )
        for index, chunk in enumerate(chunks)
    ]


def plan_book(renderer, catalog):
    if not hasattr(renderer, "citations"):
        renderer.citations = CitationIndex(catalog)
    result = [
        Page("contents", "contents", "Contents", {}),
        Page("how-read", "how_read", "How to read this atlas", {}),
    ]
    boards = sorted(catalog.boards, key=board_order)
    for kind, title in (
        ("overview", "Radio and power"),
        ("connectivity", "Connectivity"),
        ("compute", "Processing and interfaces"),
        ("memory", "Memory and storage"),
    ):
        result.extend(plan_matrix_pages(renderer, boards, kind, title))
    identities = _identity_items(catalog)
    for family, group in groupby(boards, lambda b: b.get("family")):
        members = list(group)
        result.append(_family_page(renderer, catalog, family, members))
        for board in members:
            chapter = [_opener(renderer, board, identities[board["id"]])]
            if board["status"] == "mapped":
                chapter.append(
                    Page(
                        board["id"],
                        "board",
                        board["title"],
                        {**board, "board": board, "board_id": board["id"], "placements": ()},
                    )
                )
                for aux in catalog.connectors:
                    if aux["board_id"] == board["id"]:
                        chapter.extend(
                            Page(
                                part["id"],
                                part["kind"],
                                part["title"],
                                {**part, "board_id": board["id"], "board": board},
                            )
                            for part in plan_auxiliary(renderer, aux)
                        )
            start, end = len(result) + 1, len(result) + len(chapter)
            result.extend(
                replace(
                    p,
                    data={
                        **p.data,
                        "chapter_start": start,
                        "chapter_end": end,
                        "chapter_key": f"chapter:{board['id']}",
                    },
                )
                for p in chapter
            )
    result.extend(plan_citations(renderer, renderer.citations))
    keys = [p.key for p in result]
    if len(keys) != len(set(keys)):
        raise LayoutError("Chapter page keys must be unique")
    return result
