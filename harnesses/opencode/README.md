# OpenCode (`opencode`) Adapter for `nemochonk-nano`

OpenCode (`sst/opencode`, MIT) uses `@ai-sdk/openai-compatible` providers in `opencode.json`, Markdown subagents in `.opencode/agents/*.md`, and TypeScript hooks in `.opencode/plugins/*.ts`.

## Files

- [`opencode.baseline.json`](opencode.baseline.json) — Stock OpenCode loop against a local OpenAI-compatible server (or `nemochonk-proxy --mode passthrough-telemetry`) with `reasoningField: "reasoning_content"`, `temperature: 1.0`, `top_p: 1.0`, `min_p: 0.005`, and `reasoningEffort: "low"`.
- [`opencode.optimized.json`](opencode.optimized.json) — Wired through `nemochonk-proxy --mode optimized` (`http://127.0.0.1:18080/v1`), setting `nemochonk-paced` as the `build` agent model, `nemochonk-deep` (`8K` thinking cap) as the `plan` agent model, and `nemochonk-compact` (`1K` thinking cap) for title/compaction tasks.
- [`agents/architect.md`](agents/architect.md) — Read-only `architect` subagent targeting `nemochonk-architect` (`max` effort, `4096` thinking cap) for bounded synchronous design/datasheet consultations without mutating the parent worker's Tekken v15 KV prefix cache.
- [`plugins/nemochonk-guard.ts`](plugins/nemochonk-guard.ts) — Lightweight `tool.execute.before` guardrail blocking credential/dotenv reads.
