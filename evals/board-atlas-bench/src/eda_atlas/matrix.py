"""Validated comparison cells and independent pinout/identity status vocabulary."""

from __future__ import annotations

import re

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

FIELDS = (
    "wifi",
    "bluetooth",
    "radio_802154",
    "usb",
    "adc",
    "battery",
    "cpu",
    "ram",
    "flash",
    "display",
)
UNVALIDATED = "Unvalidated"
VALIDITY_STATES = frozenset({"valid", "invalid", "unvalidated", "stale", "missing"})
_LEGACY_VALIDITY = re.compile(r"\b(?:unknown|unverified)\b|\?", re.IGNORECASE)


class MatrixError(ValueError):
    """A comparison cell or column contract is incomplete or inconsistent."""


def status(board: dict) -> str:
    """Keep a missing pinout distinct from an unvalidated physical identity."""
    if board["status"] == "mapped":
        return "Ready"
    if board["capabilities"].get("identity_validity") == "valid":
        return "Pinout pending"
    return "Identity unvalidated"


def validate_cell(metadata: dict, field: str, value: str) -> None:
    """Validate a value against the reviewed column schema in catalog.json."""
    columns = metadata.get("matrix_columns", {})
    if field not in FIELDS or field not in columns:
        raise MatrixError(f"matrix_columns: missing or unknown column {field!r}")
    column = columns[field]
    if not isinstance(column, dict) or not column.get("title") or not column.get("description"):
        raise MatrixError(f"matrix_columns.{field}: title and description required")
    schema = column.get("schema")
    if not isinstance(schema, dict) or not schema:
        raise MatrixError(f"matrix_columns.{field}: nonempty cell schema required")
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:
        raise MatrixError(f"matrix_columns.{field}: invalid cell schema") from exc
    if not isinstance(value, str) or _LEGACY_VALIDITY.search(value):
        raise MatrixError(f"{field}: use the explicit {UNVALIDATED} validity term")
    errors = list(Draft202012Validator(schema).iter_errors(value))
    if errors:
        raise MatrixError(f"{field}: {value!r} does not conform to the column schema")


def validate_matrix(catalog) -> None:
    """Validate every matrix cell, source validity term and status in the catalog.

    This is an offline check. Full descriptions retain source qualifications;
    compact cells must follow one schema regardless of pinout readiness.
    """
    columns = catalog.metadata.get("matrix_columns")
    if not isinstance(columns, dict) or set(columns) != set(FIELDS):
        raise MatrixError("matrix_columns must define exactly the supported comparison fields")
    status_schema = catalog.metadata.get("matrix_status_schema")
    if not isinstance(status_schema, dict) or not status_schema:
        raise MatrixError("matrix_status_schema is required")
    try:
        Draft202012Validator.check_schema(status_schema)
    except SchemaError as exc:
        raise MatrixError("matrix_status_schema is invalid") from exc
    for board in catalog.boards:
        try:
            caps = board["capabilities"]
            if caps.get("status") not in VALIDITY_STATES:
                raise MatrixError("capabilities.status requires a canonical validity state")
            if caps.get("identity_validity") not in {"valid", "unvalidated"}:
                raise MatrixError("capabilities.identity_validity requires valid or unvalidated")
            if board["status"] == "mapped" and caps["identity_validity"] != "valid":
                raise MatrixError("mapped pinouts require a valid physical identity")
            if set(caps["compact"]) != set(FIELDS):
                raise MatrixError("compact requires exactly the supported comparison fields")
            for field in FIELDS:
                validate_cell(catalog.metadata, field, caps["compact"][field])
                full = caps.get(field)
                if not isinstance(full, str) or _LEGACY_VALIDITY.search(full):
                    raise MatrixError(
                        f"capabilities.{field}: use {UNVALIDATED} for unchecked facts"
                    )
            if not Draft202012Validator(status_schema).is_valid(status(board)):
                raise MatrixError("status does not conform to matrix_status_schema")
        except (MatrixError, KeyError) as exc:
            raise MatrixError(f"{board['id']}: {exc}") from exc
