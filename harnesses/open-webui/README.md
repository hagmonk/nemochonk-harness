# Open WebUI (`>=0.14.0`) Plugins & Presets for `nemochonk-nano`

Standalone, Open WebUI Community-compatible **Filter**, **Tools**, and **Model Presets** maximizing `nemochonk-nano` (`Mistral 5 Nano 95B-A7B`) reliability, vision accuracy, and latency.

## Components

1. **[`nemochonk_filter.py`](nemochonk_filter.py) (Global Function / Filter):**
   - Normalizes `reasoning_effort` (`none|off|minimal|medium -> low`, `xhigh -> max`) and strips unsupported `chat_template_kwargs` / `top_k`.
   - Steps up `<= 2` recoverable failed tool rounds per user turn to `reasoning_effort: "max"` with `reasoning_budget_tokens: 4096` (`max_tokens >= 16384`), skipping unrecoverable missing-tool errors.
   - Enforces a 2-strike OpenAI Harmony (`to=functions.*`, `### Target channels`, `multi_tool_use.parallel`) circuit breaker (appending a recovery notice on strike 1 and disabling `tool_choice` on strike 2 so the model settles in plain text instead of looping 14+ rounds).
   - Upgrades image-bearing turns from `low` to `high` effort (`max_tokens >= 12288`), performs EXIF upright transposition + truncated JPEG SOI/EOI repair, and injects `[Image N: WxH px]` pixel-geometry headers when `inspect_image` is attached.
2. **[`image_inspector.py`](image_inspector.py) (`inspect_image` Workspace Tool):**
   - Pure in-process full-resolution crop (`box=[x1, y1, x2, y2]` in native source pixels or normalized `0.0..1.0`) and `0/90/180/270°` clockwise rotation, returning native multimodal tool images so small or upside-down PCB silkscreen, labels, and schematics are not blurred by Pixtral's `<= 1540 px` overview downscale.
3. **[`architect_consultant.py`](architect_consultant.py) (`consult_architect` Workspace Tool):**
   - Bounded out-of-band consultation routed to `nemochonk-architect` (`max` effort, `reasoning_budget_tokens: 4096`, `120s` timeout), configurable via Open WebUI Valves (`GATEWAY_BASE_URL`, `ARCHITECT_MODEL`).
4. **[`presets.json`](presets.json) (`General`, `Deep Thinking`, and hidden `UI Tasks`):**
   - Two clean user-facing profiles (`General` at `low` effort + `consult_architect` + `inspect_image`; `Deep Thinking` at `max` effort capped at `reasoning_budget_tokens: 8192` so multi-round web/tool lookups do not burn 20K+ thinking tokens redrafting retrieved answers) plus an internal `UI Tasks` preset (`max_tokens: 2048` floor for title/tag generation).

## Import into Open WebUI

1. Under **Admin Panel -> Functions**, click **+ New Function**, paste [`nemochonk_filter.py`](nemochonk_filter.py), save, and enable both **Active** and **Global**.
2. Under **Workspace -> Tools**, click **+ New Tool** to import [`image_inspector.py`](image_inspector.py) and [`architect_consultant.py`](architect_consultant.py).
3. Under **Workspace -> Models**, import [`presets.json`](presets.json) (update `base_model_id` if your served model ID differs from `nemochonk-nano`).
4. If Open WebUI's dynamic `ENABLE_TOOL_SEARCH=True` is enabled, include `inspect_image` and `consult_architect` (plus your 2–4 primary search/lookup tools) in `TOOL_SEARCH_ALWAYS_LOADED` to avoid mid-thread `[AVAILABLE_TOOLS]` Tekken v15 KV-cache invalidation.
