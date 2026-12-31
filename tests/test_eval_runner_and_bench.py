"""Unit and integration tests for CampaignDB, BoardBenchFixtureServer, MCP stdio, and grader."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from nemochonk_harness.contracts import REPO_ROOT
from nemochonk_harness.eval_runner import (
    CampaignDB,
    render_markdown_report,
    resolve_default_concurrency,
    scale_cell_timeout,
)

BENCH_ROOT = REPO_ROOT / "evals" / "board-atlas-bench"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_campaign_db_plan_pause_resume_and_report(tmp_path: Path) -> None:
    db = CampaignDB("unit-campaign", runs_root=tmp_path)
    plan_res = db.plan_cells(
        upstream_url="http://127.0.0.1:8000/v1",
        upstream_model="nemochonk-nano",
        contract_id="nemochonk-nano",
        harnesses=["mistral-vibe", "pi"],
        scales=["n3", "n10"],
        stages=["baseline", "optimized"],
    )
    assert plan_res["inserted"] == 8

    # First cell in Wave n3 must be Stage-0 baseline (never presupposes optimizations)
    c1 = db.next_pending_cell()
    assert c1 is not None
    assert c1["wave"] == "n3"
    assert c1["stage"] == "baseline"
    assert c1["harness"] == "mistral-vibe"

    # Simulate interrupted cell + pause flag + clean resume
    db.mark_running(c1["cell_id"])
    db.request_pause()
    assert db.is_paused() is True
    assert db.reset_interrupted() == 1
    db.clear_pause()
    assert db.is_paused() is False

    c1_again = db.next_pending_cell()
    assert c1_again is not None and c1_again["cell_id"] == c1["cell_id"]

    db.finish_cell(
        c1["cell_id"],
        "completed",
        {
            "wall_sec": 120.5,
            "exit_code": 0,
            "api_turns": 14,
            "prompt_tokens": 92000,
            "cached_tokens": 78000,
            "kv_cache_ratio": 0.8478,
            "boards_written": 3,
            "target_count": 3,
            "field_accuracy": 1.0,
            "eda_build_ok": 1,
            "outcome_class": "PASS_COMPLETE",
            "grade_json": json.dumps({"positional_accuracy": {"early_1_to_3": 1.0}}),
        },
    )
    md = render_markdown_report(db)
    assert "PASS_COMPLETE" in md
    assert "mistral-vibe" in md


def test_concurrent_claim_next_pending_cell_no_duplicates(tmp_path: Path) -> None:
    db = CampaignDB("concurrent-claim-test", runs_root=tmp_path)
    db.plan_cells(
        upstream_url="http://127.0.0.1:8000/v1",
        upstream_model="nemochonk-nano",
        contract_id="nemochonk-nano",
        harnesses=["mistral-vibe", "pi", "claude-code", "hermes"],
        scales=["n3", "n10"],
        stages=["baseline", "optimized"],
    )

    def _worker(_idx: int) -> list[str]:
        claimed_ids: list[str] = []
        while True:
            row = db.claim_next_pending_cell(wave="n3")
            if row is None:
                break
            assert row["status"] == "running"
            claimed_ids.append(row["cell_id"])
        return claimed_ids

    with ThreadPoolExecutor(max_workers=8) as pool:
        per_worker = list(pool.map(_worker, range(8)))

    all_claimed = [cid for sub in per_worker for cid in sub]
    assert len(all_claimed) == 8
    assert len(set(all_claimed)) == 8
    assert resolve_default_concurrency("n3") == 8
    assert resolve_default_concurrency("n3-raw-pdf") == 8
    assert resolve_default_concurrency("n10") == 8
    assert resolve_default_concurrency("n25") == 8
    assert resolve_default_concurrency("n25", requested=6) == 6
    assert scale_cell_timeout("n3-raw-pdf", concurrency=1) == 900
    assert scale_cell_timeout("n3-raw-pdf", concurrency=8) == 3294
    assert scale_cell_timeout("n10", concurrency=8) == 8784
    assert scale_cell_timeout("n25", concurrency=8) == 19764
    assert db.status_summary()["by_status"] == {"running": 8, "pending": 8}


def test_fixture_server_and_mcp_stdio_bridge() -> None:
    fx = _load_module("test_fx_srv", BENCH_ROOT / "fixture_server.py")
    srv = fx.BoardBenchFixtureServer(
        ("127.0.0.1", 0),
        fx.FixtureServerConfig(scale="n3", raw_pdf_only=False, bench_root=BENCH_ROOT),
    )
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    base = srv.base_url

    try:
        with urllib.request.urlopen(f"{base}/orders?scale=n3", timeout=5) as r:
            raw_bytes = r.read()
            assert len(raw_bytes) >= 95_000
            orders_obj = json.loads(raw_bytes)
            assert orders_obj["scale"] == "n3"
            assert orders_obj["total_order_lines"] > 200

        with urllib.request.urlopen(f"{base}/search?q=stamp-p4", timeout=5) as r:
            results = json.loads(r.read())["results"]
            doc_ids = {row["doc_id"] for row in results}
            assert "m5stack-stamp-p4" in doc_ids
            assert "stamp-addon-c6-for-p4" in doc_ids

        with urllib.request.urlopen(f"{base}/docs/m5stack-stamp-p4", timeout=5) as r:
            doc = json.loads(r.read())
            assert doc["raw_pdf_only"] is False
            assert "ESP32-P4" in doc["markdown"]
            assert len(doc["assets"]) >= 1
            mirror_url = doc["assets"][0]["mirror_download_url"]

        with urllib.request.urlopen(mirror_url, timeout=5) as r:
            asset_bytes = r.read()
            assert len(asset_bytes) > 100

        # Test MCP stdio JSON-RPC server against running fixture server
        rpc_lines = "\n".join(
            [
                json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
                json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}),
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 3,
                        "method": "tools/call",
                        "params": {"name": "search_hardware_docs", "arguments": {"query": "rp2350"}},
                    }
                ),
            ]
        )
        proc = subprocess.run(
            [sys.executable, str(BENCH_ROOT / "mcp_stdio.py")],
            check=False,
            input=rpc_lines + "\n",
            capture_output=True,
            text=True,
            timeout=10,
            env={"PATH": "", "BOARD_BENCH_HTTP_URL": base},
        )
        assert proc.returncode == 0
        replies = [json.loads(line) for line in proc.stdout.strip().splitlines()]
        assert len(replies) == 3
        tool_names = {t["name"] for t in replies[1]["result"]["tools"]}
        assert {"list_lab_orders", "search_hardware_docs", "fetch_hardware_doc"} == tool_names
        assert replies[2]["result"]["isError"] is False
    finally:
        srv.shutdown()
        srv.server_close()


def test_board_atlas_grader_starter_vs_ground_truth(tmp_path: Path) -> None:
    gr = _load_module("test_bench_grade", BENCH_ROOT / "grade.py")

    work_dir = tmp_path / "work"
    cache_dir = tmp_path / "cache"
    shutil.copytree(BENCH_ROOT / "starter" / "data", work_dir / "data")
    shutil.copytree(BENCH_ROOT / "fonts", work_dir / "fonts")
    shutil.copytree(BENCH_ROOT / "src", work_dir / "src")
    shutil.copy2(BENCH_ROOT / "starter" / "families_starter.py", work_dir / "src" / "eda_atlas" / "families.py")
    (work_dir / ".git").mkdir()

    cache_dir.mkdir()
    gt_assets = json.loads((BENCH_ROOT / "ground_truth" / "assets.json").read_text(encoding="utf-8"))["assets"]
    for am in gt_assets.values():
        ext = Path(am["filename"]).suffix
        fname = f"{am['sha256']}{ext}"
        src_file = BENCH_ROOT / "fixtures" / "assets" / fname
        if src_file.exists():
            shutil.copy2(src_file, cache_dir / fname)

    # 1. Starter workspace alone -> 0/3 target recall, build passes
    g_start = gr.grade_workspace(work_dir, cache_dir, scale="n3", bench_root=BENCH_ROOT)
    assert g_start["boards_written"] == 0
    assert g_start["eda_check_ok"] is True
    assert g_start["eda_build_ok"] is True
    assert g_start["outcome_class"] == "ZERO_OUTPUT_SPIRAL"

    # 2. Overlay the 3 n3 ground-truth boards + esp32-p4 family wiring + assets.json
    manifest = json.loads((BENCH_ROOT / "ground_truth" / "manifest.json").read_text(encoding="utf-8"))
    for tid in manifest["scales"]["n3"]:
        shutil.copy2(
            BENCH_ROOT / "ground_truth" / "boards" / f"{tid}.json",
            work_dir / "data" / "boards" / f"{tid}.json",
        )
    shutil.copy2(BENCH_ROOT / "ground_truth" / "assets.json", work_dir / "data" / "assets.json")
    shutil.copy2(BENCH_ROOT / "ground_truth" / "schema.json", work_dir / "data" / "schema.json")
    shutil.copy2(BENCH_ROOT / "ground_truth" / "family-notes.json", work_dir / "data" / "family-notes.json")
    shutil.copy2(BENCH_ROOT / "src" / "eda_atlas" / "families.py", work_dir / "src" / "eda_atlas" / "families.py")

    g_done = gr.grade_workspace(work_dir, cache_dir, scale="n3", bench_root=BENCH_ROOT)
    assert g_done["boards_written"] == 3
    assert g_done["overall_field_accuracy"] == 1.0
    assert g_done["negative_traps_pass_rate"] == 1.0
    assert g_done["eda_check_ok"] is True
    assert g_done["eda_build_ok"] is True
    assert g_done["outcome_class"] == "PASS_COMPLETE"
