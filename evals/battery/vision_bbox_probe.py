"""Vision grounding probe — pixel bbox of a red status banner in a synthetic
390x844 UI screenshot.

Reproduces the 2026-10-21 probe geometry (ground truth 14,85,374,115 for the
banner "OUTPUT OFF · ALL SPD CHANNELS") with a committed, deterministic
fixture so lanes can be compared in the same hour and the probe re-run
later. The fixture generator is part of this file; the PNG is committed
under fixtures/ so a font change on the control Mac cannot silently move
the ground truth.

Usage:
    uv run battery/vision_bbox_probe.py fixture              # (re)generate fixtures/bbox_ui_390x844.png
    uv run battery/vision_bbox_probe.py <target> [<target>...]

Scoring (pre-registered 2026-10-27): three samples
per lane at that lane's vision sampling. The returned box is scored under
BOTH readings — pixels, and 0-1000 normalized scaled to 390x844 — and the
convention the model states (if any) is recorded. Pass = IoU >= 0.5 on at
least 2 of 3 samples under ONE consistent reading. Coordinates need not
match the incumbent's convention (consumers convert client-side).
"""

import base64
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))

from battery.common import extract_json, make_client, save_transcript  # noqa: E402
from battery.targets import TARGETS, get_target  # noqa: E402

W, H = 390, 844
GT = (14, 85, 374, 115)  # x1, y1, x2, y2 in pixels — the red banner
BANNER_TEXT = "OUTPUT OFF · ALL SPD CHANNELS"
FIXTURE = ROOT / "fixtures" / "bbox_ui_390x844.png"
SAMPLES = 3

PROMPT = (
    f"This is a {W} pixel wide by {H} pixel tall screenshot of a device control "
    f"panel. Return the pixel bounding box of the red banner that reads "
    f"\"{BANNER_TEXT}\". Respond with JSON only, no prose: "
    '{"x1": <int>, "y1": <int>, "x2": <int>, "y2": <int>, "units": "pixels"}'
)

DEFAULT_VISION_SAMPLING = {
    "temperature": 1.0,
    "top_p": 1.0,
    "extra_body": {"min_p": 0.005, "reasoning_effort": "low"},
}

# Per-target vision sampling contract (Mistral 5 Nano: temperature=1.0, top_p=1.0, min_p=0.005).
VISION_SAMPLING = {
    "nemochonk-nano": DEFAULT_VISION_SAMPLING,
    "nemochonk-paced": DEFAULT_VISION_SAMPLING,
}


def make_fixture():
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (W, H), (244, 245, 247))
    d = ImageDraw.Draw(img)

    def font(size):
        for path in ("/System/Library/Fonts/Helvetica.ttc",
                     "/System/Library/Fonts/Supplemental/Arial.ttf",
                     "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
        return ImageFont.load_default()

    # Header bar.
    d.rectangle((0, 0, W, 64), fill=(28, 32, 40))
    d.text((16, 20), "SPD-4 CONTROLLER", fill=(236, 238, 241), font=font(20))
    d.text((W - 86, 24), "v2.3.1", fill=(150, 156, 166), font=font(14))

    # The red banner under test (ground truth GT).
    d.rectangle(GT, fill=(214, 38, 38))
    d.text((GT[0] + 12, GT[1] + 7), BANNER_TEXT, fill=(255, 255, 255), font=font(14))

    # Channel rows.
    y = 150
    for ch, v, i in (("CH1", "12.00 V", "0.00 A"), ("CH2", "5.00 V", "0.00 A"),
                     ("CH3", "3.30 V", "0.00 A"), ("CH4", "24.00 V", "0.00 A")):
        d.rounded_rectangle((14, y, W - 14, y + 120), radius=8, fill=(255, 255, 255), outline=(220, 223, 228))
        d.text((30, y + 14), ch, fill=(40, 44, 52), font=font(18))
        d.text((30, y + 50), v, fill=(28, 32, 40), font=font(28))
        d.text((30, y + 90), i, fill=(120, 126, 136), font=font(14))
        d.rounded_rectangle((W - 110, y + 44, W - 30, y + 76), radius=6, fill=(230, 232, 236))
        d.text((W - 96, y + 52), "OUTPUT", fill=(110, 116, 126), font=font(13))
        y += 136

    # Footer.
    d.rectangle((0, H - 60, W, H), fill=(255, 255, 255))
    d.line((0, H - 60, W, H - 60), fill=(220, 223, 228))
    for k, label in enumerate(("Status", "Channels", "Logs", "Setup")):
        d.text((26 + k * 96, H - 38), label, fill=(120, 126, 136), font=font(13))

    FIXTURE.parent.mkdir(parents=True, exist_ok=True)
    img.save(FIXTURE, optimize=True)
    print("fixture written:", FIXTURE, img.size)


def iou(a, b):
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1, ix2, iy2 = max(ax1, bx1), max(ay1, by1), min(ax2, bx2), min(ay2, by2)
    inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    area_a = max(0, ax2 - ax1) * max(0, ay2 - ay1)
    area_b = max(0, bx2 - bx1) * max(0, by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def parse_box(text):
    """Accept {"x1":..} objects, {"bbox":[...]} or a bare [x1,y1,x2,y2]."""
    try:
        obj = extract_json(text)
    except Exception:
        obj = None
    box, units = None, None
    if isinstance(obj, dict):
        units = obj.get("units")
        if all(k in obj for k in ("x1", "y1", "x2", "y2")):
            box = [obj["x1"], obj["y1"], obj["x2"], obj["y2"]]
        else:
            for key in ("bbox", "box", "bounding_box"):
                if isinstance(obj.get(key), list) and len(obj[key]) == 4:
                    box = obj[key]
                    break
    if box is None:
        nums = re.findall(r"-?\d+(?:\.\d+)?", text or "")
        if len(nums) >= 4:
            box = nums[:4]
    if box is None:
        return None, units
    try:
        box = [float(v) for v in box]
    except (TypeError, ValueError):
        return None, units
    x1, y1, x2, y2 = box
    return (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)), units


def score_box(box):
    if box is None:
        return {"parseable": False}
    px = box
    norm = (box[0] * W / 1000, box[1] * H / 1000, box[2] * W / 1000, box[3] * H / 1000)
    return {
        "parseable": True,
        "box_as_returned": list(box),
        "iou_pixels": round(iou(px, GT), 3),
        "iou_normalized_1000": round(iou(norm, GT), 3),
    }


def run_target(name):
    target = TARGETS.get(name) or get_target(name)
    sampling = VISION_SAMPLING.get(name, DEFAULT_VISION_SAMPLING)
    client = make_client(target)
    data_uri = "data:image/png;base64," + base64.b64encode(FIXTURE.read_bytes()).decode()
    out = {
        "target": name, "model": target.model, "fixture": str(FIXTURE.relative_to(ROOT)),
        "ground_truth_pixels": GT, "image_size": [W, H], "prompt": PROMPT,
        "sampling": sampling, "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "samples": [],
    }
    for i in range(1, SAMPLES + 1):
        t0 = time.monotonic()
        rec = {"sample": i}
        try:
            resp = client.chat.completions.create(
                model=target.model,
                messages=[{"role": "user", "content": [
                    {"type": "text", "text": PROMPT},
                    {"type": "image_url", "image_url": {"url": data_uri}},
                ]}],
                max_tokens=1024,
                temperature=sampling["temperature"],
                top_p=sampling["top_p"],
                extra_body=sampling["extra_body"] or None,
            )
            msg = resp.choices[0].message
            rec.update({
                "content": msg.content,
                "reasoning_present": bool(getattr(msg, "reasoning_content", None) or getattr(msg, "reasoning", None)),
                "finish_reason": resp.choices[0].finish_reason,
                "usage": resp.usage.model_dump() if resp.usage else None,
            })
            box, units = parse_box(msg.content or "")
            rec["units_stated"] = units
            rec.update(score_box(box))
        except Exception as e:
            rec["error"] = f"{type(e).__name__}: {e}"
        rec["latency_ms"] = round((time.monotonic() - t0) * 1000)
        out["samples"].append(rec)
        print(f"  sample {i}: {json.dumps({k: rec.get(k) for k in ('units_stated', 'box_as_returned', 'iou_pixels', 'iou_normalized_1000', 'latency_ms', 'error')}, default=str)}")

    # Pre-registered pass rule: >= 2/3 samples with IoU >= 0.5 under ONE reading.
    px_pass = sum(1 for s in out["samples"] if s.get("iou_pixels", 0) >= 0.5)
    nm_pass = sum(1 for s in out["samples"] if s.get("iou_normalized_1000", 0) >= 0.5)
    out["scoring"] = {
        "samples_iou_ge_0.5_pixels": px_pass,
        "samples_iou_ge_0.5_normalized": nm_pass,
        "pass": max(px_pass, nm_pass) >= 2,
        "reading": "pixels" if px_pass >= nm_pass else "normalized_1000",
    }
    path = save_transcript(out, str(ROOT / "results" / name), "vision_bbox.json")
    print(f"  scoring: {out['scoring']}\n  -> {path}")


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(2)
    if args == ["fixture"]:
        make_fixture()
        return
    if not FIXTURE.exists():
        sys.exit(f"fixture missing: run `uv run battery/vision_bbox_probe.py fixture` first ({FIXTURE})")
    for name in args:
        target = TARGETS.get(name) or get_target(name)
        print(f"=== {target.label or target.name} ===")
        run_target(name)


if __name__ == "__main__":
    main()
