#!/usr/bin/env python3
"""Merge NemoChonk-Nano local-engine optimizations into ~/.hermes/config.yaml with backup."""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import shutil
import sys
from pathlib import Path
from typing import Any

import yaml

HERE = Path(__file__).resolve().parent


def deep_merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in overlay.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reconcile Hermes Agent config.yaml for NemoChonk-Nano.")
    parser.add_argument(
        "--config",
        default=str(Path.home() / ".hermes" / "config.yaml"),
        help="Path to Hermes config.yaml (default: ~/.hermes/config.yaml)",
    )
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:18080/v1",
        help="nemochonk-proxy (or upstream) OpenAI v1 URL",
    )
    parser.add_argument("--dry-run", action="store_true", help="Print merged YAML without writing")
    parser.add_argument("--verify", action="store_true", help="Verify merged invariants after write")
    args = parser.parse_args(argv)

    cfg_path = Path(args.config).expanduser().resolve()
    existing: dict[str, Any] = {}
    if cfg_path.exists():
        loaded = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            existing = loaded

    overlay = yaml.safe_load((HERE / "config.overlay.yaml").read_text(encoding="utf-8"))
    overlay["model"]["base_url"] = args.base_url.rstrip("/")
    merged = deep_merge(existing, overlay)

    if args.dry_run:
        print(yaml.safe_dump(merged, sort_keys=False))
        return 0

    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path: Path | None = None
    if cfg_path.exists():
        backup_dir = cfg_path.parent / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        backup_path = backup_dir / f"config-{stamp}.yaml"
        shutil.copy2(cfg_path, backup_path)

    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(yaml.safe_dump(merged, sort_keys=False), encoding="utf-8")

    if args.verify:
        check = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
        assert check["compression"]["prepare_ahead"] is False
        assert check["tool_output"]["max_lines"] >= 2000
        assert check["auxiliary"]["compression"]["timeout"] >= 300

    print(
        json.dumps(
            {
                "ok": True,
                "config": str(cfg_path),
                "backup": str(backup_path) if backup_path else None,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
