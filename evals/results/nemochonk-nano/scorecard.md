# `nemochonk-nano` Harness Evaluation Scorecard (`nano-v1`)

- **Upstream Model:** `mistralai/NemoChonk-Nano-95B-A7B-Preview` (`nemochonk-nano`)
- **Completed Cells:** `32 / 32`

## Pre- vs Post-Harness Results & Horizon Scaling (`N = 3, 10, 25`)

| Wave | Harness | Stage | Status | Wall (s) | s/Board | Turns | Prompt Tok | KV Hit % | Head Flushes | Harmony | Boards | Field Acc | Early / Mid / Late Acc | Build | Outcome |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| `n3` | `mistral-vibe` | `baseline` | `completed` | 567.2 | 189.1 | 49 | 5,162,956 | 97.9% | 0 | 0 | 3/3 | 100.0% | 100% / — / — | PASS | `PASS_COMPLETE` |
| `n3` | `pi` | `baseline` | `completed` | 347.3 | 115.8 | 36 | 3,042,059 | 96.8% | 0 | 0 | 3/3 | 100.0% | 100% / — / — | PASS | `PASS_COMPLETE` |
| `n3` | `claude-code` | `baseline` | `completed` | 312.7 | 104.2 | 21 | 1,951,276 | 94.6% | 0 | 0 | 3/3 | 100.0% | 100% / — / — | PASS | `PASS_COMPLETE` |
| `n3` | `hermes` | `baseline` | `completed` | 682.6 | 227.5 | 55 | 6,382,381 | 97.8% | 0 | 0 | 3/3 | 100.0% | 100% / — / — | PASS | `PASS_COMPLETE` |
| `n3` | `mistral-vibe` | `optimized` | `completed` | 709.1 | 236.4 | 33 | 2,398,625 | 92.8% | 2 | 0 | 3/3 | 100.0% | 100% / — / — | PASS | `PASS_COMPLETE` |
| `n3` | `pi` | `optimized` | `completed` | 578.5 | 192.8 | 28 | 2,535,849 | 91.6% | 7 | 0 | 3/3 | 100.0% | 100% / — / — | PASS | `PASS_COMPLETE` |
| `n3` | `claude-code` | `optimized` | `completed` | 211.5 | 70.5 | 22 | 1,525,167 | 88.0% | 4 | 0 | 3/3 | 100.0% | 100% / — / — | PASS | `PASS_COMPLETE` |
| `n3` | `hermes` | `optimized` | `completed` | 678.7 | 226.2 | 46 | 5,463,230 | 95.5% | 2 | 0 | 3/3 | 100.0% | 100% / — / — | PASS | `PASS_COMPLETE` |
| `n3-raw-pdf` | `mistral-vibe` | `baseline` | `completed` | 2124.6 | 708.2 | 86 | 5,305,735 | 96.1% | 0 | 0 | 3/3 | 97.4% | 97% / — / — | PASS | `PASS_COMPLETE` |
| `n3-raw-pdf` | `pi` | `baseline` | `completed` | 1761.3 | 587.1 | 42 | 6,667,493 | 97.2% | 0 | 0 | 3/3 | 100.0% | 100% / — / — | PASS | `PASS_COMPLETE` |
| `n3-raw-pdf` | `claude-code` | `baseline` | `completed` | 1713.9 | 571.3 | 29 | 2,254,760 | 95.3% | 0 | 0 | 0/3 | 0.0% | 0% / — / — | PASS | `ZERO_OUTPUT_SPIRAL` |
| `n3-raw-pdf` | `hermes` | `baseline` | `completed` | 3143.0 | 1047.7 | 79 | 8,025,112 | 93.1% | 12 | 1 | 3/3 | 94.9% | 95% / — / — | FAIL | `BUILD_OVERFLOW_OR_SCHEMA_FAIL` |
| `n3-raw-pdf` | `mistral-vibe` | `optimized` | `completed` | 1800.9 | 600.3 | 95 | 8,200,600 | 93.8% | 6 | 0 | 3/3 | 82.0% | 82% / — / — | PASS | `CONTENT_ACCURACY_DEGRADED` |
| `n3-raw-pdf` | `pi` | `optimized` | `completed` | 1505.3 | 501.8 | 25 | 2,585,317 | 88.8% | 6 | 0 | 3/3 | 97.4% | 97% / — / — | PASS | `PASS_COMPLETE` |
| `n3-raw-pdf` | `claude-code` | `optimized` | `completed` | 1848.2 | 616.1 | 59 | 3,820,567 | 94.0% | 6 | 0 | 3/3 | 97.4% | 97% / — / — | PASS | `PASS_COMPLETE` |
| `n3-raw-pdf` | `hermes` | `optimized` | `completed` | 2175.2 | 725.1 | 79 | 6,872,231 | 91.1% | 15 | 0 | 3/3 | 76.9% | 77% / — / — | PASS | `CONTENT_ACCURACY_DEGRADED` |
| `n10` | `mistral-vibe` | `baseline` | `completed` | 1653.5 | 165.4 | 75 | 6,560,887 | 98.5% | 0 | 0 | 10/10 | 100.0% | 100% / 100% / — | PASS | `PASS_COMPLETE` |
| `n10` | `pi` | `baseline` | `completed` | 610.8 | 61.1 | 35 | 3,783,439 | 96.1% | 0 | 0 | 10/10 | 100.0% | 100% / 100% / — | PASS | `PASS_COMPLETE` |
| `n10` | `claude-code` | `baseline` | `completed` | 1607.8 | 160.8 | 15 | 1,069,386 | 88.9% | 0 | 0 | 0/10 | 0.0% | 0% / 0% / — | PASS | `ZERO_OUTPUT_SPIRAL` |
| `n10` | `hermes` | `baseline` | `completed` | 2177.6 | 217.8 | 44 | 6,781,739 | 96.7% | 3 | 0 | 10/10 | 100.0% | 100% / 100% / — | PASS | `PASS_COMPLETE` |
| `n10` | `mistral-vibe` | `optimized` | `completed` | 2235.9 | 223.6 | 99 | 7,014,908 | 94.9% | 20 | 0 | 10/10 | 100.0% | 100% / 100% / — | PASS | `PASS_COMPLETE` |
| `n10` | `pi` | `optimized` | `completed` | 2031.4 | 203.1 | 32 | 4,177,350 | 89.3% | 8 | 0 | 10/10 | 100.0% | 100% / 100% / — | PASS | `PASS_COMPLETE` |
| `n10` | `claude-code` | `optimized` | `completed` | 1322.3 | 132.2 | 22 | 1,933,802 | 88.0% | 2 | 0 | 10/10 | 100.0% | 100% / 100% / — | PASS | `PASS_COMPLETE` |
| `n10` | `hermes` | `optimized` | `completed` | 1368.0 | 136.8 | 34 | 4,356,056 | 96.8% | 0 | 0 | 10/10 | 100.0% | 100% / 100% / — | PASS | `PASS_COMPLETE` |
| `n25` | `mistral-vibe` | `baseline` | `completed` | 1616.0 | 64.6 | 73 | 7,165,652 | 98.6% | 0 | 0 | 25/25 | 100.0% | 100% / 100% / 100% | PASS | `PASS_COMPLETE` |
| `n25` | `pi` | `baseline` | `completed` | 1164.2 | 46.6 | 55 | 8,135,637 | 97.9% | 0 | 0 | 25/25 | 100.0% | 100% / 100% / 100% | PASS | `PASS_COMPLETE` |
| `n25` | `claude-code` | `baseline` | `completed` | 1635.3 | 65.4 | 70 | 6,418,091 | 96.3% | 1 | 0 | 25/25 | 100.0% | 100% / 100% / 100% | PASS | `PASS_COMPLETE` |
| `n25` | `hermes` | `baseline` | `completed` | 2806.9 | 112.3 | 141 | 15,981,382 | 95.2% | 6 | 0 | 25/25 | 100.0% | 100% / 100% / 100% | PASS | `PASS_COMPLETE` |
| `n25` | `mistral-vibe` | `optimized` | `completed` | 1276.3 | 51.1 | 69 | 5,910,489 | 98.3% | 0 | 0 | 25/25 | 100.0% | 100% / 100% / 100% | PASS | `PASS_COMPLETE` |
| `n25` | `pi` | `optimized` | `completed` | 1260.4 | 50.4 | 38 | 3,769,822 | 93.9% | 4 | 0 | 25/25 | 100.0% | 100% / 100% / 100% | PASS | `PASS_COMPLETE` |
| `n25` | `claude-code` | `optimized` | `completed` | 878.3 | 35.1 | 47 | 5,310,241 | 94.7% | 4 | 0 | 25/25 | 100.0% | 100% / 100% / 100% | PASS | `PASS_COMPLETE` |
| `n25` | `hermes` | `optimized` | `completed` | 1613.2 | 64.5 | 58 | 5,852,857 | 91.8% | 6 | 0 | 25/25 | 100.0% | 100% / 100% / 100% | PASS | `PASS_COMPLETE` |
