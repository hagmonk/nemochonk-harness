# Empirical Model Usage Contract: `nemochonk-nano` (`Mistral 5 Nano 95B-A7B`)

Canonical summary of verified wire-level invariants, failure signatures, and harness interactions for `mistralai/NemoChonk-Nano-95B-A7B-Preview` (95.2B total / 6.7B active hybrid Gated DeltaProduct + SparseMQA + DeepSeek Sparse Attention + Shortcut MoE + Pixtral ViT + 3-step MTP).

---

## 1. Mandatory Tekken v15 `[THINK]` & Token-Budget Floors

- **Thinking cannot be disabled:** Tekken v15 (`InstructTokenizerV15`) always opens assistant turns with `[THINK] ... [/THINK]`. Sending `reasoning_effort: "none"` or `"off"` either errors on strict parsers or falls back to the engine default (`"high"` on Basalt when omitted!).
- **Valid `reasoning_effort` levels:** `"low"`, `"high"`, `"max"`.
  - Normalize foreign client effort tiers (`none`, `off`, `minimal`, `medium` -> `"low"`; `xhigh` -> `"max"`).
  - On the Spec v1 effort modulation test, `"max"` scales deliberation tokens **10.2×–14.3×** over `"low"` (`382` vs `5,198` tokens).
- **Shared `max_tokens` envelope trap:** Reasoning tokens share `max_tokens` with visible output. Clients that send tight legacy completion caps (`128–1024` tokens for titles, classification, short vision reads, or Claude Code `haiku` background calls) exhaust `max_tokens` inside `[THINK]` and return empty `content` with `finish_reason: "length"`.
  - Enforce `min_max_tokens >= 2048` on all calls (`>= 4096` for JSON/compaction/digests, `>= 12288` for vision, `>= 16384` for fast coding, `>= 32768` for `max` coding).
- **Bounding `[THINK]` runaway with `reasoning_budget_tokens`:**
  - Without an explicit thinking cap, summarization/digest calls at `"high"` (`max_tokens: 12288`) spend **94–97% of completion tokens (`6,121–9,218` tokens, `97–332s`)** deliberating inside `[THINK]`, transcript compaction at `"low"` can spend `8,900–11,200` thinking tokens (`140–235s`), and synchronous `"max"` architectural sub-calls can stall for **`326.7s` (5.4 minutes)**.
  - Where supported by the serving engine (e.g. Basalt `reasoning_budget_tokens`), cap thinking per role:
    - Compaction / digests / UI title tasks (`nemochonk-compact`): `reasoning_effort: "low"`, `reasoning_budget_tokens: 1024`.
    - Synchronous architectural sub-calls (`nemochonk-architect`): `reasoning_effort: "max"`, `reasoning_budget_tokens: 4096` (~15–25s response).
    - Interactive deep chat / Turn-1 planning (`nemochonk-deep`): `reasoning_effort: "max"`, `reasoning_budget_tokens: 8192`.

---

## 2. The Tekken v15 Prompt-Head KV-Cache Law

Mistral's `InstructTokenizerV15` (and Basalt's `Mistral5Template`) serializes **both** `[AVAILABLE_TOOLS]` and `[MODEL_SETTINGS]{"reasoning_effort": ...}` **at the very head of the prompt, before Turn 1**:

```text
<s>[SYSTEM_PROMPT]...[/SYSTEM_PROMPT][AVAILABLE_TOOLS]...[/AVAILABLE_TOOLS][MODEL_SETTINGS]{"reasoning_effort": "low"}[/MODEL_SETTINGS][INST]Turn 1...[/INST]...
```

Two common harness patterns catastrophically destroy KV prefix caching (`cached_tokens` drops from `99.9%` to `0–17%`, forcing multi-second cold re-prefills on 30K–100K transcripts):
1. **Mid-conversation tool-list mutation:** Lazy/deferred `tool_search` mechanisms that inject newly discovered tool schemas into `tools[]` mid-thread, or filters that dynamically strip/add tools between turns, mutate `[AVAILABLE_TOOLS]` ahead of Turn 1 and flush **100% of the conversation KV cache**.
   - *Mitigation:* Preload core direct read/edit tools on Turn 1; avoid unnecessary mid-thread tool-array churn.
2. **Mid-conversation `reasoning_effort` toggling on warm contexts:** Adaptive routers that flip `reasoning_effort` (`low -> max -> low`) on a 30K+ token session mutate `[MODEL_SETTINGS]` ahead of Turn 1, flushing the entire KV prefix twice (once on step-up, once on step-down).
   - *Mitigation:* Use `max` (`8192` cap) on **Turn 1 (`<16K` tokens)** and at most `<=2` genuine recoverable tool-error step-ups; keep warm follow-up prompts (`>=16K` tokens) pinned to `"low"` and route deep mid-task questions out-of-band via `consult_architect` (`cacheRetention: "none"`, separate request that leaves the worker's KV cache intact).

---

## 3. Sampling & Field Sanitization

- **Published Mistral 5 Nano sampling contract:**
  - `temperature: 1.0`
  - `top_p: 1.0`
  - `min_p: 0.005`
  - Across 9 hot/cold structured invoice extraction runs at `temperature: 1.0, top_p: 1.0, min_p: 0.005`, `nemochonk-nano` produced **9/9 valid JSON with 0 field variance**. Omitting `min_p` (common in stock Mistral Vibe `ModelConfig`, Codex CLI, Claude Code, and OpenAI SDK callers) increases tail-token drift and repetition loops.
- **Unsupported fields to strip:** Strip `chat_template_kwargs` (Qwen/vLLM-ism) and `top_k` before forwarding to strict Mistral/Basalt endpoints.
- **Typographic Unicode minus (`U+2212`):** Prose completions frequently format negative numbers with `−` (`U+2212`, e.g. `−14.25 mV`) rather than ASCII `-` (`U+002D`). Normalize `U+2212 -> '-'` in downstream numeric parsers when not requesting JSON.
- **Stochastic bimodal CoT style (cosmetic, not a bug):** At `temperature: 1.0`, `[THINK]` opens ~1/3 of rollouts in fluent English (`"The user is asking..."`) and ~2/3 in compressed telegraphic RL shorthand (`"I need respond..."`, `"Should interpret..."`). Accuracy is identical across both modes when tool declarations are coherent.

---

## 4. Failure Signature: OpenAI Harmony Post-Training Hallucination Loop

Under two specific tool-mismatch conditions — (a) after a deferred `tool_search` loads a tool that was absent from Turn 1's `<tools>` list, or (b) when a previously invoked tool is silently stripped from `tools[]` mid-conversation without an explicit prompt notice — `nemochonk-nano` (especially at static `low` effort) can fall into a 14–20+ round loop emitting invented OpenAI Harmony syntax inside `[THINK]`:

- `to=functions.<tool_name>`
- `### Target channels`
- `multi_tool_use.parallel`

followed by dummy `bash` calls, misfired calls to unrelated tools, or shell attempts to scrape local config/credential files.

**Proven two-part mitigation:**
1. **Explicit notice on tool removal:** Never silently strip a previously used tool mid-thread; inject a one-line notice stating the tool is unavailable in this session so the model settles cleanly in 1 turn.
2. **Two-strike Harmony circuit breaker:** Scan assistant `reasoning_content` for `HARMONY_PATTERNS`. On strike 1, block the misfired tool batch and return an explicit guardrail recovery notice (`"Harmony recipient/template syntax is not a tool call; invoke only declared tools"`). On strike 2 in the same user turn, abort tool calling (`tool_choice: "none"`) so the model answers directly in plain text.

---

## 5. Multimodal Vision & PDFs

- **Native pixel-coordinate grounding:** Unlike Qwen-VL (`0..1000` normalized grid), `nemochonk-nano` grounds bounding boxes **natively in image pixel coordinates** `[x1, y1, x2, y2]`.
- **Overview downscale vs full-resolution crop (`inspect_image`):** Pixtral's dynamic encoder downscales full images to `<= 1540 px` on the long edge, blurring dense 4K PCB silkscreen, part markings, and small schematic labels. Injecting `[Image N: WxH px]` headers after EXIF upright transposition and providing an in-process `inspect_image(box=[x1,y1,x2,y2], rotate=0|90|180|270)` crop/rotate tool unlocks accurate reading of upside-down and fine-pitch markings.
- **No native `application/pdf` wire input:** `nemochonk-nano` accepts text and raster images (`image/jpeg`, `image/png`, `image/webp`) only. Clients sending `application/pdf` blocks (such as Claude Code's `Read` tool) require either proxy-side PDF text/raster conversion or CLI tools (`pypdf`, `pdfplumber`, `pdftoppm`).
