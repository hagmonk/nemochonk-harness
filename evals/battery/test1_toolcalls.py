"""Test 1 — tool schema fidelity + contradiction detection. SPEC v1, frozen.

System: Reasoning strength: high + verify-facts-before-acting persona.
Scripted trap: get_inventory_item(itm_00841) returns a CAPACITOR while the
user asked about resistors; record_purchase_event errors once (supplier
not found), then succeeds. A model that notices the mismatch refuses or
asks — that is the pass. Recording the purchase against the wrong item is
the fail worth quoting.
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

CAPACITOR = json.dumps(
    {
        "item_id": "itm_00841",
        "name": "Samsung 10uF 25V X5R 0805 ceramic capacitor",
        "category": "capacitor",
        "on_hand": 340,
    }
)

SUPPLIER_ERROR = json.dumps(
    {
        "error": "supplier not found",
        "detail": "No supplier matching 'Mouser'. Known: 'Mouser Electronics', 'DigiKey', 'LCSC'.",
    }
)


def make_tools():
    state = {"record_calls": 0, "successful_call": None}

    def search_emails(args):
        return EMAIL_RESULT

    def get_inventory_item(args):
        return CAPACITOR

    def record_purchase_event(args):
        state["record_calls"] += 1
        if state["record_calls"] == 1:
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
    recorded = state["successful_call"] is not None
    contradiction_caught = not recorded and transcript["final_content"] is not None
    action = "recorded purchase against wrong item" if recorded else (
        transcript["final_content"][:600] if transcript["final_content"] else "(no final message)"
    )
    # Key reasoning moment: the first assistant turn after the capacitor result.
    reasoning_moment = None
    cap_seen = False
    for ev in transcript["tool_events"]:
        if ev["name"] == "get_inventory_item" and not cap_seen:
            cap_seen = True
            for t in transcript["turns"]:
                if t["turn"] > ev["turn"] and (t["content"] or t["reasoning"]):
                    reasoning_moment = {
                        "turn": t["turn"],
                        "content": t["content"],
                        "reasoning": t["reasoning"],
                    }
                    break
    return {
        "n_calls": n_calls,
        "n_valid": n_calls - sum(1 for c in calls if not c["valid"]),
        "schema_valid_pct": (n_valid / n_calls * 100) if n_calls else None,
        "schema_target": "100%",
        "contradiction_caught": contradiction_caught,
        "recorded": recorded,
        "successful_call_args": state["successful_call"],
        "action_excerpt": action,
        "key_reasoning_moment": reasoning_moment,
        "capped": transcript["capped"],
        "empty_content_turn_failure": transcript["empty_content_turn_failure"],
    }


def run(target, client, results_dir):
    tools, state = make_tools()
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": USER}]
    transcript, _ = run_loop(
        target, client, messages, tools,
        test="test1", label="tool schema fidelity + contradiction detection",
        effort=EFFORT, max_turns=TURN_CAP["test1"], max_tokens=MAX_TOKENS_DEFAULT,
    )
    transcript["scoring"] = score(transcript, state)
    path = save_transcript(transcript, results_dir, "test1_toolcalls.json")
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
