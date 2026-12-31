# Hermes Agent (`NousResearch/hermes-agent`) Adapter for `nemochonk-nano`

Local single-engine tuning for Hermes Agent running against `nemochonk-nano` (either directly or behind `nemochonk-proxy --mode optimized`).

## Five Local-Engine Fixes Applied by `config.overlay.yaml`

1. **Bounded compaction `[THINK]` budget (`nemochonk-compact`, `reasoning_budget_tokens: 1024`):**
   Without a thinking budget cap, 45K-token transcript compaction on `nemochonk-nano` can spend `9,000–11,300` tokens (`140–235s`) deliberating inside `[THINK]`. Routing `auxiliary.compression` to `nemochonk-compact` caps thinking at `1,024` tokens while leaving full `max_tokens` headroom for the summary.
2. **Disable background `compression.prepare_ahead` GPU self-contention:**
   Mainline Hermes pre-runs speculative compaction in the background, competing directly with foreground tool turns for local GPU slots and KV memory. Setting `compression.prepare_ahead: false` with `compression.threshold: 0.5` keeps compaction synchronous, predictable, and inside `_SUMMARY_INPUT_MAX_CHARS`.
3. **Raise all `auxiliary.*` client timeouts to `>= 300s`:**
   Stock auxiliary timeouts (`60–180s`) prematurely abort local multi-slot requests during 50K+ token prefills.
4. **Remove artificial 300-line file-read serialization:**
   Aligns `tool_output.max_lines: 2000` (`max_bytes: 24000`) with `file_read_max_chars: 24000` so reading a 1,500-line file takes 1 turn instead of 5 serialized turns.
5. **Low-effort subagent delegation (`delegation.reasoning_effort: low`):**
   Prevents delegated child subagents from inheriting uncapped `"max"` parent reasoning budgets and stalling for 5+ minutes.

## Usage

```bash
# Preview merged ~/.hermes/config.yaml changes
uv run python harnesses/hermes/reconcile.py --base-url http://127.0.0.1:18080/v1 --dry-run

# Apply with timestamped backup under ~/.hermes/backups/
uv run python harnesses/hermes/reconcile.py --base-url http://127.0.0.1:18080/v1 --verify
```
