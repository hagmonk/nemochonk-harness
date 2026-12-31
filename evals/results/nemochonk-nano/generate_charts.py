"""Deterministically render SVG benchmark charts from nano-v1-cells.json."""

from __future__ import annotations

import html
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA_PATH = HERE / "nano-v1-cells.json"
OUT_DIR = HERE / "charts"

FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"

HARNESS_ORDER = ["claude-code", "pi", "mistral-vibe", "hermes"]
HARNESS_LABELS = {
    "claude-code": "Claude Code (--bare)",
    "pi": "Pi Coding Agent",
    "mistral-vibe": "Mistral Vibe",
    "hermes": "Hermes Agent",
}
HARNESS_COLORS = {
    "claude-code": "#2563eb",
    "pi": "#0d9488",
    "mistral-vibe": "#d97706",
    "hermes": "#7c3aed",
}

COLOR_BASE = "#94a3b8"
COLOR_BASE_TEXT = "#475569"
COLOR_OPT = "#2563eb"
COLOR_BG = "#ffffff"
COLOR_PANEL = "#f8fafc"
COLOR_BORDER = "#cbd5e1"
COLOR_GRID = "#e2e8f0"
COLOR_INK = "#0f172a"
COLOR_MUTED = "#475569"
COLOR_GOOD = "#15803d"
COLOR_GOOD_BG = "#dcfce7"
COLOR_WARN = "#b45309"
COLOR_WARN_BG = "#fef3c7"
COLOR_BAD = "#b91c1c"
COLOR_BAD_BG = "#fee2e2"


def esc(s: object) -> str:
    return html.escape(str(s), quote=True)


def load_index() -> dict[tuple[str, str, str], dict]:
    payload = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    return {(c["wave"], c["harness"], c["stage"]): c for c in payload["cells"]}


def svg_open(w: int, h: int, title: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{esc(title)}">',
        f"  <title>{esc(title)}</title>",
        f'  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="12" fill="{COLOR_BG}" stroke="{COLOR_BORDER}" stroke-width="1.5"/>',
    ]


def render_n25_pre_post(idx: dict[tuple[str, str, str], dict]) -> str:
    w, h = 980, 440
    out = svg_open(w, h, "N=25 Long-Horizon Performance: Baseline vs Optimized")

    out.append(
        f'  <text x="28" y="35" font-family="{FONT}" font-size="17.5" font-weight="700" fill="{COLOR_INK}">Long-Horizon Benchmark (N = 25 Boards, Uniform -j 8 Concurrency)</text>'
    )
    out.append(
        f'  <text x="28" y="56" font-family="{FONT}" font-size="12" fill="{COLOR_MUTED}">All 8 cells achieved 100.0% field accuracy (200/200 board chapters, 0 layout failures). Lower bars = faster / fewer tokens.</text>'
    )

    # Legend top-right (comfortably inside 980px width)
    out.append(f'  <rect x="652" y="22" width="13" height="13" rx="3" fill="{COLOR_BASE}"/>')
    out.append(
        f'  <text x="671" y="33" font-family="{FONT}" font-size="11.5" font-weight="600" fill="{COLOR_MUTED}">Stock Baseline</text>'
    )
    out.append(f'  <rect x="774" y="22" width="13" height="13" rx="3" fill="{COLOR_OPT}"/>')
    out.append(
        f'  <text x="793" y="33" font-family="{FONT}" font-size="11.5" font-weight="600" fill="{COLOR_INK}">Optimized (Proxy + Config)</text>'
    )

    # Two panels
    out.append(
        f'  <rect x="24" y="74" width="458" height="342" rx="8" fill="{COLOR_PANEL}" stroke="{COLOR_GRID}"/>'
    )
    out.append(
        f'  <rect x="498" y="74" width="458" height="342" rx="8" fill="{COLOR_PANEL}" stroke="{COLOR_GRID}"/>'
    )

    out.append(
        f'  <text x="40" y="100" font-family="{FONT}" font-size="13.5" font-weight="700" fill="{COLOR_INK}">A. Wall-Clock Time (seconds, lower is better)</text>'
    )
    out.append(
        f'  <text x="514" y="100" font-family="{FONT}" font-size="13.5" font-weight="700" fill="{COLOR_INK}">B. Cumulative Prompt Tokens &amp; [THINK] Output</text>'
    )

    # Left panel gridlines (0..3000s)
    lx0, lw_max = 166, 196
    max_wall = 3000.0
    for tick in (0, 1000, 2000, 3000):
        gx = lx0 + (tick / max_wall) * lw_max
        out.append(
            f'  <line x1="{gx:.1f}" y1="114" x2="{gx:.1f}" y2="386" stroke="{COLOR_GRID}" stroke-dasharray="3,3"/>'
        )
        out.append(
            f'  <text x="{gx:.1f}" y="402" text-anchor="middle" font-family="{MONO}" font-size="10.5" fill="{COLOR_MUTED}">{tick}s</text>'
        )

    # Right panel gridlines (0..18M prompt tokens)
    rx0, rw_max = 640, 188
    max_ptok = 18.0
    for tick in (0, 6, 12, 18):
        gx = rx0 + (tick / max_ptok) * rw_max
        out.append(
            f'  <line x1="{gx:.1f}" y1="114" x2="{gx:.1f}" y2="386" stroke="{COLOR_GRID}" stroke-dasharray="3,3"/>'
        )
        out.append(
            f'  <text x="{gx:.1f}" y="402" text-anchor="middle" font-family="{MONO}" font-size="10.5" fill="{COLOR_MUTED}">{tick}M</text>'
        )

    y_start = 128
    row_step = 66
    for i, hname in enumerate(HARNESS_ORDER):
        y = y_start + i * row_step
        base = idx[("n25", hname, "baseline")]
        opt = idx[("n25", hname, "optimized")]
        label = HARNESS_LABELS[hname]

        # Left panel row
        out.append(
            f'  <text x="{lx0 - 10}" y="{y + 15}" text-anchor="end" font-family="{FONT}" font-size="11.5" font-weight="600" fill="{COLOR_INK}">{esc(label)}</text>'
        )
        out.append(
            f'  <text x="{lx0 - 10}" y="{y + 31}" text-anchor="end" font-family="{MONO}" font-size="10" fill="{COLOR_MUTED}">{base["api_turns"]}t → {opt["api_turns"]}t</text>'
        )

        bw = (base["wall_sec"] / max_wall) * lw_max
        ow = (opt["wall_sec"] / max_wall) * lw_max
        out.append(f'  <rect x="{lx0}" y="{y}" width="{bw:.1f}" height="18" rx="3" fill="{COLOR_BASE}"/>')
        out.append(
            f'  <text x="{lx0 + bw + 6:.1f}" y="{y + 13}" font-family="{MONO}" font-size="10.5" fill="{COLOR_BASE_TEXT}">{base["wall_sec"]:,.0f}s</text>'
        )

        out.append(f'  <rect x="{lx0}" y="{y + 22}" width="{ow:.1f}" height="18" rx="3" fill="{COLOR_OPT}"/>')
        pct_wall = ((opt["wall_sec"] - base["wall_sec"]) / base["wall_sec"]) * 100.0
        delta_color = COLOR_GOOD if pct_wall < 0 else COLOR_MUTED
        out.append(
            f'  <text x="{lx0 + ow + 6:.1f}" y="{y + 35}" font-family="{MONO}" font-size="10.5" font-weight="700" fill="{delta_color}">{opt["wall_sec"]:,.0f}s ({pct_wall:+.1f}%)</text>'
        )

        # Right panel row
        out.append(
            f'  <text x="{rx0 - 10}" y="{y + 15}" text-anchor="end" font-family="{FONT}" font-size="11.5" font-weight="600" fill="{COLOR_INK}">{esc(label)}</text>'
        )
        b_thk = base["reasoning_tokens"] / 1000.0
        o_thk = opt["reasoning_tokens"] / 1000.0
        out.append(
            f'  <text x="{rx0 - 10}" y="{y + 31}" text-anchor="end" font-family="{MONO}" font-size="9.8" fill="{COLOR_MUTED}">[THINK] {b_thk:.0f}K→{o_thk:.0f}K</text>'
        )

        bp = (base["prompt_tokens"] / 1e6 / max_ptok) * rw_max
        op = (opt["prompt_tokens"] / 1e6 / max_ptok) * rw_max
        out.append(f'  <rect x="{rx0}" y="{y}" width="{bp:.1f}" height="18" rx="3" fill="{COLOR_BASE}"/>')
        out.append(
            f'  <text x="{rx0 + bp + 6:.1f}" y="{y + 13}" font-family="{MONO}" font-size="10.5" fill="{COLOR_BASE_TEXT}">{base["prompt_tokens"] / 1e6:.2f}M</text>'
        )

        out.append(f'  <rect x="{rx0}" y="{y + 22}" width="{op:.1f}" height="18" rx="3" fill="{COLOR_OPT}"/>')
        pct_ptok = ((opt["prompt_tokens"] - base["prompt_tokens"]) / base["prompt_tokens"]) * 100.0
        p_color = COLOR_GOOD if pct_ptok < 0 else COLOR_MUTED
        out.append(
            f'  <text x="{rx0 + op + 6:.1f}" y="{y + 35}" font-family="{MONO}" font-size="10.5" font-weight="700" fill="{p_color}">{opt["prompt_tokens"] / 1e6:.2f}M ({pct_ptok:+.1f}%)</text>'
        )

    out.append("</svg>")
    return "\n".join(out) + "\n"


def render_horizon_scaling(idx: dict[tuple[str, str, str], dict]) -> str:
    w, h = 980, 435
    out = svg_open(w, h, "Horizon Scaling N=3 to N=25: Seconds per Board and Positional Accuracy")

    out.append(
        f'  <text x="28" y="35" font-family="{FONT}" font-size="17.5" font-weight="700" fill="{COLOR_INK}">Horizon Scaling Across N = 3 → 10 → 25 Boards (Clean Transcribed Dossiers)</text>'
    )
    out.append(
        f'  <text x="28" y="56" font-family="{FONT}" font-size="12" fill="{COLOR_MUTED}">Execution time per board drops sub-linearly as discovery amortizes; positional accuracy holds at 100.0% through board #25.</text>'
    )

    # Panels
    out.append(
        f'  <rect x="24" y="74" width="546" height="338" rx="8" fill="{COLOR_PANEL}" stroke="{COLOR_GRID}"/>'
    )
    out.append(
        f'  <rect x="586" y="74" width="370" height="338" rx="8" fill="{COLOR_PANEL}" stroke="{COLOR_GRID}"/>'
    )

    out.append(
        f'  <text x="40" y="100" font-family="{FONT}" font-size="13.5" font-weight="700" fill="{COLOR_INK}">A. Amortized Wall Time per Board (s / board, Optimized)</text>'
    )
    out.append(
        f'  <text x="602" y="100" font-family="{FONT}" font-size="13.5" font-weight="700" fill="{COLOR_INK}">B. Positional Accuracy at N = 25</text>'
    )

    # Left chart axes: X = n3, n10, n25; Y = 0..260 s/board
    px0, px1 = 88, 492
    py0, py1 = 346, 128
    max_spb = 260.0
    xs = {"n3": px0 + 26, "n10": (px0 + px1) / 2, "n25": px1 - 24}
    x_labels = {"n3": "N = 3 Boards", "n10": "N = 10 (-j 8)", "n25": "N = 25 (-j 8)"}

    for tick in (0, 50, 100, 150, 200, 250):
        gy = py0 - (tick / max_spb) * (py0 - py1)
        out.append(
            f'  <line x1="{px0}" y1="{gy:.1f}" x2="{px1}" y2="{gy:.1f}" stroke="{COLOR_GRID}" stroke-dasharray="3,3"/>'
        )
        out.append(
            f'  <text x="{px0 - 8}" y="{gy + 4:.1f}" text-anchor="end" font-family="{MONO}" font-size="10.5" fill="{COLOR_MUTED}">{tick}s</text>'
        )

    for wave, x in xs.items():
        out.append(f'  <line x1="{x:.1f}" y1="{py1}" x2="{x:.1f}" y2="{py0}" stroke="{COLOR_GRID}"/>')
        out.append(
            f'  <text x="{x:.1f}" y="{py0 + 20}" text-anchor="middle" font-family="{FONT}" font-size="11.5" font-weight="600" fill="{COLOR_INK}">{x_labels[wave]}</text>'
        )

    # Pi baseline dashed reference to highlight N=10 fixed-low KV lesson
    pi_base_pts = []
    for wave in ("n3", "n10", "n25"):
        c = idx[(wave, "pi", "baseline")]
        spb = c["wall_sec"] / c["target_count"]
        gy = py0 - (spb / max_spb) * (py0 - py1)
        pi_base_pts.append((xs[wave], gy, spb))
    d_str = " ".join(f"{'M' if i == 0 else 'L'} {x:.1f} {y:.1f}" for i, (x, y, _) in enumerate(pi_base_pts))
    out.append(
        f'  <path d="{d_str}" fill="none" stroke="{HARNESS_COLORS["pi"]}" stroke-width="2" stroke-dasharray="5,4" opacity="0.75"/>'
    )
    for x, y, _ in pi_base_pts:
        out.append(
            f'  <circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{COLOR_BG}" stroke="{HARNESS_COLORS["pi"]}" stroke-width="2"/>'
        )
    # Centered callout underneath N=10 circle so it never touches N=25 end labels
    p10x, p10y, p10v = pi_base_pts[1]
    out.append(
        f'  <text x="{p10x:.1f}" y="{p10y + 18:.1f}" text-anchor="middle" font-family="{MONO}" font-size="9.8" font-weight="600" fill="{HARNESS_COLORS["pi"]}">Pi fixed-low: {p10v:.1f}s/bd (0 KV flushes)</text>'
    )

    # Optimized lines for all 4 harnesses, with cleanly separated N=25 right-edge labels
    n25_pts: dict[str, tuple[float, float, float]] = {}
    for hname in HARNESS_ORDER:
        col = HARNESS_COLORS[hname]
        pts = []
        for wave in ("n3", "n10", "n25"):
            c = idx[(wave, hname, "optimized")]
            spb = c["wall_sec"] / c["target_count"]
            gy = py0 - (spb / max_spb) * (py0 - py1)
            pts.append((xs[wave], gy, spb))
        path_d = " ".join(f"{'M' if i == 0 else 'L'} {x:.1f} {y:.1f}" for i, (x, y, _) in enumerate(pts))
        out.append(f'  <path d="{path_d}" fill="none" stroke="{col}" stroke-width="2.75"/>')
        for x, y, _ in pts:
            out.append(f'  <circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{col}" stroke="{COLOR_BG}" stroke-width="1.5"/>')
        n25_pts[hname] = pts[-1]

    # Sort N=25 endpoints top-to-bottom (smallest y = highest s/board) and space by >= 14px
    ordered_end = sorted(HARNESS_ORDER, key=lambda k: n25_pts[k][1])
    placed_ys: list[float] = []
    for hname in ordered_end:
        x_end, y_end, v_end = n25_pts[hname]
        col = HARNESS_COLORS[hname]
        ty = y_end - 6 if hname == ordered_end[0] else y_end + 3
        if placed_ys and ty - placed_ys[-1] < 13.5:
            ty = placed_ys[-1] + 13.5
        placed_ys.append(ty)
        short_tag = f"{v_end:.1f}s"
        out.append(
            f'  <line x1="{x_end + 6:.1f}" y1="{y_end:.1f}" x2="{x_end + 15:.1f}" y2="{ty - 3:.1f}" stroke="{col}" stroke-width="1" opacity="0.7"/>'
        )
        out.append(
            f'  <text x="{x_end + 18:.1f}" y="{ty:.1f}" font-family="{MONO}" font-size="10.2" font-weight="700" fill="{col}">{short_tag}</text>'
        )

    # Compact legend at bottom of Panel A
    leg_x = 38
    for hname in HARNESS_ORDER:
        col = HARNESS_COLORS[hname]
        short = {"claude-code": "Claude (--bare)", "pi": "Pi (opt)", "mistral-vibe": "Vibe (opt)", "hermes": "Hermes (opt)"}[hname]
        out.append(f'  <line x1="{leg_x}" y1="394" x2="{leg_x + 16}" y2="394" stroke="{col}" stroke-width="3"/>')
        out.append(f'  <circle cx="{leg_x + 8}" cy="394" r="3.5" fill="{col}"/>')
        out.append(f'  <text x="{leg_x + 21}" y="398" font-family="{FONT}" font-size="10.5" font-weight="600" fill="{COLOR_INK}">{esc(short)}</text>')
        leg_x += 126

    # Panel B: Positional accuracy buckets at N=25 (Early 1..3, Middle 4..10, Late 11..25)
    out.append(
        f'  <text x="602" y="120" font-family="{FONT}" font-size="11.2" fill="{COLOR_MUTED}">Field accuracy across all 8 N=25 cells (200 chapters):</text>'
    )

    buckets = [
        ("Early (Boards 1–3)", "24/24", 100.0),
        ("Middle (Boards 4–10)", "56/56", 100.0),
        ("Late (Boards 11–25)", "120/120", 100.0),
    ]
    by = 144
    for title_b, sub_b, val in buckets:
        out.append(
            f'  <text x="602" y="{by}" font-family="{FONT}" font-size="11.5" font-weight="700" fill="{COLOR_INK}">{esc(title_b)}</text>'
        )
        out.append(
            f'  <text x="940" y="{by}" text-anchor="end" font-family="{MONO}" font-size="11" font-weight="700" fill="{COLOR_GOOD}">{val:.1f}% ({esc(sub_b)})</text>'
        )
        out.append(f'  <rect x="602" y="{by + 7}" width="338" height="15" rx="4" fill="{COLOR_GOOD_BG}"/>')
        out.append(f'  <rect x="602" y="{by + 7}" width="338" height="15" rx="4" fill="{COLOR_GOOD}"/>')
        by += 53

    # Callout box inside Panel B summarizing breaking point vs non-breaking point
    out.append(
        f'  <rect x="602" y="308" width="338" height="88" rx="6" fill="{COLOR_BG}" stroke="{COLOR_BORDER}"/>'
    )
    out.append(
        f'  <text x="614" y="328" font-family="{FONT}" font-size="11.5" font-weight="700" fill="{COLOR_INK}">Where Stock Harnesses Break vs Scale:</text>'
    )
    out.append(
        f'  <text x="614" y="346" font-family="{FONT}" font-size="10.8" fill="{COLOR_BAD}">• Stock Claude Code failed N=10 (0/10, HTTP 400:</text>'
    )
    out.append(
        f'  <text x="622" y="362" font-family="{MONO}" font-size="9.8" fill="{COLOR_MUTED}">prompt &gt; 134K + max_tokens 128K &gt; 262K ctx)</text>'
    )
    out.append(
        f'  <text x="614" y="381" font-family="{FONT}" font-size="10.8" fill="{COLOR_GOOD}">• Proxy clamp (&lt;=32K) restored 10/10 &amp; 25/25 PASS.</text>'
    )

    out.append("</svg>")
    return "\n".join(out) + "\n"


def render_modality_and_matrix(idx: dict[tuple[str, str, str], dict]) -> str:
    w, h = 980, 445
    out = svg_open(w, h, "Raw-PDF Modality Cliff and Full 32-Cell Outcome Matrix")

    out.append(
        f'  <text x="28" y="35" font-family="{FONT}" font-size="17.5" font-weight="700" fill="{COLOR_INK}">The Raw-PDF Modality Cliff &amp; Complete 32-Cell Campaign Scorecard</text>'
    )
    out.append(
        f'  <text x="28" y="56" font-family="{FONT}" font-size="12" fill="{COLOR_MUTED}">Dropping pre-transcribed Markdown (n3 → n3-raw-pdf) multiplies runtime 2.5×–8.7× and cuts PASS_COMPLETE from 8/8 to 4/8.</text>'
    )

    # Panel A (Left): n3 vs n3-raw-pdf wall time (Optimized)
    out.append(
        f'  <rect x="24" y="74" width="416" height="350" rx="8" fill="{COLOR_PANEL}" stroke="{COLOR_GRID}"/>'
    )
    out.append(
        f'  <text x="40" y="100" font-family="{FONT}" font-size="13.5" font-weight="700" fill="{COLOR_INK}">A. Modality Cliff: N=3 Text vs Raw PDF/XLSX</text>'
    )
    out.append(
        f'  <text x="40" y="118" font-family="{FONT}" font-size="11" fill="{COLOR_MUTED}">Optimized stage wall time (seconds) on identical 3 boards:</text>'
    )

    lx0, lw_max = 148, 168
    max_raw = 2400.0
    for tick in (0, 1200, 2400):
        gx = lx0 + (tick / max_raw) * lw_max
        out.append(
            f'  <line x1="{gx:.1f}" y1="132" x2="{gx:.1f}" y2="386" stroke="{COLOR_GRID}" stroke-dasharray="3,3"/>'
        )
        out.append(
            f'  <text x="{gx:.1f}" y="401" text-anchor="middle" font-family="{MONO}" font-size="10" fill="{COLOR_MUTED}">{tick}s</text>'
        )

    y0 = 144
    for i, hname in enumerate(HARNESS_ORDER):
        y = y0 + i * 62
        clean = idx[("n3", hname, "optimized")]
        raw = idx[("n3-raw-pdf", hname, "optimized")]
        short = {"claude-code": "Claude (--bare)", "pi": "Pi Coding Agent", "mistral-vibe": "Mistral Vibe", "hermes": "Hermes Agent"}[hname]

        out.append(
            f'  <text x="{lx0 - 8}" y="{y + 15}" text-anchor="end" font-family="{FONT}" font-size="11.2" font-weight="600" fill="{COLOR_INK}">{esc(short)}</text>'
        )
        mult = raw["wall_sec"] / clean["wall_sec"]
        out.append(
            f'  <text x="{lx0 - 8}" y="{y + 31}" text-anchor="end" font-family="{MONO}" font-size="9.8" fill="{COLOR_WARN}">{mult:.1f}× slower</text>'
        )

        cw = (clean["wall_sec"] / max_raw) * lw_max
        rw = (raw["wall_sec"] / max_raw) * lw_max
        out.append(f'  <rect x="{lx0}" y="{y}" width="{cw:.1f}" height="17" rx="3" fill="{COLOR_GOOD}"/>')
        out.append(
            f'  <text x="{lx0 + cw + 5:.1f}" y="{y + 13}" font-family="{MONO}" font-size="10" fill="{COLOR_GOOD}">{clean["wall_sec"]:.0f}s (100%)</text>'
        )

        raw_ok = raw["outcome_class"] == "PASS_COMPLETE"
        r_col = COLOR_OPT if raw_ok else COLOR_WARN
        r_tag = f'{raw["wall_sec"]:,.0f}s ({raw["field_accuracy"]*100:.0f}% {"PASS" if raw_ok else "DEG"})'
        out.append(f'  <rect x="{lx0}" y="{y + 21}" width="{rw:.1f}" height="17" rx="3" fill="{r_col}"/>')
        out.append(
            f'  <text x="{lx0 + rw + 5:.1f}" y="{y + 34}" font-family="{MONO}" font-size="10" font-weight="600" fill="{r_col}">{esc(r_tag)}</text>'
        )

    out.append(f'  <rect x="38" y="408" width="10" height="10" rx="2" fill="{COLOR_GOOD}"/>')
    out.append(f'  <text x="52" y="417" font-family="{FONT}" font-size="10.2" fill="{COLOR_MUTED}">n3 (Markdown)</text>')
    out.append(f'  <rect x="148" y="408" width="10" height="10" rx="2" fill="{COLOR_OPT}"/>')
    out.append(f'  <text x="162" y="417" font-family="{FONT}" font-size="10.2" fill="{COLOR_MUTED}">Raw PDF PASS</text>')
    out.append(f'  <rect x="262" y="408" width="10" height="10" rx="2" fill="{COLOR_WARN}"/>')
    out.append(f'  <text x="276" y="417" font-family="{FONT}" font-size="10.2" fill="{COLOR_MUTED}">Raw PDF DEGRADED</text>')

    # Panel B (Right): 32-Cell Outcome Heatmap (8 rows = 4 harnesses x 2 stages, 4 cols = waves)
    out.append(
        f'  <rect x="456" y="74" width="500" height="350" rx="8" fill="{COLOR_PANEL}" stroke="{COLOR_GRID}"/>'
    )
    out.append(
        f'  <text x="472" y="100" font-family="{FONT}" font-size="13.5" font-weight="700" fill="{COLOR_INK}">B. All 32 Evaluated Cells (Accuracy · Wall Time)</text>'
    )

    waves = [("n3", "n3 (Clean)"), ("n3-raw-pdf", "n3-raw-pdf"), ("n10", "n10 (-j 8)"), ("n25", "n25 (-j 8)")]
    gx0 = 594
    col_w = 86
    for j, (_, wlabel) in enumerate(waves):
        cx = gx0 + j * col_w + (col_w - 6) / 2
        out.append(
            f'  <text x="{cx:.1f}" y="123" text-anchor="middle" font-family="{FONT}" font-size="10.8" font-weight="700" fill="{COLOR_INK}">{esc(wlabel)}</text>'
        )

    ry0 = 132
    row_h = 33
    rows = []
    for hname in HARNESS_ORDER:
        short = {"claude-code": "Claude", "pi": "Pi", "mistral-vibe": "Vibe", "hermes": "Hermes"}[hname]
        rows.append((hname, "baseline", f"{short} · base"))
        rows.append((hname, "optimized", f"{short} · opt"))

    for r_idx, (hname, stage, rlabel) in enumerate(rows):
        ry = ry0 + r_idx * row_h
        weight = "700" if stage == "optimized" else "500"
        fill_lbl = COLOR_INK if stage == "optimized" else COLOR_MUTED
        out.append(
            f'  <text x="{gx0 - 8}" y="{ry + 20}" text-anchor="end" font-family="{FONT}" font-size="10.8" font-weight="{weight}" fill="{fill_lbl}">{esc(rlabel)}</text>'
        )
        for j, (wkey, _) in enumerate(waves):
            c = idx[(wkey, hname, stage)]
            cx = gx0 + j * col_w
            oc = c["outcome_class"]
            acc = c["field_accuracy"] * 100.0
            if oc == "PASS_COMPLETE":
                bg, fg, brd = COLOR_GOOD_BG, COLOR_GOOD, "#86efac"
                txt = f"{acc:.0f}% · {c['wall_sec']:.0f}s"
            elif oc == "CONTENT_ACCURACY_DEGRADED":
                bg, fg, brd = COLOR_WARN_BG, COLOR_WARN, "#fcd34d"
                txt = f"{acc:.0f}% · {c['wall_sec']:.0f}s"
            elif oc == "BUILD_OVERFLOW_OR_SCHEMA_FAIL":
                bg, fg, brd = COLOR_BAD_BG, COLOR_BAD, "#fca5a5"
                txt = "BLD FAIL"
            else:
                bg, fg, brd = COLOR_BAD_BG, COLOR_BAD, "#fca5a5"
                txt = f"0/{c['target_count']} 400"

            out.append(
                f'  <rect x="{cx}" y="{ry + 2}" width="{col_w - 6}" height="{row_h - 5}" rx="4" fill="{bg}" stroke="{brd}"/>'
            )
            out.append(
                f'  <text x="{cx + (col_w - 6) / 2:.1f}" y="{ry + 19}" text-anchor="middle" font-family="{MONO}" font-size="9.6" font-weight="700" fill="{fg}">{esc(txt)}</text>'
            )

    out.append(
        f'  <text x="472" y="413" font-family="{FONT}" font-size="10" fill="{COLOR_MUTED}">Green: PASS_COMPLETE (27/32) · Amber: Build PASS, acc &lt;95% (2/32) · Red: Build or HTTP 400 fail (3/32)</text>'
    )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def _trajectory_points_time_x(
    cell: dict,
    x0: float,
    y0: float,
    pw: float,
    ph: float,
    max_sec: float,
    max_turns: float,
) -> list[tuple[float, float]]:
    """Map (elapsed_time_sec -> X, cumulative_turn -> Y)."""
    elapsed = list(cell.get("turn_elapsed_sec") or [])
    if not elapsed:
        turns = max(1, int(cell.get("api_turns") or 1))
        wall = float(cell.get("wall_sec") or 0.0)
        elapsed = [wall * (k / turns) for k in range(1, turns + 1)]
    else:
        wall = float(cell.get("wall_sec") or elapsed[-1])
        if wall > elapsed[-1]:
            elapsed[-1] = wall

    pts = [(x0, y0)]
    prev_x = x0
    for k, sec in enumerate(elapsed, 1):
        px = x0 + min(1.0, sec / max_sec) * pw
        py = y0 - min(1.0, k / max_turns) * ph
        # Step horizontally while waiting on turn k, then step up on completion
        if px > prev_x + 0.4:
            pts.append((px, pts[-1][1]))
        pts.append((px, py))
        prev_x = px
    return pts


def _draw_endpoint_marker(
    out: list[str], x: float, y: float, outcome: str, stroke_col: str, is_baseline: bool
) -> None:
    if outcome in ("ZERO_OUTPUT_SPIRAL", "BUILD_OVERFLOW_OR_SCHEMA_FAIL"):
        d = 4.3
        out.append(
            f'  <line x1="{x - d:.1f}" y1="{y - d:.1f}" x2="{x + d:.1f}" y2="{y + d:.1f}" stroke="{COLOR_BAD}" stroke-width="2.3" stroke-linecap="round"/>'
        )
        out.append(
            f'  <line x1="{x - d:.1f}" y1="{y + d:.1f}" x2="{x + d:.1f}" y2="{y - d:.1f}" stroke="{COLOR_BAD}" stroke-width="2.3" stroke-linecap="round"/>'
        )
    elif is_baseline:
        out.append(
            f'  <circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{COLOR_BG}" stroke="{stroke_col}" stroke-width="2"/>'
        )
    else:
        out.append(
            f'  <circle cx="{x:.1f}" cy="{y:.1f}" r="4.1" fill="{stroke_col}" stroke="{COLOR_BG}" stroke-width="1.4"/>'
        )


def render_hero_wall_clock(idx: dict[tuple[str, str, str], dict]) -> str:
    w, h = 1080, 588
    out = svg_open(
        w,
        h,
        "Wall-Clock Execution Trajectories Across All 32 Benchmark Cells (X = Elapsed Time, Y = API Turns)",
    )

    # Title & subtitle
    out.append(
        f'  <text x="22" y="32" font-family="{FONT}" font-size="16.8" font-weight="700" fill="{COLOR_INK}">Wall-Clock Execution Across All 4 Benchmarks (Time →, Turns ↑)</text>'
    )
    out.append(
        f'  <text x="22" y="52" font-family="{FONT}" font-size="11.5" fill="{COLOR_MUTED}">Time runs left → right (aligned down every column). Curves finishing further LEFT completed faster; flat horizontal steps show slow [THINK] / prefill turns.</text>'
    )

    # Legend (top-right, x >= 686)
    out.append(
        '  <line x1="686" y1="27" x2="708" y2="27" stroke="#64748b" stroke-width="2.2" stroke-dasharray="4,3"/>'
    )
    out.append(
        f'  <circle cx="697" cy="27" r="3.2" fill="{COLOR_BG}" stroke="#64748b" stroke-width="1.8"/>'
    )
    out.append(
        f'  <text x="714" y="31" font-family="{FONT}" font-size="11" font-weight="600" fill="{COLOR_MUTED}">Baseline</text>'
    )

    out.append(f'  <line x1="780" y1="27" x2="802" y2="27" stroke="{COLOR_OPT}" stroke-width="2.6"/>')
    out.append(
        f'  <circle cx="791" cy="27" r="3.8" fill="{COLOR_OPT}" stroke="{COLOR_BG}" stroke-width="1.2"/>'
    )
    out.append(
        f'  <text x="808" y="31" font-family="{FONT}" font-size="11" font-weight="700" fill="{COLOR_INK}">Optimized (PASS)</text>'
    )

    out.append(f'  <line x1="920" y1="27" x2="940" y2="27" stroke="{COLOR_WARN}" stroke-width="2.6"/>')
    out.append(
        f'  <text x="946" y="31" font-family="{FONT}" font-size="11" font-weight="600" fill="{COLOR_WARN}">Degraded</text>'
    )

    cx_x, cy_x = 1018, 27
    out.append(
        f'  <line x1="{cx_x - 4}" y1="{cy_x - 4}" x2="{cx_x + 4}" y2="{cy_x + 4}" stroke="{COLOR_BAD}" stroke-width="2.2" stroke-linecap="round"/>'
    )
    out.append(
        f'  <line x1="{cx_x - 4}" y1="{cy_x + 4}" x2="{cx_x + 4}" y2="{cy_x - 4}" stroke="{COLOR_BAD}" stroke-width="2.2" stroke-linecap="round"/>'
    )
    out.append(
        f'  <text x="1028" y="31" font-family="{FONT}" font-size="11" font-weight="600" fill="{COLOR_BAD}">Fail</text>'
    )

    cols = [
        ("n3", "1. N = 3 (Clean Text)", "0–15m zoom · C=1..2 base, C=4 opt*", 15.0, [0, 5, 10, 15]),
        ("n10", "2. N = 10 (-j 8 Batch)", "0–55m shared · uniform -j 8", 55.0, [0, 20, 40, 55]),
        ("n25", "3. N = 25 (-j 8 Long Horizon)", "0–55m shared · uniform -j 8", 55.0, [0, 20, 40, 55]),
        ("n3-raw-pdf", "4. N = 3 (Raw PDF / XLSX)", "0–55m shared · no transcriptions", 55.0, [0, 20, 40, 55]),
    ]

    x_left = 186
    col_w = 206
    col_gap = 12
    y_top = 100
    row_h = 105
    row_gap = 10
    badge_band = 20
    max_turns = 150.0  # shared 0–150 turn vertical scale across all 16 charts

    # Column headers
    for j, (_, ctitle, csub, _, _) in enumerate(cols):
        px = x_left + j * (col_w + col_gap)
        out.append(
            f'  <text x="{px + col_w / 2:.1f}" y="77" text-anchor="middle" font-family="{FONT}" font-size="12.5" font-weight="700" fill="{COLOR_INK}">{esc(ctitle)}</text>'
        )
        out.append(
            f'  <text x="{px + col_w / 2:.1f}" y="92" text-anchor="middle" font-family="{MONO}" font-size="9.6" fill="{COLOR_MUTED}">{esc(csub)}</text>'
        )

    harness_notes = {
        "claude-code": "2/4 base 400 → 4/4 opt PASS",
        "pi": "Fastest n10 (low) & raw-PDF",
        "mistral-vibe": "n25 −21% wall · −42% [THINK]",
        "hermes": "n25 −43% wall · −63% prompt",
    }

    for i, hname in enumerate(HARNESS_ORDER):
        py_top = y_top + i * (row_h + row_gap)
        py_bot = py_top + row_h
        plot_top = py_top + badge_band
        plot_bot = py_bot - 3
        plot_h = plot_bot - plot_top

        # Left harness header block
        out.append(
            f'  <text x="22" y="{py_top + 48}" font-family="{FONT}" font-size="12" font-weight="700" fill="{COLOR_INK}">{esc(HARNESS_LABELS[hname])}</text>'
        )
        out.append(
            f'  <text x="22" y="{py_top + 64}" font-family="{FONT}" font-size="9.6" fill="{COLOR_MUTED}">{esc(harness_notes[hname])}</text>'
        )

        # Shared Y-axis turn ticks on left edge of column 1
        for t_tick in (0, 50, 100, 150):
            gy = plot_bot - (t_tick / max_turns) * plot_h
            lbl_t = f"{t_tick}t" if t_tick > 0 else "0t"
            out.append(
                f'  <text x="{x_left - 7}" y="{gy + 3.5:.1f}" text-anchor="end" font-family="{MONO}" font-size="9.3" fill="{COLOR_MUTED}">{lbl_t}</text>'
            )

        for j, (wkey, _, _, max_min, xticks) in enumerate(cols):
            px = x_left + j * (col_w + col_gap)
            max_sec = max_min * 60.0
            base = idx[(wkey, hname, "baseline")]
            opt = idx[(wkey, hname, "optimized")]

            out.append(
                f'  <rect x="{px}" y="{py_top}" width="{col_w}" height="{row_h}" rx="6" fill="{COLOR_PANEL}" stroke="{COLOR_GRID}"/>'
            )

            # Horizontal turn gridlines (50t, 100t, 150t) aligned across every chart in the row
            for t_tick in (50, 100, 150):
                gy = plot_bot - (t_tick / max_turns) * plot_h
                out.append(
                    f'  <line x1="{px + 1}" y1="{gy:.1f}" x2="{px + col_w - 1}" y2="{gy:.1f}" stroke="{COLOR_GRID}" stroke-dasharray="3,3"/>'
                )

            # Vertical time gridlines aligned straight down every harness row in the column
            inner_x0 = px + 5
            inner_w = col_w - 13
            for m_tick in xticks[1:-1]:
                gx = inner_x0 + (m_tick / max_min) * inner_w
                out.append(
                    f'  <line x1="{gx:.1f}" y1="{plot_top}" x2="{gx:.1f}" y2="{plot_bot}" stroke="{COLOR_GRID}" stroke-dasharray="2,3"/>'
                )

            b_pts = _trajectory_points_time_x(base, inner_x0, plot_bot, inner_w, plot_h, max_sec, max_turns)
            o_pts = _trajectory_points_time_x(opt, inner_x0, plot_bot, inner_w, plot_h, max_sec, max_turns)

            b_fail = base["outcome_class"] in ("ZERO_OUTPUT_SPIRAL", "BUILD_OVERFLOW_OR_SCHEMA_FAIL")
            b_col = COLOR_BAD if b_fail else "#64748b"
            o_col = COLOR_OPT if opt["outcome_class"] == "PASS_COMPLETE" else COLOR_WARN

            # Faint vertical finish drop-lines down to the X time axis so completion time is obvious
            out.append(
                f'  <line x1="{b_pts[-1][0]:.1f}" y1="{b_pts[-1][1]:.1f}" x2="{b_pts[-1][0]:.1f}" y2="{plot_bot:.1f}" stroke="{b_col}" stroke-width="1" stroke-dasharray="2,2" opacity="0.45"/>'
            )
            out.append(
                f'  <line x1="{o_pts[-1][0]:.1f}" y1="{o_pts[-1][1]:.1f}" x2="{o_pts[-1][0]:.1f}" y2="{plot_bot:.1f}" stroke="{o_col}" stroke-width="1.2" stroke-dasharray="2,2" opacity="0.55"/>'
            )

            b_path = " ".join(f"{'M' if k == 0 else 'L'} {x:.1f} {y:.1f}" for k, (x, y) in enumerate(b_pts))
            o_path = " ".join(f"{'M' if k == 0 else 'L'} {x:.1f} {y:.1f}" for k, (x, y) in enumerate(o_pts))

            out.append(
                f'  <path d="{b_path}" fill="none" stroke="{b_col}" stroke-width="1.9" stroke-dasharray="4,3" opacity="0.9"/>'
            )
            out.append(
                f'  <path d="{o_path}" fill="none" stroke="{o_col}" stroke-width="2.5"/>'
            )

            _draw_endpoint_marker(out, b_pts[-1][0], b_pts[-1][1], base["outcome_class"], b_col, True)
            _draw_endpoint_marker(out, o_pts[-1][0], o_pts[-1][1], opt["outcome_class"], o_col, False)

            # Top-left compact delta summary inside dedicated top badge band
            bm = base["wall_sec"] / 60.0
            om = opt["wall_sec"] / 60.0
            if base["outcome_class"] == "ZERO_OUTPUT_SPIRAL":
                badge_txt = f"HTTP 400 ({bm:.0f}m) → {om:.1f}m PASS"
                badge_col = COLOR_GOOD
            elif base["outcome_class"] == "BUILD_OVERFLOW_OR_SCHEMA_FAIL":
                tag_o = "PASS" if opt["outcome_class"] == "PASS_COMPLETE" else f'{opt["field_accuracy"]*100:.0f}% DEG'
                badge_txt = f"BLD FAIL ({bm:.0f}m) → {om:.1f}m {tag_o}"
                badge_col = COLOR_GOOD if opt["outcome_class"] == "PASS_COMPLETE" else COLOR_WARN
            else:
                pct = ((opt["wall_sec"] - base["wall_sec"]) / base["wall_sec"]) * 100.0
                if opt["outcome_class"] != "PASS_COMPLETE":
                    badge_txt = f"{bm:.1f}m → {om:.1f}m ({opt['field_accuracy']*100:.0f}% DEG)"
                    badge_col = COLOR_WARN
                else:
                    badge_txt = f"{bm:.1f}m → {om:.1f}m ({pct:+.0f}%)"
                    badge_col = COLOR_GOOD if pct <= -5.0 else (COLOR_MUTED if pct <= 10.0 else "#b45309")

            out.append(
                f'  <rect x="{px + 4}" y="{py_top + 3}" width="{min(col_w - 8, len(badge_txt) * 5.7 + 10):.1f}" height="15" rx="3" fill="{COLOR_BG}" opacity="0.92"/>'
            )
            out.append(
                f'  <text x="{px + 8}" y="{py_top + 13.5}" font-family="{MONO}" font-size="9.3" font-weight="700" fill="{badge_col}">{esc(badge_txt)}</text>'
            )

            # Bottom X-axis time ticks on bottom row
            if i == len(HARNESS_ORDER) - 1:
                for m_tick in xticks:
                    gx = inner_x0 + (m_tick / max_min) * inner_w
                    anchor = "start" if m_tick == 0 else ("end" if m_tick == xticks[-1] else "middle")
                    lbl = f"{m_tick}m" if m_tick > 0 else "0m"
                    out.append(
                        f'  <text x="{gx:.1f}" y="{py_bot + 14}" text-anchor="{anchor}" font-family="{MONO}" font-size="9.5" fill="{COLOR_MUTED}">{lbl}</text>'
                    )

    out.append(
        f'  <text x="{x_left + (4 * col_w + 3 * col_gap) / 2:.1f}" y="576" text-anchor="middle" font-family="{FONT}" font-size="10.8" font-weight="600" fill="{COLOR_MUTED}">Elapsed Wall-Clock Time in Minutes (aligned vertically down each column; finishing further left = faster)</text>'
    )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main() -> None:
    idx = load_index()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    charts = {
        "hero-wall-clock.svg": render_hero_wall_clock(idx),
        "n25-pre-post.svg": render_n25_pre_post(idx),
        "horizon-scaling.svg": render_horizon_scaling(idx),
        "modality-cliff-and-outcomes.svg": render_modality_and_matrix(idx),
    }
    for name, content in charts.items():
        path = OUT_DIR / name
        path.write_text(content, encoding="utf-8")
        print(f"wrote {path} ({len(content)} B)")


if __name__ == "__main__":
    main()
