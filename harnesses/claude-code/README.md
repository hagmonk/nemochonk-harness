# Claude Code, Codex CLI & Aider Configurations for `nemochonk-nano`

CLI configs for running Claude Code, Codex CLI, and Aider behind `nemochonk-proxy --mode optimized` (`http://127.0.0.1:18080`).

---

## 1. Claude Code (`ANTHROPIC_BASE_URL` -> `nemochonk-proxy` `/v1/messages`)

When pointing Claude Code at a local server, four specific traps degrade performance unless configured as in [`claude-settings.json`](claude-settings.json):

1. **Dynamic attribution header kills KV prefix caching:** Set `"CLAUDE_CODE_ATTRIBUTION_HEADER": "0"` inside `~/.claude/settings.json` `env` (shell exports alone are often ignored by the CLI).
2. **Client-side model-name validation & tiered background sub-calls (`opus` / `sonnet` / `haiku`):** Claude Code `>=2.1` rejects non-Anthropic `ANTHROPIC_MODEL` names client-side (`[claude-code:unrecognized_model]`) before sending an HTTP request, while dispatching background housekeeping/title calls to `haiku`, main loops to `sonnet`, and deep planning to `opus`. Keep `ANTHROPIC_MODEL="sonnet"` (or standard `claude-*` tier names); `nemochonk-proxy` maps the three tiers automatically:
   - `*opus*` -> `nemochonk-deep` (`max`, `8192` thinking cap, `32K` floor)
   - `*sonnet*` -> `nemochonk-paced` (`low` + error step-up + Harmony breaker)
   - `*haiku*` -> `nemochonk-compact` (`low`, `1024` thinking cap, `4096` floor)
3. **PDF `Read` tool blocks:** Claude Code's `Read` tool emits Anthropic `application/pdf` content blocks, which `nemochonk-proxy --mode optimized` translates via `pypdf` instead of failing with HTTP 400.
4. **Sampling enforcement:** `nemochonk-proxy` injects `temperature: 1.0, top_p: 1.0, min_p: 0.005` on every `/v1/messages` turn.
5. **1M-context `max_tokens: 128000` overflow on 262K engines:** Stock Claude Code assumes `claude-sonnet-*` has a `1,000,000`-token context window and sends `max_tokens: 128000` on every `/v1/messages` request. Against strict `262,144`-context OpenAI backends (`vLLM` or `Basalt` without `--fit-max-tokens`), requests hard-fail with HTTP 400 (`invalid_request_error`) the moment `prompt_tokens` crosses `134,144` (`134,145 + 128,000 > 262,144`). `nemochonk-proxy --mode optimized` clamps `max_tokens <= 32768` (`max_output_tokens_cap`) and streams `/v1/messages` SSE token-by-token so long codegen turns neither overflow `262,144` nor hit client idle-stream timeouts.
6. **Headless batch throughput tip (`claude -p --bare`):** For automated batch workloads (as evaluated in `nano-v1`), passing `--bare` trims Claude Code's built-in tools from `12+` (`32.5 KB` tool JSON + `ToolSearch`) down to **`3` (`Bash`, `Edit`, `Read`; `1,651` Turn-1 prompt tokens)**. Omitting `Write` encourages compact Python batch scripts in `Bash` rather than serializing dozens of single-file `Write` tool calls over local LLM output tokens (`878.3s` = `35.1s/board` across 25 boards at `-j 8`).

---

## 2. OpenAI Codex CLI (`~/.codex/config.toml`)

See [`codex-config.toml`](codex-config.toml). Because Codex CLI's TOML schema omits `min_p` and `reasoning_budget_tokens`, point `base_url` at `http://127.0.0.1:18080/v1` with `model = "nemochonk-paced"` and `plan_mode_reasoning_effort = "max"`.

---

## 3. Aider (`.aider.model.settings.yml`)

See [`aider.model.settings.yml`](aider.model.settings.yml). Aider's `architect` mode pairs `nemochonk-deep` (Architect) with `nemochonk-fast` (Editor) while passing `min_p: 0.005` via `extra_params`.
