"""Anthropic /v1/messages <-> OpenAI /v1/chat/completions bridge for Claude Code."""

from __future__ import annotations

import base64
import binascii
import json
import uuid
from io import BytesIO
from typing import Any

from pypdf import PdfReader

from .contracts import ModelContract


def _extract_pdf_base64_text(b64_data: str, max_chars: int = 80_000) -> str:
    try:
        raw = base64.b64decode(b64_data)
        reader = PdfReader(BytesIO(raw))
        pages: list[str] = []
        for idx, page in enumerate(reader.pages, 1):
            text = (page.extract_text() or "").strip()
            pages.append(f"--- Page {idx} / {len(reader.pages)} ---\n{text}")
        joined = "\n\n".join(pages).strip()
        if not joined:
            return (
                f"[PDF document ({len(reader.pages)} pages): vector/raster-only PDF with no embedded text layer; "
                "rasterize pages with pdftoppm if visual inspection is needed.]"
            )
        if len(joined) > max_chars:
            raise ValueError(
                f"PDF extracted text ({len(joined)} chars) exceeds proxy inline limit ({max_chars} chars); "
                "extract targeted pages via pypdf/pdfplumber."
            )
        return f"[Extracted PDF text ({len(reader.pages)} pages)]\n{joined}"
    except ValueError:
        raise
    except (binascii.Error, OSError, KeyError, TypeError, IndexError) as exc:
        return f"[PDF extraction error: {type(exc).__name__}: {exc}]"


def anthropic_to_openai_request(
    anth_body: dict[str, Any],
    contract: ModelContract,
    upstream_model: str,
    mode: str = "optimized",
) -> dict[str, Any]:
    """Translate an Anthropic /v1/messages request into an OpenAI /v1/chat/completions payload."""
    requested = str(anth_body.get("model") or "")
    target_model = (
        contract.map_anthropic_model(requested) if mode == "optimized" else upstream_model
    )

    oa_messages: list[dict[str, Any]] = []
    system_raw = anth_body.get("system")
    if isinstance(system_raw, str) and system_raw.strip():
        oa_messages.append({"role": "system", "content": system_raw})
    elif isinstance(system_raw, list):
        sys_texts = [
            str(b.get("text") or "")
            for b in system_raw
            if isinstance(b, dict) and b.get("type") == "text"
        ]
        if any(sys_texts):
            oa_messages.append({"role": "system", "content": "\n".join(t for t in sys_texts if t)})

    for msg in anth_body.get("messages") or []:
        if not isinstance(msg, dict):
            continue
        role = msg.get("role")
        content = msg.get("content")
        if role == "user":
            if isinstance(content, str):
                oa_messages.append({"role": "user", "content": content})
                continue
            if not isinstance(content, list):
                continue
            user_parts: list[dict[str, Any]] = []
            for block in content:
                if not isinstance(block, dict):
                    continue
                btype = block.get("type")
                if btype == "tool_result":
                    if user_parts:
                        oa_messages.append({"role": "user", "content": list(user_parts)})
                        user_parts.clear()
                    tr_content = block.get("content")
                    if isinstance(tr_content, list):
                        tr_text = "\n".join(
                            str(p.get("text") or "")
                            for p in tr_content
                            if isinstance(p, dict) and p.get("type") == "text"
                        )
                    else:
                        tr_text = str(tr_content or "")
                    tool_msg: dict[str, Any] = {
                        "role": "tool",
                        "tool_call_id": str(block.get("tool_use_id") or ""),
                        "content": tr_text,
                    }
                    if block.get("is_error") is True:
                        tool_msg["is_error"] = True
                    oa_messages.append(tool_msg)
                elif btype == "text":
                    user_parts.append({"type": "text", "text": str(block.get("text") or "")})
                elif btype == "image":
                    src = block.get("source") or {}
                    if src.get("type") == "base64":
                        mime = src.get("media_type") or "image/png"
                        data = src.get("data") or ""
                        user_parts.append(
                            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{data}"}}
                        )
                    elif src.get("type") == "url" and src.get("url"):
                        user_parts.append({"type": "image_url", "image_url": {"url": src["url"]}})
                elif btype == "document":
                    src = block.get("source") or {}
                    if mode == "optimized" and src.get("media_type") == "application/pdf" and src.get("data"):
                        pdf_text = _extract_pdf_base64_text(str(src["data"]))
                        user_parts.append({"type": "text", "text": pdf_text})
                    else:
                        raise ValueError(
                            "Unsupported native application/pdf block in passthrough mode; "
                            "enable --mode optimized or extract PDF text via pypdf/pdftoppm."
                        )
            if user_parts:
                if len(user_parts) == 1 and user_parts[0].get("type") == "text":
                    oa_messages.append({"role": "user", "content": user_parts[0]["text"]})
                else:
                    oa_messages.append({"role": "user", "content": user_parts})
        elif role == "assistant":
            if isinstance(content, str):
                oa_messages.append({"role": "assistant", "content": content})
                continue
            if not isinstance(content, list):
                continue
            text_chunks: list[str] = []
            thinking_chunks: list[str] = []
            tool_calls: list[dict[str, Any]] = []
            for block in content:
                if not isinstance(block, dict):
                    continue
                btype = block.get("type")
                if btype == "text":
                    text_chunks.append(str(block.get("text") or ""))
                elif btype == "thinking":
                    thinking_chunks.append(str(block.get("thinking") or ""))
                elif btype == "tool_use":
                    tool_calls.append(
                        {
                            "id": str(block.get("id") or f"toolu_{uuid.uuid4().hex[:16]}"),
                            "type": "function",
                            "function": {
                                "name": str(block.get("name") or ""),
                                "arguments": json.dumps(block.get("input") or {}, ensure_ascii=False),
                            },
                        }
                    )
            a_msg: dict[str, Any] = {"role": "assistant", "content": "\n".join(text_chunks)}
            if thinking_chunks:
                a_msg["reasoning_content"] = "\n".join(thinking_chunks)
            if tool_calls:
                a_msg["tool_calls"] = tool_calls
            oa_messages.append(a_msg)

    oa_req: dict[str, Any] = {
        "model": target_model,
        "messages": oa_messages,
        "stream": bool(anth_body.get("stream", False)),
    }
    if anth_body.get("max_tokens") is not None:
        oa_req["max_tokens"] = int(anth_body["max_tokens"])
    if anth_body.get("temperature") is not None:
        oa_req["temperature"] = anth_body["temperature"]
    if anth_body.get("top_p") is not None:
        oa_req["top_p"] = anth_body["top_p"]

    thinking_cfg = anth_body.get("thinking")
    if isinstance(thinking_cfg, dict) and thinking_cfg.get("type") == "enabled":
        b_tok = thinking_cfg.get("budget_tokens")
        if isinstance(b_tok, int) and b_tok > 0:
            oa_req["reasoning_budget_tokens"] = b_tok
            oa_req["reasoning_effort"] = "max" if b_tok >= 8192 else ("high" if b_tok >= 2048 else "low")

    anth_tools = anth_body.get("tools")
    if isinstance(anth_tools, list) and anth_tools:
        oa_tools: list[dict[str, Any]] = []
        for t in anth_tools:
            if not isinstance(t, dict) or not t.get("name"):
                continue
            oa_tools.append(
                {
                    "type": "function",
                    "function": {
                        "name": t["name"],
                        "description": t.get("description") or "",
                        "parameters": t.get("input_schema") or {"type": "object", "properties": {}},
                    },
                }
            )
        if oa_tools:
            oa_req["tools"] = oa_tools

    return oa_req


def openai_to_anthropic_response(oa_resp: dict[str, Any], requested_model: str) -> dict[str, Any]:
    """Convert a non-streaming OpenAI chat completion JSON into an Anthropic Message object."""
    choices = oa_resp.get("choices") or []
    choice = choices[0] if choices else {}
    msg = choice.get("message") or {}
    finish = choice.get("finish_reason")

    blocks: list[dict[str, Any]] = []
    reasoning = msg.get("reasoning_content") or msg.get("reasoning")
    if isinstance(reasoning, str) and reasoning:
        blocks.append(
            {
                "type": "thinking",
                "thinking": reasoning,
                "signature": "nemochonk-reasoning",
            }
        )
    text = msg.get("content")
    if isinstance(text, str) and text:
        blocks.append({"type": "text", "text": text})

    tool_calls = msg.get("tool_calls") or []
    for tc in tool_calls:
        fn = tc.get("function") or {}
        raw_args = fn.get("arguments") or "{}"
        try:
            parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
        except (json.JSONDecodeError, TypeError):
            parsed_args = {"_raw": raw_args}
        blocks.append(
            {
                "type": "tool_use",
                "id": tc.get("id") or f"toolu_{uuid.uuid4().hex[:16]}",
                "name": fn.get("name") or "",
                "input": parsed_args if isinstance(parsed_args, dict) else {"value": parsed_args},
            }
        )

    if not blocks:
        blocks.append({"type": "text", "text": ""})

    stop_map = {
        "stop": "end_turn",
        "length": "max_tokens",
        "tool_calls": "tool_use",
    }
    stop_reason = stop_map.get(str(finish or ""), "tool_use" if tool_calls else "end_turn")
    usage = oa_resp.get("usage") or {}
    cached = int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
    prompt_tok = int(usage.get("prompt_tokens") or 0)

    return {
        "id": oa_resp.get("id") or f"msg_{uuid.uuid4().hex[:20]}",
        "type": "message",
        "role": "assistant",
        "model": requested_model,
        "content": blocks,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {
            "input_tokens": max(0, prompt_tok - cached),
            "cache_read_input_tokens": cached,
            "cache_creation_input_tokens": 0,
            "output_tokens": int(usage.get("completion_tokens") or 0),
        },
    }


def anthropic_sse_events_from_message(anth_msg: dict[str, Any]) -> list[bytes]:
    """Encode an Anthropic Message dict as a compliant Anthropic SSE event stream."""
    out: list[bytes] = []

    def emit(event: str, payload: dict[str, Any]) -> None:
        out.append(
            f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n".encode()
        )

    start_msg = {
        **anth_msg,
        "content": [],
        "stop_reason": None,
        "usage": {**anth_msg["usage"], "output_tokens": 0},
    }
    emit("message_start", {"type": "message_start", "message": start_msg})

    for idx, block in enumerate(anth_msg.get("content") or []):
        btype = block.get("type")
        if btype == "thinking":
            emit(
                "content_block_start",
                {
                    "type": "content_block_start",
                    "index": idx,
                    "content_block": {"type": "thinking", "thinking": ""},
                },
            )
            emit(
                "content_block_delta",
                {
                    "type": "content_block_delta",
                    "index": idx,
                    "delta": {"type": "thinking_delta", "thinking": block.get("thinking", "")},
                },
            )
            emit(
                "content_block_delta",
                {
                    "type": "content_block_delta",
                    "index": idx,
                    "delta": {
                        "type": "signature_delta",
                        "signature": block.get("signature", "nemochonk-reasoning"),
                    },
                },
            )
            emit("content_block_stop", {"type": "content_block_stop", "index": idx})
        elif btype == "text":
            emit(
                "content_block_start",
                {
                    "type": "content_block_start",
                    "index": idx,
                    "content_block": {"type": "text", "text": ""},
                },
            )
            emit(
                "content_block_delta",
                {
                    "type": "content_block_delta",
                    "index": idx,
                    "delta": {"type": "text_delta", "text": block.get("text", "")},
                },
            )
            emit("content_block_stop", {"type": "content_block_stop", "index": idx})
        elif btype == "tool_use":
            emit(
                "content_block_start",
                {
                    "type": "content_block_start",
                    "index": idx,
                    "content_block": {
                        "type": "tool_use",
                        "id": block["id"],
                        "name": block["name"],
                        "input": {},
                    },
                },
            )
            emit(
                "content_block_delta",
                {
                    "type": "content_block_delta",
                    "index": idx,
                    "delta": {
                        "type": "input_json_delta",
                        "partial_json": json.dumps(block.get("input") or {}, ensure_ascii=False),
                    },
                },
            )
            emit("content_block_stop", {"type": "content_block_stop", "index": idx})

    emit(
        "message_delta",
        {
            "type": "message_delta",
            "delta": {"stop_reason": anth_msg.get("stop_reason"), "stop_sequence": None},
            "usage": {"output_tokens": anth_msg["usage"]["output_tokens"]},
        },
    )
    emit("message_stop", {"type": "message_stop"})
    return out
