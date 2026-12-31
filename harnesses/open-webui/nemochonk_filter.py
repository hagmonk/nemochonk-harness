"""
title: NemoChonk Request Sanitizer, Paced Error Step-Up, Harmony Guard & Vision Geometry
author: hagmonk
description: Normalizes nemochonk-nano (Mistral 5 Nano) request parameters, bounds recoverable tool-error step-ups to <=2 rounds per user turn, steers/aborts OpenAI Harmony tool hallucinations in <=2 rounds, and upgrades image turns to high effort with EXIF normalization and source pixel dimensions for inspect_image.
required_open_webui_version: 0.14.0
version: 1.3.0
"""

import base64
import json
import re
from io import BytesIO
from typing import Any, Optional

import anyio
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field

_EFFORT_MAP = {
    "none": "low",
    "off": "low",
    "minimal": "low",
    "medium": "low",
    "xhigh": "max",
}
_UNSUPPORTED_FIELDS = ("chat_template_kwargs", "top_k")
_UPGRADE_FROM_EFFORTS = frozenset({"", "low"})
_MIN_VISION_MAX_TOKENS = 12288
_MIN_ERROR_STEP_UP_MAX_TOKENS = 16384
_PACED_ERROR_REASONING_BUDGET_TOKENS = 4096
_MAX_ERROR_STEP_UPS_PER_TURN = 2
_PIXTRAL_MAX_EDGE = 1540
_TOOL_IMAGE_PROMPT_PREFIX = "Here are the images from the tool results above."
_IMAGE_HEADER_PREFIX = "[Image "
_PLAIN_ERROR_PREFIXES = (
    "Error:",
    "Tool error:",
    "Exception:",
    "Traceback (most recent call last):",
    "Failed to ",
    "MCP error",
    "ValidationError",
    "HTTP Error ",
)
_UNRECOVERABLE_TOOL_ERROR_SUBSTRINGS = (
    "is not available",
    "unknown tool",
    "tool not found",
    "not in the available tools",
)
_HARMONY_PATTERNS = (
    re.compile(r"to\s*=\s*(?:functions|multi_tool_use)\s*\.", re.IGNORECASE),
    re.compile(r"###\s*Target channels", re.IGNORECASE),
    re.compile(r"multi_tool_use\.parallel", re.IGNORECASE),
)
_HARMONY_GUARD_MARKER = "[Tool guardrail:"
_HARMONY_RECOVERY_NOTE = (
    "[Tool guardrail: OpenAI Harmony recipient/template syntax (`to=functions.*`, "
    "`multi_tool_use.parallel`, `### Target channels`) is invalid on Mistral 5 and is not a tool call. "
    "Invoke only tools declared in your active tool list, or answer the user directly in plain text "
    "if the tool you want is unavailable.]"
)
_HARMONY_ABORT_NOTE = (
    "[Tool guardrail: Stopped repeated OpenAI Harmony tool-syntax hallucination. "
    "Tool calling is disabled for this final recovery step; answer the user's request directly "
    "in plain text and state clearly if an external tool is unavailable.]"
)
_RASTER_FORMATS = (
    "JPEG", "MPO", "PNG", "WEBP", "GIF", "TIFF", "BMP", "AVIF", "ICO", "JPEG2000", "PPM",
)
_workers = anyio.CapacityLimiter(2)


def _extract_model_ids(body: dict, model: Optional[dict]) -> set[str]:
    ids: set[str] = set()
    req_model = str(body.get("model") or "").strip()
    if req_model:
        ids.add(req_model)
    if isinstance(model, dict):
        mid = str(model.get("id") or "").strip()
        if mid:
            ids.add(mid)
        info = model.get("info")
        if isinstance(info, dict):
            for candidate in (
                info.get("base_model_id"),
                (info.get("meta") or {}).get("base_model_id")
                if isinstance(info.get("meta"), dict)
                else None,
            ):
                if candidate:
                    ids.add(str(candidate).strip())
    return ids


def _extract_model_params(model: Optional[dict]) -> dict[str, Any]:
    if not isinstance(model, dict):
        return {}
    info = model.get("info")
    if not isinstance(info, dict):
        return {}
    params = info.get("params")
    if isinstance(params, dict):
        return params
    if hasattr(params, "model_dump"):
        try:
            dumped = params.model_dump()
            return dumped if isinstance(dumped, dict) else {}
        except Exception:
            return {}
    return {}


def _is_task_request(body: dict, model: Optional[dict], metadata: Optional[dict], task_id: str) -> bool:
    if any(isinstance(meta, dict) and meta.get("task") for meta in (metadata, body.get("metadata"))):
        return True
    if str(body.get("model") or "").strip() == task_id:
        return True
    if isinstance(model, dict) and str(model.get("id") or "").strip() == task_id:
        return True
    return False


def _normalize_effort(raw: Any) -> str:
    val = str(raw or "").strip().lower()
    return _EFFORT_MAP.get(val, val)


def _sanitize_nemochonk_fields(body: dict) -> Optional[dict]:
    raw_effort = body.get("reasoning_effort")
    effort_needs_map = False
    mapped_effort = ""
    if raw_effort is not None:
        raw_str = str(raw_effort).strip()
        mapped_effort = _normalize_effort(raw_str)
        effort_needs_map = bool(raw_str) and mapped_effort != raw_str

    has_unsupported = any(field in body for field in _UNSUPPORTED_FIELDS)
    if not has_unsupported and not effort_needs_map:
        return None

    out = {k: v for k, v in body.items() if k not in _UNSUPPORTED_FIELDS}
    if effort_needs_map:
        out["reasoning_effort"] = mapped_effort
    return out


def _has_tool(body: dict, tool_name: str) -> bool:
    tools = body.get("tools")
    if not isinstance(tools, list):
        return False
    for spec in tools:
        if not isinstance(spec, dict):
            continue
        fn = spec.get("function")
        name = fn.get("name") if isinstance(fn, dict) else spec.get("name")
        if name == tool_name:
            return True
    return False


def _is_tool_result_image_message(content: Any) -> bool:
    if not isinstance(content, list):
        return False
    for part in content:
        if isinstance(part, dict) and part.get("type") == "text":
            text = part.get("text")
            if isinstance(text, str) and text.startswith(_TOOL_IMAGE_PROMPT_PREFIX):
                return True
    return False


def _already_has_image_header(content: list[Any]) -> bool:
    for part in content:
        if isinstance(part, dict) and part.get("type") == "text":
            text = part.get("text")
            if isinstance(text, str) and _IMAGE_HEADER_PREFIX in text:
                return True
    return False


def _extract_tool_text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        chunks: list[str] = []
        for part in content:
            if isinstance(part, str):
                chunks.append(part)
            elif isinstance(part, dict):
                val = part.get("text") if part.get("type") == "text" else part.get("content")
                if isinstance(val, str):
                    chunks.append(val)
        return "\n".join(chunks).strip()
    if isinstance(content, dict):
        return json.dumps(content, ensure_ascii=False)
    return ""


def _is_unrecoverable_missing_tool_text(text: str) -> bool:
    lower = text.lower()
    return any(needle in lower for needle in _UNRECOVERABLE_TOOL_ERROR_SUBSTRINGS)


def _is_tool_error_message(msg: dict) -> bool:
    text = _extract_tool_text(msg.get("content"))
    if text and _is_unrecoverable_missing_tool_text(text):
        return False
    if msg.get("is_error") is True or msg.get("isError") is True or msg.get("status") == "error":
        return True
    if not text:
        return False
    if text.startswith("{"):
        try:
            parsed = json.loads(text)
        except Exception:
            parsed = None
        if isinstance(parsed, dict):
            err_val = parsed.get("error") or parsed.get("message")
            if isinstance(err_val, str) and _is_unrecoverable_missing_tool_text(err_val):
                return False
            if (
                parsed.get("isError") is True
                or parsed.get("is_error") is True
                or parsed.get("status") == "error"
                or bool(parsed.get("error"))
            ):
                return True
            stderr = parsed.get("stderr")
            if isinstance(stderr, str) and "Traceback (most recent call last):" in stderr:
                return True
            return False
    return text.startswith(_PLAIN_ERROR_PREFIXES)


def _find_last_real_user_index(messages: list[Any]) -> int:
    for idx in range(len(messages) - 1, -1, -1):
        msg = messages[idx]
        if not isinstance(msg, dict) or msg.get("role") != "user":
            continue
        if _is_tool_result_image_message(msg.get("content")):
            continue
        return idx
    return -1


def _assistant_has_harmony_hallucination(msg: dict) -> bool:
    for key in ("reasoning_content", "reasoning", "content"):
        val = msg.get(key)
        if isinstance(val, str) and any(p.search(val) for p in _HARMONY_PATTERNS):
            return True
    return False


def _analyze_turn_harmony(messages: list[Any]) -> tuple[int, int]:
    last_real_user_idx = _find_last_real_user_index(messages)
    if last_real_user_idx < 0:
        return 0, -1

    harmony_rounds = 0
    latest_assistant_had_harmony = False
    last_role = "user"
    last_tool_idx = -1

    for idx in range(last_real_user_idx + 1, len(messages)):
        msg = messages[idx]
        if not isinstance(msg, dict):
            continue
        role = str(msg.get("role") or "")
        if role == "assistant":
            latest_assistant_had_harmony = _assistant_has_harmony_hallucination(msg)
            if latest_assistant_had_harmony:
                harmony_rounds += 1
            last_role = "assistant"
        elif role == "tool":
            last_role = "tool"
            last_tool_idx = idx

    if last_role != "tool" or not latest_assistant_had_harmony or last_tool_idx < 0:
        return 0, -1
    return harmony_rounds, last_tool_idx


def _append_note_to_tool_message(msg: dict, note: str) -> tuple[dict, bool]:
    content = msg.get("content")
    if isinstance(content, str):
        if _HARMONY_GUARD_MARKER in content:
            return msg, False
        sep = "\n\n" if content.strip() else ""
        return {**msg, "content": f"{content}{sep}{note}"}, True
    if isinstance(content, list):
        for part in content:
            if isinstance(part, dict) and isinstance(part.get("text"), str) and _HARMONY_GUARD_MARKER in part["text"]:
                return msg, False
        return {**msg, "content": [*content, {"type": "text", "text": note}]}, True
    return msg, False


def _should_step_up_for_tool_error(messages: list[Any]) -> bool:
    last_real_user_idx = _find_last_real_user_index(messages)
    if last_real_user_idx < 0:
        return False

    rounds: list[list[dict]] = []
    last_role = "user"
    for msg in messages[last_real_user_idx + 1 :]:
        if not isinstance(msg, dict):
            continue
        role = str(msg.get("role") or "")
        if role == "assistant":
            rounds.append([])
            last_role = "assistant"
        elif role == "tool":
            if not rounds:
                rounds.append([])
            rounds[-1].append(msg)
            last_role = "tool"

    if not rounds or last_role != "tool" or not rounds[-1]:
        return False

    if not any(_is_tool_error_message(m) for m in rounds[-1]):
        return False

    error_rounds = sum(1 for tr in rounds if any(_is_tool_error_message(m) for m in tr))
    return error_rounds <= _MAX_ERROR_STEP_UPS_PER_TURN


def _inspect_and_normalize_data_url(url: str) -> tuple[str, Optional[tuple[int, int]]]:
    header, sep, encoded = url.partition(",")
    if not sep or not header.lower().endswith(";base64"):
        return url, None
    try:
        data = base64.b64decode(encoded)
    except Exception:
        return url, None
    if data.startswith(b"\xff\xd8") and not data.endswith(b"\xff\xd9"):
        data += b"\xff\xd9"
    try:
        source = Image.open(BytesIO(data))
    except (UnidentifiedImageError, OSError):
        return url, None
    with source:
        orientation = source.getexif().get(274)
        if orientation in (None, 1) or source.format not in _RASTER_FORMATS:
            return url, source.size
        upright = ImageOps.exif_transpose(source)
        size = upright.size
        mode = "RGBA" if upright.has_transparency_data else "RGB"
        pixels = upright if upright.mode == mode else upright.convert(mode)
        output = BytesIO()
        if mode == "RGB":
            pixels.save(output, "JPEG", quality=95, subsampling=0)
            mime = "image/jpeg"
        else:
            pixels.save(output, "PNG", compress_level=1)
            mime = "image/png"
        normalized = f"data:{mime};base64," + base64.b64encode(output.getbuffer()).decode("ascii")
        return normalized, size


def _format_image_header(index: int, width: int, height: int, has_inspect_tool: bool) -> str:
    if not has_inspect_tool:
        return ""
    if max(width, height) > _PIXTRAL_MAX_EDGE:
        return (
            f"[Image {index}: {width}x{height} px (overview downscaled to <={_PIXTRAL_MAX_EDGE} px; "
            f"use inspect_image(box=[x1,y1,x2,y2], rotate=0|90|180|270, image_index={index}) "
            f"to zoom/upright small, dense, or inverted markings at full resolution)]"
        )
    return (
        f"[Image {index}: {width}x{height} px ("
        f"use inspect_image(box=[x1,y1,x2,y2], rotate=0|90|180|270, image_index={index}) "
        f"to zoom or rotate small, dense, or inverted markings)]"
    )


def _ensure_max_tokens_floor(out: dict, body: dict, model_params: dict[str, Any], floor: int) -> None:
    raw_max = body.get("max_tokens") if body.get("max_tokens") is not None else model_params.get("max_tokens")
    try:
        max_tok = int(raw_max) if raw_max is not None else 0
    except (TypeError, ValueError):
        max_tok = 0
    if max_tok < floor:
        out["max_tokens"] = floor


class Filter:
    class Valves(BaseModel):
        priority: int = Field(default=10, description="Filter priority on outgoing nemochonk requests.")
        model_prefix: str = Field(
            default="nemochonk-nano",
            description="Apply filter to models whose ID or base_model_id starts with this prefix (or contains NemoChonk-Nano).",
        )
        task_model_id: str = Field(
            default="nemochonk-nano-task",
            description="Internal UI title/tag preset ID that bypasses vision/step-up rewriting.",
        )

    def __init__(self):
        self.valves = self.Valves()

    def _matches_model(self, body: dict, model: Optional[dict]) -> bool:
        ids = _extract_model_ids(body, model)
        prefix = self.valves.model_prefix.strip().lower()
        for mid in ids:
            low = mid.lower()
            if low.startswith(prefix) or "nemochonk-nano" in low or "mistral-5-nano" in low:
                return True
        return False

    async def request(
        self,
        body: dict,
        __model__: Optional[dict] = None,
        __metadata__: Optional[dict] = None,
    ) -> dict:
        if not isinstance(body, dict) or not self._matches_model(body, __model__):
            return body

        sanitized = _sanitize_nemochonk_fields(body)
        if _is_task_request(body, __model__, __metadata__, self.valves.task_model_id):
            return sanitized if sanitized is not None else body

        messages = body.get("messages")
        if not isinstance(messages, list) or not messages:
            return sanitized if sanitized is not None else body

        has_inspect_tool = _has_tool(body, "inspect_image")
        has_any_image = False
        messages_changed = False
        next_user_image_index = 0
        new_messages = list(messages)

        for msg_idx, message in enumerate(messages):
            if not isinstance(message, dict):
                continue
            content = message.get("content")
            if not isinstance(content, list):
                continue

            image_positions = [
                pos
                for pos, part in enumerate(content)
                if isinstance(part, dict) and part.get("type") in ("image_url", "input_image")
            ]
            if not image_positions:
                continue

            has_any_image = True
            is_user_attachment_msg = (
                message.get("role") == "user" and not _is_tool_result_image_message(content)
            )
            new_parts = list(content)
            part_changed = False
            headers_for_msg: list[str] = []

            for pos in image_positions:
                part = content[pos]
                image = part.get("image_url")
                url = image.get("url") if isinstance(image, dict) else image
                dims: Optional[tuple[int, int]] = None
                if isinstance(url, str) and url.startswith("data:image/"):
                    norm_url, dims = await anyio.to_thread.run_sync(
                        _inspect_and_normalize_data_url, url, limiter=_workers
                    )
                    if norm_url != url:
                        replacement = {**image, "url": norm_url} if isinstance(image, dict) else norm_url
                        new_parts[pos] = {**part, "image_url": replacement}
                        part_changed = True

                if is_user_attachment_msg:
                    img_index = next_user_image_index
                    next_user_image_index += 1
                    if dims is not None:
                        hdr = _format_image_header(img_index, dims[0], dims[1], has_inspect_tool)
                        if hdr:
                            headers_for_msg.append(hdr)

            if headers_for_msg and not _already_has_image_header(content):
                header_block = "\n".join(headers_for_msg)
                injected = False
                for pos, part in enumerate(new_parts):
                    if isinstance(part, dict) and part.get("type") == "text":
                        existing_text = str(part.get("text") or "")
                        merged = f"{header_block}\n{existing_text}" if existing_text else header_block
                        new_parts[pos] = {**part, "text": merged}
                        injected = True
                        break
                if not injected:
                    new_parts.insert(0, {"type": "text", "text": header_block})
                part_changed = True

            if part_changed:
                new_messages[msg_idx] = {**message, "content": new_parts}
                messages_changed = True

        model_params = _extract_model_params(__model__)
        req_effort = _normalize_effort(body.get("reasoning_effort"))
        preset_effort = _normalize_effort(model_params.get("reasoning_effort"))
        effective_effort = req_effort or preset_effort

        harmony_rounds, harmony_tool_idx = _analyze_turn_harmony(messages)
        harmony_abort = harmony_rounds >= 2
        if harmony_rounds > 0 and 0 <= harmony_tool_idx < len(new_messages):
            note = _HARMONY_ABORT_NOTE if harmony_abort else _HARMONY_RECOVERY_NOTE
            updated_tool_msg, note_added = _append_note_to_tool_message(
                new_messages[harmony_tool_idx], note
            )
            if note_added:
                new_messages[harmony_tool_idx] = updated_tool_msg
                messages_changed = True

        error_step_up = (
            harmony_rounds == 0
            and effective_effort != "max"
            and _should_step_up_for_tool_error(messages)
        )

        if not has_any_image and not error_step_up and not messages_changed and not harmony_abort:
            return sanitized if sanitized is not None else body

        out = sanitized if sanitized is not None else {
            k: v for k, v in body.items() if k not in _UNSUPPORTED_FIELDS
        }
        if messages_changed:
            out["messages"] = new_messages
        if harmony_abort:
            out["tool_choice"] = "none"

        if error_step_up:
            out["reasoning_effort"] = "max"
            if out.get("reasoning_budget_tokens") is None:
                out["reasoning_budget_tokens"] = _PACED_ERROR_REASONING_BUDGET_TOKENS
            _ensure_max_tokens_floor(out, body, model_params, _MIN_ERROR_STEP_UP_MAX_TOKENS)
            return out

        if has_any_image:
            if effective_effort in _UPGRADE_FROM_EFFORTS:
                out["reasoning_effort"] = "high"
            elif effective_effort:
                out["reasoning_effort"] = effective_effort
            _ensure_max_tokens_floor(out, body, model_params, _MIN_VISION_MAX_TOKENS)
        return out
