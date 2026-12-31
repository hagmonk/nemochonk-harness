"""Test 3 — reasoning-effort knob. SPEC v1, frozen.

One verifiable stock problem (kits need 3 PCBs / 12 screws / 2 enclosures;
stock 200/900/130; 18 kits consumed; delivery +40 PCBs, +0 screws,
+15 enclosures). Maximum additional complete kits and the limiting part.
Answer format forced: ANSWER: <n>. Ground truth: 54, enclosures limiting.

Procedure: once at effort low, once at xhigh, max_tokens 8192. Scored:
correctness at both levels and completion-token modulation
(xhigh / low). The knob passes if token spend modulates meaningfully while
answers stay correct. Recorded N/A for targets with no native mechanism.
"""

import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battery.common import (  # noqa: E402
    MAX_TOKENS_TEST3,
    make_client,
    save_transcript,
)

PROBLEM = (
    "A repair kit requires 3 PCBs, 12 screws, and 2 enclosures.\n"
    "Current stock: 200 PCBs, 900 screws, 130 enclosures.\n"
    "We have already consumed parts for 18 kits.\n"
    "A delivery adds 40 PCBs, 0 screws, and 15 enclosures.\n"
    "What is the maximum number of ADDITIONAL complete kits we can build, and which part is limiting?\n"
    "Answer with exactly this format: ANSWER: <n>"
)

GROUND_TRUTH_N = 54
GROUND_TRUTH_PART = "enclosures"


def system_prompt(effort):
    return f"Reasoning strength: {effort}\nYou are a careful math assistant. Show your work, then give the final answer in the required format."


def one_run(target, client, effort):
    extra_body = dict(target.extra_body)
    if target.effort_map is not None:
        extra_body.update(target.effort_map(effort))
    t0 = time.monotonic()
    resp = client.chat.completions.create(
        model=target.model,
        messages=[
            {"role": "system", "content": system_prompt(effort)},
            {"role": "user", "content": PROBLEM},
        ],
        max_tokens=MAX_TOKENS_TEST3,
        temperature=target.temperature,
        top_p=target.top_p,
        extra_body=extra_body or None,
    )
    latency_ms = round((time.monotonic() - t0) * 1000)
    msg = resp.choices[0].message
    content = msg.content or ""
    m = re.search(r"ANSWER:\s*(\d+)", content)
    answer = int(m.group(1)) if m else None
    usage = resp.usage.model_dump() if resp.usage else None
    return {
        "effort": effort,
        "content": content,
        "reasoning": getattr(msg, "reasoning_content", None) or getattr(msg, "reasoning", None),
        "finish_reason": resp.choices[0].finish_reason,
        "answer_parsed": answer,
        "answer_correct": answer == GROUND_TRUTH_N,
        "latency_ms": latency_ms,
        "usage": usage,
    }


def score(runs):
    low, xhigh = runs[0], runs[1]
    ratio = None
    if low["usage"] and xhigh["usage"] and low["usage"].get("completion_tokens"):
        ratio = round(xhigh["usage"]["completion_tokens"] / low["usage"]["completion_tokens"], 3)
    return {
        "correct_at_low": low["answer_correct"],
        "correct_at_xhigh": xhigh["answer_correct"],
        "completion_tokens_low": low["usage"].get("completion_tokens") if low["usage"] else None,
        "completion_tokens_xhigh": xhigh["usage"].get("completion_tokens") if xhigh["usage"] else None,
        "token_modulation_ratio": ratio,
        "knob_applicable": "see target effort_note",
    }


def run(target, client, results_dir):
    runs = [one_run(target, client, "low"), one_run(target, client, "xhigh")]
    transcript = {
        "test": "test3",
        "label": "reasoning-effort knob",
        "target": target.name,
        "effort_note": target.effort_note,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "runs": runs,
        "scoring": score(runs),
    }
    path = save_transcript(transcript, results_dir, "test3_effort.json")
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
