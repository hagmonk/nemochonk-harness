#!/usr/bin/env python3
"""Single-knob wire A/B reproductions for NemoChonk-Nano Tekken v15 & tool loops.

Probes:
  1. Tekken v15 prompt-head KV invalidation: mutating `reasoning_effort` or `tools[]`
     on Turn 2 flushes `cached_tokens` vs pinned warm prefix retention.
  2. Mid-thread tool removal: silent stripping with leftover `search_tools` triggers
     extra tool-hunting rounds vs 1-round clean settlement when an explicit notice
     is injected.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from typing import Any


def call_chat(base_url: str, model: str, body: dict[str, Any]) -> dict[str, Any]:
    payload = {
        "model": model,
        "temperature": 1.0,
        "top_p": 1.0,
        "min_p": 0.005,
        "max_tokens": 2048,
        "reasoning_budget_tokens": 1024,
        **body,
    }
    tok = os.environ.get("OPENAI_API_KEY") or "local"
    req = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {tok}"},
        method="POST",
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=180) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    dt = round(time.perf_counter() - t0, 3)
    choice = raw["choices"][0]
    msg = choice["message"]
    usage = raw.get("usage", {})
    return {
        "elapsed_s": dt,
        "finish_reason": choice.get("finish_reason"),
        "prompt_tokens": usage.get("prompt_tokens"),
        "cached_tokens": (usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "tool_calls": [tc["function"]["name"] for tc in (msg.get("tool_calls") or [])],
        "content_head": (msg.get("content") or "")[:200],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run single-knob wire A/B probes against NemoChonk-Nano.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000/v1")
    parser.add_argument("--model", default="nemochonk-nano")
    parser.add_argument("--output", default="")
    args = parser.parse_args(argv)

    tool_web = {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the public web and return ranked snippets and URLs.",
            "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
        },
    }
    tool_local = {
        "type": "function",
        "function": {
            "name": "local_notes_search",
            "description": "Search strictly private offline notes.",
            "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
        },
    }
    tool_meta_search = {
        "type": "function",
        "function": {
            "name": "search_tools",
            "description": "Search deferred tools by keyword.",
            "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
        },
    }

    filler = "\n".join(f"Reference row {i:04d}: v_in=12.0V, v_out=3.3V, eff=0.91" for i in range(250))
    history = [
        {"role": "user", "content": f"{filler}\n\nWhat vintage LED C7 bulb brand did Alec Watson recommend?"},
        {
            "role": "assistant",
            "content": "",
            "reasoning_content": "Check web_search and local_notes_search.",
            "tool_calls": [
                {"id": "c1", "type": "function", "function": {"name": "web_search", "arguments": '{"query":"Alec Watson C7 LED bulbs"}'}},
                {"id": "c2", "type": "function", "function": {"name": "local_notes_search", "arguments": '{"query":"C7 LED bulbs"}'}},
            ],
        },
        {"role": "tool", "tool_call_id": "c1", "content": "Recommended brand: Tru-Tone C7/C9 filament bulbs."},
        {"role": "tool", "tool_call_id": "c2", "content": "[local-only] No matching private notes."},
        {"role": "assistant", "reasoning_content": "Found Tru-Tone.", "content": "Tru-Tone C7/C9 bulbs."},
    ]

    results: dict[str, Any] = {}
    # Warm seed turn
    results["seed_turn_low"] = call_chat(
        args.base_url,
        args.model,
        {
            "reasoning_effort": "low",
            "tools": [tool_web, tool_local],
            "messages": [*history, {"role": "user", "content": "Summarize in 5 words."}],
        },
    )
    # Control: pinned effort + identical tools[] -> should hit ~100% cached_tokens
    results["followup_pinned_low_same_tools"] = call_chat(
        args.base_url,
        args.model,
        {
            "reasoning_effort": "low",
            "tools": [tool_web, tool_local],
            "messages": [*history, {"role": "user", "content": "Now give a 1-sentence buyer tip."}],
        },
    )
    # Treatment A: flip reasoning_effort low -> max -> mutates [MODEL_SETTINGS] at prompt head
    results["followup_flipped_effort_max"] = call_chat(
        args.base_url,
        args.model,
        {
            "reasoning_effort": "max",
            "tools": [tool_web, tool_local],
            "messages": [*history, {"role": "user", "content": "Now give a 1-sentence buyer tip."}],
        },
    )
    # Treatment B1: silent mid-thread tool strip + leftover search_tools
    results["tool_strip_silent_with_search_tools"] = call_chat(
        args.base_url,
        args.model,
        {
            "reasoning_effort": "low",
            "tools": [tool_local, tool_meta_search],
            "messages": [*history, {"role": "user", "content": "Find the official external website URL for Tru-Tone."}],
        },
    )
    # Treatment B2: explicit tool-unavailable notice + no dead meta-search
    results["tool_strip_explicit_notice"] = call_chat(
        args.base_url,
        args.model,
        {
            "reasoning_effort": "low",
            "tools": [tool_local],
            "messages": [
                {
                    "role": "system",
                    "content": "[Policy notice: External web_search is disabled for the remainder of this offline-locked thread. Answer directly and state plainly if external web lookup requires a new untainted session.]",
                },
                *history,
                {"role": "user", "content": "Find the official external website URL for Tru-Tone."},
            ],
        },
    )

    out_json = json.dumps(results, indent=2)
    print(out_json)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(out_json + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
