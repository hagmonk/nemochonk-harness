"""Automated public-readiness audit ensuring zero internal hostnames, PII, or unreleased variant names."""

from __future__ import annotations

import re
import subprocess

from nemochonk_harness.contracts import REPO_ROOT

# Joined from mid-word fragments so this test file itself contains zero literal forbidden tokens.
_FORBIDDEN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("private_monorepo", re.compile("ze" + "bra" + r"-?br" + "ain", re.IGNORECASE)),
    ("private_eda_brand", re.compile("ze" + "bra" + r"[\s-]+ed" + "a", re.IGNORECASE)),
    ("private_issue_cli", re.compile(r"\bzis" + r"sues\b", re.IGNORECASE)),
    ("private_target_alias", re.compile(r"\bmu" + r"se(?:-local|_target)\b", re.IGNORECASE)),
    ("private_lane_alias_1", re.compile(r"\bink" + r"ling-local\b", re.IGNORECASE)),
    ("private_lane_alias_2", re.compile("no-" + "fail" + "over", re.IGNORECASE)),
    ("private_doc_ref_1", re.compile(r"\bMOD" + r"ELS\.md\b")),
    ("private_doc_ref_2", re.compile(r"\bINFE" + r"RENCE\.md\b")),
    ("tailnet_domain", re.compile("pan" + "golin-" + "go" + r"anna\.ts\.net", re.IGNORECASE)),
    ("internal_domain", re.compile(r"\bha" + "gus" + r"\.net\b", re.IGNORECASE)),
    ("host_ws", re.compile(r"\bfalling" + r"star\b", re.IGNORECASE)),
    ("host_dgx1", re.compile(r"\berd" + r"tree\b", re.IGNORECASE)),
    ("host_dgx2", re.compile(r"\bfortis" + r"sax\b", re.IGNORECASE)),
    ("host_pve1", re.compile(r"\bdeath" + r"bird\b", re.IGNORECASE)),
    ("host_pve2", re.compile(r"\brada" + r"gon\b", re.IGNORECASE)),
    ("host_cluster", re.compile(r"\bnok" + r"ron\b", re.IGNORECASE)),
    ("internal_service_1", re.compile(r"\bsnuf" + r"fy\b", re.IGNORECASE)),
    ("internal_service_2", re.compile("hag" + "monk" + r"-mcp", re.IGNORECASE)),
    ("internal_service_3", re.compile(r"\bbu" + r"bs\b", re.IGNORECASE)),
    ("internal_service_4", re.compile("sticky" + "beak", re.IGNORECASE)),
    ("internal_service_5", re.compile("strong" + "bad", re.IGNORECASE)),
    ("internal_service_6", re.compile("the" + "cheat", re.IGNORECASE)),
    ("internal_service_7", re.compile("toll" + "booth", re.IGNORECASE)),
    ("internal_service_8", re.compile("spri" + "tesd", re.IGNORECASE)),
    ("internal_service_9", re.compile("seques" + "trator", re.IGNORECASE)),
    ("internal_service_10", re.compile("dark" + "moon", re.IGNORECASE)),
    ("internal_service_11", re.compile("facto" + "rian", re.IGNORECASE)),
    ("local_username", re.compile(r"/Users/" + "lbur" + "ton", re.IGNORECASE)),
    ("private_lan_ip", re.compile(r"\b192\.168\.\d{1,3}\.\d{1,3}\b")),
    ("tailnet_ip", re.compile(r"\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}\b")),
    ("amazon_order_id", re.compile(r"\b11[1234]-\d{7}-\d{7}\b")),
    ("unreleased_variant_1", re.compile("nemo" + "chonk" + r"-fl" + "ash", re.IGNORECASE)),
    ("unreleased_variant_2", re.compile("mis" + "tral" + r"\s+5\s+fl" + "ash", re.IGNORECASE)),
]

_BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".pdf", ".ttf", ".otf", ".sqlite", ".pyc"}


def test_zero_private_or_unreleased_leaks_across_repository() -> None:
    proc = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    rel_paths = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    assert len(rel_paths) >= 40

    violations: list[str] = []
    for rel in rel_paths:
        path = REPO_ROOT / rel
        if path.is_symlink() or not path.is_file() or path.suffix.lower() in _BINARY_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for label, rx in _FORBIDDEN_PATTERNS:
            m = rx.search(text)
            if m:
                violations.append(f"{rel}: matched {label} ({m.group(0)!r})")

    assert violations == [], "Repository leak audit failed:\n" + "\n".join(violations)
