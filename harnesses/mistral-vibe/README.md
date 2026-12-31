# Mistral Vibe (`mistral-vibe` `>=3.2`) Configuration for `nemochonk-nano`

Mistral Vibe (`mistralai/mistral-vibe`, Apache-2.0) is Mistral's first-party coding CLI and Agent Client Protocol (ACP) server for Zed and JetBrains IDEs.

## Five Self-Hosted Traps in Stock `mistral-vibe` (`3.2.x`)

Direct inspection of `vibe.core.config` (`vibe config schema`) in `mistral-vibe==3.2.9` reveals five self-hosted configuration nuances when targeting a local `NemoChonk-Nano-95B-A7B-Preview` server:

1. **`ModelConfig` has no `min_p` field:** Stock `[models.<id>]` entries accept `temperature` and `top_p`, omitting Mistral 5 Nano's published `min_p: 0.005` contract unless enforced by the serving engine or `nemochonk-proxy`.
2. **`ModelConfig.thinking` defaults to `"off"` on custom `[models.<id>]` entries:** Unless `thinking = "low"` (or `"high"` / `"max"`) and `thinking_levels = ["low", "high", "max"]` are explicitly declared under `[models.<id>]`, Vibe leaves thinking unconfigured (`"off"`), causing engines like Basalt to fall back to their internal default (`"high"`) or reject `"off"`.
3. **`[utility_models]` (`title`, `smart_approve`, `prompt_suggestion`) lack `reasoning_budget_tokens`:** Vibe spawns auxiliary calls for session titles, smart command approval, and prompt suggestions. Routing `[utility_models]` to `nemochonk-compact` on `nemochonk-proxy` (`reasoning_effort: "low"`, `reasoning_budget_tokens: 1024`, `min_max_tokens: 4096`) prevents background calls from spending thousands of tokens inside `[THINK]`.
4. **`[tools.web_search]` calls Mistral's hosted API (`mistral-medium-latest`):** For strictly local setups or reproducible offline benchmarks, set `[tools.web_search] permission = "never"` (or `disabled_tools = ["web_search"]`) and attach a local MCP search server under `[[mcp_servers]]`.
5. **Vibe `3.2.x` `models` table vs `[[providers]]` array:** In `vibe>=3.2`, `[[providers]]` and `[[mcp_servers]]` remain TOML arrays-of-tables, whereas `models` is a keyed TOML table (`[models.nemochonk-paced]`), rejecting older `[[models]]` snippets.

## Configurations

- [`config.baseline.toml`](config.baseline.toml) — Unmodified stock Vibe loop against a local endpoint (or `nemochonk-proxy --mode passthrough-telemetry`) with `temperature = 1.0`, `top_p = 1.0`, `thinking = "low"`, telemetry/GrowthBook disabled, and hosted `web_search` disabled. Validated against `vibe config schema`. Used for Stage-0 baseline evaluations.
- [`config.optimized.toml`](config.optimized.toml) — Wired through `nemochonk-proxy --mode optimized` (`http://127.0.0.1:18080/v1`), exposing `nemochonk-paced` (default), `nemochonk-deep` (`8K` thinking cap), `nemochonk-architect` (`4K` thinking cap), and `[utility_models]` bound to `nemochonk-compact` (`1K` thinking cap).

## Usage

Isolate a test profile with `VIBE_HOME` (or copy into `~/.vibe/config.toml`):

```bash
mkdir -p /tmp/vibe-nemochonk
cp harnesses/mistral-vibe/config.optimized.toml /tmp/vibe-nemochonk/config.toml

VIBE_HOME=/tmp/vibe-nemochonk \
  vibe --approval-policy auto-approve --output json -p "Run pytest and summarize any failure."
```

For Zed or JetBrains ACP integration, point the editor's ACP agent command to `vibe-acp` with `VIBE_HOME` (or `~/.vibe/config.toml`) configured as above.
