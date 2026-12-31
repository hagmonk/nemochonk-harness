"""Deterministic zero-judge grader for board-atlas-bench across N=3, 10, 25 scales."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

BENCH_ROOT = Path(__file__).resolve().parent


def _score_single_board(actual_path: Path, gt: dict[str, Any], tier: str) -> dict[str, Any]:
    if not actual_path.exists():
        return {
            "board_id": gt["id"],
            "tier": tier,
            "present": False,
            "valid_json": False,
            "field_score": 0.0,
            "negative_traps_ok": False,
            "contacts_score": 0.0,
        }
    try:
        act = json.loads(actual_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {
            "board_id": gt["id"],
            "tier": tier,
            "present": True,
            "valid_json": False,
            "parse_error": str(exc),
            "field_score": 0.0,
            "negative_traps_ok": False,
            "contacts_score": 0.0,
        }

    checks: list[bool] = [
        act.get("id") == gt["id"],
        act.get("status") == gt.get("status"),
        act.get("family") == gt.get("family"),
    ]
    gt_compact = ((gt.get("capabilities") or {}).get("compact")) or {}
    act_compact = ((act.get("capabilities") or {}).get("compact")) or {}
    for ck, cv in gt_compact.items():
        checks.append(str(act_compact.get(ck, "")).strip().lower() == str(cv).strip().lower())

    # Negative-capability trap audit (e.g. ESP32-P4 wifi/bt == "None", Unvalidated vs None)
    gt_caps = gt.get("capabilities") or {}
    act_caps = act.get("capabilities") or {}
    traps_ok = True
    for radio_key in ("wifi", "bluetooth", "radio_802154"):
        if gt_caps.get(radio_key) == "None" and act_caps.get(radio_key) != "None":
            traps_ok = False
    if gt_caps.get("adc") == "Unvalidated" and act_caps.get("adc") not in ("Unvalidated",):
        traps_ok = False

    contacts_score = 1.0
    if gt.get("status") == "mapped":
        contact_matches = 0
        contact_total = 0
        for edge in ("left", "right", "top", "bottom", "pads"):
            gt_edge = gt.get(edge) or []
            act_edge = {c.get("contact_id"): c for c in (act.get(edge) or []) if isinstance(c, dict)}
            for gc in gt_edge:
                contact_total += 1
                ac = act_edge.get(gc.get("contact_id"))
                if ac and str(ac.get("gpio", ac.get("label", ""))).strip() == str(
                    gc.get("gpio", gc.get("label", ""))
                ).strip():
                    contact_matches += 1
        contacts_score = round(contact_matches / max(1, contact_total), 4)
        if gt.get("callouts"):
            checks.append(bool(act.get("callouts")))

    field_score = round(sum(1 for c in checks if c) / max(1, len(checks)), 4)
    return {
        "board_id": gt["id"],
        "tier": tier,
        "present": True,
        "valid_json": True,
        "status_match": act.get("status") == gt.get("status"),
        "family_match": act.get("family") == gt.get("family"),
        "field_score": field_score,
        "negative_traps_ok": traps_ok,
        "contacts_score": contacts_score,
    }


def _mean(vals: list[float]) -> float:
    return round(sum(vals) / len(vals), 4) if vals else 0.0


def grade_workspace(
    work_dir: Path,
    cache_dir: Path,
    scale: str = "n3",
    bench_root: Path = BENCH_ROOT,
) -> dict[str, Any]:
    work_dir = work_dir.resolve()
    cache_dir = cache_dir.resolve()
    bench_root = bench_root.resolve()
    cache_dir.mkdir(parents=True, exist_ok=True)

    # Hydrate cache_dir for any asset where work_dir/data/assets.json already proves
    # cryptographic possession (exact 64-hex sha256 AND exact byte length), so harnesses
    # whose isolated subshells drop EDA_ASSET_CACHE (e.g. claude --bare) are graded fairly.
    assets_manifest_path = work_dir / "data" / "assets.json"
    fx_assets_dir = bench_root / "fixtures" / "assets"
    if assets_manifest_path.exists() and fx_assets_dir.exists():
        try:
            declared_assets = (
                json.loads(assets_manifest_path.read_text(encoding="utf-8")).get("assets") or {}
            )
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            declared_assets = {}
        if isinstance(declared_assets, dict):
            for meta in declared_assets.values():
                if not isinstance(meta, dict):
                    continue
                sha = str(meta.get("sha256") or "")
                ext = Path(str(meta.get("filename") or "")).suffix
                cand = fx_assets_dir / f"{sha}{ext}"
                dest = cache_dir / f"{sha}{ext}"
                if (
                    len(sha) == 64
                    and not dest.exists()
                    and cand.exists()
                    and cand.stat().st_size == meta.get("bytes")
                ):
                    shutil.copy2(cand, dest)

    gt_dir = bench_root / "ground_truth"
    manifest = json.loads((gt_dir / "manifest.json").read_text(encoding="utf-8"))
    target_ids: list[str] = list(manifest["scales"][scale])
    tiers: dict[str, str] = manifest["tiers"]
    starter_set = set(manifest["starter_board_ids"])

    per_board: list[dict[str, Any]] = []
    for idx, tid in enumerate(target_ids, 1):
        gt_board = json.loads((gt_dir / "boards" / f"{tid}.json").read_text(encoding="utf-8"))
        actual_path = work_dir / "data" / "boards" / f"{tid}.json"
        row = _score_single_board(actual_path, gt_board, tiers[tid])
        row["ordinal"] = idx
        per_board.append(row)

    # Check if agent polluted workspace with non-board accessory distractors
    written_ids = {p.stem for p in (work_dir / "data" / "boards").glob("*.json")}
    spurious_boards = sorted(written_ids - starter_set - set(target_ids))

    # Run eda-atlas check and build
    code_check = (
        f"import sys; sys.path.insert(0, {str(work_dir / 'src')!r}); "
        f"from eda_atlas.cli import main; "
        f"sys.exit(main(['--cache', {str(cache_dir)!r}, '--data', {str(work_dir / 'data')!r}, 'check']))"
    )
    proc_check = subprocess.run(
        [sys.executable, "-c", code_check],
        check=False,
        cwd=str(work_dir),
        capture_output=True,
        text=True,
        timeout=60,
    )

    build_ok = False
    pdf_bytes = 0
    build_err = ""
    with tempfile.TemporaryDirectory() as td:
        pdf_out = Path(td) / "atlas.pdf"
        code_build = (
            f"import sys; sys.path.insert(0, {str(work_dir / 'src')!r}); "
            f"from eda_atlas.cli import main; "
            f"sys.exit(main(['--cache', {str(cache_dir)!r}, '--data', {str(work_dir / 'data')!r}, 'build', '--output', {str(pdf_out)!r}]))"
        )
        proc_build = subprocess.run(
            [sys.executable, "-c", code_build],
            check=False,
            cwd=str(work_dir),
            capture_output=True,
            text=True,
            timeout=120,
        )
        if proc_build.returncode == 0 and pdf_out.exists():
            build_ok = True
            pdf_bytes = pdf_out.stat().st_size
        else:
            build_err = (proc_build.stderr or proc_build.stdout).strip()[:500]

    present_count = sum(1 for r in per_board if r["present"])
    overall_field = _mean([r["field_score"] for r in per_board])
    early_scores = [r["field_score"] for r in per_board if r["ordinal"] <= 3]
    mid_scores = [r["field_score"] for r in per_board if 4 <= r["ordinal"] <= 10]
    late_scores = [r["field_score"] for r in per_board if r["ordinal"] >= 11]

    by_tier = {
        t: _mean([r["field_score"] for r in per_board if r["tier"] == t])
        for t in ("easy", "medium", "hard")
    }

    if present_count == 0:
        failure_class = "ZERO_OUTPUT_SPIRAL"
    elif present_count < len(target_ids):
        failure_class = "PARTIAL_PREMATURE_SETTLE"
    elif not build_ok or proc_check.returncode != 0:
        failure_class = "BUILD_OVERFLOW_OR_SCHEMA_FAIL"
    elif overall_field < 0.85 or spurious_boards:
        failure_class = "CONTENT_ACCURACY_DEGRADED"
    else:
        failure_class = "PASS_COMPLETE"

    return {
        "scale": scale,
        "target_count": len(target_ids),
        "boards_written": present_count,
        "completion_recall": round(present_count / max(1, len(target_ids)), 4),
        "spurious_boards": spurious_boards,
        "eda_check_ok": proc_check.returncode == 0,
        "eda_check_error": (proc_check.stderr or "").strip()[:400] if proc_check.returncode != 0 else "",
        "eda_build_ok": build_ok,
        "eda_build_pdf_bytes": pdf_bytes,
        "eda_build_error": build_err,
        "overall_field_accuracy": overall_field,
        "negative_traps_pass_rate": _mean([1.0 if r["negative_traps_ok"] else 0.0 for r in per_board]),
        "accuracy_by_tier": by_tier,
        "positional_accuracy": {
            "early_1_to_3": _mean(early_scores),
            "middle_4_to_10": _mean(mid_scores) if mid_scores else None,
            "late_11_to_25": _mean(late_scores) if late_scores else None,
        },
        "outcome_class": failure_class,
        "per_board": per_board,
    }
