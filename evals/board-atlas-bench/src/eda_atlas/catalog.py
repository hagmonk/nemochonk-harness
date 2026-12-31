"""Validated, presentation-independent input records and automatic page planning."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import SchemaError

from .capabilities import CapabilityError, validate_capabilities
from .families import FAMILIES, board_order
from .matrix import MatrixError, validate_matrix


class CatalogError(ValueError):
    """A reviewed catalog record is incomplete or inconsistent."""


def read_json(path: Path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise CatalogError(f"{path}: duplicate JSON key {key!r}")
            result[key] = value
        return result

    def invalid_constant(value):
        raise CatalogError(f"{path}: invalid JSON constant {value}")

    try:
        return json.loads(
            path.read_text(), object_pairs_hook=unique, parse_constant=invalid_constant
        )
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CatalogError(f"{path}: {exc}") from exc


def _validate_schema(record, schema, location):
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(record), key=lambda error: str(error.path))
    if errors:
        error = errors[0]
        path = ".".join(str(part) for part in error.path)
        raise CatalogError(f"{location}{':' + path if path else ''}: {error.message}")


def _load_records(directory, schema_path):
    schema = read_json(schema_path)
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:
        raise CatalogError(f"{schema_path.name}: invalid JSON schema: {exc.message}") from exc
    records = []
    for path in sorted(directory.glob("*.json")):
        record = read_json(path)
        _validate_schema(record, schema, path.name)
        records.append(record)
    return records


def _validate_contact_voltage(contact, location):
    """Check explicit contact rail labels, never voltage mentions in surrounding prose."""
    labels = [contact.get(field, "") for field in ("pin", "gpio", "label")]
    stated = []
    for label in labels:
        match = re.fullmatch(r"\+?(\d+(?:\.\d+)?)\s*V", label.strip())
        if match:
            stated.append(float(match[1]))
    description = contact.get("functions", contact.get("function", "")).strip()
    supply = re.fullmatch(
        r"(?:USB\s+)?(\d+(?:\.\d+)?)\s*V(?:\s+(?:supply|power|input|output))?",
        description,
        re.IGNORECASE,
    )
    domain = re.fullmatch(r"[^|]+\|\s*(\d+(?:\.\d+)?)\s*V domain", description)
    supply_range = re.fullmatch(
        r"(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)\s*V\s+(?:supply(?: input)?|input)",
        description,
        re.IGNORECASE,
    )
    if supply or domain:
        stated.append(float((supply or domain)[1]))
    nominal, maximum = contact.get("voltage_nominal"), contact.get("voltage_max")
    if nominal is not None and maximum is not None and nominal > maximum:
        raise CatalogError(f"{location}: voltage_nominal exceeds voltage_max")
    if supply_range and float(supply_range[2]) >= 5:
        lower, upper = float(supply_range[1]), float(supply_range[2])
        if maximum != upper or (nominal is not None and not lower <= nominal <= upper):
            raise CatalogError(
                f"{location}: voltage metadata must match the explicit {lower:g}–{upper:g} V range"
            )
    for voltage in stated:
        if voltage < 5:
            continue
        if nominal is None and maximum is None:
            raise CatalogError(
                f"{location}: explicit {voltage:g} V contact requires voltage metadata"
            )
        if (nominal is not None and nominal != voltage) or (
            maximum is not None and maximum < voltage
        ):
            raise CatalogError(f"{location}: voltage metadata contradicts {voltage:g} V contact")


def _validate_contacts(group, location):
    contact_ids = [contact["contact_id"] for contact in group]
    if any(not identity.strip() for identity in contact_ids):
        raise CatalogError(f"{location}: contact_id must not be blank")
    if len(contact_ids) != len(set(contact_ids)):
        raise CatalogError(f"{location}: duplicate contact_id")
    if not group:
        raise CatalogError(f"{location}: no mapped contacts")
    for contact in group:
        _validate_contact_voltage(contact, f"{location}: {contact['contact_id']}")
        signal = contact.get("gpio", contact.get("label", ""))
        if not signal.strip():
            raise CatalogError(f"{location}: contact without a signal; use explicit NC / unknown")
    # Repeated power silkscreen labels are valid. Only wholly numbered groups
    # claim physical pin numbers; leading zeroes cannot distinguish contacts.
    pins = [contact.get("pin", "") for contact in group]
    if all(re.fullmatch(r"[0-9]+", pin) for pin in pins):
        numbers = [int(pin) for pin in pins]
        if len(numbers) != len(set(numbers)):
            raise CatalogError(f"{location}: duplicate numeric physical pin identifier")


def _reject_inactive_contacts(record, active, fields):
    for field in fields:
        if field not in active and record.get(field):
            raise CatalogError(
                f"{record['id']}: nonempty {field} conflicts with "
                f"layout {record.get('layout', record.get('kind'))!r}"
            )


def _validate_pad_diagram(board):
    """Keep presentation geometry inside the pad layout's printable drawing area."""
    diagram = board["pad_diagram"]
    x0, y0 = diagram["origin"]
    width, height = diagram["size"]
    scale = diagram["scale"]
    labels = diagram["labels"]
    prefix = f"{board['id']}: pad_diagram"

    def box_inside(box, name):
        x, y, w, h = box
        if w <= 0 or h <= 0 or x < 30 or y < 80 or x + w > 558 or y + h > 465:
            raise CatalogError(f"{prefix}: {name} outside printable drawing area")

    box_inside([x0, y0, width, height], "board box")
    if width <= 16 or height <= 24 or y0 - 14 < 80:
        raise CatalogError(f"{prefix}: board box leaves no room for title or caption")
    if not 0 < diagram["label_split"] < width:
        raise CatalogError(f"{prefix}: label_split must fall inside the board box")
    if labels["width"] <= 7 or labels["height"] < 12:
        raise CatalogError(f"{prefix}: labels too small for readable text")
    if labels["left_x"] + labels["width"] > x0 or labels["right_x"] < x0 + width:
        raise CatalogError(f"{prefix}: labels must lie outside the board box")
    positions = {"left": [], "right": []}
    for pad in board["pads"]:
        x, y = pad["x"] * scale, pad["y"] * scale
        if not 5 <= x <= width - 5 or not 5 <= y <= height - 25:
            raise CatalogError(f"{prefix}: pad {pad['contact_id']} outside board contact area")
        side = "right" if x > diagram["label_split"] else "left"
        box_inside(
            [labels[f"{side}_x"], y0 + y - labels["height"] / 2, labels["width"], labels["height"]],
            f"{side} label",
        )
        if any(abs(y - other) < labels["height"] + 2 for other in positions[side]):
            raise CatalogError(f"{prefix}: overlapping {side} pad labels")
        positions[side].append(y)
    if connector := diagram.get("connector"):
        box_inside(connector["box"], "connector box")
        x, y, w, h = connector["box"]
        label_x, label_y = connector["label_position"]
        if w <= 8 or not x <= label_x <= x + w or not y <= label_y <= y + h - 8:
            raise CatalogError(f"{prefix}: connector label outside connector box")


_METADATA_SCHEMA = {
    "type": "object",
    "required": ["schema_version", "title", "as_of"],
    "properties": {
        "schema_version": {"type": "integer", "const": 1},
        "title": {"type": "string", "minLength": 1},
        "as_of": {"type": "string", "format": "date"},
        "matrix_notes": {"type": "array", "items": {"type": "string"}},
        "family_notes_schema_version": {"type": "integer", "const": 1},
    },
}
_FAMILY_NOTES_SCHEMA = {
    "type": "object",
    "required": ["schema_version", "families"],
    "additionalProperties": False,
    "properties": {
        "schema_version": {"type": "integer", "const": 1},
        "families": {
            "type": "object",
            "required": [identity for identity, _, _ in FAMILIES],
            "propertyNames": {"enum": [identity for identity, _, _ in FAMILIES]},
            "additionalProperties": {
                "type": "object",
                "required": ["title", "facts"],
                "properties": {
                    "title": {"type": "string", "minLength": 1},
                    "facts": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["id", "text", "applies_to", "sources"],
                            "properties": {
                                "id": {"type": "string", "minLength": 1},
                                "text": {"type": "string", "minLength": 1},
                                "applies_to": {
                                    "type": "array",
                                    "minItems": 1,
                                    "uniqueItems": True,
                                    "items": {"type": "string", "minLength": 1},
                                },
                                "sources": {
                                    "type": "array",
                                    "minItems": 1,
                                    "items": {
                                        "type": "object",
                                        "required": ["title", "url"],
                                        "properties": {
                                            "title": {"type": "string", "minLength": 1},
                                            "url": {"type": "string", "format": "uri"},
                                        },
                                    },
                                },
                            },
                        },
                    },
                },
            },
        },
    },
}
_ASSETS_SCHEMA = {
    "type": "object",
    "required": ["schema_version", "assets"],
    "properties": {
        "schema_version": {"type": "integer", "const": 1},
        "assets": {"type": "object", "additionalProperties": {"type": "object"}},
    },
}
_UNRESOLVED_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "required": ["board_id", "title", "detail"],
        "properties": {
            "board_id": {"type": "string", "minLength": 1},
            "title": {"type": "string", "minLength": 1},
            "detail": {"type": "string", "minLength": 1},
        },
    },
}


def _validate_header_families(boards):
    """Shared physical headers retain names unless a sourced exception is explicit."""
    families = {}
    for board in boards:
        family = board.get("header_family")
        if not family:
            if board.get("header_function_conflicts"):
                raise CatalogError(f"{board['id']}: header conflicts require header_family")
            continue
        if board.get("layout") != "header" or board["status"] != "mapped":
            raise CatalogError(f"{board['id']}: header_family requires a mapped header")
        pins = {p["pin"]: p for edge in ("left", "right") for p in board[edge]}
        conflicts = [c["pin"] for c in board.get("header_function_conflicts", [])]
        if len(conflicts) != len(set(conflicts)) or set(conflicts) - pins.keys():
            raise CatalogError(f"{board['id']}: duplicate or unknown header conflict pin")
        families.setdefault(family, []).append((board, pins, set(conflicts)))
    for family, members in families.items():
        for index, (base, expected, exceptions) in enumerate(members):
            for board, actual, conflicts in members[index + 1 :]:
                if actual.keys() != expected.keys():
                    raise CatalogError(f"{family}: inconsistent physical contact set")
                for pin, reference in expected.items():
                    if actual[pin]["gpio"] != reference["gpio"]:
                        raise CatalogError(f"{family}: pin {pin} GPIO differs from {base['id']}")
                    if (
                        actual[pin].get("functions", "") != reference.get("functions", "")
                        and pin not in conflicts | exceptions
                    ):
                        raise CatalogError(
                            f"{family}: pin {pin} function divergence requires a sourced conflict"
                        )


@dataclass(frozen=True)
class Page:
    key: str
    kind: str
    title: str
    data: dict


@dataclass
class Catalog:
    root: Path
    metadata: dict
    boards: list[dict]
    connectors: list[dict]
    unresolved: list[dict]
    assets: dict
    digest: str
    family_notes: dict = dataclass_field(default_factory=dict)

    @classmethod
    def load(cls, root: Path) -> Catalog:
        root = root.resolve()
        boards = _load_records(root / "boards", root / "schema.json")
        if not boards:
            raise CatalogError("Catalog contains no board records")
        connectors = _load_records(root / "connectors", root / "connector-schema.json")
        metadata = read_json(root / "catalog.json")
        assets = read_json(root / "assets.json")
        unresolved = read_json(root / "unresolved.json")
        _validate_schema(metadata, _METADATA_SCHEMA, "catalog.json")
        _validate_schema(assets, _ASSETS_SCHEMA, "assets.json")
        _validate_schema(unresolved, _UNRESOLVED_SCHEMA, "unresolved.json")
        family_path = root / "family-notes.json"
        family_notes = {}
        if metadata.get("family_notes_schema_version") == 1:
            family_notes = read_json(family_path)
            _validate_schema(family_notes, _FAMILY_NOTES_SCHEMA, "family-notes.json")
        elif family_path.exists():
            raise CatalogError("family-notes.json requires a catalog schema-version declaration")
        files = sorted(root.rglob("*.json"))
        digest = hashlib.sha256()
        for path in files:
            digest.update(str(path.relative_to(root)).encode() + b"\0" + path.read_bytes())
        result = cls(
            root, metadata, boards, connectors, unresolved, assets, digest.hexdigest(), family_notes
        )
        result.validate()
        result.boards.sort(key=board_order)
        result.connectors.sort(key=lambda b: (b["order"], b["id"]))
        return result

    def validate(self):
        try:
            validate_matrix(self)
        except MatrixError as exc:
            raise CatalogError(str(exc)) from exc
        try:
            validate_capabilities(self)
        except CapabilityError as exc:
            raise CatalogError(str(exc)) from exc
        _validate_header_families(self.boards)
        ids = [r["id"] for r in self.boards + self.connectors]
        if len(ids) != len(set(ids)):
            raise CatalogError("Duplicate board or connector id")
        board_ids = {r["id"] for r in self.boards}
        board_families = {r["id"]: r.get("family") for r in self.boards}
        for family, record in self.family_notes.get("families", {}).items():
            seen = set()
            for fact in record["facts"]:
                if fact["id"] in seen:
                    raise CatalogError(f"family-notes.json: duplicate fact id in {family}")
                seen.add(fact["id"])
                for identity in fact["applies_to"]:
                    if identity not in board_families or board_families[identity] != family:
                        raise CatalogError(
                            "family-notes.json: applies_to requires an existing board in its family"
                        )
        for identity in self.unresolved:
            if identity["board_id"] not in board_ids:
                raise CatalogError("Unresolved identity requires an existing board chapter")
        assets = self.assets["assets"]
        for board in self.boards:
            prefix = board["id"]
            if board.get("family") is None and (
                board["capabilities"]["identity_validity"] == "valid" or board["status"] == "mapped"
            ):
                raise CatalogError(f"{prefix}: an identified board requires a hardware family")
            main_contacts = {
                contact["contact_id"]
                for edge in ("left", "right", "top", "bottom", "pads")
                for contact in board.get(edge, [])
            }
            main_contacts.update(
                p["contact_id"]
                for connector in board.get("connectors", [])
                for side in ("left", "right")
                for p in connector.get(side, [])
            )
            callout_ids = [item["id"] for item in board.get("callouts", [])]
            if len(callout_ids) != len(set(callout_ids)):
                raise CatalogError(f"{prefix}: duplicate callout id")
            for item in board.get("callouts", []):
                if set(item["contacts"]) - main_contacts:
                    raise CatalogError(f"{prefix}: callout references unknown physical contact")
            unknown_markers = set(board.get("pin1_contacts", [])) - main_contacts
            if unknown_markers:
                raise CatalogError(
                    f"{prefix}: pin1_contacts reference unknown main-edge contacts "
                    f"{sorted(unknown_markers)}"
                )
            if board["status"] == "catalog_only":
                continue
            active = {
                "dual": ("left", "right", "top", "bottom"),
                "header": ("left", "right", "top", "bottom"),
                "pads": ("pads",),
                "connectors": ("connectors",),
            }[board["layout"]]
            _reject_inactive_contacts(
                board, active, ("left", "right", "top", "bottom", "pads", "connectors")
            )
            viewport = board["photo"].get("viewport")
            if viewport is not None:
                left, top, right, bottom = viewport
                if min(viewport) < 0 or left >= right or top >= bottom:
                    raise CatalogError(
                        f"{prefix}: photo viewport must be a positive, ascending rectangle "
                        "with nonnegative coordinates"
                    )
            groups = []
            if board["layout"] in ("dual", "header"):
                groups.append(
                    [
                        contact
                        for edge in ("left", "right", "top", "bottom")
                        for contact in board.get(edge, [])
                    ]
                )
            elif board["layout"] == "pads":
                _validate_pad_diagram(board)
                groups.append(board["pads"])
            else:
                groups.extend(c.get("left", []) + c.get("right", []) for c in board["connectors"])
            if not any(groups):
                raise CatalogError(f"{prefix}: no mapped contacts")
            contact_ids = [contact["contact_id"] for group in groups for contact in group]
            if len(contact_ids) != len(set(contact_ids)):
                raise CatalogError(f"{prefix}: duplicate contact_id across board contacts")
            for index, group in enumerate(groups):
                _validate_contacts(group, f"{prefix}: connector {index + 1}")
            if board["layout"] == "header":
                left, right = board["left"], board["right"]
                if len(left) != len(right):
                    raise CatalogError(f"{prefix}: header columns have unequal length")
                if not all(re.fullmatch(r"[0-9]+", p["pin"]) for p in left + right):
                    raise CatalogError(f"{prefix}: header requires numeric physical pin labels")
                if [int(p["pin"]) for p in left] != list(range(1, 2 * len(left), 2)) or [
                    int(p["pin"]) for p in right
                ] != list(range(2, 2 * len(right) + 1, 2)):
                    raise CatalogError(
                        f"{prefix}: paired header must retain physical odd/even order"
                    )
            if not board.get("photo"):
                raise CatalogError(f"{prefix}: mapped board requires an identification photograph")
        for page in self.connectors:
            if page.get("board_id") not in board_ids:
                raise CatalogError(f"{page['id']}: missing parent board")
            active = {
                "panels": ("connectors",),
                "ribbon": ("pins",),
                "test_pads": ("test_pads",),
                "overview": (),
            }[page["kind"]]
            _reject_inactive_contacts(
                page, active, ("left", "right", "top", "bottom", "connectors", "pins", "test_pads")
            )
            groups = []
            if page["kind"] == "panels":
                groups = [connector["pins"] for connector in page["connectors"]]
            elif page["kind"] == "ribbon":
                groups = [page["pins"]]
            elif page["kind"] == "test_pads":
                groups = [page["test_pads"]]
            for index, group in enumerate(groups):
                _validate_contacts(group, f"{page['id']}: connector {index + 1}")

        def walk(value, location):
            if isinstance(value, dict):
                if "asset_id" in value:
                    if not isinstance(value["asset_id"], str) or not value["asset_id"]:
                        raise CatalogError(f"{location}: asset_id must be a nonempty string")
                    if value["asset_id"] not in assets:
                        raise CatalogError(
                            f"{location}: unknown asset reference {value['asset_id']!r}"
                        )
                for key, item in value.items():
                    if key == "url" and (
                        not isinstance(item, str) or not item.startswith("https://")
                    ):
                        raise CatalogError("Source links must be public HTTPS URLs")
                    walk(item, f"{location}.{key}")
            elif isinstance(value, list):
                for index, item in enumerate(value):
                    walk(item, f"{location}[{index}]")
            elif isinstance(value, str) and ("/tmp/" in value or "/Users/" in value):
                raise CatalogError("Catalog must not depend on temporary or machine-specific paths")

        for name, value in (
            ("boards", self.boards),
            ("connectors", self.connectors),
            ("catalog", self.metadata),
            ("unresolved", self.unresolved),
            ("family-notes.json", self.family_notes),
        ):
            walk(value, name)

    @property
    def mapped_boards(self):
        return [b for b in self.boards if b["status"] == "mapped"]
