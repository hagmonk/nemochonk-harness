# Pi Coding Agent (`@earendil-works/pi-coding-agent` `>=1.11`) Adapter

Portable extensions, startup settings, and stdlib reconciler for running `nemochonk-nano` in Pi.

## Installation

### Option 1: Native Pi Package Manager
Because the repository root includes a `"pi"` manifest in [`package.json`](../../package.json), Pi can install the extensions and agent skills directly:

```bash
pi install git:github.com/hagmonk/nemochonk-harness
```

### Option 2: Reconciler (Configures `models.json`, `settings.json`, and Extensions Together)
```bash
# Preview changes first
python3 harnesses/pi/reconcile.py --base-url http://127.0.0.1:18080/v1 --dry-run

# Apply with automatic backup under ~/.pi/agent/backups/
python3 harnesses/pi/reconcile.py --base-url http://127.0.0.1:18080/v1 --verify
```

## Included Extensions

1. **`paced-orchestrator.ts` (`nemochonk/paced` virtual model):**
   - Routes Turn 1 (`initial_planning`) + `<=2` recoverable tool-error step-ups to `nemochonk-deep` (`max`, `reasoning_budget_tokens: 8192`), and routine inner-loop turns plus warm `>=16K`-token follow-up prompts to `nemochonk-fast` (`low`) so Tekken v15's head-of-prompt `[MODEL_SETTINGS]` KV prefix cache stays `99.9%+` warm.
   - Restores `reasoning_content` across `nemochonk-deep <-> nemochonk-fast` transitions (working around mainline Pi's `transformMessages` `isSameModel` check that otherwise drops thinking blocks on virtual-model switches).
   - Provides optional `PI_RUN_BUDGET_SEC` 40% exploration-to-write and 72% wrap-up pacing (plus an unbounded 12-turn / 24-tool-call anti-spiral checkpoint) and a `<3s` out-of-band `nemochonk-fast` `agent_before_settle` completeness gate.
2. **`selective-delegation.ts` (`consult_architect` tool):**
   - Out-of-band synchronous consultation (`cacheRetention: "none"`, `120s` timeout) routed to `nemochonk-architect` (`max` effort, `4096` thinking cap). Gives a fast `low` worker deep multi-constraint synthesis in `~15–25s` without polluting worker context or flushing its KV cache.
3. **`tool-guardrails.ts`:**
   - Denies tool reads referencing Pi OAuth credential files (`mcp-auth.json`, `auth.json`) and enforces a 2-strike circuit breaker on OpenAI Harmony (`to=functions.*`, `### Target channels`, `multi_tool_use.parallel`) hallucinations regardless of whether `tool_search` ran.
4. **`whole-mcp-results.ts`:**
   - Preserves complete MCP tool outputs up to `50,000` characters (`PI_MCP_RESULT_CHARS`), avoiding Pi's default 20 KB middle-drop truncation on structured JSON tool outputs.
5. **`compact-tool-output.ts`:**
   - Presentation-only renderer collapsing verbose `bash`/`grep`/`find`/`ls` output in the TUI (`Ctrl+O` or left-click to expand; `PI_SHOW_TOOL_OUTPUT=1` to disable).

## Selective MCP Tip

Because Tekken v15 serializes `[AVAILABLE_TOOLS]` ahead of Turn 1:
- Keep only ~4–6 high-frequency read schemas as `exposure: "direct"` in `~/.pi/agent/mcp.json`, and mark secondary servers `exposure: "deferred"`.
- For read-only sessions that retain `tool_search`, prefer `pi --exclude-tools write,edit,bash` rather than `pi --tools read,grep,find,ls` (an explicit `--tools` allowlist omits `tool_search` while leaving deferred MCP server hints in the system prompt).
