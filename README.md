# `nemochonk-harness`

**Maximizing `nemochonk-nano` (`mistralai/NemoChonk-Nano-95B-A7B-Preview`) performance across coding and chat harnesses — with reproducible baselines, wire-level normalization, and multi-horizon breaking-point evaluations.**

<p align="center">
  <img src="evals/results/nemochonk-nano/charts/hero-wall-clock.svg" alt="Wall-Clock Execution Trajectories Across All 32 Benchmark Cells (X = Elapsed Time, Y = API Turns)" width="100%">
</p>

> [!IMPORTANT]
> **Serving Engine Lineage & Shared-Hardware Disclosure (Read Before Replicating)**
> - **Custom Basalt `TP=2` serving branch:** All benchmarks in this repository ran against [`hagmonk/basalt`](https://github.com/hagmonk/basalt/pull/1) (`m5n-sm121-tp2`: 2-node 200G RoCEv2 tensor parallelism, `16` lazy VMM KV slots via `--max-running 16`, `--spec 8` MTP/PLD+ hybrid, and `reasoning_budget_tokens` enforcement), which builds directly on Bradley Dice's [`bdice/basalt`](https://github.com/bdice/basalt) (`m5n-main-sm121` + SM121 unified-memory/kernel optimizations in [`bdice/basalt#1`](https://github.com/bdice/basalt/pull/1)), serving `jesdga/Mistral-5-Nano-Basalt` (`MXFP4`). Stock single-node or unpatched engines lacking turn-boundary prefix caching, `reasoning_budget_tokens`, `16` elastic slots, or resident SM121 decode weight copies will see materially lower tok/s and cyclic KV slot evictions at `-j 8` (see [`docs/SERVING.md`](docs/SERVING.md)).
> - **Non-exclusive 2× DGX Spark (`2 × 128 GB`) mixed-workload environment (`~32%–37%` UMA share):** Evaluations ran on two NVIDIA DGX Sparks (`GB10` SM121, `128 GB` nominal / `~119.7 GiB` OS-usable unified LPDDR5x per node = `~239 GiB` usable cluster total) **shared with co-resident production services** rather than dedicated benchmark machines. `nemochonk-nano` (`TP=2`) held **`~30.1 GiB` of weights/runtime per Spark (`~25%` of usable UMA)** plus **`~8–14.1 GiB` of elastic `FP8` VMM KV & scratch per Spark under peak `-j 8` / `1.21M`-token load** — utilizing **`~38–44 GiB` per node (`~32%–37%` of usable memory, or `~30%–35%` of `128 GB` nominal)**. Co-resident workloads (including a `~42.3 GiB` 30B speech/diarization engine + streaming ASR on Node 2, where batch ASR yielded GPU compute cycles during active `nemochonk-nano` requests while keeping its `~42+ GiB` memory resident, and text/multimodal embedding services on Node 1) occupied `~35%–45%` of node memory, leaving an `11.3 GiB` free `MemAvailable` floor at peak load. Exclusive `2 × 128 GB` hardware can allocate a `2×–3×` larger KV pool; conversely, a single `128 GB` node with `40+ GiB` of co-resident workloads cannot fit Basalt's `~74 GiB` single-node full-decode-copy footprint (`~36–43 tok/s` fallback without `TP=2`).

`NemoChonk-Nano-95B-A7B-Preview` (Mistral 5 Nano: `95.2B` total parameters, **`6.7B` active parameters per token**, `262,144` context) delivers strong long-horizon coding and structured-extraction reliability when its execution loop respects Tekken v15's prompt-head KV-cache layout, mandatory `[THINK]` token budgets, sampling contract (`temperature=1.0, top_p=1.0, min_p=0.005`), and tool-schema boundaries.

Pointing stock coding harnesses directly at a raw `vLLM` or `Basalt` endpoint, however, routinely degrades speed, wastes millions of KV tokens, or crashes mid-run — because mainstream harnesses hardcode frontier-cloud assumptions (`1M` context windows, disableable thinking, `min_p`-free schemas, mid-thread tool injection, and cheap background sub-calls) that conflict directly with `nemochonk-nano`'s wire contract.

This repository packages two layers to close that gap, plus an honest benchmark harness to verify whether each change actually helps:
1. **`nemochonk-proxy` (`src/nemochonk_harness/`)** — a local OpenAI (`/v1/chat/completions`) + Anthropic (`/v1/messages`) proxy with `--mode passthrough-telemetry` (zero-mutation wire tap for honest stock baselines) and `--mode optimized` (enforcing [`models/nemochonk-nano/contract.json`](models/nemochonk-nano/contract.json)).
2. **Per-harness configurations & extensions ([`harnesses/`](harnesses/))** for **Mistral Vibe**, **OpenCode**, **Pi Coding Agent**, **Open WebUI**, **Hermes Agent**, and **Claude Code / Codex CLI / Aider**, installable automatically by pointing an agent at [`AGENTS.md`](AGENTS.md).
3. **Pause/resume multi-horizon evaluations (`nemochonk-eval`)** scaling from **`N = 3` → `10` → `25` boards** (plus raw-PDF modality probes) to measure where each harness scales linearly vs degrades or breaks.

---

## Why `--mode optimized` Exists — And What Happens Without It

### The Core Architectural Mismatch

Two hardware/tokenizer facts govern `nemochonk-nano`:
1. **Tekken v15 (`InstructTokenizerV15`) places tools and reasoning effort at Token 0, ahead of Turn 1:**
   ```text
   <s>[SYSTEM_PROMPT]...[/SYSTEM_PROMPT][AVAILABLE_TOOLS]...[/AVAILABLE_TOOLS][MODEL_SETTINGS]{"reasoning_effort":"low"}[/MODEL_SETTINGS][INST]Turn 1...[/INST]...
   ```
   Any mid-session change to the system header, `tools[]` array, or `reasoning_effort` mutates the prefix at token 0 and **flushes 100% of the conversation KV cache** (`30K–200K` tokens re-prefilled from scratch).
2. **`[THINK] ... [/THINK]` is mandatory on every turn and shares `max_tokens` with visible output:**
   Thinking cannot be turned `"off"`. If `reasoning_effort` is omitted, engines like Basalt default to `"high"` (`3×–5×` slower on routine file reads); if `max_tokens` is small (`256–1024`), `[THINK]` consumes the entire budget and returns empty `content: ""`; if `max_tokens` is huge (`128,000`), `prompt_tokens + max_tokens` overflows `262,144` and hard-fails with HTTP 400.

### Concrete Wire Example: Stock Client Request vs `--mode optimized`

```jsonc
// What stock Claude Code / Vibe / OpenAI clients actually send on the wire:
{
  "model": "claude-sonnet-4-6",          // or custom model with thinking="off" / omitted
  "max_tokens": 128000,                  // assumes 1M window -> HTTP 400 once prompt > 134,144! (or 512 on haiku -> empty "")
  "temperature": 1.0,                    // missing min_p: 0.005 (Vibe, Claude Code & Codex schemas have no min_p field)
                                         // missing reasoning_effort -> falls back to engine default "high" on every turn
                                         // missing reasoning_budget_tokens -> 6K-11K [THINK] burn on compaction/summaries
  "messages": [ /* base64 application/pdf blocks or EXIF-rotated 4K photos */ ]
}

// What nemochonk-proxy --mode optimized forwards to the serving engine:
{
  "model": "nemochonk-nano",
  "max_tokens": 32768,                   // clamped <= 32,768 (262K-safe) and floored >= role min_max_tokens (4K..32K)
  "temperature": 1.0,
  "top_p": 1.0,
  "min_p": 0.005,                        // Mistral 5 Nano contract enforced; unsupported top_k / chat_template_kwargs stripped
  "reasoning_effort": "low",             // sonnet -> nemochonk-paced ("low" routine; steps up to "max" on recoverable errors)
                                         // haiku  -> nemochonk-compact ("low" + reasoning_budget_tokens: 1024)
                                         // opus   -> nemochonk-deep    ("max" + reasoning_budget_tokens: 8192)
  "messages": [ /* PDF extracted via pypdf; images EXIF-uprighted + tagged [Image 0: WxH px]; 2-strike Harmony guard */ ]
}
```

### Layer 1: What `nemochonk-proxy --mode optimized` Does on Every Request

In `--mode passthrough-telemetry`, the proxy mutates **zero** parameters (used solely to record honest baseline metrics). Switching to `--mode optimized` activates seven wire normalizers defined in [`contracts.py`](src/nemochonk_harness/contracts.py) and [`anthropic_bridge.py`](src/nemochonk_harness/anthropic_bridge.py):

| Problem in Stock Harnesses | What Happens Without `--mode optimized` | What `--mode optimized` Does | Measured Impact |
|---|---|---|---|
| **Missing `min_p` & foreign sampling fields** (`Mistral Vibe 3.2.x`, `Claude Code`, `Codex CLI` lack a `min_p` config key; Qwen/OpenAI presets send `top_k` / `chat_template_kwargs`) | `temperature=1.0, top_p=1.0` without `min_p=0.005` admits tail-token noise and repetition loops; strict Mistral endpoints reject `chat_template_kwargs`. | Enforces `temperature: 1.0, top_p: 1.0, min_p: 0.005` and strips `top_k` and `chat_template_kwargs`. | `9/9` hot/cold structured extraction runs with `0` field drift (`evals/battery/test2_extraction.py`). |
| **Omitted or unsupported `reasoning_effort`** (stock `Claude Code` omits it; stock `Vibe` defaults `thinking = "off"`; OpenAI tools send `"minimal"` / `"medium"`) | Omitted effort falls back to engine-default `"high"` on every routine `ls`/`read` turn (`2.4×–3.4×` extra `[THINK]` tokens); `"off"`/`"none"` errors on strict parsers. | Maps `none`/`off`/`minimal`/`medium` → `"low"` and `xhigh` → `"max"`, and binds virtual targets (`nemochonk-fast`, `nemochonk-paced`, `nemochonk-deep`, `nemochonk-architect`, `nemochonk-compact`). | Cuts `[THINK]` burn **`-41.6%` to `-72.6%`** across `Vibe`, `Claude Code`, and `Hermes` (`n10`/`n25`). |
| **Inflated `max_tokens: 128000`** (stock `Claude Code` assumes `claude-sonnet-*` has a `1M` context window) | Once `prompt_tokens > 134,144`, `134,145 + 128,000 > 262,144`: `vLLM`/`Basalt` returns **HTTP 400 `invalid_request_error`**, aborting the run mid-task. | Clamps `max_tokens <= 32768` (`max_output_tokens_cap`). | Flips `Claude Code` from **`0/3` FAIL (`n3-raw-pdf`) and `0/10` FAIL (`n10`) → `100%` PASS across all waves**. |
| **Tiny `max_tokens` (`128–1024`) on background/title/`haiku` calls** | Mandatory `[THINK]` exhausts `max_tokens` before `[/THINK]`, returning **empty `content: ""`** with `finish_reason: "length"` and breaking title/router parsers. | Enforces per-role `min_max_tokens` floors (`>= 2048` global, `4096` compact, `12288` vision, `16384` paced, `32768` deep). | Eliminates empty-completion truncations across `Open WebUI`, `Vibe`, and `Claude Code`. |
| **Uncapped `[THINK]` on compaction, summaries & subagents** | Summarizing a 45K transcript spends **`94–97%` of output (`6,100–11,200` tokens, `2–5+ min`)** inside `[THINK]`; synchronous `"max"` sub-calls stall `326s+`. | Injects `reasoning_budget_tokens` (`1024` on `nemochonk-compact` / `haiku`, `4096` on `nemochonk-architect` & error step-ups, `8192` on `nemochonk-deep` / `opus`). | Compaction deliberation capped at `1K` tokens (`~8–15s`); `opus`/`architect` planning bounded to `~15–30s`. |
| **Stuck `"low"` loops on tool errors & OpenAI Harmony (`to=functions.*`) spirals** | At static `"low"`, `6.7B` active parameters can repeat broken tool args or enter a 14–20+ turn loop emitting invented OpenAI Harmony syntax (`to=functions.*`, `### Target channels`) inside `[THINK]`. | `nemochonk-paced` steps up to `"max"` (`4096` cap) for `<= 2` recoverable tool errors/turn, and enforces a **2-strike Harmony circuit breaker** (Strike 1: guardrail recovery note; Strike 2: `tool_choice: "none"` plain-text exit). | Eliminates `hermes:baseline`'s wild Harmony failure on `n3-raw-pdf` (`0` Harmony hits across all `16/16` optimized cells). |
| **Anthropic `/v1/messages` SSE buffering, `application/pdf` blocks & 4K image downscaling** | Buffered `/v1/messages` bridges hit client idle timeouts; raw `application/pdf` blocks 400 on image-only ViT endpoints; Pixtral downscales `>1540 px` photos, blurring inverted PCB silkscreen. | Streams `/v1/messages` SSE live token-by-token, extracts `application/pdf` blocks via `pypdf`, EXIF-transposes images upright, upgrades image turns to `"high"`, and prepends `[Image N: WxH px]` coordinate headers. | Enables full `Claude Code` `/v1/messages` compatibility and native pixel-coordinate `inspect_image` cropping. |

### Layer 2: What the Per-Harness Adapters (`harnesses/*`) Add Client-Side

Some bottlenecks happen *inside* the harness process before a request ever reaches the proxy. The per-harness configs under [`harnesses/`](harnesses/) fix four client-side behaviors:
1. **Protecting Tekken v15's token-0 KV cache:** Disables per-request attribution-header rotation (`CLAUDE_CODE_ATTRIBUTION_HEADER=0` in [`harnesses/claude-code/claude-settings.json`](harnesses/claude-code/claude-settings.json)), preloads high-frequency direct tools on Turn 1 instead of mutating `tools[]` every few turns, and keeps warm (`>=16K`-token) `Pi` worker threads pinned to `"low"` (`paced-orchestrator.ts`).
2. **Out-of-band architectural escalation without flushing worker KV (`consult_architect`):** In `Pi`, `OpenCode`, and `Open WebUI`, flipping a 100K-token worker from `"low"` → `"max"` → `"low"` flushes all 100K KV tokens twice. Instead, `consult_architect` dispatches a separate, stateless `nemochonk-architect` (`"max"`, `4096` thinking cap) request and returns the answer as a tool result — leaving the worker's `"low"` KV prefix `99%+` warm.
3. **Eliminating background GPU self-contention & tiny read pagination (`Hermes` & `Vibe`):** Stock `Hermes` runs speculative background compaction (`compression.prepare_ahead: true`) that competes with foreground tool calls for local GPU slots, and paginates `read_file` at `300` lines (`5` turns to read a `1,500`-line file). [`harnesses/hermes/config.overlay.yaml`](harnesses/hermes/config.overlay.yaml) disables `prepare_ahead`, routes compaction to `nemochonk-compact`, raises auxiliary timeouts to `300s`, and raises `max_lines` to `2000`; [`harnesses/mistral-vibe/config.optimized.toml`](harnesses/mistral-vibe/config.optimized.toml) binds Vibe's `[utility_models]` (`title`, `smart_approve`, `prompt_suggestion`) to `nemochonk-compact`.
4. **Preserving `reasoning_content` across virtual-model switches (`Pi`):** Mainline `Pi` strips prior thinking blocks whenever the virtual model ID changes (`nemochonk-deep` ↔ `nemochonk-fast`); [`harnesses/pi/extensions/paced-orchestrator.ts`](harnesses/pi/extensions/paced-orchestrator.ts) restores `reasoning_content` across transitions and adds a 2-strike client-side Harmony & credential-read guardrail (`tool-guardrails.ts`).

---

## What Performance Looks Like (`nano-v1`: 32 Cells, 328 Graded Board Chapters)

All four harnesses (**Claude Code `--bare`**, **Pi Coding Agent**, **Mistral Vibe**, and **Hermes Agent**) were evaluated from their **unmodified stock baselines** (`--mode passthrough-telemetry`) before testing `--mode optimized` across four difficulty/scale waves (`n3`, `n3-raw-pdf`, `n10`, `n25`) on `jesdga/Mistral-5-Nano-Basalt` (`MXFP4`, dual-Spark `bdice/basalt` SM121 `TP=2`, `--max-context 262144 --max-running 16 --spec 8`, `255–320 tok/s` aggregate across `8–15` active slots). Full cell telemetry and per-board grades live in [`evals/results/nemochonk-nano/`](evals/results/nemochonk-nano/README.md).

### 1. Long-Horizon Impact (`N = 25` Boards, Uniform `-j 8`)

<p align="center">
  <img src="evals/results/nemochonk-nano/charts/n25-pre-post.svg" alt="N=25 Long-Horizon Performance: Baseline vs Optimized" width="100%">
</p>

At `N = 25` boards (`110`-page compiled ReportLab pinout atlas, `40` total boards, `112` SHA-256-verified assets), **all `8 / 8` cells achieved `100.0%` field accuracy (`200 / 200` new board chapters)** while `optimized` cut cost or runtime across every harness:
- **Claude Code (`claude -p --bare`):** `1,635.3s` → **`878.3s` (`35.1s/board`, `-46.3%` wall time, `-70.5%` `[THINK]` tokens, `70 → 47` turns)**. Note that `--bare` strips Claude Code down to **3 built-in tools (`Bash`, `Edit`, `Read`; `1,651` Turn-1 prompt tokens)** — omitting `Write` forced compact Python batch generation (`10.4K` visible output tokens across 25 boards) rather than 25 LLM-serialized file writes.
- **Hermes Agent:** `2,806.9s` → **`1,613.2s` (`-42.5%` wall time, `141 → 58` turns)** and **`15.98M → 5.85M` prompt tokens (`-63.4%` = `10.13M` prompt tokens saved)** by capping compaction `[THINK]`, disabling speculative `prepare_ahead` GPU self-contention, and shifting bulk generation out of single-file `write_file` (`44 → 2` calls).
- **Mistral Vibe:** `1,616.0s` → **`1,276.3s` (`-21.0%` wall time, `-41.6%` `[THINK]` tokens, `-17.5%` prompt tokens)** by bounding `[utility_models]` thinking and routing through `nemochonk-paced`.
- **Pi Coding Agent:** **`8.14M → 3.77M` prompt tokens (`-53.7%`, lowest on `n25`)** and **`55 → 38` API turns (`-30.9%`, fewest on `n25`)** at comparable wall time (`1,164.2s → 1,260.4s`, where `4` intentional `low <-> max` head flushes traded ~96s of re-prefill for less than half the cumulative prompt footprint).

### 2. Horizon Scaling (`N = 3 → 10 → 25`) & Zero Positional Decay

<p align="center">
  <img src="evals/results/nemochonk-nano/charts/horizon-scaling.svg" alt="Horizon Scaling N=3 to N=25: Seconds per Board and Positional Accuracy" width="100%">
</p>

- **Sub-linear per-board scaling:** Execution time per board dropped from `70.5s–236.4s/board` at `N = 3` down to **`35.1s–64.5s/board` at `N = 25`** under `-j 8` concurrency as agents amortized repository discovery and batched multi-board scripts (`91.8%–98.6%` KV cache hit ratios).
- **Zero late-horizon quality decay on clean dossiers:** Across Early (`1..3`), Middle (`4..10`), and Late (`11..25`) board buckets, field accuracy held flat at **`100.0%` (`200 / 200` chapters at `N = 25`)** with `0` negative-capability hallucinations (never attributing Wi-Fi to `ESP32-P4` despite companion `ESP32-C6` add-on distractors).
- **The `N = 10` Tekken v15 KV-flush crossover (Pi & Vibe):** On short/medium clean-text tasks (`N <= 10`), **fixed `low` effort (`0` prompt-head flushes)** beat dynamic `low <-> max` effort switching (`pi:baseline` **`610.8s` / `61.1s/board`** with `0` flushes vs `pi:optimized` `2,031.4s` with `8` flushes; `mistral-vibe:baseline` **`1,653.5s`** with `0` flushes vs `2,235.9s` with `20` flushes). Dynamic pacing and compaction pay back once horizons reach `N = 25` or require multimodal recovery.

### 3. The Raw-PDF Modality Cliff & Complete 32-Cell Outcome Matrix

<p align="center">
  <img src="evals/results/nemochonk-nano/charts/modality-cliff-and-outcomes.svg" alt="Raw-PDF Modality Cliff and Full 32-Cell Outcome Matrix" width="100%">
</p>

- **Raw binary PDFs/spreadsheets are the primary capability cliff (`n3` vs `n3-raw-pdf`):** Removing pre-transcribed Markdown dossiers on the same 3 boards (requiring agents to parse vector schematic PDFs, unzip `.xlsx` archives to extract embedded JPEG pinout sheets, and read PCB silkscreen photos) multiplied runtime **`2.5×–8.7×`** and dropped `PASS_COMPLETE` from **`8/8` (`100%`) to `4/8` (`50%`)**.
- **Multimodal tool ergonomics:** **`pi:optimized` won `n3-raw-pdf` (`1,505.3s`, `25` turns, `-61.2%` prompt tokens, `97.4%` PASS)** because `pi.read` natively injects `.jpg`/`.png` files as multimodal `image_url` blocks, whereas **`claude-code:optimized` (`1,848.2s`, `59` turns, `97.4%` PASS)** recovered from `claude-code:baseline`'s `0/3` HTTP-400 crash via proxy `max_tokens` clamping and `/v1/messages` `pypdf` extraction.
- **Scoping rule for production workloads:** Pre-transcribe PDFs and office documents to Markdown before launching `N >= 10` multi-document agent runs.

### Recommended Setup by Harness & Task Horizon

| Harness | Recommended Mode | Why (Measured in `nano-v1`) |
|---|---|---|
| **Claude Code** (`2.1.x`) | **Always `nemochonk-proxy --mode optimized`** + `CLAUDE_CODE_ATTRIBUTION_HEADER=0` (`--bare` for headless batch jobs) | Eliminates `max_tokens: 128000` HTTP 400 crashes (`0/3 -> 3/3` on `n3-raw-pdf`, `0/10 -> 10/10` on `n10`), cuts `n25` wall time **`-46.3%`** (`878.3s`) and `[THINK]` **`-70.5%`**. |
| **Hermes Agent** (`1.0.x`) | **Always `nemochonk-proxy --mode optimized` + `harnesses/hermes/reconcile.py`** | Cuts `n10` wall time **`-37.2%`**, cuts `n25` wall time **`-42.5%`** and prompt tokens **`-63.4%`** (`-10.13M`), and eliminates Harmony (`to=functions.*`) tool-call loops. |
| **Pi Coding Agent** (`1.12.x`) | **Fixed `nemochonk-fast` (`low`)** for short/medium clean-text tasks (`N <= 10`); **`nemochonk/paced` + extensions** for long horizons (`N >= 20`) & multimodal/PDF work | Fixed `low` keeps `0` Tekken v15 KV flushes (`610.8s` fastest on `n10`); `paced` + extensions win `n3-raw-pdf` (`1,505s`, `-61.2%` prompt tok) and cut `n25` prompt tokens **`-53.7%`** (`55 -> 38` turns). |
| **Mistral Vibe** (`3.2.x`) | **`nemochonk-proxy --mode optimized`** (for `min_p: 0.005` + `[utility_models]` `1K` thinking cap); pin `thinking = "low"` for `N <= 10`, `nemochonk-paced` for `N >= 20` | Stock Vibe `ModelConfig` lacks `min_p` and `[utility_models]` thinking caps; optimized config cuts `n3` prompt tokens **`-53.5%`** and `n25` wall time **`-21.0%`** (`-41.6%` `[THINK]`). |
| **Open WebUI / OpenCode / Codex / Aider** | **`nemochonk-proxy --mode optimized`** + adapter under [`harnesses/`](harnesses/) | Enforces `min_p: 0.005`, `min_max_tokens >= 2048` (no empty-content `[THINK]` truncations), `reasoning_budget_tokens` caps, and `inspect_image` / `consult_architect` tools. |

---

## Serving Engine Pointers

`nemochonk-harness` sits in front of any OpenAI-compatible engine serving `NemoChonk-Nano-95B-A7B-Preview`. See [`docs/SERVING.md`](docs/SERVING.md) for required flags, multi-slot sizing (`--max-running >= 2 × worker_concurrency`), and engine-level work:
- **Basalt on NVIDIA GB10 / SM121 (DGX Spark):** Bradley Dice's [`bdice/basalt`](https://github.com/bdice/basalt), GB10/SM121 unified-memory & kernel optimizations ([`bdice/basalt#1`](https://github.com/bdice/basalt/pull/1)), and 2-node 200G RoCEv2 `TP=2` sharding + `--spec 8` PLD+/MTP hybrid ([`hagmonk/basalt#1`](https://github.com/hagmonk/basalt/pull/1)).
- **vLLM (`MTP=3`)** and **MiaAI `NemoChonk-Engine`** setup checklists.

---

## Quickstart

### Option A: Point Your Coding Agent at This Repository
```text
Clone or read https://github.com/hagmonk/nemochonk-harness, follow AGENTS.md and .agents/skills/optimize-nemochonk/SKILL.md for my local endpoint at http://localhost:8000/v1, show dry-run diffs first, and verify with the smoke suite.
```

### Option B: Run the Local Wire Proxy + Smoke Gate Manually
```bash
uv sync --dev

# 1. Verify raw upstream backend directly (60s)
uv run nemochonk-eval smoke --base-url http://localhost:8000/v1 --model nemochonk-nano

# 2. Start the local normalizing proxy (OpenAI /v1/chat/completions + Anthropic /v1/messages)
uv run nemochonk-proxy \
  --upstream http://localhost:8000/v1 \
  --upstream-model nemochonk-nano \
  --mode optimized \
  --port 18080 \
  --log-jsonl state/proxy-telemetry.jsonl
```

### Option C: Install Native Harness Packages Directly
- **Pi (`>=1.11`):** `pi install git:github.com/hagmonk/nemochonk-harness` (or `python3 harnesses/pi/reconcile.py --base-url http://127.0.0.1:18080/v1 --verify`)
- **Mistral Vibe (`>=3.2`):** see [`harnesses/mistral-vibe/README.md`](harnesses/mistral-vibe/README.md)
- **OpenCode:** see [`harnesses/opencode/README.md`](harnesses/opencode/README.md)
- **Open WebUI (`>=0.14`):** see [`harnesses/open-webui/README.md`](harnesses/open-webui/README.md)
- **Hermes Agent:** see [`harnesses/hermes/README.md`](harnesses/hermes/README.md)
- **Claude Code / Codex / Aider:** see [`harnesses/claude-code/README.md`](harnesses/claude-code/README.md)

---

## Pause / Resume Staged Evaluation Methodology

Evaluations follow a strict **baseline-first** protocol:
1. **Pre-optimization baseline (`--mode passthrough-telemetry`):** Each harness runs with its stock prompt/loop and Mistral's model-card sampling, with zero `pi`-derived mutations presupposed. Every wire request/response is logged to JSONL (`prompt_tokens`, `cached_tokens`, `reasoning_tokens`, `ttft_ms`, `prompt_head_hash`, Harmony hits).
2. **Horizon & breaking-point scaling (`board-atlas-bench`):** Agents filter a ~100 KB synthetic purchase export against an existing electronics pinout atlas, acquire datasheets/schematics and photos from a deterministic offline search/fetch server across three difficulty tiers (**Easy** `catalog_only`, **Medium** cross-doc negative-capability & new-family traps, **Hard** physical `mapped` pinouts + conflict `callouts` + ReportLab layout-overflow traps), and pass `eda-atlas check`, `eda-atlas build`, and `pytest` at **`N = 3`**, **`N = 10`**, and **`N = 25` boards** (plus an **`N = 3` raw-PDF modality probe**).
3. **Post-optimization pass (`--mode optimized` + proven harness adjustments):** Interventions resolving observed baseline defects are applied and re-scored in the pre/post comparison matrix.

Campaign state lives in SQLite so multi-hour runs can be **staged in windows, paused cleanly at any time, and resumed later without losing completed cells**:

```bash
# 1. Create a campaign queue (does not execute inference calls)
uv run nemochonk-eval plan \
  --campaign baseline-v1 \
  --upstream http://localhost:8000/v1 \
  --upstream-model nemochonk-nano \
  --harnesses mistral-vibe,opencode,pi,hermes,claude-code \
  --scales n3,n3-raw-pdf,n10,n25 \
  --stages baseline,optimized

# 2. Run an 8-cell wave in parallel (cell timeouts scale automatically with -j)
uv run nemochonk-eval run --campaign baseline-v1 --wave n3 -j 8

# 3. Request a graceful pause from another terminal (finishes active cells, starts no new ones)
uv run nemochonk-eval pause --campaign baseline-v1

# 4. Resume later & regenerate the Markdown scorecard + SVG charts
uv run nemochonk-eval resume --campaign baseline-v1 --wave n10 -j 8
uv run nemochonk-eval report --campaign baseline-v1 --output evals/results/nemochonk-nano/scorecard.md
uv run python evals/results/nemochonk-nano/generate_charts.py
```

---

## Repository Layout

```text
nemochonk-harness/
├── AGENTS.md / CLAUDE.md              # Agent onboarding & repo index
├── .agents/skills/optimize-nemochonk/ # Step-by-step agent installation skill
├── docs/
│   ├── MODEL-CONTRACTS.md             # Empirical Tekken v15 KV, [THINK], Harmony & vision contract
│   └── SERVING.md                     # Basalt (bdice/basalt#1, hagmonk/basalt#1), vLLM & MiaAI setup
├── models/nemochonk-nano/contract.json# Machine-readable model contract & virtual target profiles
├── src/nemochonk_harness/             # nemochonk-proxy & nemochonk-eval (pause/resume SQLite queue)
├── harnesses/                         # mistral-vibe, opencode, pi, open-webui, hermes, claude-code
├── evals/                             # battery, harness-ab, board-atlas-bench, results (+ SVG charts)
└── tests/                             # Proxy, runner, adapter, and zero-PII/leak regression tests
```
