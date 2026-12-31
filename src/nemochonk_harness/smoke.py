"""60-second 4-probe smoke suite for NemoChonk-Nano endpoints and proxies."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any


def _post_chat(base_url: str, payload: dict[str, Any], api_key: str = "", timeout: int = 120) -> dict[str, Any]:
    url = base_url.rstrip("/") + "/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    tok = (api_key or os.environ.get("OPENAI_API_KEY") or "").strip()
    if tok and tok not in ("local", "dummy"):
        headers["Authorization"] = f"Bearer {tok}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:500]
        return {"error": f"HTTP {exc.code}: {body}", "elapsed_s": round(time.perf_counter() - t0, 3)}
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return {"error": f"{type(exc).__name__}: {exc}", "elapsed_s": round(time.perf_counter() - t0, 3)}

    dt = round(time.perf_counter() - t0, 3)
    choice = (raw.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    usage = raw.get("usage") or {}
    return {
        "error": None,
        "elapsed_s": dt,
        "finish_reason": choice.get("finish_reason"),
        "content": str(msg.get("content") or ""),
        "reasoning_content": str(msg.get("reasoning_content") or msg.get("reasoning") or ""),
        "tool_calls": msg.get("tool_calls") or [],
        "prompt_tokens": int(usage.get("prompt_tokens") or 0),
        "cached_tokens": int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0),
        "completion_tokens": int(usage.get("completion_tokens") or 0),
        "reasoning_tokens": int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0),
    }


def run_smoke_suite(base_url: str, model: str, api_key: str = "") -> dict[str, Any]:
    """Run four fast capability and contract probes (<60s total)."""
    checks: dict[str, dict[str, Any]] = {}
    base_sampling = {"temperature": 1.0, "top_p": 1.0, "min_p": 0.005}

    # 1. Thinking headroom floor check (tight caller max_tokens=256 vs mandatory [THINK])
    r_floor = _post_chat(
        base_url,
        {
            "model": model,
            "messages": [{"role": "user", "content": "What is 19 * 23? Reply with the integer only."}],
            "max_tokens": 2048,
            "reasoning_effort": "low",
            **base_sampling,
        },
        api_key=api_key,
    )
    checks["thinking_and_answer"] = {
        "ok": bool(
            not r_floor["error"]
            and "437" in r_floor["content"]
            and len(r_floor["reasoning_content"]) > 0
            and r_floor["finish_reason"] == "stop"
        ),
        "elapsed_s": r_floor.get("elapsed_s"),
        "finish_reason": r_floor.get("finish_reason"),
        "completion_tokens": r_floor.get("completion_tokens"),
        "has_reasoning_content": bool(r_floor.get("reasoning_content")),
        "answer_snippet": (r_floor.get("content") or "")[:80],
        "error": r_floor.get("error"),
    }

    # 2. Effort modulation check (low vs max with 2048 thinking cap)
    prompt_effort = (
        "A 3.3 V LDO powers an MCU drawing 42 mA continuous and a sensor pulsing 180 mA for 50 ms every 2 s "
        "from a 5.0 V rail. Compute average power dissipated in the LDO in mW. Show final number."
    )
    r_low = _post_chat(
        base_url,
        {
            "model": model,
            "messages": [{"role": "user", "content": prompt_effort}],
            "max_tokens": 4096,
            "reasoning_effort": "low",
            **base_sampling,
        },
        api_key=api_key,
    )
    r_max = _post_chat(
        base_url,
        {
            "model": model,
            "messages": [{"role": "user", "content": prompt_effort}],
            "max_tokens": 8192,
            "reasoning_effort": "max",
            "reasoning_budget_tokens": 2048,
            **base_sampling,
        },
        api_key=api_key,
    )
    low_tok = max(1, int(r_low.get("completion_tokens") or 1))
    max_tok = int(r_max.get("completion_tokens") or 0)
    ratio = round(max_tok / low_tok, 2)
    checks["effort_modulation"] = {
        "ok": bool(not r_low["error"] and not r_max["error"] and max_tok > low_tok),
        "low_completion_tokens": r_low.get("completion_tokens"),
        "max_completion_tokens": max_tok,
        "modulation_ratio": ratio,
        "low_elapsed_s": r_low.get("elapsed_s"),
        "max_elapsed_s": r_max.get("elapsed_s"),
        "error": r_low.get("error") or r_max.get("error"),
    }

    # 3. Turn-boundary KV prefix cache check (~4.5K token prefix + 2-turn tool continuation)
    filler = "\n".join(
        f"Log entry {i:04d}: rail_mv={3300 + (i % 7)}, status=NOMINAL, node=bench_{i % 13}"
        for i in range(220)
    )
    tool_spec = [
        {
            "type": "function",
            "function": {
                "name": "lookup_offset_mv",
                "description": "Look up calibration offset in millivolts for a calibration code.",
                "parameters": {
                    "type": "object",
                    "properties": {"code": {"type": "string"}},
                    "required": ["code"],
                },
            },
        }
    ]
    t1_msgs = [
        {
            "role": "user",
            "content": (
                f"{filler}\n\nCalibration token: CAL-BENCH-7319.\n"
                "Call lookup_offset_mv for that calibration token, then report the offset."
            ),
        }
    ]
    r_t1 = _post_chat(
        base_url,
        {
            "model": model,
            "messages": t1_msgs,
            "tools": tool_spec,
            "max_tokens": 2048,
            "reasoning_effort": "low",
            **base_sampling,
        },
        api_key=api_key,
    )
    tcs = r_t1.get("tool_calls") or []
    if not r_t1["error"] and tcs:
        tc0 = tcs[0]
        t2_msgs = [
            *t1_msgs,
            {
                "role": "assistant",
                "content": r_t1.get("content") or "",
                "reasoning_content": r_t1.get("reasoning_content") or "",
                "tool_calls": tcs,
            },
            {
                "role": "tool",
                "tool_call_id": tc0.get("id") or "call_1",
                "content": json.dumps({"code": "CAL-BENCH-7319", "offset_mv": -14.25}),
            },
        ]
        r_t2 = _post_chat(
            base_url,
            {
                "model": model,
                "messages": t2_msgs,
                "tools": tool_spec,
                "max_tokens": 2048,
                "reasoning_effort": "low",
                **base_sampling,
            },
            api_key=api_key,
        )
        ans_norm = (r_t2.get("content") or "").replace("\u2212", "-")
        checks["kv_prefix_cache_and_tool_loop"] = {
            "ok": bool(not r_t2["error"] and "-14.25" in ans_norm),
            "turn1_prompt_tokens": r_t1.get("prompt_tokens"),
            "turn2_prompt_tokens": r_t2.get("prompt_tokens"),
            "turn2_cached_tokens": r_t2.get("cached_tokens"),
            "kv_cache_active": int(r_t2.get("cached_tokens") or 0) > 0,
            "turn1_elapsed_s": r_t1.get("elapsed_s"),
            "turn2_elapsed_s": r_t2.get("elapsed_s"),
            "error": r_t2.get("error"),
        }
    else:
        checks["kv_prefix_cache_and_tool_loop"] = {
            "ok": False,
            "error": r_t1.get("error") or "Model did not emit tool_calls on Turn 1",
        }

    all_ok = all(c.get("ok") for c in checks.values())
    return {"ok": all_ok, "base_url": base_url, "model": model, "checks": checks}
