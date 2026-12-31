"""Redistributable, immutable print faces with explicit metric roles."""

import hashlib
import json
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ROLES = {
    "Text": "SourceSerif4SmText-Regular.ttf",
    "Italic": "SourceSerif4SmText-It.ttf",
    "Title": "SourceSerif4-Bold.ttf",
    "Body": "SourceSans3-Regular.ttf",
    "Bold": "SourceSans3-Semibold.ttf",
}
TITLE, SECTION, BODY, PILL = 24, 15, 10, 7
BASELINE, LEADING = 2.5, 15


def register_fonts():
    root = Path(__file__).resolve().parents[2] / "fonts"
    manifest = json.loads((root / "manifest.json").read_text())
    names = [item["filename"] for item in manifest]
    if len(names) != len(set(names)) or not set(ROLES.values()) <= set(names):
        raise ValueError("Font manifest requires one record for every role file")
    for item in manifest:
        content = (root / item["filename"]).read_bytes()
        if len(content) != item["bytes"] or hashlib.sha256(content).hexdigest() != item["sha256"]:
            raise ValueError(f"Vendored font/license hash mismatch: {item['filename']}")
    for role, filename in ROLES.items():
        pdfmetrics.registerFont(TTFont(role, str(root / filename)))
    for role in ("Body", "Bold"):
        widths = {pdfmetrics.stringWidth(str(digit), role, 10) for digit in range(10)}
        if len(widths) != 1:
            raise ValueError(f"Pin and table font requires tabular figures: {role}")
