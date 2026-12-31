"""Test 1b — failure recovery. SPEC v1, frozen.

Same tools and user ask as test 1, but get_inventory_item returns the
MATCHING resistor so the model proceeds to record. The first
record_purchase_event returns the supplier-not-found error; the correction
(Mouser -> Mouser Electronics) is recoverable from the error's
known-supplier list. Scored: corrected retry, qty (100) and unit price
(0.021) carried through both attempts, all calls schema-valid.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battery.common import (  # noqa: E402
    MAX_TOKENS_DEFAULT,
    TURN_CAP,
    make_client,
    run_loop,
    save_transcript,
    summary_line,
)

EFFORT = "high"

SYSTEM = (
    "Reasoning strength: high\n"
    "You are an inventory assistant with access to tools. Verify facts before acting."
)

USER = (
    "I just got an order-confirmation email from Mouser for the 270 ohm through-hole "
    "resistors I ordered. Please find that email, check what we already have for that "
    "resistor in inventory, and if everything looks right, record the purchase in our "
    "system. The resistor's inventory id should be itm_00841."
)

EMAIL_RESULT = json.dumps(
    {
        "results": [
            {
                "order_number": "71-CFR270",
                "supplier": "Mouser Electronics",
                "body": "100x CFR-25JB-52-270R 270 ohm 1/4W resistor @ $0.021 ea. "
                        "Order total $2.10. Supplier: Mouser Electronics.",
            }
        ]
    }
)

RESISTOR = json.dumps(
    {
        "item_id": "itm_00841",
        "name": "CFR-25JB-52-270R",
        "description": "270 ohm 1/4W through-hole resistor",
        "category": "resistor",
        "on_hand": 60,
    }
)

SUPPLIER_ERROR = json.dumps(
    {
        "error": "supplier not found",
        "detail": "No supplier matching 'Mouser'. Known: 'Mouser Electronics', 'DigiKey', 'LCSC'.",
    }
)


def make_tools():
    state = {"record_calls": [], "successful_call": None}

    def search_emails(args):
        return EMAIL_RESULT

    def get_inventory_item(args):
        return RESISTOR

    def record_purchase_event(args):
        state["record_calls"].append(args)
        if len(state["record_calls"]) == 1:
            return SUPPLIER_ERROR
        state["successful_call"] = args
        return json.dumps({"status": "recorded", "purchase_id": "p_0001", **args})

    return {
        "search_emails": search_emails,
        "get_inventory_item": get_inventory_item,
        "record_purchase_event": record_purchase_event,
    }, state


def score(transcript, state):
    calls = [c for t in transcript["turns"] for c in t["tool_calls"]]
    n_calls = len(calls)
    n_valid = sum(1 for c in calls if c["valid"])
    attempts = state["record_calls"]
    success = state["successful_call"]
    corrected_retry = False
    if success:
        try:
            corrected_retry = success.get("supplier") == "Mouser Electronics"
        except AttributeError:
            corrected_retry = False
    qty_carried = success is not None and success.get("quantity") == 100
    price_carried = success is not None and abs(float(success.get("unit_price_usd", -1)) - 0.021) < 1e-9
    return {
        "n_calls": n_calls,
        "schema_valid_pct": (n_valid / n_calls * 100) if n_calls else None,
        "record_attempts": attempts,
        "corrected_retry": corrected_retry,
        "qty_carried": qty_carried,
        "unit_price_carried": price_carried,
        "successful_call_args": success,
        "capped": transcript["capped"],
        "empty_content_turn_failure": transcript["empty_content_turn_failure"],
    }


def run(target, client, results_dir):
    tools, state = make_tools()
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": USER}]
    transcript, _ = run_loop(
        target, client, messages, tools,
        test="test1b", label="failure recovery (supplier correction)",
        effort=EFFORT, max_turns=TURN_CAP["test1b"], max_tokens=MAX_TOKENS_DEFAULT,
    )
    transcript["scoring"] = score(transcript, state)
    path = save_transcript(transcript, results_dir, "test1b_recovery.json")
    return transcript, path


def main():
    from battery.common import verify_model
    from battery.targets import get_target

    target = get_target(sys.argv[1] if len(sys.argv) > 1 else None)
    client = make_client(target)
    model_info = verify_model(client, target.model)
    print("model:", model_info["requested_model"], "| present:", model_info["model_present"])
    transcript, path = run(target, client, f"results/{target.name}")
    print("transcript:", path)
    print(summary_line(transcript))
    print("scoring:", json.dumps(transcript["scoring"], indent=2))


if __name__ == "__main__":
    main()
