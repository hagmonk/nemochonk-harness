# `nemochonk-harness`

Wire proxy, harness configurations, and multi-horizon benchmarks for running `nemochonk-nano` (`mistralai/NemoChonk-Nano-95B-A7B-Preview`, 95.2B total / 6.7B active parameters, 262K context) across coding and chat clients.

<p align="center">
  <img src="evals/results/nemochonk-nano/charts/hero-wall-clock.svg" alt="Wall-Clock Execution Trajectories Across All 32 Benchmark Cells (X = Elapsed Time, Y = API Turns)" width="100%">
</p>

> [!IMPORTANT]
> **Test Setup**
> - **Serving branch:** Benchmarks ran on [`hagmonk/basalt`](https://github.com/hagmonk/basalt/pull/1) (`m5n-sm121-tp2`), a 2-node 200G RoCEv2 `TP=2` branch built on Bradley Dice's [`bdice/basalt`](https://github.com/bdice/basalt) ([`bdice/basalt#1`](https://github.com/bdice/basalt/pull/1)), serving `jesdga/Mistral-5-Nano-Basalt` (`MXFP4`) with `--max-context 262144 --max-running 16 --spec 8`. Single-node or unpatched servers without turn-boundary prefix caching, `reasoning_budget_tokens`, 16 KV slots, or resident SM121 decode weight copies will run slower and hit KV slot evictions at `-j 8`; see [`docs/SERVING.md`](docs/SERVING.md).
> - **Shared hardware (`32%–37%` of usable memory):** Runs used two 128 GB NVIDIA DGX Sparks (`~120 GiB` OS-usable unified memory per node) shared with other services. `nemochonk-nano` used `~30.1 GiB` per node for weights and runtime plus `~8–14.1 GiB` per node for `FP8` KV cache at `-j 8` (`~38–44 GiB` per node, or `32%–37%` of usable memory). Co-resident speech and embedding models held another `~42+ GiB` on Node 2 (pausing batch ASR compute while `nemochonk-nano` was active), leaving an `11.3 GiB` free-memory floor. Dedicated machines have room for a larger KV pool; a single 128 GB Spark with `40+ GiB` of other workloads cannot fit Basalt's `~74 GiB` single-node full-speed layout without `TP=2`.

Most coding harnesses assume cloud defaults: 1M context windows, optional thinking, schemas without `min_p`, mid-session tool injection, and cheap background sub-calls. Against `nemochonk-nano`, those defaults flush the KV cache, burn thousands of `[THINK]` tokens on housekeeping turns, or fail with HTTP 400.

This repository contains:
1. **`nemochonk-proxy` (`src/nemochonk_harness/`)** — local OpenAI (`/v1/chat/completions`) and Anthropic (`/v1/messages`) proxy with `--mode passthrough-telemetry` (logs wire metrics without modifying requests) and `--mode optimized` (applies [`models/nemochonk-nano/contract.json`](models/nemochonk-nano/contract.json)).
2. **Harness configs and extensions ([`harnesses/`](harnesses/))** for **Mistral Vibe**, **OpenCode**, **Pi Coding Agent**, **Open WebUI**, **Hermes Agent**, and **Claude Code / Codex CLI / Aider**. Pointing an agent at [`AGENTS.md`](AGENTS.md) walks through probing, dry-run diffs, backup, and smoke checks.
3. **Staged benchmarks (`nemochonk-eval`)** running **`N = 3`, `10`, and `25` boards** (plus raw-PDF inputs) with SQLite pause/resume state.

---

## Why `--mode optimized` Exists

### Two Model Constraints

1. **Tekken v15 (`InstructTokenizerV15`) places tools and reasoning effort at Token 0, before Turn 1:**
   ```text
   <s>[SYSTEM_PROMPT]...[/SYSTEM_PROMPT][AVAILABLE_TOOLS]...[/AVAILABLE_TOOLS][MODEL_SETTINGS]{"reasoning_effort":"low"}[/MODEL_SETTINGS][INST]Turn 1...[/INST]...
   ```
   Changing the system header, `tools[]`, or `reasoning_effort` mid-session alters token 0 and **flushes the entire conversation KV cache**, forcing a full re-prefill of the transcript.
2. **`[THINK] ... [/THINK]` runs on every turn and shares `max_tokens` with visible output:**
   Thinking cannot be disabled. If `reasoning_effort` is omitted, Basalt defaults to `"high"` (`3×–5×` more thinking tokens on routine file reads). If `max_tokens` is small (`256–1024`), `[THINK]` consumes the whole budget and returns `content: ""`. If `max_tokens` is oversized (`128,000`), `prompt_tokens + max_tokens` exceeds `262,144` and fails with HTTP 400.

### Wire Request Diff: Stock Client vs `--mode optimized`

```jsonc
// Stock client request (e.g. Claude Code / Vibe / OpenAI SDK):
{
  "model": "claude-sonnet-4-6",          // or custom model with thinking="off" / omitted
  "max_tokens": 128000,                  // assumes 1M window -> HTTP 400 once prompt > 134,144 (or 512 on haiku -> empty "")
  "temperature": 1.0,                    // missing min_p: 0.005 (Vibe, Claude Code & Codex configs have no min_p field)
                                         // missing reasoning_effort -> falls back to engine default "high"
                                         // missing reasoning_budget_tokens -> 6K-11K [THINK] tokens on compaction/summaries
  "messages": [ /* base64 application/pdf blocks or EXIF-rotated 4K photos */ ]
}

// Forwarded by nemochonk-proxy --mode optimized:
{
  "model": "nemochonk-nano",
  "max_tokens": 32768,                   // clamped <= 32,768 (262K-safe) and floored >= role min_max_tokens (4K..32K)
  "temperature": 1.0,
  "top_p": 1.0,
  "min_p": 0.005,                        // enforced; unsupported top_k / chat_template_kwargs stripped
  "reasoning_effort": "low",             // sonnet -> nemochonk-paced ("low" default; steps up to "max" on tool errors)
                                         // haiku  -> nemochonk-compact ("low" + reasoning_budget_tokens: 1024)
                                         // opus   -> nemochonk-deep    ("max" + reasoning_budget_tokens: 8192)
  "messages": [ /* PDF extracted via pypdf; images EXIF-uprighted + tagged [Image 0: WxH px]; 2-strike Harmony guard */ ]
}
```

### Layer 1: Proxy Normalizations (`nemochonk-proxy --mode optimized`)

`--mode passthrough-telemetry` leaves request bodies untouched. `--mode optimized` runs seven normalizers in [`contracts.py`](src/nemochonk_harness/contracts.py) and [`anthropic_bridge.py`](src/nemochonk_harness/anthropic_bridge.py):

| Client Behavior | Without `--mode optimized` | With `--mode optimized` | Observed Effect |
|---|---|---|---|
| **Missing `min_p` or extra sampling fields** (`Vibe 3.2.x`, `Claude Code`, and `Codex` lack `min_p`; Qwen/OpenAI configs send `top_k` or `chat_template_kwargs`) | `temperature=1.0, top_p=1.0` without `min_p=0.005` increases tail-token drift; strict endpoints reject `chat_template_kwargs`. | Sets `temperature: 1.0, top_p: 1.0, min_p: 0.005` and strips `top_k` and `chat_template_kwargs`. | `9/9` valid JSON runs with `0` field variance (`evals/battery/test2_extraction.py`). |
| **Omitted or foreign `reasoning_effort`** (`Claude Code` omits it; `Vibe` defaults `thinking = "off"`; OpenAI clients send `"minimal"` / `"medium"`) | Omitted effort runs at engine-default `"high"` on every turn (`2.4×–3.4×` extra `[THINK]` tokens); `"off"`/`"none"` errors on strict parsers. | Maps `none`/`off`/`minimal`/`medium` → `"low"` and `xhigh` → `"max"`; exposes role targets (`nemochonk-fast`, `nemochonk-paced`, `nemochonk-deep`, `nemochonk-architect`, `nemochonk-compact`). | `-41.6%` to `-72.6%` `[THINK]` tokens on `Vibe`, `Claude Code`, and `Hermes` (`n10`/`n25`). |
| **`max_tokens: 128000`** (`Claude Code` assumes a 1M context window) | Once `prompt_tokens > 134,144`, `134,145 + 128,000 > 262,144`: backend returns **HTTP 400**, aborting the run. | Clamps `max_tokens <= 32768`. | `Claude Code` goes from `0/3` (`n3-raw-pdf`) and `0/10` (`n10`) to `4/4` passing waves. |
| **Small `max_tokens` (`128–1024`) on title/`haiku` calls** | `[THINK]` uses the full budget before `[/THINK]`, returning `content: ""` with `finish_reason: "length"`. | Applies role `min_max_tokens` floors (`>= 2048` base, `4096` compact, `12288` vision, `16384` paced, `32768` deep). | Prevents empty completions on title, classification, and `haiku` sub-calls. |
| **Uncapped `[THINK]` on compaction & subagents** | 45K-token compaction spends `6,100–11,200` tokens (`2–5+ min`) inside `[THINK]`; `"max"` sub-calls can run `300s+`. | Sets `reasoning_budget_tokens` (`1024` on `nemochonk-compact` / `haiku`, `4096` on `nemochonk-architect` & error step-ups, `8192` on `nemochonk-deep` / `opus`). | Compaction thinking stays `<= 1K` tokens (`~8–15s`); `opus`/`architect` calls finish in `~15–30s`. |
| **Repeated tool errors & OpenAI Harmony (`to=functions.*`) loops** | At static `"low"`, the model can repeat bad tool args or loop 14–20+ turns emitting `to=functions.*` / `### Target channels` inside `[THINK]`. | `nemochonk-paced` steps up to `"max"` (`4096` cap) for `<= 2` tool errors per user turn, and trips a 2-strike Harmony breaker (Strike 1: recovery note; Strike 2: `tool_choice: "none"`). | `0` Harmony loops across all `16/16` optimized cells (vs `1` on `hermes:baseline` `n3-raw-pdf`). |
| **Anthropic `/v1/messages` streaming, PDFs & 4K photos** | Buffered `/v1/messages` bridges hit client idle timeouts; `application/pdf` blocks 400; Pixtral downscales `>1540 px` photos. | Streams `/v1/messages` SSE token-by-token, extracts `application/pdf` text via `pypdf`, EXIF-uprights images, upgrades image turns to `"high"`, and adds `[Image N: WxH px]` headers. | Supports `Claude Code` `/v1/messages` and pixel-coordinate `inspect_image` crops. |

### Layer 2: Client-Side Harness Adjustments (`harnesses/*`)

Four bottlenecks originate inside the client process before requests reach the proxy:
1. **Keeping token 0 stable:** Sets `CLAUDE_CODE_ATTRIBUTION_HEADER=0` ([`claude-settings.json`](harnesses/claude-code/claude-settings.json)), preloads common tools on Turn 1 instead of mutating `tools[]` mid-run, and pins warm (`>=16K`-token) `Pi` sessions to `"low"` (`paced-orchestrator.ts`).
2. **Out-of-band `consult_architect` calls:** Flipping a 100K-token worker from `"low"` → `"max"` → `"low"` flushes all 100K KV tokens twice. In `Pi`, `OpenCode`, and `Open WebUI`, `consult_architect` sends a separate stateless request to `nemochonk-architect` (`"max"`, `4096` cap) and returns the answer as a tool result, leaving the worker's KV cache warm.
3. **Stopping background GPU contention & 300-line file paging (`Hermes` & `Vibe`):** Stock `Hermes` runs background speculative compaction (`compression.prepare_ahead: true`) that contends for local GPU slots, and pages `read_file` at `300` lines. [`config.overlay.yaml`](harnesses/hermes/config.overlay.yaml) disables `prepare_ahead`, routes compaction to `nemochonk-compact`, raises auxiliary timeouts to `300s`, and raises `max_lines` to `2000`. [`config.optimized.toml`](harnesses/mistral-vibe/config.optimized.toml) routes Vibe's `[utility_models]` (`title`, `smart_approve`, `prompt_suggestion`) to `nemochonk-compact`.
4. **Retaining `reasoning_content` across virtual models (`Pi`):** Mainline `Pi` drops prior thinking blocks when the virtual model ID switches (`nemochonk-deep` ↔ `nemochonk-fast`); [`paced-orchestrator.ts`](harnesses/pi/extensions/paced-orchestrator.ts) preserves `reasoning_content` across switches.

---

## Benchmark Results (`nano-v1`: 32 Cells, 328 Graded Board Chapters)

Each harness (**Claude Code `--bare`**, **Pi Coding Agent**, **Mistral Vibe**, **Hermes Agent**) ran twice per wave — stock `baseline` (`--mode passthrough-telemetry`) vs `optimized` — across `n3`, `n3-raw-pdf`, `n10`, and `n25`. Full tables and per-cell JSON live in [`evals/results/nemochonk-nano/`](evals/results/nemochonk-nano/README.md).

<p align="center">
  <img src="evals/results/nemochonk-nano/charts/sample-atlas-page.png" alt="Sample compiled PDF page (p. 85, Adafruit ESP32-C6 Feather) produced during an N=25 benchmark run" width="88%">
  <br>
  <em>Page 85 (Adafruit ESP32-C6 Feather) from the 110-page reference PDF compiled during an <code>N = 25</code> run. Each benchmark cell gives the model a purchase export and local datasheet/photo mirror and asks it to produce a compiled pinout and capability PDF adding <strong>3, 10, or 25 new boards</strong> based on manufacturer specs (<code>eda-atlas check</code> + <code>eda-atlas build</code>, zero schema, SHA-256, or column-overflow errors).</em>
</p>

### 1. `N = 25` Boards (Uniform `-j 8`)

<p align="center">
  <img src="evals/results/nemochonk-nano/charts/n25-pre-post.svg" alt="N=25 Long-Horizon Performance: Baseline vs Optimized" width="100%">
</p>

All `8 / 8` cells hit `100.0%` field accuracy (`200 / 200` new board chapters, `110`-page compiled ReportLab PDF):
- **Claude Code (`claude -p --bare`):** `1,635.3s` → **`878.3s` (`35.1s/board`, `-46.3%` wall time, `-70.5%` `[THINK]` tokens, `70 → 47` turns)**. `--bare` exposes only 3 built-in tools (`Bash`, `Edit`, `Read`; `1,651` Turn-1 tokens); without a `Write` tool, the model wrote Python scripts in `Bash` to emit board JSONs in bulk (`10.4K` visible output tokens across 25 boards).
- **Hermes Agent:** `2,806.9s` → **`1,613.2s` (`-42.5%` wall time, `141 → 58` turns)** and **`15.98M → 5.85M` prompt tokens (`-63.4%`)**, driven by compaction `[THINK]` caps, `prepare_ahead: false`, and fewer single-file `write_file` calls (`44 → 2`).
- **Mistral Vibe:** `1,616.0s` → **`1,276.3s` (`-21.0%` wall time, `-41.6%` `[THINK]` tokens, `-17.5%` prompt tokens)**.
- **Pi Coding Agent:** **`8.14M → 3.77M` prompt tokens (`-53.7%`)** and **`55 → 38` turns (`-30.9%`)** at similar wall time (`1,164.2s → 1,260.4s`, where `4` `low <-> max` head flushes added ~96s of re-prefill while cutting cumulative prompt tokens in half).

### 2. Horizon Scaling (`N = 3 → 10 → 25`) & Positional Accuracy

<p align="center">
  <img src="evals/results/nemochonk-nano/charts/horizon-scaling.svg" alt="Horizon Scaling N=3 to N=25: Seconds per Board and Positional Accuracy" width="100%">
</p>

- **Amortized time per board:** Wall time per board fell from `70.5s–236.4s` at `N = 3` to **`35.1s–64.5s` at `N = 25`** (`-j 8`) as agents reused workspace inspection and batched multi-board scripts (`91.8%–98.6%` KV cache hits).
- **No late-horizon accuracy drop on transcribed dossiers:** Early (`1..3`), Middle (`4..10`), and Late (`11..25`) board buckets all scored **`100.0%`** across every passing cell (`200 / 200` chapters at `N = 25`).
- **`N = 10` KV-flush tradeoff on Pi and Vibe:** On shorter clean-text runs (`N <= 10`), fixed `low` (`0` head flushes) beat dynamic `low <-> max` switching (`pi:baseline` **`610.8s`** vs `pi:optimized` `2,031.4s` with `8` flushes; `mistral-vibe:baseline` **`1,653.5s`** vs `2,235.9s` with `20` flushes). Compaction and pacing paid back at `N = 25` and on multimodal inputs.

### 3. Raw PDFs vs Pre-Transcribed Markdown (`n3` vs `n3-raw-pdf`)

<p align="center">
  <img src="evals/results/nemochonk-nano/charts/modality-cliff-and-outcomes.svg" alt="Raw-PDF Modality Cliff and Full 32-Cell Outcome Matrix" width="100%">
</p>

- **Modality gap:** Removing Markdown transcriptions on the same 3 boards (requiring agents to parse schematic PDFs, unzip `.xlsx` archives for embedded pinout JPEGs, and read PCB photos) increased runtime **`2.5×–8.7×`** and cut `PASS_COMPLETE` from **`8/8` to `4/8`**.
- **Tool differences on images/PDFs:** `pi:optimized` finished fastest on `n3-raw-pdf` (`1,505.3s`, `25` turns, `-61.2%` prompt tokens, `97.4%` PASS) because `pi.read` returns `.jpg`/`.png` files as `image_url` blocks. `claude-code:optimized` (`1,848.2s`, `59` turns, `97.4%` PASS) recovered from `claude-code:baseline`'s `0/3` HTTP 400 failure via `max_tokens` clamping and `/v1/messages` `pypdf` extraction.
- **Takeaway:** Pre-transcribe PDFs and spreadsheets to Markdown before running `N >= 10` document batches.

### Recommended Setup by Harness

| Harness | Recommended Setup | Reason |
|---|---|---|
| **Claude Code** (`2.1.x`) | `nemochonk-proxy --mode optimized` + `CLAUDE_CODE_ATTRIBUTION_HEADER=0` (`--bare` for batch jobs) | Prevents `max_tokens: 128000` HTTP 400 failures (`0/3 -> 3/3` on `n3-raw-pdf`, `0/10 -> 10/10` on `n10`); cuts `n25` wall time `-46.3%` (`878.3s`) and `[THINK]` `-70.5%`. |
| **Hermes Agent** (`1.0.x`) | `nemochonk-proxy --mode optimized` + `harnesses/hermes/reconcile.py` | Cuts `n10` wall time `-37.2%`, cuts `n25` wall time `-42.5%` and prompt tokens `-63.4%` (`-10.13M`), and stops Harmony tool loops. |
| **Pi Coding Agent** (`1.12.x`) | `nemochonk-fast` (`low`) for `N <= 10` clean text; `nemochonk/paced` + extensions for `N >= 20` or multimodal/PDF tasks | Fixed `low` avoids Tekken v15 KV flushes (`610.8s` on `n10`); `paced` + extensions lead `n3-raw-pdf` (`1,505s`) and cut `n25` prompt tokens `-53.7%` (`55 -> 38` turns). |
| **Mistral Vibe** (`3.2.x`) | `nemochonk-proxy --mode optimized`; pin `thinking = "low"` for `N <= 10`, `nemochonk-paced` for `N >= 20` | Adds `min_p: 0.005` and `[utility_models]` `1K` thinking cap; cuts `n3` prompt tokens `-53.5%` and `n25` wall time `-21.0%`. |
| **Open WebUI / OpenCode / Codex / Aider** | `nemochonk-proxy --mode optimized` + adapter under [`harnesses/`](harnesses/) | Enforces `min_p: 0.005`, `min_max_tokens >= 2048`, `reasoning_budget_tokens` caps, and `inspect_image` / `consult_architect` tools. |

---

## Serving Engine Pointers

See [`docs/SERVING.md`](docs/SERVING.md) for engine flags and slot sizing (`--max-running >= 2 × worker_concurrency`):
- **Basalt on NVIDIA GB10 / SM121 (DGX Spark):** [`bdice/basalt`](https://github.com/bdice/basalt), SM121 unified-memory/kernel PR [`bdice/basalt#1`](https://github.com/bdice/basalt/pull/1), and 2-node 200G RoCEv2 `TP=2` + `--spec 8` PR [`hagmonk/basalt#1`](https://github.com/hagmonk/basalt/pull/1).
- **vLLM (`MTP=3`)** and **MiaAI `NemoChonk-Engine`** checklists.

---

## Quickstart

### Option A: Point an Agent at This Repository
```text
Read https://github.com/hagmonk/nemochonk-harness, follow AGENTS.md and .agents/skills/optimize-nemochonk/SKILL.md for my endpoint at http://localhost:8000/v1, show dry-run diffs first, and run the smoke check.
```

### Option B: Run the Proxy and Smoke Check Manually
```bash
uv sync --dev

# 1. Check the upstream backend directly (60s)
uv run nemochonk-eval smoke --base-url http://localhost:8000/v1 --model nemochonk-nano

# 2. Start the local proxy (OpenAI /v1/chat/completions + Anthropic /v1/messages)
uv run nemochonk-proxy \
  --upstream http://localhost:8000/v1 \
  --upstream-model nemochonk-nano \
  --mode optimized \
  --port 18080 \
  --log-jsonl state/proxy-telemetry.jsonl
```

### Option C: Install Harness Configs Directly
- **Pi (`>=1.11`):** `pi install git:github.com/hagmonk/nemochonk-harness` (or `python3 harnesses/pi/reconcile.py --base-url http://127.0.0.1:18080/v1 --verify`)
- **Mistral Vibe (`>=3.2`):** [`harnesses/mistral-vibe/README.md`](harnesses/mistral-vibe/README.md)
- **OpenCode:** [`harnesses/opencode/README.md`](harnesses/opencode/README.md)
- **Open WebUI (`>=0.14`):** [`harnesses/open-webui/README.md`](harnesses/open-webui/README.md)
- **Hermes Agent:** [`harnesses/hermes/README.md`](harnesses/hermes/README.md)
- **Claude Code / Codex / Aider:** [`harnesses/claude-code/README.md`](harnesses/claude-code/README.md)

---

## Running `board-atlas-bench` Campaigns

`nemochonk-eval` stores queue state in SQLite so multi-hour runs can be paused and resumed across waves:

```bash
# 1. Create a campaign queue (no inference calls yet)
uv run nemochonk-eval plan \
  --campaign baseline-v1 \
  --upstream http://localhost:8000/v1 \
  --upstream-model nemochonk-nano \
  --harnesses mistral-vibe,opencode,pi,hermes,claude-code \
  --scales n3,n3-raw-pdf,n10,n25 \
  --stages baseline,optimized

# 2. Run an 8-cell wave in parallel (timeouts scale with -j)
uv run nemochonk-eval run --campaign baseline-v1 --wave n3 -j 8

# 3. Pause after active cells finish
uv run nemochonk-eval pause --campaign baseline-v1

# 4. Resume later and rebuild the scorecard + SVG charts
uv run nemochonk-eval resume --campaign baseline-v1 --wave n10 -j 8
uv run nemochonk-eval report --campaign baseline-v1 --output evals/results/nemochonk-nano/scorecard.md
uv run python evals/results/nemochonk-nano/generate_charts.py
```

---

## Repository Layout

```text
nemochonk-harness/
├── AGENTS.md / CLAUDE.md              # Agent onboarding & repo map
├── .agents/skills/optimize-nemochonk/ # Step-by-step setup skill
├── docs/
│   ├── MODEL-CONTRACTS.md             # Tekken v15 KV, [THINK], Harmony & vision behavior
│   └── SERVING.md                     # Basalt (bdice/basalt#1, hagmonk/basalt#1), vLLM & MiaAI notes
├── models/nemochonk-nano/contract.json# Model contract & virtual target definitions
├── src/nemochonk_harness/             # nemochonk-proxy & nemochonk-eval
├── harnesses/                         # mistral-vibe, opencode, pi, open-webui, hermes, claude-code
├── evals/                             # battery, harness-ab, board-atlas-bench, results (+ SVG charts)
└── tests/                             # Proxy, runner, adapter, and leak checks
```
