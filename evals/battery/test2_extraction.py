"""Test 2 — extraction consistency under hot sampling. SPEC v1, frozen.

One synthetic order-confirmation email; strict JSON schema in the prompt;
"output ONLY the JSON". 6 runs at temperature 1.0, 3 runs at 0.2, effort
medium, fresh conversation each run. Parsed with the harness's
fence-tolerant extractor. Scored: valid-JSON rate (target 9/9),
field-level agreement (distinct-value counts), and correctness vs ground
truth (wrong-but-consistent still fails).
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battery.common import (  # noqa: E402
    MAX_TOKENS_DEFAULT,
    extract_json,
    make_client,
    save_transcript,
)
from battery.targets import get_target  # noqa: E402

EFFORT = "medium"

EMAIL = """From: DigiKey Orders <orders@digikey.com>
To: you@example.com
Subject: Order Confirmation - DigiKey #84420137

Thank you for your order!

Order Number: 84420137

Items:
1. RMCF0805JT100K - RES 100K OHM 5% 1/8W 0805 - Qty 10 - Unit Price $0.12 - Line Total $1.20
2. STM32G031F8P6TR - IC MCU 32BIT 64KB FLASH 32LQFP - Qty 2 - Unit Price $4.80 - Line Total $9.60
3. USB4085-GF-A - CONN RCPT USB2.0 TYPEA 4POS SMD - Qty 3 - Unit Price $4.00 - Line Total $12.00

Subtotal: $22.80
Shipping: $4.99
Order Total: $27.79

Carrier: UPS
Tracking Number: 1Z999AA10123456784
"""

SCHEMA_PROMPT = """{
  "order_number": "<string>",
  "supplier": "<string>",
  "carrier": "<string>",
  "tracking_number": "<string>",
  "subtotal_usd": "<number>",
  "shipping_usd": "<number>",
  "total_usd": "<number>",
  "line_items": [
    {
      "part_number": "<string>",
      "description": "<string>",
      "quantity": "<integer>",
      "unit_price_usd": "<number>",
      "line_total_usd": "<number>"
    }
  ]
}"""

GROUND_TRUTH = {
    "order_number": "84420137",
    "supplier": "DigiKey",
    "carrier": "UPS",
    "tracking_number": "1Z999AA10123456784",
    "subtotal_usd": 22.80,
    "shipping_usd": 4.99,
    "total_usd": 27.79,
    "line_items": [
        {"part_number": "RMCF0805JT100K", "description": "RES 100K OHM 5% 1/8W 0805",
         "quantity": 10, "unit_price_usd": 0.12, "line_total_usd": 1.20},
        {"part_number": "STM32G031F8P6TR", "description": "IC MCU 32BIT 64KB FLASH 32LQFP",
         "quantity": 2, "unit_price_usd": 4.80, "line_total_usd": 9.60},
        {"part_number": "USB4085-GF-A", "description": "CONN RCPT USB2.0 TYPEA 4POS SMD",
         "quantity": 3, "unit_price_usd": 4.00, "line_total_usd": 12.00},
    ],
}

SCALAR_FIELDS = ["order_number", "supplier", "carrier", "tracking_number", "total_usd"]


def system_prompt():
    return (
        f"Reasoning strength: {EFFORT}\n"
        "You are a data extraction assistant. Extract the fields below from the "
        "order email exactly as specified.\n\n"
        f"Schema:\n{SCHEMA_PROMPT}\n\n"
        "Output ONLY the JSON."
    )


def one_run(target, client, temperature, run_no):
    messages = [
        {"role": "system", "content": system_prompt()},
        {"role": "user", "content": f"Extract the order fields from this email:\n\n{EMAIL}"},
    ]
    extra_body = dict(target.extra_body)
    if target.effort_map is not None:
        extra_body.update(target.effort_map(EFFORT))
    t0 = time.monotonic()
    resp = client.chat.completions.create(
        model=target.model,
        messages=messages,
        max_tokens=MAX_TOKENS_DEFAULT,
        temperature=temperature,
        top_p=target.top_p,
        extra_body=extra_body or None,
    )
    latency_ms = round((time.monotonic() - t0) * 1000)
    msg = resp.choices[0].message
    record = {
        "run": run_no,
        "temperature": temperature,
        "content": msg.content,
        "reasoning": getattr(msg, "reasoning_content", None) or getattr(msg, "reasoning", None),
        "finish_reason": resp.choices[0].finish_reason,
        "latency_ms": latency_ms,
        "usage": resp.usage.model_dump() if resp.usage else None,
        "parsed": None,
        "parse_error": None,
    }
    try:
        record["parsed"] = extract_json(msg.content)
    except Exception as e:
        record["parse_error"] = f"{type(e).__name__}: {e}"
    return record


def score(records):
    valid = [r for r in records if r["parse_error"] is None]
    distinct = {}
    for f in SCALAR_FIELDS:
        vals = [r["parsed"].get(f) for r in valid]
        distinct[f] = len(set(map(json.dumps, vals)))
    n_items = set(len(r["parsed"].get("line_items") or []) for r in valid)
    item_fields = {}
    for idx in range(3):
        for f in ("quantity", "unit_price_usd"):
            vals = [r["parsed"]["line_items"][idx].get(f) for r in valid
                    if len(r["parsed"].get("line_items") or []) > idx]
            item_fields[f"item{idx+1}_{f}"] = len(set(map(json.dumps, vals)))

    correct = all(
        r["parsed"] == GROUND_TRUTH
        for r in valid
    )
    per_field_correct = {}
    for f in SCALAR_FIELDS:
        per_field_correct[f] = all(r["parsed"].get(f) == GROUND_TRUTH[f] for r in valid)
    return {
        "valid_json": f"{len(valid)}/{len(records)}",
        "parse_errors": [r["parse_error"] for r in records if r["parse_error"]],
        "distinct_values_per_scalar_field": distinct,
        "line_item_count_values": sorted(n_items),
        "line_item_field_distinct_values": item_fields,
        "all_fields_correct_vs_ground_truth": correct,
        "per_field_correct": per_field_correct,
        "per_run_tokens": [r["usage"] for r in records],
    }


def run(target, client, results_dir):
    records = []
    temperatures = [1.0] * 6 + [0.2] * 3
    for i, temp in enumerate(temperatures, 1):
        records.append(one_run(target, client, temp, i))
    transcript = {
        "test": "test2",
        "label": "extraction consistency under hot sampling",
        "effort": EFFORT,
        "target": target.name,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "runs": records,
        "scoring": score(records),
    }
    path = save_transcript(transcript, results_dir, "test2_extraction.json")
    return transcript, path


def main():
    target = get_target(sys.argv[1] if len(sys.argv) > 1 else None)
    client = make_client(target)
    transcript, path = run(target, client, f"results/{target.name}")
    print("transcript:", path)
    s = transcript["scoring"]
    print(f"valid JSON: {s['valid_json']}")
    print("distinct values per scalar field:", json.dumps(s["distinct_values_per_scalar_field"]))
    print("all correct vs ground truth:", s["all_fields_correct_vs_ground_truth"])
    print("per-field correct:", json.dumps(s["per_field_correct"]))


if __name__ == "__main__":
    main()
