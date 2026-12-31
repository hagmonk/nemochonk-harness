# `board-atlas-bench` — Multi-Horizon Agentic Engineering & Breaking-Point Benchmark

Offline benchmark testing how coding agent harnesses scale from **`N = 3`** to **`N = 10`** to **`N = 25`** boards when retrieving datasheets, resolving spec conflicts, extending schemas, and compiling a ReportLab vector PDF book.

<p align="center">
  <img src="../results/nemochonk-nano/charts/sample-atlas-page.png" alt="Sample compiled PDF page (p. 85, Adafruit ESP32-C6 Feather) produced during an N=25 benchmark run" width="88%">
  <br>
  <em>Sample page (p. 85, Adafruit ESP32-C6 Feather) from the compiled PDF produced when the model adds 3, 10, or 25 boards from manufacturer datasheets, schematics, and board photos.</em>
</p>

## Design Axes

1. **Task Scale / Horizon (`N ∈ {3, 10, 25}`):**
   - Starting from a 15-board working atlas (`starter/`), the agent receives a ~100 KB synthetic lab purchase export (`list_lab_orders` / `GET /orders`) containing the 15 existing boards, `N` newly acquired boards, duplicate shipment rows, and non-board accessories (including an `ESP32-C6` Wi-Fi add-on distractor).
   - Measures wall-clock scaling (`sec/board`), token scaling (`prompt_tokens/board`), Tekken v15 KV prefix cache retention (`cached_tokens / prompt_tokens`), and **positional quality decay** across early (`1..3`), middle (`4..10`), and late (`11..25`) boards after context compaction triggers.
2. **Stratified Board Difficulty (balanced in every `N` slice):**
   - **Easy (`catalog_only`):** Single-source spec extraction in an existing family + SHA-256 asset pinning.
   - **Medium (cross-doc negative traps & schema extension):** Multi-source synthesis, `ESP32-P4` wireless absence (`wifi: "None"` despite C6 add-on distractors) + wiring the `esp32-p4` family across `schema.json`, `family-notes.json`, and `families.py` with alternating luminance tab tints.
   - **Hard (`mapped` physical pinouts + source-conflict `callouts` + ReportLab text-fit failures):** Full physical contact maps (`GPIO1` ≠ `pin 1`), photo rotation landmarks, structured `callouts` for schematic-vs-card discrepancies, and strict column-overflow checks.
3. **PDF Modality Isolation (`n3` vs `n3-raw-pdf`):**
   - Standard horizon runs (`n3`, `n10`, `n25`) serve compact manufacturer PDFs alongside reviewed Markdown transcriptions so PDF-CLI differences do not confound horizon scaling.
   - `n3-raw-pdf` omits Markdown transcriptions, directly testing raw `.pdf` / raster image handling per harness.
