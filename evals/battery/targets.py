"""Public target configuration for Spec v1 agentic reliability battery."""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

SPEC_VERSION = "1"

_EFFORT_MAP = {
    "none": "low",
    "off": "low",
    "minimal": "low",
    "low": "low",
    "medium": "low",
    "high": "high",
    "xhigh": "max",
    "max": "max",
}


def nemochonk_effort(level: str) -> dict[str, Any]:
    mapped = _EFFORT_MAP.get(level.strip().lower(), "low")
    return {"reasoning_effort": mapped}


@dataclass(frozen=True)
class Target:
    name: str
    model: str
    base_url: str
    label: str = ""
    effort_note: str = "Tekken v15 reasoning_effort levels: low, high, max"
    temperature: float = 1.0
    top_p: float = 1.0
    extra_body: dict[str, Any] = field(default_factory=lambda: {"min_p": 0.005})
    effort_map: Callable[[str], dict[str, Any]] | None = nemochonk_effort
    preserve_reasoning: bool = True
    request_timeout_s: float = 300.0
    archived_on: str | None = None


TEST5_EFFORT_OVERRIDE: dict[str, str] = {}


def get_target(name: str | None = None) -> Target:
    tname = name or os.environ.get("NEMOCHONK_TARGET") or "nemochonk-nano"
    base_url = os.environ.get("OPENAI_BASE_URL") or "http://127.0.0.1:18080/v1"
    model = os.environ.get("NEMOCHONK_MODEL") or tname
    return Target(name=tname, model=model, base_url=base_url, label=tname)


TARGETS = {
    "nemochonk-nano": get_target("nemochonk-nano"),
    "nemochonk-paced": get_target("nemochonk-paced"),
}
