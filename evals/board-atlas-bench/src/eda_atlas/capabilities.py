"""Long-form capability contracts and lossless, field-local qualifications.

The reviewed catalog supplies one grammar per field. Descriptions are never
inferred from board names, and validation neither downloads nor changes facts.
"""

from __future__ import annotations

import re

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

from .matrix import FIELDS


class CapabilityError(ValueError):
    """A full capability violates its field contract or compact projection."""


def compact_value(field: str, value: str) -> str:
    """Project a validated canonical full value into its comparison cell."""
    if value in {"None", "Unvalidated"}:
        return value
    if field == "wifi":
        return re.sub(r" \(802\.11[^)]+\)", "", value)
    if field == "radio_802154":
        return "Yes"
    if field == "adc":
        return value.rsplit(" · ", 1)[-1]
    return value


def validate_capability(metadata: dict, field: str, value: str) -> None:
    """Validate one main line against the catalog's documented field grammar."""
    definition = metadata.get("capability_fields", {}).get(field)
    if field not in FIELDS or not isinstance(definition, dict):
        raise CapabilityError(f"capability_fields: missing or unsupported field {field!r}")
    for key in ("title", "template", "description"):
        if not isinstance(definition.get(key), str) or not definition[key].strip():
            raise CapabilityError(f"capability_fields.{field}: {key} is required")
    schema = definition.get("schema")
    if not isinstance(schema, dict) or not schema:
        raise CapabilityError(f"capability_fields.{field}: nonempty schema required")
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:
        raise CapabilityError(f"capability_fields.{field}: invalid schema") from exc
    if not isinstance(value, str) or not Draft202012Validator(schema).is_valid(value):
        raise CapabilityError(
            f"{field}: {value!r} does not conform to the full capability template"
        )


def validate_capabilities(catalog) -> None:
    """Check every full field, qualification and matrix projection offline."""
    definitions = catalog.metadata.get("capability_fields")
    if not isinstance(definitions, dict) or set(definitions) != set(FIELDS):
        raise CapabilityError("capability_fields must define exactly the supported fields")
    for board in catalog.boards:
        try:
            caps = board["capabilities"]
            if "title" in caps or "matrix_title" in board:
                raise CapabilityError("board.title is the only canonical board title")
            qualifications = caps.get("qualifications")
            if not isinstance(qualifications, dict) or set(qualifications) != set(FIELDS):
                raise CapabilityError("qualifications requires exactly the supported fields")
            for field in FIELDS:
                value = caps[field]
                validate_capability(catalog.metadata, field, value)
                expected = compact_value(field, value)
                if caps["compact"][field] != expected:
                    raise CapabilityError(
                        f"{field}: compact value {caps['compact'][field]!r} disagrees with "
                        f"full capability projection {expected!r}"
                    )
                notes = qualifications[field]
                if not isinstance(notes, list) or any(
                    not isinstance(note, str)
                    or not note.strip()
                    or note.strip().lower() in {"yes", "no", "none", "unknown", "unverified", "?"}
                    for note in notes
                ):
                    raise CapabilityError(
                        f"qualifications.{field}: substantive text array required"
                    )
                if len(notes) != len(set(notes)):
                    raise CapabilityError(f"qualifications.{field}: duplicate qualification")
        except (CapabilityError, KeyError) as exc:
            raise CapabilityError(f"{board['id']}: {exc}") from exc
