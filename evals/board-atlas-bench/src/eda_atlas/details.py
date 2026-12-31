"""Canonical text and physical contact facts consumed by chapter flow."""

import re

_FIELDS = (
    ("wifi", "Wi-Fi"),
    ("bluetooth", "Bluetooth"),
    ("radio_802154", "802.15.4"),
    ("cpu", "Processor"),
    ("ram", "RAM"),
    ("flash", "Flash / storage"),
    ("usb", "USB"),
    ("adc", "ADC"),
    ("battery", "Battery"),
    ("display", "Display / video"),
    ("extras", "Other capabilities"),
)


def _text(value):
    if value is None:
        return "Unvalidated"
    if isinstance(value, (list, tuple)):
        return "; ".join(_text(v) for v in value)
    if isinstance(value, dict):
        return "; ".join(f"{key}: {_text(v)}" for key, v in value.items())
    return str(value)


def _normalized(renderer, text):
    text = renderer.clean(text)
    for pattern in ("ADC1_CH", "ADC1 CH", "ADC2_CH", "ADC2 CH"):
        text = text.replace(pattern, pattern[:4] + ".")
    return re.sub(r"\s+", "", text.replace("GPIO", "IO")).strip("|·")


def _pin_entries(renderer, board):
    """Select actual omitted facts, not rows whose notation alone was shortened."""
    entries = []

    def collect(pins, group, hidden=False, abbreviated=True):
        for p in pins:
            original = p.get("functions", "")
            if not original or original.strip().lower() in {"ground", "power", "digital i/o"}:
                continue
            shown = " / ".join(renderer.funcs(p, 2)) if abbreviated else original
            if hidden or _normalized(renderer, original) != _normalized(renderer, shown):
                entries.append(
                    {
                        "contact_id": p["contact_id"],
                        "group": group,
                        "pin": p.get("pin", ""),
                        "gpio": p.get("gpio", p.get("label", "")),
                        "functions": original,
                    }
                )

    if board.get("connectors"):
        for index, connector in enumerate(board["connectors"], 1):
            name = connector.get("name", f"Connector {index}")
            paired = bool(connector.get("right"))
            for side in ("left", "right"):
                collect(connector.get(side, []), name + " / " + side, paired, False)
    elif board.get("pads"):
        collect(board["pads"], "Pads", True)
    else:
        for edge in ("left", "right"):
            collect(board.get(edge, []), edge.capitalize())
        collect(board.get("top", []), "Top edge", True)
        # The bottom-edge table already draws complete functions.
    return entries
