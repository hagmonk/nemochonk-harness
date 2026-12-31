"""CLI entrypoint for nemochonk-eval (smoke + SQLite pause/resume campaign runner)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .eval_runner import (
    CampaignDB,
    regrade_completed_cells,
    render_markdown_report,
    run_staged_batch,
)
from .smoke import run_smoke_suite


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="nemochonk-eval",
        description="Smoke gate and pause/resume multi-horizon evaluation runner for NemoChonk harnesses.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_smoke = sub.add_parser("smoke", help="Run 60-second 4-probe capability & contract gate")
    p_smoke.add_argument("--base-url", default="http://127.0.0.1:8000/v1")
    p_smoke.add_argument("--model", default="nemochonk-nano")
    p_smoke.add_argument("--api-key", default="")

    p_plan = sub.add_parser("plan", help="Create or extend a pause/resume SQLite evaluation campaign")
    p_plan.add_argument("--campaign", required=True)
    p_plan.add_argument("--upstream", "--upstream-url", dest="upstream", default="http://127.0.0.1:8000/v1")
    p_plan.add_argument("--upstream-model", default="nemochonk-nano")
    p_plan.add_argument("--contract", default="nemochonk-nano")
    p_plan.add_argument("--harnesses", default="mistral-vibe,opencode,pi,hermes,claude-code")
    p_plan.add_argument("--scales", default="n3,n3-raw-pdf,n10,n25")
    p_plan.add_argument("--stages", default="baseline,optimized")

    for run_cmd in ("run", "resume"):
        p_r = sub.add_parser(run_cmd, help=f"{run_cmd.capitalize()} queued cells in bounded windows")
        p_r.add_argument("--campaign", required=True)
        p_r.add_argument("--wave", default="", help="Optional filter: n3 | n3-raw-pdf | n10 | n25")
        p_r.add_argument("--harness", default="", help="Optional filter: mistral-vibe | pi | opencode | ...")
        p_r.add_argument("--stage", default="", help="Optional filter: baseline | optimized")
        p_r.add_argument("--max-cells", type=int, default=0, help="Stop cleanly after N cells (0 = all matching)")
        p_r.add_argument("--max-minutes", type=float, default=0.0, help="Stop starting new cells after M minutes")
        p_r.add_argument("--cell-timeout", type=int, default=0, help="Override per-cell timeout in seconds")
        p_r.add_argument(
            "-j",
            "--concurrency",
            type=int,
            default=0,
            help="Parallel worker cells (0 = wave-aware default: 8 for n3/n10 on --max-running 16, 6 for n25 UMA budget)",
        )

    p_pause = sub.add_parser("pause", help="Signal an active runner to pause cleanly after the current cell")
    p_pause.add_argument("--campaign", required=True)

    p_status = sub.add_parser("status", help="Show campaign progress and GPU time consumed")
    p_status.add_argument("--campaign", required=True)

    p_reset = sub.add_parser("reset-cells", help="Reset specific comma-separated cell_ids back to pending")
    p_reset.add_argument("--campaign", required=True)
    p_reset.add_argument("--cells", required=True)

    p_regrade = sub.add_parser("regrade", help="Re-run deterministic grader on completed cell workspaces")
    p_regrade.add_argument("--campaign", required=True)
    p_regrade.add_argument("--wave", default="")

    p_rep = sub.add_parser("report", help="Render pre- vs post-harness Markdown scorecard")
    p_rep.add_argument("--campaign", required=True)
    p_rep.add_argument("--output", "--out", dest="output", default="")

    args = parser.parse_args(argv)

    if args.cmd == "smoke":
        res = run_smoke_suite(args.base_url, args.model, api_key=args.api_key)
        print(json.dumps(res, indent=2))
        return 0 if res.get("ok") else 1

    db = CampaignDB(args.campaign)

    if args.cmd == "plan":
        summary = db.plan_cells(
            upstream_url=args.upstream,
            upstream_model=args.upstream_model,
            contract_id=args.contract,
            harnesses=[h.strip() for h in args.harnesses.split(",") if h.strip()],
            scales=[s.strip() for s in args.scales.split(",") if s.strip()],
            stages=[st.strip() for st in args.stages.split(",") if st.strip()],
        )
        print(json.dumps(summary, indent=2))
        return 0

    if args.cmd == "pause":
        db.request_pause()
        print(json.dumps(db.status_summary(), indent=2))
        return 0

    if args.cmd == "status":
        print(json.dumps(db.status_summary(), indent=2))
        return 0

    if args.cmd == "reset-cells":
        ids = [c.strip() for c in args.cells.split(",") if c.strip()]
        count = db.reset_cells(ids)
        print(json.dumps({"reset": count, **db.status_summary()}, indent=2))
        return 0

    if args.cmd == "regrade":
        rows = regrade_completed_cells(db, wave=args.wave)
        print(json.dumps({"regraded": len(rows), "cells": rows}, indent=2))
        return 0

    if args.cmd in ("run", "resume"):
        out = run_staged_batch(
            db,
            wave=args.wave,
            harness=args.harness,
            stage=args.stage,
            max_cells=args.max_cells,
            max_minutes=args.max_minutes,
            cell_timeout=args.cell_timeout,
            concurrency=args.concurrency,
            resume=(args.cmd == "resume"),
        )
        print(json.dumps(out, indent=2))
        return 0

    if args.cmd == "report":
        md = render_markdown_report(db)
        if args.output:
            out_path = Path(args.output).expanduser().resolve()
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(md, encoding="utf-8")
        print(md)
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
