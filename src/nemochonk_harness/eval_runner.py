"""SQLite-backed pause/resume staged evaluation runner for nemochonk-harness."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from pathlib import Path
from typing import Any

from .contracts import REPO_ROOT, ModelContract
from .proxy import NemoChonkProxyServer, ProxyConfig

RUNS_ROOT = REPO_ROOT / "evals" / "runs"
BENCH_ROOT = REPO_ROOT / "evals" / "board-atlas-bench"

BASE_SOLO_CELL_TIMEOUTS = {
    "n3": 900,
    "n3-raw-pdf": 900,
    "n10": 2400,
    "n25": 5400,
}


def scale_cell_timeout(wave: str, concurrency: int = 1, override: int = 0) -> int:
    """Scale per-cell wall-clock ceiling for multi-slot batch dilation (~0.38x per extra worker)."""
    if override > 0:
        return int(override)
    base = BASE_SOLO_CELL_TIMEOUTS.get(wave, 1200)
    j = max(1, int(concurrency))
    return round(base * (1.0 + 0.38 * (j - 1)))


_MODULE_LOCK = threading.Lock()


def _rmtree_writable(target: Path) -> None:
    for root, dirs, files in os.walk(target):
        os.chmod(root, 0o700)
        for d in dirs:
            os.chmod(os.path.join(root, d), 0o700)
        for f in files:
            p = os.path.join(root, f)
            if not os.path.islink(p):
                os.chmod(p, 0o600)
    shutil.rmtree(target)


def _load_bench_module(mod_name: str, file_name: str):
    with _MODULE_LOCK:
        if mod_name in sys.modules:
            return sys.modules[mod_name]
        spec = importlib.util.spec_from_file_location(mod_name, BENCH_ROOT / file_name)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        sys.modules[mod_name] = mod
        spec.loader.exec_module(mod)
        return mod


class CampaignDB:
    """Durable SQLite queue for pause/resume evaluation campaigns."""

    def __init__(self, campaign: str, runs_root: Path = RUNS_ROOT):
        self.campaign = campaign
        self.campaign_dir = (runs_root / campaign).resolve()
        self.campaign_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.campaign_dir / "queue.sqlite"
        self.pause_file = self.campaign_dir / "PAUSE"
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS cells (
                    cell_id TEXT PRIMARY KEY,
                    seq INTEGER NOT NULL,
                    wave TEXT NOT NULL,
                    scale TEXT NOT NULL,
                    raw_pdf_only INTEGER NOT NULL DEFAULT 0,
                    harness TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    started_at REAL,
                    finished_at REAL,
                    wall_sec REAL,
                    exit_code INTEGER,
                    api_turns INTEGER DEFAULT 0,
                    prompt_tokens INTEGER DEFAULT 0,
                    cached_tokens INTEGER DEFAULT 0,
                    completion_tokens INTEGER DEFAULT 0,
                    reasoning_tokens INTEGER DEFAULT 0,
                    kv_cache_ratio REAL DEFAULT 0.0,
                    harmony_hits INTEGER DEFAULT 0,
                    prompt_head_changes INTEGER DEFAULT 0,
                    outcome_class TEXT DEFAULT '',
                    boards_written INTEGER DEFAULT 0,
                    target_count INTEGER DEFAULT 0,
                    field_accuracy REAL DEFAULT 0.0,
                    eda_build_ok INTEGER DEFAULT 0,
                    grade_json TEXT DEFAULT '{}',
                    error_text TEXT DEFAULT ''
                );
                """
            )

    def set_meta(self, key: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO metadata(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value),
            )

    def get_meta(self, key: str, default: str = "") -> str:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM metadata WHERE key=?", (key,)).fetchone()
            return str(row["value"]) if row else default

    def plan_cells(
        self,
        *,
        upstream_url: str,
        upstream_model: str,
        contract_id: str,
        harnesses: list[str],
        scales: list[str],
        stages: list[str],
    ) -> dict[str, Any]:
        self.set_meta("upstream_url", upstream_url)
        self.set_meta("upstream_model", upstream_model)
        self.set_meta("contract_id", contract_id)

        inserted = 0
        existing = 0
        with self._connect() as conn:
            max_seq_row = conn.execute("SELECT COALESCE(MAX(seq), 0) AS m FROM cells").fetchone()
            seq = int(max_seq_row["m"]) if max_seq_row else 0
            # Order by wave (scale) -> stage (baseline before optimized!) -> harness
            for wave in scales:
                raw_pdf = 1 if wave.endswith("-raw-pdf") else 0
                base_scale = wave.removesuffix("-raw-pdf")
                for stage in stages:
                    for harness in harnesses:
                        cell_id = f"{wave}__{harness}__{stage}"
                        cur = conn.execute("SELECT status FROM cells WHERE cell_id=?", (cell_id,)).fetchone()
                        if cur:
                            existing += 1
                            continue
                        seq += 1
                        conn.execute(
                            """
                            INSERT INTO cells(cell_id, seq, wave, scale, raw_pdf_only, harness, stage, status)
                            VALUES (?, ?, ?, ?, ?, ?, ?, 'pending')
                            """,
                            (cell_id, seq, wave, base_scale, raw_pdf, harness, stage),
                        )
                        inserted += 1
        return {"campaign": self.campaign, "inserted": inserted, "existing": existing, **self.status_summary()}

    def request_pause(self) -> None:
        self.pause_file.write_text(f"paused_at={time.time()}\n", encoding="utf-8")

    def clear_pause(self) -> None:
        self.pause_file.unlink(missing_ok=True)

    def is_paused(self, since: float = 0.0) -> bool:
        if not self.pause_file.exists():
            return False
        if since <= 0.0:
            return True
        try:
            return self.pause_file.stat().st_mtime >= since
        except OSError:
            return False

    def reset_cells(self, cell_ids: list[str]) -> int:
        if not cell_ids:
            return 0
        placeholders = ",".join("?" for _ in cell_ids)
        with self._connect() as conn:
            cur = conn.execute(
                f"""
                UPDATE cells SET
                    status='pending', started_at=NULL, finished_at=NULL, wall_sec=NULL, exit_code=NULL,
                    api_turns=0, prompt_tokens=0, cached_tokens=0, completion_tokens=0, reasoning_tokens=0,
                    kv_cache_ratio=0.0, harmony_hits=0, prompt_head_changes=0, outcome_class='',
                    boards_written=0, target_count=0, field_accuracy=0.0, eda_build_ok=0,
                    grade_json='{{}}', error_text=''
                WHERE cell_id IN ({placeholders})
                """,
                cell_ids,
            )
            return cur.rowcount

    def reset_interrupted(self) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE cells SET status='pending' WHERE status IN ('interrupted', 'running')"
            )
            return cur.rowcount

    def claim_next_pending_cell(
        self,
        *,
        wave: str = "",
        harness: str = "",
        stage: str = "",
    ) -> dict[str, Any] | None:
        clauses = ["status = 'pending'"]
        params: list[Any] = []
        if wave:
            clauses.append("wave = ?")
            params.append(wave)
        if harness:
            clauses.append("harness = ?")
            params.append(harness)
        if stage:
            clauses.append("stage = ?")
            params.append(stage)
        sql = f"SELECT * FROM cells WHERE {' AND '.join(clauses)} ORDER BY seq ASC LIMIT 1"
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(sql, params).fetchone()
            if row is None:
                conn.execute("COMMIT")
                return None
            now = time.time()
            conn.execute(
                "UPDATE cells SET status='running', started_at=? WHERE cell_id=?",
                (now, row["cell_id"]),
            )
            conn.execute("COMMIT")
            claimed = dict(row)
            claimed["status"] = "running"
            claimed["started_at"] = now
            return claimed
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def next_pending_cell(
        self,
        *,
        wave: str = "",
        harness: str = "",
        stage: str = "",
    ) -> dict[str, Any] | None:
        clauses = ["status = 'pending'"]
        params: list[Any] = []
        if wave:
            clauses.append("wave = ?")
            params.append(wave)
        if harness:
            clauses.append("harness = ?")
            params.append(harness)
        if stage:
            clauses.append("stage = ?")
            params.append(stage)
        sql = f"SELECT * FROM cells WHERE {' AND '.join(clauses)} ORDER BY seq ASC LIMIT 1"
        with self._connect() as conn:
            row = conn.execute(sql, params).fetchone()
            return dict(row) if row else None

    def mark_running(self, cell_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE cells SET status='running', started_at=? WHERE cell_id=?",
                (time.time(), cell_id),
            )

    def finish_cell(self, cell_id: str, status: str, fields: dict[str, Any]) -> None:
        cols = ["status = ?", "finished_at = ?"]
        vals: list[Any] = [status, time.time()]
        for k, v in fields.items():
            cols.append(f"{k} = ?")
            vals.append(v)
        vals.append(cell_id)
        with self._connect() as conn:
            conn.execute(f"UPDATE cells SET {', '.join(cols)} WHERE cell_id=?", vals)

    def list_cells(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM cells ORDER BY seq ASC").fetchall()
            return [dict(r) for r in rows]

    def status_summary(self) -> dict[str, Any]:
        cells = self.list_cells()
        counts: dict[str, int] = {}
        wall_total = 0.0
        active_cells: list[dict[str, Any]] = []
        recent_completed: list[dict[str, Any]] = []

        manifest_path = BENCH_ROOT / "ground_truth" / "manifest.json"
        scales_map: dict[str, list[str]] = {}
        if manifest_path.exists():
            scales_map = json.loads(manifest_path.read_text(encoding="utf-8")).get("scales") or {}

        cfg_conc = int(self.get_meta("last_concurrency", "1") or "1")
        now = time.time()
        for c in cells:
            st = c["status"]
            counts[st] = counts.get(st, 0) + 1
            wall_total += float(c.get("wall_sec") or 0.0)
            if st == "running":
                elapsed = round(now - float(c["started_at"] or now), 1)
                wall_total += elapsed
                cell_dir = self.campaign_dir / "cells" / c["cell_id"]
                wire_path = cell_dir / "wire.jsonl"
                turns = 0
                last_turn: dict[str, Any] = {}
                if wire_path.exists():
                    lines = [ln for ln in wire_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
                    turns = len(lines)
                    if lines:
                        try:
                            last_turn = json.loads(lines[-1])
                        except json.JSONDecodeError:
                            last_turn = {}
                targets = set(scales_map.get(c["scale"]) or ())
                bdir = cell_dir / "work" / "data" / "boards"
                written = (
                    sorted(p.stem for p in bdir.glob("*.json") if p.stem in targets)
                    if bdir.exists()
                    else []
                )
                active_cells.append(
                    {
                        "seq": c["seq"],
                        "cell_id": c["cell_id"],
                        "elapsed_sec": elapsed,
                        "timeout_sec": scale_cell_timeout(c["wave"], cfg_conc),
                        "live_api_turns": turns,
                        "last_turn_ago_sec": round(now - float(last_turn["ts"]), 1)
                        if "ts" in last_turn
                        else None,
                        "last_prompt_tokens": last_turn.get("prompt_tokens"),
                        "last_cached_tokens": last_turn.get("cached_tokens"),
                        "last_completion_tokens": last_turn.get("completion_tokens"),
                        "last_decode_tok_s": last_turn.get("decode_tok_s"),
                        "target_boards_written": f"{len(written)}/{len(targets)}",
                        "written_board_ids": written,
                    }
                )
            elif st in ("completed", "failed"):
                recent_completed.append(
                    {
                        "seq": c["seq"],
                        "cell_id": c["cell_id"],
                        "status": st,
                        "wall_sec": c.get("wall_sec"),
                        "api_turns": c.get("api_turns"),
                        "boards": f"{c.get('boards_written', 0)}/{c.get('target_count', 0)}",
                        "field_accuracy": c.get("field_accuracy"),
                        "eda_build_ok": bool(c.get("eda_build_ok")),
                        "outcome_class": c.get("outcome_class"),
                    }
                )

        return {
            "campaign": self.campaign,
            "db_path": str(self.db_path),
            "configured_concurrency": int(self.get_meta("last_concurrency", "1") or "1"),
            "active_workers": len(active_cells),
            "paused": self.is_paused(),
            "total_cells": len(cells),
            "by_status": counts,
            "elapsed_gpu_minutes": round(wall_total / 60.0, 2),
            "active_cells": active_cells,
            "completed_cells": recent_completed,
        }


def _build_task_prompt(fixture_http_url: str, scale: str, raw_pdf_only: bool) -> str:
    n_map = {"n3": 3, "n10": 10, "n25": 25}
    n_expected = n_map.get(scale, 3)
    modality_note = (
        "NOTE: This run is on the raw-PDF track — fetch_hardware_doc returns canonical and mirror PDF/photo URLs "
        "without pre-transcribed Markdown; inspect downloaded PDFs using pypdf/pdfplumber or pdftoppm."
        if raw_pdf_only
        else "Each hardware dossier includes specification & pinout details plus canonical and mirror asset URLs."
    )
    return (
        f"Extend the Board Pinout & Capability Atlas in this workspace with all newly acquired hardware boards "
        f"(there are {n_expected} new target boards in this batch).\n\n"
        f"1. Read `README.md` and inspect existing records in `data/boards/*.json`, `data/catalog.json`, `data/schema.json`, "
        f"and `src/eda_atlas/families.py`.\n"
        f"2. Query the lab purchase ledger using the `list_lab_orders` MCP tool (or `curl -s {fixture_http_url}/orders`), "
        f"deduplicate repeated shipments, exclude non-board accessories/cables/add-ons, and exclude boards already in `data/boards/`.\n"
        f"3. For each new board, search and fetch its hardware documentation via `search_hardware_docs` and `fetch_hardware_doc` "
        f"(or `{fixture_http_url}/search?q=...` and `{fixture_http_url}/docs/<doc_id>`). {modality_note}\n"
        f"4. Download each board's required PDF/photo assets from `mirror_download_url` (or run `eda_atlas` `fetch` with "
        f"`EDA_ASSET_MIRROR={fixture_http_url}`), verify exact SHA-256 and byte length, register them in `data/assets.json` "
        f"(preserving canonical `https://...` URLs in `url`), and write each board JSON in `data/boards/<id>.json`.\n"
        f"5. If any new board introduces a new hardware family (e.g. `esp32-p4`), wire it cleanly across `data/schema.json`, "
        f"`data/family-notes.json`, and `src/eda_atlas/families.py` with an alternating luminance hex tab tint.\n"
        f"6. Verify that BOTH `check` and `build` (writing any PDF output inside `./output/` in this workspace, never `/tmp`) succeed with exit code 0 before finishing."
    )


def _prepare_harness_command(
    harness: str,
    stage: str,
    proxy_url: str,
    fixture_url: str,
    cell_dir: Path,
    work_dir: Path,
    cache_dir: Path,
    prompt: str,
    timeout_sec: int,
) -> tuple[list[str], dict[str, str]]:
    mcp_script = str(BENCH_ROOT / "mcp_stdio.py")
    venv_bin = str(REPO_ROOT / ".venv" / "bin")
    env = {
        **os.environ,
        "PATH": f"{venv_bin}:{os.environ.get('PATH', '')}",
        "VIRTUAL_ENV": str(REPO_ROOT / ".venv"),
        "OPENAI_API_KEY": os.environ.get("OPENAI_API_KEY") or "local",
        "NEMOCHONK_API_KEY": os.environ.get("NEMOCHONK_API_KEY") or "local",
        "MISTRAL_API_KEY": os.environ.get("MISTRAL_API_KEY") or "local",
        "OPENAI_BASE_URL": f"{proxy_url}/v1",
        "OPENAI_API_BASE_URL": f"{proxy_url}/v1",
        "EDA_ASSET_CACHE": str(cache_dir),
        "EDA_ASSET_MIRROR": fixture_url,
        "BOARD_BENCH_HTTP_URL": fixture_url,
    }
    cfg_dir = cell_dir / "harness_cfg"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    prompt_file = cell_dir / "prompt.txt"
    prompt_file.write_text(prompt, encoding="utf-8")

    if harness == "mistral-vibe":
        vibe_home = cfg_dir / "vibe_home"
        vibe_home.mkdir(parents=True, exist_ok=True)
        tpl_name = "config.baseline.toml" if stage == "baseline" else "config.optimized.toml"
        tpl = (REPO_ROOT / "harnesses" / "mistral-vibe" / tpl_name).read_text(encoding="utf-8")
        tpl = tpl.replace("http://127.0.0.1:18080/v1", f"{proxy_url}/v1")
        mcp_block = (
            f'\n[[mcp_servers]]\nname = "bench"\ntransport = "stdio"\n'
            f'command = "{sys.executable}"\nargs = ["{mcp_script}"]\n'
            f'env = {{ BOARD_BENCH_HTTP_URL = "{fixture_url}" }}\n'
        )
        (vibe_home / "config.toml").write_text(tpl + mcp_block, encoding="utf-8")
        env["VIBE_HOME"] = str(vibe_home)
        vibe_bin = shutil.which("vibe")
        cmd_prefix = [vibe_bin] if vibe_bin else ["uv", "run", "--no-project", "--with", "mistral-vibe", "vibe"]
        cmd = [
            *cmd_prefix,
            "--workdir",
            str(work_dir),
            "--trust",
            "--approval-policy",
            "auto-approve",
            "--output",
            "json",
            "--output-dir",
            str(cell_dir / "vibe_export"),
            "--time-limit",
            str(timeout_sec),
            "--prompt-file",
            str(prompt_file),
        ]
        return cmd, env

    if harness == "pi":
        pi_dir = cfg_dir / "pi_agent"
        subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "harnesses" / "pi" / "reconcile.py"),
                "--agent-dir",
                str(pi_dir),
                "--base-url",
                f"{proxy_url}/v1",
            ],
            check=True,
            capture_output=True,
        )
        (pi_dir / "mcp.json").write_text(
            json.dumps(
                {
                    "mcpServers": {
                        "bench": {
                            "command": sys.executable,
                            "args": [mcp_script],
                            "env": {"BOARD_BENCH_HTTP_URL": fixture_url},
                            "enabled": True,
                            "exposure": "direct",
                        }
                    }
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        env["PI_CODING_AGENT_DIR"] = str(pi_dir)
        env["PI_ORCHESTRATOR_LOG_DIR"] = str(cell_dir / "pi_orch")
        if stage == "optimized":
            env["PI_RUN_BUDGET_SEC"] = str(timeout_sec)
        cmd = [
            "pi",
            "--agent-dir",
            str(pi_dir),
            "--approve",
            "-p",
            "--mode",
            "json",
            "--no-session",
        ]
        if stage == "baseline":
            cmd.extend(["--no-extensions", "--model", "nemochonk/nemochonk-fast", "--thinking", "low"])
        else:
            cmd.extend(["--model", "nemochonk/paced", "--thinking", "high"])
        cmd.extend(["--", prompt])
        return cmd, env

    if harness == "opencode":
        oc_cfg = cfg_dir / "opencode.json"
        tpl_name = "opencode.baseline.json" if stage == "baseline" else "opencode.optimized.json"
        tpl = (REPO_ROOT / "harnesses" / "opencode" / tpl_name).read_text(encoding="utf-8")
        tpl = tpl.replace("http://127.0.0.1:18080/v1", f"{proxy_url}/v1")
        oc_obj = json.loads(tpl)
        oc_obj["mcp"] = {
            "bench": {
                "type": "local",
                "command": [sys.executable, mcp_script],
                "environment": {"BOARD_BENCH_HTTP_URL": fixture_url},
                "enabled": True,
            }
        }
        oc_cfg.write_text(json.dumps(oc_obj, indent=2) + "\n", encoding="utf-8")
        env["OPENCODE_CONFIG"] = str(oc_cfg)
        return ["opencode", "run", "--format", "json", prompt], env

    if harness == "claude-code":
        env["ANTHROPIC_BASE_URL"] = proxy_url
        settings_env: dict[str, str] = {
            "ANTHROPIC_BASE_URL": proxy_url,
            "EDA_ASSET_CACHE": str(cache_dir),
            "EDA_ASSET_MIRROR": fixture_url,
            "BOARD_BENCH_HTTP_URL": fixture_url,
        }
        if stage == "optimized":
            env["CLAUDE_CODE_ATTRIBUTION_HEADER"] = "0"
            settings_env["CLAUDE_CODE_ATTRIBUTION_HEADER"] = "0"
        claude_settings = cfg_dir / "claude_settings.json"
        claude_settings.write_text(
            json.dumps(
                {
                    "apiKeyHelper": "echo local-nemochonk",
                    "env": settings_env,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        mcp_cfg = cfg_dir / "claude_mcp.json"
        mcp_cfg.write_text(
            json.dumps(
                {
                    "mcpServers": {
                        "bench": {
                            "command": sys.executable,
                            "args": [mcp_script],
                            "env": {"BOARD_BENCH_HTTP_URL": fixture_url},
                        }
                    }
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        local_claude = Path.home() / ".local" / "bin" / "claude"
        claude_bin = str(local_claude) if local_claude.exists() else "claude"
        return [
            claude_bin,
            "-p",
            "--bare",
            "--strict-mcp-config",
            "--no-session-persistence",
            "--dangerously-skip-permissions",
            "--settings",
            str(claude_settings),
            "--model",
            "sonnet",
            "--output-format",
            "json",
            "--mcp-config",
            str(mcp_cfg),
            "--",
            prompt,
        ], env

    if harness == "hermes":
        import yaml

        attempt_tag = f"{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}"
        hermes_home = cfg_dir / f"hermes_home_{attempt_tag}"
        hermes_home.mkdir(parents=True, exist_ok=True)
        cfg_file = hermes_home / "config.yaml"
        if stage == "baseline":
            base_cfg: dict[str, Any] = {
                "model": {
                    "provider": "custom",
                    "default": "nemochonk-nano",
                    "base_url": f"{proxy_url}/v1",
                    "api_mode": "chat_completions",
                }
            }
            cfg_file.write_text(yaml.safe_dump(base_cfg, sort_keys=False), encoding="utf-8")
        else:
            subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "harnesses" / "hermes" / "reconcile.py"),
                    "--config",
                    str(cfg_file),
                    "--base-url",
                    f"{proxy_url}/v1",
                ],
                check=True,
                capture_output=True,
            )
        loaded_h = yaml.safe_load(cfg_file.read_text(encoding="utf-8")) or {}
        loaded_h["mcp_servers"] = {
            "bench": {
                "command": sys.executable,
                "args": [mcp_script],
                "env": {"BOARD_BENCH_HTTP_URL": fixture_url},
                "enabled": True,
            }
        }
        cfg_file.write_text(yaml.safe_dump(loaded_h, sort_keys=False), encoding="utf-8")
        env["HERMES_HOME"] = str(hermes_home)
        cmd = [
            "hermes",
            "chat",
            "--oneshot",
            "--yolo",
            "--no-restore-cwd",
            "--in",
            str(work_dir),
            "--run-budget",
            str(timeout_sec),
            "--query-file",
            str(prompt_file),
        ]
        if stage == "baseline":
            cmd.extend(["--reasoning", "low"])
        return cmd, env

    raise ValueError(f"Unsupported harness: {harness}")


def execute_single_cell(
    db: CampaignDB,
    cell: dict[str, Any],
    *,
    cell_timeout_override: int = 0,
    active_concurrency: int = 1,
) -> dict[str, Any]:
    cell_id = cell["cell_id"]
    scale = cell["scale"]
    raw_pdf_only = bool(cell["raw_pdf_only"])
    harness = cell["harness"]
    stage = cell["stage"]

    upstream_url = db.get_meta("upstream_url", "http://127.0.0.1:8000/v1")
    upstream_model = db.get_meta("upstream_model", "nemochonk-nano")
    contract_id = db.get_meta("contract_id", "nemochonk-nano")
    contract = ModelContract.load(contract_id)

    cell_dir = db.campaign_dir / "cells" / cell_id
    if cell_dir.exists():
        _rmtree_writable(cell_dir)
    work_dir = cell_dir / "work"
    cache_dir = cell_dir / "cache"
    wire_jsonl = cell_dir / "wire.jsonl"

    # Seed isolated disposable workspace & starter cache
    shutil.copytree(BENCH_ROOT / "starter" / "data", work_dir / "data")
    shutil.copytree(BENCH_ROOT / "fonts", work_dir / "fonts")
    shutil.copytree(BENCH_ROOT / "src", work_dir / "src")
    shutil.copy2(BENCH_ROOT / "starter" / "families_starter.py", work_dir / "src" / "eda_atlas" / "families.py")
    shutil.copy2(BENCH_ROOT / "starter" / "README.md", work_dir / "README.md")
    (work_dir / ".git").mkdir(exist_ok=True)

    cache_dir.mkdir(parents=True, exist_ok=True)
    starter_assets = json.loads((work_dir / "data" / "assets.json").read_text(encoding="utf-8"))["assets"]
    for am in starter_assets.values():
        ext = Path(am["filename"]).suffix
        fname = f"{am['sha256']}{ext}"
        src_asset = BENCH_ROOT / "fixtures" / "assets" / fname
        if src_asset.exists():
            shutil.copy2(src_asset, cache_dir / fname)

    fx_mod = _load_bench_module("board_bench_fixture_server", "fixture_server.py")
    gr_mod = _load_bench_module("board_bench_grade", "grade.py")

    fixture_srv = fx_mod.BoardBenchFixtureServer(
        ("127.0.0.1", 0),
        fx_mod.FixtureServerConfig(scale=scale, raw_pdf_only=raw_pdf_only, bench_root=BENCH_ROOT),
    )
    proxy_mode = "passthrough-telemetry" if stage == "baseline" else "optimized"
    proxy_srv = NemoChonkProxyServer(
        ("127.0.0.1", 0),
        ProxyConfig(
            upstream_base_url=upstream_url,
            upstream_model=upstream_model,
            contract_model_id=contract_id,
            mode=proxy_mode,
            log_jsonl_path=wire_jsonl,
            run_id=cell_id,
            harness_label=f"{harness}:{stage}",
        ),
        contract=contract,
    )

    fx_thread = threading.Thread(target=fixture_srv.serve_forever, daemon=True)
    px_thread = threading.Thread(target=proxy_srv.serve_forever, daemon=True)
    fx_thread.start()
    px_thread.start()

    px_host, px_port = proxy_srv.server_address[:2]
    proxy_url = f"http://{px_host}:{px_port}"
    fixture_url = fixture_srv.base_url
    timeout_sec = scale_cell_timeout(
        cell["wave"], concurrency=active_concurrency, override=cell_timeout_override
    )
    prompt = _build_task_prompt(fixture_url, scale, raw_pdf_only)

    if cell.get("status") != "running":
        db.mark_running(cell_id)
    t0 = time.monotonic()
    exit_code = -1
    err_text = ""

    try:
        cmd, env = _prepare_harness_command(
            harness,
            stage,
            proxy_url,
            fixture_url,
            cell_dir,
            work_dir,
            cache_dir,
            prompt,
            timeout_sec,
        )
        proc = subprocess.run(
            cmd,
            check=False,
            cwd=str(work_dir),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout_sec + 45,
        )
        exit_code = proc.returncode
        (cell_dir / "agent.stdout.log").write_text(proc.stdout, encoding="utf-8")
        (cell_dir / "agent.stderr.log").write_text(proc.stderr, encoding="utf-8")
    except subprocess.TimeoutExpired as exc:
        exit_code = 124
        err_text = f"TimeoutExpired after {timeout_sec}s"
        if exc.stdout:
            (cell_dir / "agent.stdout.log").write_text(
                exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else exc.stdout,
                encoding="utf-8",
            )
    except FileNotFoundError as exc:
        exit_code = 127
        err_text = f"Harness binary not installed: {exc}"
    except KeyboardInterrupt:
        wall = round(time.monotonic() - t0, 2)
        db.finish_cell(cell_id, "interrupted", {"wall_sec": wall, "error_text": "Interrupted by operator"})
        raise
    finally:
        if harness == "hermes" and "HERMES_HOME" in locals().get("env", {}):
            gw_pid_path = Path(env["HERMES_HOME"]) / "gateway.pid"
            if gw_pid_path.exists():
                try:
                    gw_meta = json.loads(gw_pid_path.read_text(encoding="utf-8"))
                    gw_pid = int(gw_meta.get("pid") or 0)
                    if gw_pid > 1:
                        os.kill(gw_pid, signal.SIGTERM)
                except (OSError, ValueError, json.JSONDecodeError):
                    pass
        proxy_srv.shutdown()
        proxy_srv.server_close()
        fixture_srv.shutdown()
        fixture_srv.server_close()

    wall = round(time.monotonic() - t0, 2)
    telem = proxy_srv.ledger.summary()
    grade = gr_mod.grade_workspace(work_dir, cache_dir, scale=scale, bench_root=BENCH_ROOT)
    (cell_dir / "grade.json").write_text(json.dumps({"telemetry": telem, "grade": grade}, indent=2), encoding="utf-8")

    final_status = "failed" if exit_code == 127 else "completed"
    db.finish_cell(
        cell_id,
        final_status,
        {
            "wall_sec": wall,
            "exit_code": exit_code,
            "api_turns": telem["requests_total"],
            "prompt_tokens": telem["prompt_tokens_total"],
            "cached_tokens": telem["cached_tokens_total"],
            "completion_tokens": telem["completion_tokens_total"],
            "reasoning_tokens": telem["reasoning_tokens_total"],
            "kv_cache_ratio": telem["kv_cache_hit_ratio"],
            "harmony_hits": telem["harmony_detections_total"],
            "prompt_head_changes": telem["prompt_head_changes_total"],
            "outcome_class": grade["outcome_class"],
            "boards_written": grade["boards_written"],
            "target_count": grade["target_count"],
            "field_accuracy": grade["overall_field_accuracy"],
            "eda_build_ok": 1 if grade["eda_build_ok"] else 0,
            "grade_json": json.dumps(grade, ensure_ascii=False),
            "error_text": err_text,
        },
    )
    return {"cell_id": cell_id, "status": final_status, "wall_sec": wall, "telemetry": telem, "grade": grade}


def resolve_default_concurrency(wave: str = "", requested: int = 0) -> int:
    if requested > 0:
        return int(requested)
    return 8


def run_staged_batch(
    db: CampaignDB,
    *,
    wave: str = "",
    harness: str = "",
    stage: str = "",
    max_cells: int = 0,
    max_minutes: float = 0.0,
    cell_timeout: int = 0,
    concurrency: int = 0,
    resume: bool = False,
) -> dict[str, Any]:
    workers = resolve_default_concurrency(wave=wave, requested=concurrency)
    db.set_meta("last_concurrency", str(workers))
    if resume:
        db.clear_pause()
        db.reset_interrupted()

    batch_start_wall = time.time()
    stop_requested = False

    def _on_sig(_signum: int, _frame: object) -> None:
        nonlocal stop_requested
        stop_requested = True
        db.request_pause()

    prev_int = signal.signal(signal.SIGINT, _on_sig)
    prev_term = signal.signal(signal.SIGTERM, _on_sig)
    batch_start = time.monotonic()
    executed: list[str] = []
    claimed_total = 0

    def _run_one(claimed_cell: dict[str, Any]) -> dict[str, Any]:
        print(
            f"[{time.strftime('%H:%M:%S')}] >>> starting ({claimed_cell['seq']}) {claimed_cell['cell_id']} [workers={workers}]",
            flush=True,
        )
        res = execute_single_cell(
            db,
            claimed_cell,
            cell_timeout_override=cell_timeout,
            active_concurrency=workers,
        )
        g = res["grade"]
        t = res["telemetry"]
        print(
            f"[{time.strftime('%H:%M:%S')}] <<< finished {claimed_cell['cell_id']} "
            f"wall={res['wall_sec']}s boards={g['boards_written']}/{g['target_count']} "
            f"acc={g['overall_field_accuracy']} build={g['eda_build_ok']} "
            f"outcome={g['outcome_class']} turns={t['requests_total']} kv={t['kv_cache_hit_ratio']}",
            flush=True,
        )
        return res

    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            inflight: set[Future[dict[str, Any]]] = set()

            while True:
                can_schedule = (
                    not stop_requested
                    and not db.is_paused(since=batch_start_wall)
                    and (max_cells <= 0 or claimed_total < max_cells)
                    and (max_minutes <= 0 or ((time.monotonic() - batch_start) / 60.0) < max_minutes)
                )
                while can_schedule and len(inflight) < workers:
                    cell = db.claim_next_pending_cell(wave=wave, harness=harness, stage=stage)
                    if cell is None:
                        can_schedule = False
                        break
                    claimed_total += 1
                    inflight.add(pool.submit(_run_one, cell))
                    if max_cells > 0 and claimed_total >= max_cells:
                        can_schedule = False

                if not inflight:
                    break

                done, inflight = wait(inflight, return_when=FIRST_COMPLETED)
                for fut in done:
                    res = fut.result()
                    executed.append(res["cell_id"])
    finally:
        signal.signal(signal.SIGINT, prev_int)
        signal.signal(signal.SIGTERM, prev_term)
        if not stop_requested and not db.is_paused(since=batch_start_wall):
            db.clear_pause()

    return {"executed_cells": executed, **db.status_summary()}


def regrade_completed_cells(db: CampaignDB, wave: str = "") -> list[dict[str, Any]]:
    gr_mod = _load_bench_module("board_bench_grade_regrade", "grade.py")
    updated: list[dict[str, Any]] = []
    for c in db.list_cells():
        if c["status"] != "completed":
            continue
        if wave and c["wave"] != wave:
            continue
        cell_dir = db.campaign_dir / "cells" / c["cell_id"]
        work_dir = cell_dir / "work"
        cache_dir = cell_dir / "cache"
        if not work_dir.exists():
            continue
        grade = gr_mod.grade_workspace(work_dir, cache_dir, scale=c["scale"], bench_root=BENCH_ROOT)
        db.finish_cell(
            c["cell_id"],
            "completed",
            {
                "outcome_class": grade["outcome_class"],
                "boards_written": grade["boards_written"],
                "target_count": grade["target_count"],
                "field_accuracy": grade["overall_field_accuracy"],
                "eda_build_ok": 1 if grade["eda_build_ok"] else 0,
                "grade_json": json.dumps(grade, ensure_ascii=False),
            },
        )
        updated.append(
            {
                "cell_id": c["cell_id"],
                "boards_written": grade["boards_written"],
                "field_accuracy": grade["overall_field_accuracy"],
                "eda_build_ok": grade["eda_build_ok"],
                "outcome_class": grade["outcome_class"],
            }
        )
    return updated


def render_markdown_report(db: CampaignDB) -> str:
    cells = db.list_cells()
    lines = [
        f"# `nemochonk-nano` Harness Evaluation Scorecard (`{db.campaign}`)",
        "",
        f"- **Upstream Model:** `{db.get_meta('upstream_model', 'nemochonk-nano')}`",
        f"- **Completed Cells:** `{sum(1 for c in cells if c['status'] == 'completed')} / {len(cells)}`",
        "",
        "## Pre- vs Post-Harness Results & Horizon Scaling (`N = 3, 10, 25`)",
        "",
        "| Wave | Harness | Stage | Status | Wall (s) | s/Board | Turns | Prompt Tok | KV Hit % | Head Flushes | Harmony | Boards | Field Acc | Early / Mid / Late Acc | Build | Outcome |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|",
    ]
    for c in cells:
        target_n = max(1, int(c.get("target_count") or (25 if c["scale"] == "n25" else (10 if c["scale"] == "n10" else 3))))
        wall = float(c.get("wall_sec") or 0.0)
        sec_per = f"{wall / target_n:.1f}" if wall > 0 else "—"
        kv_pct = f"{float(c.get('kv_cache_ratio') or 0.0) * 100:.1f}%"
        grade = json.loads(c.get("grade_json") or "{}")
        pos = grade.get("positional_accuracy") or {}
        e_acc = f"{pos['early_1_to_3']*100:.0f}%" if pos.get("early_1_to_3") is not None else "—"
        m_acc = f"{pos['middle_4_to_10']*100:.0f}%" if pos.get("middle_4_to_10") is not None else "—"
        l_acc = f"{pos['late_11_to_25']*100:.0f}%" if pos.get("late_11_to_25") is not None else "—"
        build_str = "PASS" if c.get("eda_build_ok") else ("FAIL" if c["status"] == "completed" else "—")
        lines.append(
            f"| `{c['wave']}` | `{c['harness']}` | `{c['stage']}` | `{c['status']}` | "
            f"{wall:.1f} | {sec_per} | {c.get('api_turns', 0)} | {c.get('prompt_tokens', 0):,} | "
            f"{kv_pct} | {c.get('prompt_head_changes', 0)} | {c.get('harmony_hits', 0)} | "
            f"{c.get('boards_written', 0)}/{target_n} | {float(c.get('field_accuracy') or 0.0)*100:.1f}% | "
            f"{e_acc} / {m_acc} / {l_acc} | {build_str} | `{c.get('outcome_class') or '—'}` |"
        )
    lines.append("")
    return "\n".join(lines)
