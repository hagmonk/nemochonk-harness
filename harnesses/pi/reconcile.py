#!/usr/bin/env python3
"""Pure-stdlib reconciler for Pi Coding Agent (`~/.pi/agent`) with NemoChonk-Nano."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXT_DIR = HERE / "extensions"


def build_models_catalog(base_url: str, provider_id: str = "nemochonk") -> dict:
    def entry(mid: str, name: str, max_tok: int, effort: str) -> dict:
        return {
            "id": mid,
            "name": name,
            "reasoning": True,
            "input": ["text", "image"],
            "contextWindow": 262144,
            "maxTokens": max_tok,
            "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0},
            "compat": {
                "supportsDeveloperRole": False,
                "supportsStore": False,
                "supportsReasoningEffort": True,
                "thinkingFormat": "openai",
                "thinkingLevelMap": {
                    "off": None,
                    "minimal": "low",
                    "low": "low",
                    "medium": "low",
                    "high": "high",
                    "xhigh": "max",
                    "max": "max",
                },
            },
            "defaultThinkingLevel": effort,
        }

    return {
        "providers": {
            provider_id: {
                "baseUrl": base_url.rstrip("/"),
                "api": "openai-completions",
                "apiKey": "NEMOCHONK_API_KEY",
                "models": [
                    entry("nemochonk-fast", "NemoChonk-Nano Fast (Low Effort)", 16384, "low"),
                    entry("nemochonk-deep", "NemoChonk-Nano Deep (Max / 8K Cap)", 32768, "max"),
                    entry("nemochonk-architect", "NemoChonk-Nano Architect (Max / 4K Cap)", 16384, "max"),
                    entry("nemochonk-compact", "NemoChonk-Nano Compact (Low / 1K Cap)", 8192, "low"),
                ],
            }
        }
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reconcile Pi Coding Agent configuration for NemoChonk-Nano.")
    parser.add_argument(
        "--agent-dir",
        default=os.environ.get("PI_CODING_AGENT_DIR") or str(Path.home() / ".pi" / "agent"),
        help="Target Pi agent directory (default: ~/.pi/agent)",
    )
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:18080/v1",
        help="nemochonk-proxy (or upstream) OpenAI v1 base URL (default: http://127.0.0.1:18080/v1)",
    )
    parser.add_argument("--provider", default="nemochonk", help="Provider key (default: nemochonk)")
    parser.add_argument("--dry-run", action="store_true", help="Print planned actions without writing files")
    parser.add_argument("--verify", action="store_true", help="Verify written JSON and extensions")
    args = parser.parse_args(argv)

    agent_dir = Path(args.agent_dir).expanduser().resolve()
    models_obj = build_models_catalog(args.base_url, args.provider)
    settings_obj = json.loads((HERE / "settings.json").read_text(encoding="utf-8"))
    settings_obj["defaultProvider"] = args.provider

    ext_files = sorted(EXT_DIR.glob("*.ts"))
    planned = [
        agent_dir / "models.json",
        agent_dir / "settings.json",
        *[agent_dir / "extensions" / f.name for f in ext_files],
    ]

    if args.dry_run:
        print(json.dumps({"dry_run": True, "agent_dir": str(agent_dir), "files": [str(p) for p in planned]}, indent=2))
        return 0

    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_dir = agent_dir / "backups" / f"nemochonk-{stamp}"
    for target in planned:
        if target.exists():
            backup_dir.mkdir(parents=True, exist_ok=True)
            rel = target.relative_to(agent_dir)
            dest = backup_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, dest)

    (agent_dir / "extensions").mkdir(parents=True, exist_ok=True)
    (agent_dir / "models.json").write_text(json.dumps(models_obj, indent=2) + "\n", encoding="utf-8")
    (agent_dir / "settings.json").write_text(json.dumps(settings_obj, indent=2) + "\n", encoding="utf-8")
    for src in ext_files:
        shutil.copy2(src, agent_dir / "extensions" / src.name)

    if args.verify:
        loaded_models = json.loads((agent_dir / "models.json").read_text(encoding="utf-8"))
        assert args.provider in loaded_models["providers"]
        for src in ext_files:
            assert (agent_dir / "extensions" / src.name).read_text(encoding="utf-8") == src.read_text(encoding="utf-8")

    print(
        json.dumps(
            {
                "ok": True,
                "agent_dir": str(agent_dir),
                "backup_dir": str(backup_dir) if backup_dir.exists() else None,
                "extensions_installed": [f.name for f in ext_files],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
