"""
title: Image Inspector (Full-Resolution Crop & Rotate)
author: hagmonk
description: Pure in-process full-resolution crop and 90/180/270-degree clockwise rotation tool for chat-attached images, returning native multimodal tool images for Pixtral / NemoChonk-Nano vision inspection.
required_open_webui_version: 0.14.0
version: 1.0.0
"""

import base64
import json
import math
import re
from io import BytesIO
from typing import Any, Optional

import anyio
from PIL import Image, ImageOps, UnidentifiedImageError

_PIXTRAL_MAX_EDGE = 1540
_MIN_UPSCALE_EDGE = 640
_TARGET_UPSCALE_EDGE = 960
_MAX_UPSCALE_FACTOR = 2.5
_PAD_FRACTION = 0.04
_MIN_BOX_SPAN_PX = 8
_TOOL_IMAGE_PROMPT_PREFIX = "Here are the images from the tool results above."
_FILE_CONTENT_RE = re.compile(r"^/api/v1/files/([^/?#]+)/content(?:[?#]|$)")
_workers = anyio.CapacityLimiter(2)


def _is_tool_result_image_message(content: list[Any]) -> bool:
    for part in content:
        if isinstance(part, dict) and part.get("type") == "text":
            text = part.get("text")
            if isinstance(text, str) and text.startswith(_TOOL_IMAGE_PROMPT_PREFIX):
                return True
    return False


def _collect_image_refs(messages: Optional[list], files: Optional[list]) -> list[str]:
    refs: list[str] = []
    if isinstance(messages, list):
        for msg in messages:
            if not isinstance(msg, dict) or msg.get("role") != "user":
                continue
            content = msg.get("content")
            if not isinstance(content, list) or _is_tool_result_image_message(content):
                continue
            for part in content:
                if not isinstance(part, dict) or part.get("type") not in ("image_url", "input_image"):
                    continue
                img = part.get("image_url")
                url = img.get("url") if isinstance(img, dict) else img
                if isinstance(url, str) and url.strip():
                    refs.append(url.strip())

    if refs or not isinstance(files, list):
        return refs

    for item in files:
        if not isinstance(item, dict):
            continue
        item_type = str(item.get("type") or "").lower()
        nested = item.get("file") if isinstance(item.get("file"), dict) else {}
        mime = str(
            item.get("content_type")
            or (item.get("meta") or {}).get("content_type")
            or (nested.get("meta") or {}).get("content_type")
            or ""
        ).lower()
        url = item.get("url")
        file_id = item.get("id") or nested.get("id")
        if isinstance(url, str) and url.startswith("data:image/"):
            refs.append(url)
        elif item_type == "image" or mime.startswith("image/"):
            if isinstance(url, str) and url.strip():
                refs.append(url.strip())
            elif isinstance(file_id, str) and file_id.strip():
                refs.append(file_id.strip())
    return refs


async def _resolve_ref_to_data_url(ref: str, user: Optional[dict]) -> tuple[Optional[str], Optional[str]]:
    if ref.startswith("data:image/"):
        return ref, None
    if ref.startswith("http://") or ref.startswith("https://"):
        return None, "External HTTP image URLs are not permitted; inspect only chat-attached images."

    match = _FILE_CONTENT_RE.match(ref)
    file_id = match.group(1) if match else ref
    if not file_id or "/" in file_id:
        return None, "Unsupported image reference format."
    if not isinstance(user, dict) or not user.get("id"):
        return None, "Authenticated user context is required to load attached files."

    from open_webui.models.users import UserModel
    from open_webui.utils.files import get_image_base64_from_file_id

    user_model = UserModel(**user)
    data_url = await get_image_base64_from_file_id(file_id, user=user_model)
    if not data_url:
        return None, f"Attached image {file_id!r} could not be loaded or access was denied."
    return data_url, None


def _parse_box(raw_box: Any) -> tuple[Optional[tuple[float, float, float, float]], Optional[str]]:
    candidate = raw_box
    if isinstance(candidate, str):
        try:
            candidate = json.loads(candidate)
        except Exception:
            candidate = [p.strip() for p in candidate.strip("[]() ").split(",") if p.strip()]
    if not isinstance(candidate, (list, tuple)) or len(candidate) != 4:
        return None, "box must be a 4-element [x1, y1, x2, y2] array."
    coords: list[float] = []
    for val in candidate:
        if isinstance(val, bool):
            return None, "box coordinates must be numeric, not boolean."
        try:
            num = float(val)
        except (TypeError, ValueError):
            return None, "box coordinates must be numbers."
        if not math.isfinite(num):
            return None, "box coordinates must be finite numbers."
        coords.append(num)
    return (coords[0], coords[1], coords[2], coords[3]), None


def _crop_and_rotate_sync(
    data_url: str,
    coords: tuple[float, float, float, float],
    rot_deg: int,
    image_index: int,
) -> dict[str, Any]:
    header, sep, encoded = data_url.partition(",")
    if not sep or not header.lower().endswith(";base64"):
        return {"error": "Invalid base64 image data URI."}
    try:
        raw_bytes = base64.b64decode(encoded)
    except Exception:
        return {"error": "Failed to decode base64 image bytes."}
    if raw_bytes.startswith(b"\xff\xd8") and not raw_bytes.endswith(b"\xff\xd9"):
        raw_bytes += b"\xff\xd9"

    try:
        opened = Image.open(BytesIO(raw_bytes))
    except (UnidentifiedImageError, OSError) as exc:
        return {"error": f"Failed to decode image: {exc}"}

    with opened:
        image = ImageOps.exif_transpose(opened)
        src_w, src_h = image.size
        if src_w <= 0 or src_h <= 0:
            return {"error": "Image has invalid dimensions."}

        x1, y1, x2, y2 = coords
        if (
            0.0 <= min(x1, y1, x2, y2)
            and max(x1, y1, x2, y2) <= 1.0
            and (max(x1, x2) > 0.0 or max(y1, y2) > 0.0)
        ):
            x1, x2 = x1 * src_w, x2 * src_w
            y1, y2 = y1 * src_h, y2 * src_h

        if x1 > x2:
            x1, x2 = x2, x1
        if y1 > y2:
            y1, y2 = y2, y1

        x1 = max(0.0, min(float(src_w), x1))
        x2 = max(0.0, min(float(src_w), x2))
        y1 = max(0.0, min(float(src_h), y1))
        y2 = max(0.0, min(float(src_h), y2))

        if (x2 - x1) < 2.0 or (y2 - y1) < 2.0:
            return {
                "error": f"Requested box is empty or outside image bounds [0..{src_w}, 0..{src_h}].",
                "source_size": [src_w, src_h],
            }

        pad_x = max(4, round((x2 - x1) * _PAD_FRACTION))
        pad_y = max(4, round((y2 - y1) * _PAD_FRACTION))
        cx1 = max(0, int(math.floor(x1)) - pad_x)
        cy1 = max(0, int(math.floor(y1)) - pad_y)
        cx2 = min(src_w, int(math.ceil(x2)) + pad_x)
        cy2 = min(src_h, int(math.ceil(y2)) + pad_y)

        if (cx2 - cx1) < _MIN_BOX_SPAN_PX:
            cx2 = min(src_w, cx1 + _MIN_BOX_SPAN_PX)
            cx1 = max(0, cx2 - _MIN_BOX_SPAN_PX)
        if (cy2 - cy1) < _MIN_BOX_SPAN_PX:
            cy2 = min(src_h, cy1 + _MIN_BOX_SPAN_PX)
            cy1 = max(0, cy2 - _MIN_BOX_SPAN_PX)

        cropped = image.crop((cx1, cy1, cx2, cy2))

        if rot_deg == 90:
            cropped = cropped.transpose(Image.Transpose.ROTATE_270)
        elif rot_deg == 180:
            cropped = cropped.transpose(Image.Transpose.ROTATE_180)
        elif rot_deg == 270:
            cropped = cropped.transpose(Image.Transpose.ROTATE_90)

        cw, ch = cropped.size
        long_edge = max(cw, ch)
        if long_edge > _PIXTRAL_MAX_EDGE:
            scale = _PIXTRAL_MAX_EDGE / float(long_edge)
            target = (max(1, round(cw * scale)), max(1, round(ch * scale)))
        elif long_edge < _MIN_UPSCALE_EDGE:
            scale = min(_MAX_UPSCALE_FACTOR, _TARGET_UPSCALE_EDGE / float(max(1, long_edge)))
            target = (max(1, round(cw * scale)), max(1, round(ch * scale)))
        else:
            target = (cw, ch)

        mode = "RGBA" if cropped.has_transparency_data else "RGB"
        pixels = cropped if cropped.mode == mode else cropped.convert(mode)
        if target != (cw, ch):
            pixels = pixels.resize(target, Image.Resampling.LANCZOS)

        out = BytesIO()
        if mode == "RGBA":
            pixels.save(out, "PNG", compress_level=1)
            mime = "image/png"
        else:
            pixels.save(out, "JPEG", quality=95, subsampling=0)
            mime = "image/jpeg"

        b64 = base64.b64encode(out.getbuffer()).decode("ascii")
        return {
            "image_index": image_index,
            "source_size": [src_w, src_h],
            "crop_box": [cx1, cy1, cx2, cy2],
            "rotated_clockwise_degrees": rot_deg,
            "zoom_size": [pixels.width, pixels.height],
            "image": f"data:{mime};base64,{b64}",
        }


class Tools:
    """High-resolution crop and rotation inspector for chat-attached images."""

    async def inspect_image(
        self,
        box: list[float],
        rotate: int = 0,
        image_index: int = 0,
        __messages__: Optional[list] = None,
        __files__: Optional[list] = None,
        __user__: Optional[dict] = None,
    ) -> dict[str, Any]:
        """
        Crop and optionally rotate a region of an attached chat image at full original resolution.

        Use this whenever an image contains small, dense, blurry, angled, or upside-down text,
        part numbers, labels, PCB silkscreen, pinouts, gauges, or fine details — the full-image
        overview is downscaled to <=1540 px and loses fine markings.

        :param box: [x1, y1, x2, y2] bounding box in original image pixels (from [Image N: WxH px]), or normalized [0.0..1.0] coordinates.
        :param rotate: Clockwise rotation in degrees to apply to the crop (0, 90, 180, or 270).
        :param image_index: 0-based index of the attached image in the conversation (-1 selects latest).
        :return: Crop metadata and the high-resolution zoomed image for visual inspection.
        """
        coords, box_err = _parse_box(box)
        if box_err is not None or coords is None:
            return {"error": box_err or "Invalid box."}

        try:
            rot_val = int(rotate)
        except (TypeError, ValueError):
            return {"error": "rotate must be one of 0, 90, 180, or 270 degrees clockwise."}
        rot_deg = rot_val % 360
        if rot_deg not in (0, 90, 180, 270):
            return {"error": f"Unsupported rotate={rotate}; use 0, 90, 180, or 270 degrees clockwise."}

        refs = _collect_image_refs(__messages__, __files__)
        if not refs:
            return {"error": "No attached images found in this chat."}

        try:
            idx = int(image_index)
        except (TypeError, ValueError):
            return {"error": "image_index must be an integer."}
        if idx < 0:
            idx += len(refs)
        if idx < 0 or idx >= len(refs):
            noun = "image" if len(refs) == 1 else "images"
            return {"error": f"image_index {image_index} out of range; chat has {len(refs)} attached {noun}."}

        data_url, ref_err = await _resolve_ref_to_data_url(refs[idx], __user__)
        if ref_err is not None or not data_url:
            return {"error": ref_err or "Failed to load attached image."}

        return await anyio.to_thread.run_sync(
            _crop_and_rotate_sync,
            data_url,
            coords,
            rot_deg,
            idx,
            limiter=_workers,
        )
