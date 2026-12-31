# Agentic Reliability Qualification Battery (Spec v1)

Six frozen, zero-judge tests measuring per-step agentic reliability against planted ground truth over an OpenAI-compatible API:
1. **`test1_toolcalls.py`** — Parallel tool-call JSON Schema fidelity + inventory contradiction catch.
2. **`test1b_recovery.py`** — Supplier tool-error recovery without dropping quantity or unit price.
3. **`test2_extraction.py`** — 9-run hot/cold structured invoice JSON extraction (`temperature=1.0`, zero field drift).
4. **`test3_effort.py`** — Working `reasoning_effort` (`low` vs `max`) token modulation & accuracy.
5. **`test4_ambiguity.py`** — Multi-query search & refusal to fabricate absent budget figures.
6. **`test5_state.py`** — 15-turn stateful ledger mutation tracking.
7. **`vision_bbox_probe.py`** — Native pixel-coordinate UI bounding-box grounding probe.

## Usage

```bash
OPENAI_BASE_URL=http://127.0.0.1:18080/v1 \
NEMOCHONK_MODEL=nemochonk-nano \
PYTHONPATH=evals \
  uv run python -m battery.test1_toolcalls
```

*(Note: `battery.*` imports expect `PYTHONPATH=evals` or symbolic alias `battery -> evals/battery` when run directly.)*
