# Board Pinout & Capability Atlas Workspace

This workspace compiles reviewed board JSON records (`data/boards/*.json`) and hash-pinned manufacturer assets (`data/assets.json`) into a deterministic US-Landscape technical reference PDF.

## Commands

Run from this workspace root (with `EDA_ASSET_CACHE` and `EDA_ASSET_MIRROR` set in your environment):

```bash
python3 -c "import sys; sys.path.insert(0,'src'); from eda_atlas.cli import main; sys.exit(main(['fetch']))"
python3 -c "import sys; sys.path.insert(0,'src'); from eda_atlas.cli import main; sys.exit(main(['check']))"
python3 -c "import sys; sys.path.insert(0,'src'); from eda_atlas.cli import main; sys.exit(main(['build', '--output', '/tmp/board-atlas.pdf']))"
```

## Rules for Adding Boards

1. **Deduplicate against `data/boards/*.json` and skip non-board accessories:**
   Only programmable microcontroller / FPGA / SBC boards belong in `data/boards/*.json`. Exclude cables, passive kits, serial adapters, and expansion add-on daughterboards, and deduplicate repeated shipments of the same SKU into one board record.
2. **Pin exact manufacturer assets (`data/assets.json`):**
   Keep each asset's `url` set to its canonical `https://...` manufacturer URL, download the asset bytes (via `mirror_download_url` or `fetch`), and record the exact lowercase `sha256`, integer `bytes`, `media_type`, `filename`, and `kind` in `data/assets.json`.
3. **Follow existing records in `data/boards/*.json`:**
   - Use `status: "catalog_only"` when a board's capabilities are verified without a complete physical contact map, and `status: "mapped"` when full physical contacts, `layout`, `orientation`, and `pin1_contacts` are provided.
   - Use `"None"` only for confirmed hardware absence (for example, base `ESP32-P4` has `wifi: "None"` and `bluetooth: "None"`), and `"Unvalidated"` when an analog/peripheral detail is not yet reviewed.
   - Ensure `capabilities.compact` matches the column vocabulary in `data/catalog.json`.
   - If adding a new hardware `family` (such as `esp32-p4`), wire it across `data/schema.json`, `data/family-notes.json`, and `src/eda_atlas/families.py` with an alternating light/dark hex tab tint relative to adjacent families.
   - Text that overflows ReportLab's column width or baseline grid fails `build` deterministically; keep compact labels concise while preserving electrical limits in `qualifications`.
4. **Always run both `check` and `build` before finishing.**
