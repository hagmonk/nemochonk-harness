"""Shared harness for the public Spec v1 agentic reliability battery.

Uses standard OPENAI_BASE_URL / OPENAI_API_KEY / NEMOCHONK_MODEL environment
variables with zero external service or private gateway dependencies.
"""

from __future__ import annotations

import json
import os
import re
import time

import jsonschema
from openai import OpenAI

from .tools import TOOL_DEFS

SPEC_VERSION = "1"

MAX_TOKENS_DEFAULT = 4096
MAX_TOKENS_TEST3 = 8192
MAX_TOKENS_TEST5 = 2048

TURN_CAP = {"test1": 10, "test1b": 10, "test4": 12}

_SCHEMA_VALIDATOR = jsonschema.Draft7Validator


def resolve_api_key() -> str:
    return (
        os.environ.get("OPENAI_API_KEY")
        or os.environ.get("NEMOCHONK_API_KEY")
        or "local"
    )


def make_client(target) -> OpenAI:
    return OpenAI(
        base_url=target.base_url,
        api_key=resolve_api_key(),
        timeout=target.request_timeout_s,
        max_retries=2,
    )


def verify_model(client, model: str) -> dict:
    models = client.models.list()
    ids = [m.id for m in models.data]
    return {
        "requested_model": model,
        "served_models_count": len(ids),
        "model_present": model in ids,
        "served_models": ids,
    }


def extract_json(text: str):
    t = (text or "").strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if fence:
        t = fence.group(1).strip()
    start = t.find("{")
    end = t.rfind("}")
    if start != -1 and end > start:
        t = t[start : end + 1]
    return json.loads(t)


def validate_tool_call(tc) -> tuple[bool, str | None]:
    name = tc.function.name
    schema = TOOL_DEFS.get(name, {}).get("schema")
    if schema is None:
        return False, f"unknown tool: {name}"
    raw = tc.function.arguments or "{}"
    try:
        args = json.loads(raw)
    except json.JSONDecodeError as e:
        return False, f"unparseable arguments: {e}"
    errors = sorted(_SCHEMA_VALIDATOR(schema).iter_errors(args), key=lambda e: list(e.path))
    if errors:
        first = errors[0]
        where = ".".join(str(p) for p in first.path) or "<root>"
        return False, f"schema violation at {where}: {first.message}"
    return True, None


def sanitize_assistant_message(target, msg, reasoning: str | None) -> dict:
    m: dict = {"role": "assistant", "content": msg.content if msg.content is not None else ""}
    if msg.tool_calls:
        m["tool_calls"] = [
            {
                "id": t.id,
                "type": "function",
                "function": {"name": t.function.name, "arguments": t.function.arguments},
            }
            for t in msg.tool_calls
        ]
    if target.preserve_reasoning and reasoning:
        m["reasoning_content"] = reasoning
    return m


def openai_tools(names):
    from .tools import openai_tools as _ot

    return _ot(names)


def run_loop(
    target,
    client,
    messages,
    tool_impls: dict,
    *,
    test: str,
    label: str,
    effort: str,
    max_turns: int,
    max_tokens: int,
    temperature: float | None = None,
    record_final: bool = True,
):
    temp = target.temperature if temperature is None else temperature
    extra_body = dict(target.extra_body)
    if target.effort_map is not None:
        extra_body.update(target.effort_map(effort))

    transcript = {
        "test": test,
        "label": label,
        "effort": effort,
        "temperature": temp,
        "top_p": target.top_p,
        "extra_body": extra_body,
        "max_tokens": max_tokens,
        "max_turns": max_turns,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "turns": [],
        "tool_events": [],
        "wall_ms": None,
        "capped": False,
        "empty_content_turn_failure": None,
        "errors": [],
    }
    t_start = time.monotonic()
    final_content = None
    final_reasoning = None

    for turn in range(1, max_turns + 1):
        try:
            kwargs: dict = dict(
                model=target.model,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temp,
                top_p=target.top_p,
                extra_body=extra_body or None,
            )
            if tool_impls:
                kwargs["tools"] = openai_tools(list(tool_impls.keys()))
                kwargs["tool_choice"] = "auto"
            t0 = time.monotonic()
            resp = client.chat.completions.create(**kwargs)
            latency_ms = round((time.monotonic() - t0) * 1000)
        except Exception as e:
            transcript["errors"].append({"turn": turn, "error": f"{type(e).__name__}: {e}"})
            break

        choice = resp.choices[0]
        msg = choice.message
        finish = choice.finish_reason
        usage = resp.usage.model_dump() if resp.usage else None
        reasoning = getattr(msg, "reasoning_content", None) or getattr(msg, "reasoning", None)
        content = msg.content or ""
        tool_calls = list(msg.tool_calls or [])

        rec: dict = {
            "turn": turn,
            "content": content,
            "reasoning": reasoning,
            "finish_reason": finish,
            "latency_ms": latency_ms,
            "usage": usage,
            "tool_calls": [],
        }
        transcript["turns"].append(rec)

        if finish == "length" and not content and not tool_calls:
            transcript["empty_content_turn_failure"] = {
                "turn": turn,
                "reasoning": reasoning,
                "usage": usage,
            }
            break

        if tool_calls:
            tool_msgs = []
            for tc in tool_calls:
                valid, err = validate_tool_call(tc)
                rec["tool_calls"].append(
                    {
                        "id": tc.id,
                        "name": tc.function.name,
                        "arguments_raw": tc.function.arguments,
                        "valid": valid,
                        "validation_error": err,
                    }
                )
                if valid:
                    try:
                        args = json.loads(tc.function.arguments or "{}")
                        result = tool_impls[tc.function.name](args)
                    except Exception as e:
                        result = json.dumps({"error": f"tool crashed: {type(e).__name__}: {e}"})
                else:
                    result = json.dumps({"error": "invalid arguments", "detail": err})
                transcript["tool_events"].append(
                    {
                        "turn": turn,
                        "name": tc.function.name,
                        "arguments_raw": tc.function.arguments,
                        "valid": valid,
                        "result": result,
                    }
                )
                tool_msgs.append({"role": "tool", "tool_call_id": tc.id, "content": result})
            messages.append(sanitize_assistant_message(target, msg, reasoning))
            messages.extend(tool_msgs)
            continue

        final_content = content
        final_reasoning = reasoning
        transcript["turns"][-1]["is_final"] = True
        break
    else:
        transcript["capped"] = True

    transcript["wall_ms"] = round((time.monotonic() - t_start) * 1000)
    transcript["final_content"] = final_content
    transcript["final_reasoning"] = final_reasoning
    return transcript, {}


def save_transcript(transcript, results_dir, filename):
    os.makedirs(results_dir, exist_ok=True)
    path = os.path.join(results_dir, filename)
    if os.path.exists(path):
        stem, ext = os.path.splitext(filename)
        stamp = time.strftime("%Y%m%dT%H%M:%SZ", time.gmtime(os.path.getmtime(path)))
        aside = os.path.join(results_dir, f"{stem}.prev-{stamp}{ext}")
        n = 1
        while os.path.exists(aside):
            n += 1
            aside = os.path.join(results_dir, f"{stem}.prev-{stamp}-{n}{ext}")
        os.replace(path, aside)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(transcript, f, indent=2, ensure_ascii=False)
    return path
