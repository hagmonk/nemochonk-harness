---
name: optimize-nemochonk
description: Configure and verify local agent harnesses (Mistral Vibe, OpenCode, Pi, Open WebUI, Hermes, Claude Code, Codex, Aider) and optional wire normalization proxy for NemoChonk-Nano (Mistral 5 Nano 95B-A7B). Use whenever a user asks to optimize their harness, fix thinking truncation/loops, preserve KV cache, or install nemochonk-harness adapters.
---

# Optimize a Local Setup for `nemochonk-nano`

Follow these five steps in order. Do not skip discovery, backup, or verification.

## Step 1 — Read the Model Contract & Probe the Serving Endpoint

1. Read [`models/nemochonk-nano/contract.json`](../../../models/nemochonk-nano/contract.json) and [`docs/MODEL-CONTRACTS.md`](../../../docs/MODEL-CONTRACTS.md).
2. Ask for (or detect from non-secret config) the user's inference endpoint `BASE_URL` (e.g. `http://localhost:8000/v1`) and served model ID. Never read or print API keys, OAuth tokens, or keyring credentials.
3. Probe `/v1/models` and run the 60-second smoke probe against the raw backend:
   ```bash
   uv run nemochonk-eval smoke --base-url "$BASE_URL" --model "$MODEL_ID"
   ```
   Note whether the backend natively honors `min_p`, `reasoning_budget_tokens`, and `usage.prompt_tokens_details.cached_tokens`.

## Step 2 — Identify Installed Client Harnesses

Check which harnesses the user actively uses:
- **Mistral Vibe** (`vibe --version`, `~/.vibe/config.toml`) -> [`harnesses/mistral-vibe/README.md`](../../../harnesses/mistral-vibe/README.md)
- **OpenCode** (`opencode --version`, `~/.config/opencode/opencode.json`) -> [`harnesses/opencode/README.md`](../../../harnesses/opencode/README.md)
- **Pi Coding Agent** (`pi --version`, `~/.pi/agent/`) -> [`harnesses/pi/README.md`](../../../harnesses/pi/README.md) (supports `pi install git:github.com/hagmonk/nemochonk-harness` or `harnesses/pi/reconcile.py`)
- **Open WebUI** (HTTP instance) -> [`harnesses/open-webui/README.md`](../../../harnesses/open-webui/README.md)
- **Hermes Agent** (`hermes --version`, `~/.hermes/config.yaml`) -> [`harnesses/hermes/README.md`](../../../harnesses/hermes/README.md)
- **Claude Code / Codex CLI / Aider** -> [`harnesses/claude-code/README.md`](../../../harnesses/claude-code/README.md)

## Step 3 — Decide Whether to Enable the Local Wire Proxy

Recommend running `nemochonk-proxy --mode optimized` locally (`http://127.0.0.1:18080`) whenever:
- The client harness cannot send `min_p: 0.005` or `reasoning_budget_tokens` natively (true of stock **Mistral Vibe 3.2.x**, **Claude Code**, **Codex CLI**, and **Roo/Cline**).
- The client speaks Anthropic `/v1/messages` (**Claude Code** `ANTHROPIC_BASE_URL`) against an OpenAI-only engine (such as `Basalt` or `MiaAI`), or emits `application/pdf` document blocks that the model cannot ingest natively.
- Multiple auxiliary sub-calls (titles, compaction, smart-approve, Haiku tier) share the same local GPU engine and need automatic `nemochonk-compact` (`reasoning_budget_tokens: 1024`, `min_max_tokens: 4096`) routing.

## Step 4 — Dry-Run, Back Up, and Apply Configuration

1. Run any reconciler with `--dry-run` first and show the exact diff to the user.
2. Confirm with the user before writing outside this repository.
3. Back up existing files under a UTC-timestamped backup directory before applying changes.

## Step 5 — Verify End-to-End

Re-run the smoke check through the configured proxy or harness endpoint:
```bash
uv run nemochonk-eval smoke --base-url http://127.0.0.1:18080/v1 --model nemochonk-paced
```
Report which checks passed (`sampling`, `thinking_floor`, `effort_modulation`, `kv_prefix_cache`, `harmony_breaker`) and any remaining backend limitations (e.g. if an engine build does not yet support `reasoning_budget_tokens`).
