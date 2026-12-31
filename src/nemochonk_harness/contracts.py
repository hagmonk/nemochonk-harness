"""Model contract loader, Tekken v15 prompt-head hashing, and wire normalization."""

from __future__ import annotations

import base64
import binascii
import copy
import hashlib
import json
import re
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps, UnidentifiedImageError

REPO_ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = REPO_ROOT / "models"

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

_HARMONY_GUARD_MARKER = "[Tool guardrail:"
_HARMONY_RECOVERY_NOTE = (
    "[Tool guardrail: OpenAI Harmony recipient/template syntax (`to=functions.*`, "
    "`multi_tool_use.parallel`, `### Target channels`) is invalid on Mistral 5 and is not a tool call. "
    "Invoke only tools declared in your active tool list, or answer directly in plain text "
    "if the tool you want is unavailable.]"
)
_HARMONY_ABORT_NOTE = (
    "[Tool guardrail: Stopped repeated OpenAI Harmony tool-syntax hallucination. "
    "Tool calling is disabled for this final recovery step; answer the user's request directly "
    "in plain text and state clearly if an external tool is unavailable.]"
)
_RASTER_FORMATS = (
    "JPEG",
    "MPO",
    "PNG",
    "WEBP",
    "GIF",
    "TIFF",
    "BMP",
    "AVIF",
    "ICO",
    "JPEG2000",
    "PPM",
)


@dataclass(frozen=True)
class NormalizationAction:
    applied: list[str] = field(default_factory=list)
    virtual_target: str | None = None
    harmony_strikes: int = 0
    error_step_up: bool = False
    vision_upgraded: bool = False


class ModelContract:
    """Loaded JSON contract for a NemoChonk model variant."""

    def __init__(self, raw: dict[str, Any]):
        self.raw = raw
        self.model_id: str = str(raw["model_id"])
        self.sampling: dict[str, Any] = dict(raw.get("sampling") or {})
        self.reasoning: dict[str, Any] = dict(raw.get("reasoning") or {})
        self.architecture: dict[str, Any] = dict(raw.get("architecture") or {})
        self.guardrails: dict[str, Any] = dict(raw.get("guardrails") or {})
        self.virtual_targets: dict[str, dict[str, Any]] = dict(raw.get("virtual_targets") or {})
        self.anthropic_tier_map: dict[str, str] = dict(raw.get("anthropic_tier_map") or {})
        self.effort_map: dict[str, str] = {
            str(k).lower(): str(v) for k, v in (self.reasoning.get("effort_map") or {}).items()
        }
        self.unsupported_fields: tuple[str, ...] = tuple(
            self.sampling.get("unsupported_fields") or ()
        )
        self.harmony_regexes: tuple[re.Pattern[str], ...] = tuple(
            re.compile(pat, re.IGNORECASE)
            for pat in (self.guardrails.get("harmony_patterns") or ())
        )
        self.unrecoverable_substrings: tuple[str, ...] = tuple(
            s.lower() for s in (self.guardrails.get("unrecoverable_tool_error_substrings") or ())
        )
        self.max_harmony_strikes: int = int(self.guardrails.get("max_harmony_strikes", 2))
        self.max_error_step_ups: int = int(
            self.guardrails.get("max_error_step_ups_per_user_turn", 2)
        )
        self.min_thinking_headroom: int = int(
            self.reasoning.get("min_thinking_headroom_tokens", 2048)
        )
        self.max_output_cap: int = int(
            self.architecture.get("max_output_tokens_cap", 32768)
        )
        self.pixtral_max_edge: int = int(
            self.architecture.get("vision_overview_max_edge_px", 1540)
        )

    @classmethod
    def load(cls, model_id: str = "nemochonk-nano", models_dir: Path | None = None) -> ModelContract:
        base = models_dir or MODELS_DIR
        path = base / model_id / "contract.json"
        if not path.exists():
            raise FileNotFoundError(f"Model contract not found: {path}")
        return cls(json.loads(path.read_text(encoding="utf-8")))

    def contains_harmony(self, text: str | None) -> bool:
        if not text:
            return False
        return any(rx.search(text) for rx in self.harmony_regexes)

    def map_anthropic_model(self, requested_model: str) -> str:
        lower = requested_model.lower()
        for tier, target in self.anthropic_tier_map.items():
            if tier in lower:
                return target
        if requested_model in self.virtual_targets:
            return requested_model
        return "nemochonk-paced"


def compute_prompt_head_hash(body: dict[str, Any]) -> str:
    """Hash the Tekken v15 prompt head: system prompt + tools[] + reasoning_effort.

    On Mistral 5 (`InstructTokenizerV15`), any mutation in system messages, tools[],
    or reasoning_effort invalidates 100% of the conversation KV prefix from token 0.
    """
    messages = body.get("messages") if isinstance(body.get("messages"), list) else []
    sys_parts: list[Any] = []
    for msg in messages:
        if isinstance(msg, dict) and msg.get("role") in ("system", "developer"):
            sys_parts.append(msg.get("content"))
        elif isinstance(msg, dict) and msg.get("role") in ("user", "assistant"):
            break
    head_obj = {
        "system": sys_parts,
        "tools": body.get("tools") or [],
        "reasoning_effort": body.get("reasoning_effort"),
    }
    encoded = json.dumps(head_obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(encoded).hexdigest()[:16]


def _extract_msg_text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                val = item.get("text") if item.get("type") == "text" else item.get("content")
                if isinstance(val, str):
                    parts.append(val)
        return "\n".join(parts).strip()
    if isinstance(content, dict):
        return json.dumps(content, ensure_ascii=False)
    return ""


def _find_last_user_index(messages: list[Any]) -> int:
    for idx in range(len(messages) - 1, -1, -1):
        msg = messages[idx]
        if isinstance(msg, dict) and msg.get("role") == "user":
            return idx
    return -1


def analyze_harmony_rounds(messages: list[Any], contract: ModelContract) -> tuple[int, int]:
    """Return (harmony_strike_count, trailing_tool_idx) when latest completed round emitted Harmony."""
    last_user = _find_last_user_index(messages)
    if last_user < 0:
        return 0, -1

    strikes = 0
    latest_had_harmony = False
    last_role = "user"
    last_tool_idx = -1

    for idx in range(last_user + 1, len(messages)):
        msg = messages[idx]
        if not isinstance(msg, dict):
            continue
        role = str(msg.get("role") or "")
        if role == "assistant":
            latest_had_harmony = any(
                contract.contains_harmony(msg.get(field_name))
                for field_name in ("reasoning_content", "reasoning", "content")
                if isinstance(msg.get(field_name), str)
            )
            if latest_had_harmony:
                strikes += 1
            last_role = "assistant"
        elif role == "tool":
            last_role = "tool"
            last_tool_idx = idx

    if last_role != "tool" or not latest_had_harmony or last_tool_idx < 0:
        return 0, -1
    return strikes, last_tool_idx


def _is_recoverable_tool_error(msg: dict[str, Any], contract: ModelContract) -> bool:
    text = _extract_msg_text(msg.get("content"))
    lower = text.lower()
    if text and any(sub in lower for sub in contract.unrecoverable_substrings):
        return False
    if msg.get("is_error") is True or msg.get("isError") is True or msg.get("status") == "error":
        return True
    if not text:
        return False
    if text.startswith("{"):
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, dict):
            err_val = parsed.get("error") or parsed.get("message")
            if isinstance(err_val, str) and any(
                sub in err_val.lower() for sub in contract.unrecoverable_substrings
            ):
                return False
            if (
                parsed.get("isError") is True
                or parsed.get("is_error") is True
                or parsed.get("status") == "error"
                or bool(parsed.get("error"))
            ):
                return True
            stderr = parsed.get("stderr")
            return bool(isinstance(stderr, str) and "Traceback (most recent call last):" in stderr)
    return text.startswith(_PLAIN_ERROR_PREFIXES)


def should_step_up_for_tool_error(messages: list[Any], contract: ModelContract) -> bool:
    last_user = _find_last_user_index(messages)
    if last_user < 0:
        return False
    rounds: list[list[dict[str, Any]]] = []
    last_role = "user"
    for msg in messages[last_user + 1 :]:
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
    if not any(_is_recoverable_tool_error(m, contract) for m in rounds[-1]):
        return False
    err_rounds = sum(
        1 for tr in rounds if any(_is_recoverable_tool_error(m, contract) for m in tr)
    )
    return err_rounds <= contract.max_error_step_ups


def _append_guard_note(msg: dict[str, Any], note: str) -> tuple[dict[str, Any], bool]:
    content = msg.get("content")
    if isinstance(content, str):
        if _HARMONY_GUARD_MARKER in content:
            return msg, False
        sep = "\n\n" if content.strip() else ""
        return {**msg, "content": f"{content}{sep}{note}"}, True
    if isinstance(content, list):
        for part in content:
            if (
                isinstance(part, dict)
                and isinstance(part.get("text"), str)
                and _HARMONY_GUARD_MARKER in part["text"]
            ):
                return msg, False
        return {**msg, "content": [*content, {"type": "text", "text": note}]}, True
    return msg, False


def _normalize_data_url_image(url: str) -> tuple[str, tuple[int, int] | None]:
    header, sep, encoded = url.partition(",")
    if not sep or not header.lower().endswith(";base64"):
        return url, None
    try:
        data = base64.b64decode(encoded)
    except (binascii.Error, ValueError):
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
        out_buf = BytesIO()
        if mode == "RGB":
            pixels.save(out_buf, "JPEG", quality=95, subsampling=0)
            mime = "image/jpeg"
        else:
            pixels.save(out_buf, "PNG", compress_level=1)
            mime = "image/png"
        norm = f"data:{mime};base64," + base64.b64encode(out_buf.getbuffer()).decode("ascii")
        return norm, size


def _has_tool(body: dict[str, Any], name: str) -> bool:
    tools = body.get("tools")
    if not isinstance(tools, list):
        return False
    for spec in tools:
        if not isinstance(spec, dict):
            continue
        fn = spec.get("function")
        fn_name = fn.get("name") if isinstance(fn, dict) else spec.get("name")
        if fn_name == name:
            return True
    return False


def normalize_openai_chat_request(
    body: dict[str, Any],
    contract: ModelContract,
    upstream_model: str,
    mode: str = "optimized",
) -> tuple[dict[str, Any], NormalizationAction]:
    """Normalize (or passthrough) an OpenAI /v1/chat/completions request body.

    In ``passthrough-telemetry`` mode, ZERO sampling, effort, message, or budget
    fields are modified; only ``model`` is pointed to ``upstream_model`` when a
    virtual target alias was sent so the upstream server does not 404.
    """
    requested_model = str(body.get("model") or "").strip()
    virtual_cfg = contract.virtual_targets.get(requested_model)

    if mode == "passthrough-telemetry":
        if virtual_cfg is not None and requested_model != upstream_model:
            out = {**body, "model": upstream_model}
            return out, NormalizationAction(
                applied=["rewrite_virtual_model_id_only"], virtual_target=requested_model
            )
        return body, NormalizationAction()

    out = copy.copy(body)
    applied: list[str] = []

    # 1. Rewrite virtual target -> upstream model & apply virtual defaults
    if virtual_cfg is not None:
        out["model"] = upstream_model
        applied.append(f"virtual_target:{requested_model}")
    elif not requested_model:
        out["model"] = upstream_model
        applied.append("default_upstream_model")

    # 2. Strip unsupported fields
    for bad_field in contract.unsupported_fields:
        if bad_field in out:
            del out[bad_field]
            applied.append(f"strip:{bad_field}")

    # 3. Enforce Mistral 5 Nano sampling contract when missing or out-of-contract
    for samp_key in ("temperature", "top_p", "min_p"):
        target_val = contract.sampling.get(samp_key)
        if target_val is not None and out.get(samp_key) != target_val:
            out[samp_key] = target_val
            applied.append(f"sampling:{samp_key}={target_val}")

    # 4. Normalize reasoning_effort
    raw_effort = out.get("reasoning_effort")
    if raw_effort is not None:
        norm_effort = contract.effort_map.get(str(raw_effort).strip().lower(), str(raw_effort).strip().lower())
        if norm_effort != raw_effort:
            out["reasoning_effort"] = norm_effort
            applied.append(f"effort_map:{raw_effort}->{norm_effort}")
    elif virtual_cfg and virtual_cfg.get("reasoning_effort"):
        out["reasoning_effort"] = virtual_cfg["reasoning_effort"]
        applied.append(f"target_effort:{virtual_cfg['reasoning_effort']}")

    # 5. Apply virtual target reasoning_budget_tokens when caller didn't override
    if (
        virtual_cfg
        and virtual_cfg.get("reasoning_budget_tokens") is not None
        and out.get("reasoning_budget_tokens") is None
    ):
        out["reasoning_budget_tokens"] = int(virtual_cfg["reasoning_budget_tokens"])
        applied.append(f"target_reasoning_budget:{out['reasoning_budget_tokens']}")

    # 6. Inspect messages for images, Harmony hallucinations, and paced error step-ups
    messages = out.get("messages")
    harmony_strikes = 0
    error_step_up = False
    vision_upgraded = False

    if isinstance(messages, list) and messages:
        new_messages = list(messages)
        messages_changed = False
        has_any_image = False
        has_inspect = _has_tool(out, "inspect_image")
        img_idx = 0

        for m_i, msg in enumerate(messages):
            if not isinstance(msg, dict) or not isinstance(msg.get("content"), list):
                continue
            parts = list(msg["content"])
            img_positions = [
                p_i
                for p_i, p in enumerate(parts)
                if isinstance(p, dict) and p.get("type") in ("image_url", "input_image")
            ]
            if not img_positions:
                continue
            has_any_image = True
            part_changed = False
            headers: list[str] = []

            for pos in img_positions:
                part = parts[pos]
                img_obj = part.get("image_url")
                url = img_obj.get("url") if isinstance(img_obj, dict) else img_obj
                dims: tuple[int, int] | None = None
                if isinstance(url, str) and url.startswith("data:image/"):
                    norm_url, dims = _normalize_data_url_image(url)
                    if norm_url != url:
                        repl = {**img_obj, "url": norm_url} if isinstance(img_obj, dict) else norm_url
                        parts[pos] = {**part, "image_url": repl}
                        part_changed = True
                        applied.append("exif_transpose_image")
                if msg.get("role") == "user":
                    cur_idx = img_idx
                    img_idx += 1
                    if dims is not None and has_inspect:
                        w, h = dims
                        if max(w, h) > contract.pixtral_max_edge:
                            headers.append(
                                f"[Image {cur_idx}: {w}x{h} px (overview downscaled to <={contract.pixtral_max_edge} px; "
                                f"use inspect_image(box=[x1,y1,x2,y2], rotate=0|90|180|270, image_index={cur_idx}) "
                                f"to zoom/upright small or inverted markings at full resolution)]"
                            )
                        else:
                            headers.append(
                                f"[Image {cur_idx}: {w}x{h} px (use inspect_image(box=[x1,y1,x2,y2], "
                                f"rotate=0|90|180|270, image_index={cur_idx}) to zoom/rotate fine markings)]"
                            )

            already_tagged = any(
                isinstance(p, dict)
                and p.get("type") == "text"
                and isinstance(p.get("text"), str)
                and "[Image " in p["text"]
                for p in parts
            )
            if headers and not already_tagged:
                hdr_block = "\n".join(headers)
                injected = False
                for pos, p in enumerate(parts):
                    if isinstance(p, dict) and p.get("type") == "text":
                        existing = str(p.get("text") or "")
                        parts[pos] = {**p, "text": f"{hdr_block}\n{existing}" if existing else hdr_block}
                        injected = True
                        break
                if not injected:
                    parts.insert(0, {"type": "text", "text": hdr_block})
                part_changed = True
                applied.append("inject_image_pixel_header")

            if part_changed:
                new_messages[m_i] = {**msg, "content": parts}
                messages_changed = True

        harmony_strikes, harmony_tool_idx = analyze_harmony_rounds(messages, contract)
        harmony_abort = harmony_strikes >= contract.max_harmony_strikes
        if harmony_strikes > 0 and 0 <= harmony_tool_idx < len(new_messages):
            note = _HARMONY_ABORT_NOTE if harmony_abort else _HARMONY_RECOVERY_NOTE
            updated_msg, added = _append_guard_note(new_messages[harmony_tool_idx], note)
            if added:
                new_messages[harmony_tool_idx] = updated_msg
                messages_changed = True
                applied.append(f"harmony_guard_strike:{harmony_strikes}")
        if harmony_abort:
            out["tool_choice"] = "none"
            applied.append("harmony_abort_tool_choice_none")

        paced_enabled = bool(virtual_cfg and virtual_cfg.get("paced_error_step_up")) or (
            requested_model == ""
        )
        eff_now = str(out.get("reasoning_effort") or "")
        if (
            paced_enabled
            and harmony_strikes == 0
            and eff_now != "max"
            and should_step_up_for_tool_error(messages, contract)
        ):
            error_step_up = True
            out["reasoning_effort"] = "max"
            if out.get("reasoning_budget_tokens") is None:
                out["reasoning_budget_tokens"] = int(
                    (virtual_cfg or {}).get("paced_error_reasoning_budget_tokens", 4096)
                )
            applied.append("paced_error_step_up:max")

        if has_any_image and not error_step_up:
            upgrade_to = (virtual_cfg or {}).get("vision_upgrade_effort")
            if upgrade_to and eff_now in ("", "low"):
                out["reasoning_effort"] = upgrade_to
                vision_upgraded = True
                applied.append(f"vision_effort_upgrade:{upgrade_to}")

        if messages_changed:
            out["messages"] = new_messages

    # 7. Enforce min_max_tokens floor so mandatory [THINK] never starves visible output
    floor = contract.min_thinking_headroom
    if virtual_cfg and virtual_cfg.get("min_max_tokens"):
        floor = max(floor, int(virtual_cfg["min_max_tokens"]))
    if error_step_up:
        floor = max(floor, 16384)
    if vision_upgraded:
        floor = max(floor, 12288)

    cur_max = out.get("max_tokens")
    if cur_max is None:
        cur_max = out.get("max_completion_tokens")
    try:
        cur_max_int = int(cur_max) if cur_max is not None else 0
    except (TypeError, ValueError):
        cur_max_int = 0
    if 0 < cur_max_int < floor or (cur_max is None and virtual_cfg and virtual_cfg.get("recommended_max_tokens")):
        new_max = max(
            floor,
            int((virtual_cfg or {}).get("recommended_max_tokens", floor)) if cur_max is None else floor,
        )
        out["max_tokens"] = new_max
        applied.append(f"min_max_tokens:{cur_max_int}->{new_max}")
    elif cur_max_int > contract.max_output_cap:
        out["max_tokens"] = contract.max_output_cap
        if "max_completion_tokens" in out:
            out["max_completion_tokens"] = contract.max_output_cap
        applied.append(f"cap_max_tokens:{cur_max_int}->{contract.max_output_cap}")

    return out, NormalizationAction(
        applied=applied,
        virtual_target=requested_model if virtual_cfg else None,
        harmony_strikes=harmony_strikes,
        error_step_up=error_step_up,
        vision_upgraded=vision_upgraded,
    )
