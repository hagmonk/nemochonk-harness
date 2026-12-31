# AGENTS.md — `nemochonk-harness`

Repository of wire-level normalizers, harness configurations/extensions, and reproducible multi-horizon evaluations for maximizing **`nemochonk-nano`** (`mistralai/NemoChonk-Nano-95B-A7B-Preview`, Mistral 5 Nano 95B-A7B) performance across coding and chat harnesses.

## Agent Onboarding (When a User Points an Agent Here)

If the user asked you to optimize their local `nemochonk-nano` / Mistral 5 Nano setup, read and execute:
- [`.agents/skills/optimize-nemochonk/SKILL.md`](.agents/skills/optimize-nemochonk/SKILL.md)

Safety rules when configuring a user's machine:
1. **Probe before assuming:** Verify the user's live inference endpoint (`/v1/models`) and installed harnesses (`vibe`, `opencode`, `pi`, `hermes`, `claude`, `codex`, `aider`, or Open WebUI).
2. **Never read or print credentials:** Do not inspect API key stores, OAuth token JSONs, or `.env` secrets.
3. **Dry-run and back up first:** Show planned file changes (`--dry-run`) and create a timestamped backup before modifying user configuration files.
4. **Verify with the smoke suite:** Run `uv run nemochonk-eval smoke --base-url <url> --model <id>` to confirm KV caching, thinking-budget floors, and sampling compliance.

## Repository Map

- `models/<model-id>/contract.json` — Canonical per-model sampling, effort mapping, thinking budget caps, virtual targets, and guardrail rules (`models/nemochonk-nano/contract.json`).
- `docs/MODEL-CONTRACTS.md` — Empirical Tekken v15 KV-cache laws, mandatory `[THINK]` token budgeting, bimodal CoT behavior, Harmony hallucination traps, and pixel-coordinate vision grounding.
- `docs/SERVING.md` — Serving engine guidance and upstream pointers (`bdice/basalt` SM121 & `TP=2` RoCEv2 PRs, `vLLM` MTP=3, `MiaAI`).
- `src/nemochonk_harness/` — Python package implementing:
  - `nemochonk-proxy` (`proxy.py`): Local OpenAI (`/v1/chat/completions`) + Anthropic (`/v1/messages`) proxy supporting `--mode passthrough-telemetry` (zero-mutation wire tap for baseline evals) and `--mode optimized` (contract normalizer, virtual targets, Harmony breaker, PDF/image helpers).
  - `nemochonk-eval` (`eval_runner.py`): Resumable SQLite-backed staged evaluation runner (`plan`, `run`, `pause`, `resume`, `status`, `report`).
- `harnesses/` — Per-harness baseline and tuned configurations/extensions:
  - `harnesses/mistral-vibe/` — `.vibe/config.toml` templates (`VIBE_HOME`), utility-model & thinking fixes, ACP notes.
  - `harnesses/opencode/` — `opencode.jsonc`, `architect.md` subagent, `nemochonk-guard.ts` plugin.
  - `harnesses/pi/` — Portable TypeScript extensions (`paced-orchestrator.ts`, `selective-delegation.ts`, `tool-guardrails.ts`, `whole-mcp-results.ts`, `compact-tool-output.ts`) + reconciler.
  - `harnesses/open-webui/` — Standalone Filter (`nemochonk_filter.py`), Tools (`image_inspector.py`, `architect_consultant.py`), SVG normalizer, and `General` / `Deep Thinking` presets.
  - `harnesses/hermes/` — Local-engine compaction, timeout, pagination, and delegation tuning + reconciler.
  - `harnesses/claude-code/` — `ANTHROPIC_BASE_URL` + `CLAUDE_CODE_ATTRIBUTION_HEADER="0"` + `opus`/`sonnet`/`haiku` tier mapping, plus Codex CLI & Aider configs.
- `evals/` — Zero-judge ground-truth benchmarks:
  - `uv run nemochonk-eval smoke` (`src/nemochonk_harness/eval_cli.py`) — 60-second 4-check capability & contract gate.
  - `evals/battery/` — Spec v1 6-test agentic reliability battery + pixel bounding-box probe.
  - `evals/harness-ab/` — Single-knob wire reproductions (KV cache invalidation, `reasoning_content` replay, Harmony loops, tool-strip notices).
  - `evals/board-atlas-bench/` — Multi-horizon (`N = 3, 10, 25` boards + `N = 3` raw-PDF probe) datasheet acquisition, schema extension, pinout transcription, and deterministic ReportLab PDF layout benchmark.

## Development & Verification Commands

- Install/sync environment: `uv sync --dev`
- Run unit, proxy, leak, and benchmark tests: `uv run pytest`
- Lint: `uv run ruff check src tests evals`
