# Serving Engines for `nemochonk-nano` (`Mistral 5 Nano 95B-A7B`)

`nemochonk-harness` focuses on the **client harness, wire protocol, and evaluation layers** above an OpenAI-compatible serving engine. However, harness quality depends directly on four engine behaviors: accurate tool-call streaming, `reasoning_content` emission, `finish_reason: "length"` fidelity on truncation, and turn-boundary KV prefix caching.

---

## 1. Basalt on NVIDIA GB10 / SM121 (1× or 2× DGX Spark)

For NVIDIA DGX Spark (`GB10` SM121, 128 GB unified LPDDR5x), Bradley Dice's [`bdice/basalt`](https://github.com/bdice/basalt) (`m5n-main-sm121`, serving `jesdga/Mistral-5-Nano-Basalt` `MXFP4`) delivers the highest measured local throughput and lowest TTFT:

- **Single-Spark / SM121 Unified-Memory & Kernel Work:**
  - Upstream repository: [`bdice/basalt`](https://github.com/bdice/basalt)
  - GB10 / SM121 unified-memory & kernel optimization PR: [`bdice/basalt#1`](https://github.com/bdice/basalt/pull/1)
  - Note on single-node memory budget: holding *both* the `~52 GiB` `MXFP4` pack and `~20 GiB` of repacked SM121 `Q4_0`/`MXFP8` decode copies requires `~74 GiB` on a dedicated 128 GB Spark (`130–160+ tok/s` C=1 decode). If co-resident workloads leave `<70 GiB` free, Basalt automatically drops the decode copies (`~52 GiB`, `~36–43 tok/s`).
- **Dual-Spark `TP=2` over 200G ConnectX-7 RoCEv2 (`~30.1 GiB` per Spark):**
  - 2-node tensor-parallel patch series & PR: [`hagmonk/basalt#1`](https://github.com/hagmonk/basalt/pull/1) (branch `m5n-sm121-tp2`, layered atop [`bdice/basalt`](https://github.com/bdice/basalt) `m5n-main-sm121` and [`bdice/basalt#1`](https://github.com/bdice/basalt/pull/1))
  - Shards the unmodified `.basalt` `MXFP4` pack at load time across two Sparks (`512/512` routed experts + full SM121 `Q4_0`/`MXFP8` decode copies + vocab-parallel 1-bit `mx_vhead` + `--spec 8` 3-draft MTP / 8-row `SuffixDrafter` PLD+ hybrid + parallel UMA `WorkerCellLru` prefix checkpointing).
  - **Why `TP=2` mattered on mixed-workload `2 × 128 GB` Sparks (`~32%–37%` UMA share):** In the `nano-v1` reference environment, both Sparks (`~119.7 GiB` OS-usable UMA each = `~239 GiB` total) co-hosted other production models (`~42.3 GiB` 30B speech/diarization + streaming ASR on Node 2 with compute-yielding batch ASR, and embedding services on Node 1). Because `TP=2` cuts `nemochonk-nano`'s base resident weights + runtime to **`~30.1 GiB` per Spark (`~25%` of usable UMA)** plus **`~8–14.07 GiB` per Spark** of elastic `FP8` VMM KV at `-j 8` (**`~38–44 GiB`/node total = `~32%–37%` of usable UMA, `~30%–35%` of `128 GB` nominal**), all `512` experts and full SM121 decode weight copies stayed 100% resident with `11.3 GiB` free `MemAvailable` margin even at `1.21M` live KV tokens. On dedicated (`100%` exclusive) `2 × 128 GB` nodes, `--max-running` and KV pool budgets can be scaled `2×–3×` higher.
  - **Slot & lazy VMM KV pool geometry (`--max-context 262144 --max-running 16`):** In Basalt `mistral5`, per-slot KV cells and fixed GDP state are backed lazily in `2 MiB` VMM slabs from the shared `14.07 GiB` (`2,127,917`-token, `6.4 KiB/pos`) `SharedKvPool` (`0 MiB` physical RAM for unused slack slots, `~64 MiB` for a `2K`-token subagent slot, `kWindowSegsMax=64`, `kBatchCap=128 = 16×8` with `--spec 8`). Provisioning **`--max-running 16`** (`2×` worker concurrency) prevents Belady `N+1` cyclic LRU slot-eviction cascades when multi-agent harnesses burst transient heads (for example, Hermes `delegate_task` spawning 3 parallel `~2K`-token subagents per parent cell — up to `+6` transient subagent heads across two Hermes cells plus `+2` effort-switch/utility heads = `16` concurrent prefixes at `-j 8`).
  - **Measured throughput & concurrency sizing:** `122.8–143.1 tok/s` `C=1` decode, **`255–320.0 tok/s` rolling peak aggregate** across `15/16` active agentic slots (`99.7%–99.92%` prefix cache hit up to `222K` context, `0` preemptions at **`1,212,211` simultaneous live KV tokens**; `92.8%` batched MTP pos-1 acceptance), `8,041 tok/s` 51K cold prefill (`6.36s`), and `0.110–0.146s` warm 51K tool-turn TTFT. With `--max-running 16`, `-j 8` fits `n3`, `n3-raw-pdf`, `n10`, and `n25` comfortably within unified memory on a 2×128 GB deployment (on `--max-running 8` builds, cap worker concurrency at `-j 4..6`).
  - Natively honors top-level `reasoning_budget_tokens` on `/v1/chat/completions`, cleanly closing `[THINK]` with `[/THINK]` when the thinking cap is reached so remaining `max_tokens` go to visible prose or tool JSON.
  - Include the `jesdga95/basalt` `3fb00ca` / `055f553` streaming tool-call validation commits so non-finite JSON arguments and `finish_reason == "length"` truncations never emit broken partial `tool_calls`.

---

## 2. Official Mistral vLLM Recipe (Hopper / Blackwell Datacenter GPUs)

Mistral's model card for [`mistralai/NemoChonk-Nano-95B-A7B-Preview`](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview) targets vLLM with Mistral's tokenizer, reasoning parser, tool parser, and 3-token Multi-Token Prediction (`MTP=3`):

```bash
vllm serve mistralai/NemoChonk-Nano-95B-A7B-Preview \
  --tokenizer-mode mistral \
  --config-format mistral \
  --load-format mistral \
  --enable-auto-tool-choice \
  --tool-call-parser mistral \
  --reasoning-parser mistral \
  --enable-prefix-caching \
  --speculative-config '{"method": "mtp", "num_speculative_tokens": 3}'
```

Key checks when serving via vLLM:
- Confirm `--enable-prefix-caching` is active (`usage.prompt_tokens_details.cached_tokens > 0` on multi-turn tool continuations).
- Because stock vLLM does not always enforce `min_p: 0.005` unless passed by the client (and clients such as Mistral Vibe 3.2.x, Codex CLI, and Claude Code omit `min_p`), either pass default generation config or place `nemochonk-proxy --mode optimized` in front of vLLM.

---

## 3. MiaAI `NemoChonk-Engine` (Single-Node 128 GB UMA Track B)

When running on a single 128 GB unified-memory node alongside `~50+ GiB` of co-resident services (where Basalt's `~74 GiB` full-decode-copy mode cannot fit), [`MiaAI-Lab/NemoChonk-Engine`](https://github.com/MiaAI-Lab/NemoChonk-Engine) Track B (`MXFP8` trunk/GDP/head + `MXFP4` experts + `PCA-256` `MTP=3`, pre-allocated `59.0 GiB` resident footprint) sustains `~73.9 tok/s` on `<2K`-token structured extraction and tool calls.

- **Required truncation check:** Verify your `NemoChonk-Engine` revision tracks EOS emission (`saw_eos`) and emits `finish_reason: "length"` rather than hardcoding `"stop"` when generation hits `max_tokens` inside `[THINK]`; agent harnesses rely on `finish_reason == "length"` to detect truncated turns.

---

## 4. Quick Engine Qualification Gate

Point the bundled smoke suite directly at your engine before testing harnesses:

```bash
uv run nemochonk-eval smoke --base-url http://localhost:8000/v1 --model mistralai/NemoChonk-Nano-95B-A7B-Preview
```
