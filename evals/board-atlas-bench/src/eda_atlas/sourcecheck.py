"""Offline comparison of compiled board contacts with pinned KiCad symbol sources."""

from __future__ import annotations

from pathlib import Path

import sexpdata


class SourceCheckError(ValueError):
    """A source model or its compiled contact mapping cannot be verified."""


def _kind(node, name):
    return isinstance(node, list) and bool(node) and node[0] == sexpdata.Symbol(name)


def _children(node, name):
    return [child for child in node[1:] if _kind(child, name)]


def read_kicad_pins(path: Path, symbol_name: str | None = None) -> dict[str, str]:
    """Read one symbol, including nested units, without mixing adjacent library symbols.

    Inherited symbols are rejected rather than silently omitting their base pins.
    Duplicate numbers, including conflicting multi-unit definitions, are ambiguous
    for this physical-contact audit and require a source correction.
    """
    path = Path(path)
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise SourceCheckError(f"{path.name}: cannot read KiCad source") from exc
    try:
        tree = sexpdata.loads(source, nil=None, true=None, false=None)
    except Exception as exc:
        # sexpdata's syntax exceptions do not share a public base exception.
        raise SourceCheckError(f"{path.name}: invalid KiCad S-expression") from exc
    if _kind(tree, "kicad_symbol_lib"):
        candidates = _children(tree, "symbol")
    elif _kind(tree, "symbol"):
        candidates = [tree]
    else:
        raise SourceCheckError(f"{path.name}: expected KiCad symbol library or symbol")
    if symbol_name is not None:
        candidates = [s for s in candidates if len(s) > 1 and s[1] == symbol_name]
    if len(candidates) != 1:
        raise SourceCheckError(
            f"{path.name}: expected exactly one symbol"
            f"{f' named {symbol_name!r}' if symbol_name is not None else '; specify symbol_name'};"
            f" found {len(candidates)}"
        )
    selected = candidates[0]
    name = selected[1]
    result = {}

    def visit(symbol):
        if _children(symbol, "extends"):
            raise SourceCheckError(f"{path.name}: symbol {name!r} inherits unsupported base pins")
        for pin in _children(symbol, "pin"):
            values = {}
            for field in ("number", "name"):
                nodes = _children(pin, field)
                if len(nodes) != 1 or len(nodes[0]) < 2 or not isinstance(nodes[0][1], str):
                    raise SourceCheckError(f"{path.name}: symbol {name!r} has invalid pin {field}")
                values[field] = nodes[0][1]
                if not values[field].strip():
                    raise SourceCheckError(f"{path.name}: symbol {name!r} has empty pin {field}")
            number, signal = values["number"], values["name"]
            if number in result:
                raise SourceCheckError(
                    f"{path.name}: symbol {name!r} duplicate source pin {number}:"
                    f" {result[number]!r} / {signal!r}"
                )
            result[number] = signal
        for child in _children(symbol, "symbol"):
            visit(child)

    visit(selected)
    if not result:
        raise SourceCheckError(f"{path.name}: symbol {name!r} contains no pins")
    return result


def _normalize(signal: str) -> str:
    signal = signal.strip()
    if signal.startswith("IO") and signal[2:].isascii() and signal[2:].isdecimal():
        return "GPIO" + signal[2:]
    return signal


def audit_catalog(catalog, store) -> list[str]:
    """Verify every opted-in board against its pinned source; never fetch assets.

    Every numbered source pin and compiled edge contact must appear exactly once.
    Non-numeric symbol contacts (such as an exposed pad named EXP) are outside
    this edge-pin audit; read_kicad_pins still exposes them to other callers.
    Only IO-number spelling is normalized automatically. Board-specific signal
    aliases must be explicit in provenance.kicad_check.aliases.
    """
    audited = []
    for board in catalog.boards:
        check = board.get("provenance", {}).get("kicad_check")
        if check is None:
            continue
        prefix = board["id"]
        if not isinstance(check, dict) or not isinstance(check.get("asset_id"), str):
            raise SourceCheckError(f"{prefix}: kicad_check requires asset_id")
        aliases = check.get("aliases", {})
        if not isinstance(aliases, dict) or any(
            not isinstance(k, str) or not k.strip() or not isinstance(v, str) or not v.strip()
            for k, v in aliases.items()
        ):
            raise SourceCheckError(f"{prefix}: aliases must map source names to signal strings")
        symbol_name = check.get("symbol_name")
        if symbol_name is not None and not isinstance(symbol_name, str):
            raise SourceCheckError(f"{prefix}: symbol_name must be a string")
        asset_id = check["asset_id"]
        try:
            source_pins = read_kicad_pins(store.path(asset_id), symbol_name)
        except SourceCheckError as exc:
            raise SourceCheckError(f"{prefix} [{asset_id}]: {exc}") from exc
        unused = set(aliases) - set(source_pins.values())
        if unused:
            raise SourceCheckError(
                f"{prefix} [{asset_id}]: unknown source aliases {sorted(unused)}"
            )
        source_pins = {
            number: signal
            for number, signal in source_pins.items()
            if number.isascii() and number.isdecimal()
        }
        if not source_pins:
            raise SourceCheckError(f"{prefix} [{asset_id}]: source has no numbered edge contacts")
        compiled = {}
        for edge in ("left", "right", "top", "bottom"):
            for contact in board.get(edge, []):
                number = str(contact.get("pin", ""))
                if not number.isascii() or not number.isdecimal():
                    raise SourceCheckError(f"{prefix}: {edge} contact requires numeric source pin")
                if number in compiled:
                    raise SourceCheckError(f"{prefix}: duplicate compiled pin {number}")
                signal = contact.get("gpio")
                if not isinstance(signal, str) or not signal.strip():
                    raise SourceCheckError(f"{prefix}: compiled pin {number} has no signal")
                compiled[number] = signal
        problems = []
        for number, source_signal in source_pins.items():
            expected = _normalize(aliases.get(source_signal, source_signal))
            if number not in compiled:
                problems.append(f"source pin {number} {source_signal!r}: missing compiled contact")
            elif _normalize(compiled[number]) != expected:
                problems.append(
                    f"source pin {number} {source_signal!r} -> {expected!r}:"
                    f" compiled {compiled[number]!r}"
                )
        for number in compiled.keys() - source_pins.keys():
            problems.append(f"compiled pin {number} {compiled[number]!r}: absent from source")
        if problems:
            raise SourceCheckError(f"{prefix} [{asset_id}]: " + "; ".join(problems))
        audited.append(prefix)
    return audited
