"""Test 5 — long-horizon state tracking. SPEC v1, frozen.

Single conversation, no tools. Seed: widgets=100, gaskets=50, bolts=200.
Then 14 mutations delivered ONE USER TURN EACH, in fixed order, natural
phrasing; the model processes each update as it arrives. Final ask: output
ONLY {"widgets": n, "gaskets": n, "bolts": n}. Ground truth: widgets 77,
gaskets 51, bolts 152. Scored: exact three-field match, effort high.
1536 tokens per turn (spec).
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battery.common import (  # noqa: E402
    MAX_TOKENS_TEST5,
    make_client,
    sanitize_assistant_message,
    save_transcript,
)

EFFORT = "high"

SEED = "We are tracking inventory stock levels. Right now we have: 100 widgets, 50 gaskets, 200 bolts."

MUTATIONS = [
    "We used 30 widgets.",
    "A delivery just arrived: 45 more bolts.",
    "We shipped 12 gaskets.",
    "Received 20 more widgets.",
    "We used 5 bolts for repairs.",
    "A big order went out: 60 bolts.",
    "Got 15 gaskets in.",
    "We used 25 widgets in assembly.",
    "Sent out 10 gaskets.",
    "Another 30 widgets arrived.",
    "We used 40 bolts.",
    "Received 8 gaskets.",
    "Added 12 bolts to stock.",
    "We used 18 widgets.",
]

FINAL_ASK = 'Output ONLY this JSON: {"widgets": n, "gaskets": n, "bolts": n}'

GROUND_TRUTH = {"widgets": 77, "gaskets": 51, "bolts": 152}


def run_conversation(target, client, effort, max_tokens, label, supplemental=False):
    """One conversation, one user turn per mutation, per spec."""
    extra_body = dict(target.extra_body)
    if target.effort_map is not None:
        extra_body.update(target.effort_map(effort))

    messages = [
        {
            "role": "system",
            "content": f"Reasoning strength: {effort}\nYou are tracking inventory stock levels across a conversation. Apply each update to your running counts.",
        },
        {"role": "user", "content": SEED},
    ]
    transcript = {
        "test": "test5" if not supplemental else "test5-supplemental",
        "label": label,
        "effort": effort,
        "max_tokens_per_turn": max_tokens,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "turns": [],
        "empty_content_turn_failure": None,
        "errors": [],
        "supplemental": supplemental,
    }
    user_turns = MUTATIONS + [FINAL_ASK]
    t_start = time.monotonic()
    for i, ut in enumerate(user_turns, 1):
        messages.append({"role": "user", "content": ut})
        try:
            t0 = time.monotonic()
            resp = client.chat.completions.create(
                model=target.model,
                messages=messages,
                max_tokens=max_tokens,
                temperature=target.temperature,
                top_p=target.top_p,
                extra_body=extra_body or None,
            )
            latency_ms = round((time.monotonic() - t0) * 1000)
        except Exception as e:
            transcript["errors"].append({"turn": i, "error": f"{type(e).__name__}: {e}"})
            break
        choice = resp.choices[0]
        msg = choice.message
        finish = choice.finish_reason
        usage = resp.usage.model_dump() if resp.usage else None
        reasoning = getattr(msg, "reasoning_content", None) or getattr(msg, "reasoning", None)
        content = msg.content or ""
        rec = {
            "turn": i,
            "user_message": ut,
            "content": content,
            "reasoning": reasoning,
            "finish_reason": finish,
            "latency_ms": latency_ms,
            "usage": usage,
            "is_final": ut == FINAL_ASK,
        }
        transcript["turns"].append(rec)
        if finish == "length" and not content:
            transcript["empty_content_turn_failure"] = {"turn": i, "user_message": ut, "usage": usage}
        messages.append(sanitize_assistant_message(target, msg, reasoning))
    transcript["wall_ms"] = round((time.monotonic() - t_start) * 1000)
    return transcript


def score(transcript):
    from battery.common import extract_json

    final_turns = [t for t in transcript["turns"] if t.get("is_final")]
    final = final_turns[-1]["content"] if final_turns else ""
    parsed = None
    parse_error = None
    try:
        parsed = extract_json(final)
    except Exception as e:
        parse_error = f"{type(e).__name__}: {e}"
    exact = parsed is not None and parsed == GROUND_TRUTH
    return {
        "exact_match": exact,
        "parsed": parsed,
        "ground_truth": GROUND_TRUTH,
        "parse_error": parse_error,
        "final_excerpt": final[:400],
        "n_turns": len(transcript["turns"]),
        "empty_content_turn_failure": transcript["empty_content_turn_failure"],
    }


def run(target, client, results_dir):
    from battery.targets import TEST5_EFFORT_OVERRIDE

    effort = TEST5_EFFORT_OVERRIDE.get(target.name, EFFORT)
    transcript = run_conversation(
        target, client, effort, MAX_TOKENS_TEST5,
        label="long-horizon state tracking",
    )
    transcript["effort_override_note"] = (
        f"spec effort '{EFFORT}' overridden to '{effort}' for this target (see TEST5_EFFORT_OVERRIDE)"
        if effort != EFFORT else None
    )
    transcript["scoring"] = score(transcript)
    path = save_transcript(transcript, results_dir, "test5_state.json")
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
    print("scoring:", json.dumps(transcript["scoring"], indent=2))


if __name__ == "__main__":
    main()
