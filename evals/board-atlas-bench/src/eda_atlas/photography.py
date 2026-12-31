"""Photo annotation geometry; original pixels use an upper-left origin.

All PDF rectangles are (x, y, width, height), with a lower-left origin.
Callers supply reviewed physical identities and calibration, never image guesses.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass

Point = tuple[float, float]
Box = tuple[float, float, float, float]


class PhotographyError(ValueError):
    """Photographic evidence or its presentation geometry is incomplete."""


def photo_frame(photo, panel: Box) -> Box:
    """Reserve callout gutters and calibration space inside the photo panel."""
    x, y, width, height = panel
    gutter = 65 if photo.get("landmarks") else 0
    bottom = 20 if photo.get("pixels_per_mm") else 0
    frame = (x + gutter, y + bottom, width - 2 * gutter, height - bottom)
    _box(frame, "photo frame")
    return frame


def validate_photo(photo, image_size, frame):
    """Check evidence against decoded original pixels and actual printed size."""
    transform = PhotoTransform(image_size, frame, photo.get("viewport"), photo.get("rotate", 0))
    if "image_size" in photo and tuple(photo["image_size"]) != tuple(image_size):
        raise PhotographyError("image_size: metadata differs from decoded original")
    for landmark in photo.get("landmarks", []):
        transform.point(landmark["anchor"])
    if photo.get("pixels_per_mm"):
        reference = photo.get("scale_reference")
        if not reference:
            raise PhotographyError("scale calibration: measured reference required")
        original = PhotoTransform(image_size, (0, 0, *image_size))
        start, end = (original.point(reference[key]) for key in ("start", "end"))
        expected = math.dist(start, end) / reference["length_mm"]
        if not math.isclose(photo["pixels_per_mm"], expected, rel_tol=0.01):
            raise PhotographyError("scale calibration: differs from measured reference")
    if photo.get("source_kind") == "owner":
        required = ("credit", "captured_at", "image_size", "pixels_per_mm", "landmarks")
        if any(not photo.get(key) for key in required):
            raise PhotographyError("owner photograph: missing capture or calibration evidence")
        if not any(item["kind"] == "pin1" for item in photo["landmarks"]):
            raise PhotographyError("owner photograph: a reviewed physical pin-1 anchor is required")
        if 72 / transform.points_per_pixel < 300:
            raise PhotographyError(
                "owner photograph: fewer than 300 source pixels per printed inch"
            )
    return transform


def _numbers(values, count, name):
    if (
        not isinstance(values, (tuple, list))
        or len(values) != count
        or any(
            isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
            for v in values
        )
    ):
        raise PhotographyError(f"{name}: expected {count} finite numbers")


def _box(box, name):
    _numbers(box, 4, name)
    if box[2] <= 0 or box[3] <= 0:
        raise PhotographyError(f"{name}: width and height must be positive")


def _contains(outer, inner):
    x, y, w, h = outer
    a, b, c, d = inner
    return a >= x and b >= y and a + c <= x + w and b + d <= y + h


@dataclass(frozen=True)
class PhotoTransform:
    image_size: tuple[float, float]
    box: Box
    viewport: tuple[float, float, float, float] | None = None
    rotate: int = 0

    def __post_init__(self):
        _numbers(self.image_size, 2, "image_size")
        if min(self.image_size) <= 0:
            raise PhotographyError("image_size: dimensions must be positive")
        _box(self.box, "box")
        if type(self.rotate) is not int or self.rotate not in (0, 90, 180, 270):
            raise PhotographyError("rotate: expected clockwise 0, 90, 180 or 270")
        _numbers(self.crop, 4, "viewport")
        left, top, right, bottom = self.crop
        if not (
            0 <= left < right <= self.image_size[0] and 0 <= top < bottom <= self.image_size[1]
        ):
            raise PhotographyError("viewport: outside original image or nonpositive area")

    @property
    def crop(self):
        return self.viewport if self.viewport is not None else (0, 0, *self.image_size)

    @property
    def rotated_size(self):
        left, top, right, bottom = self.crop
        size = (right - left, bottom - top)
        return size[::-1] if self.rotate in (90, 270) else size

    @property
    def points_per_pixel(self):
        width, height = self.rotated_size
        return min(self.box[2] / width, self.box[3] / height)

    @property
    def bounds(self):
        x, y, width, height = self.box
        iw, ih = self.rotated_size
        drawn_w, drawn_h = iw * self.points_per_pixel, ih * self.points_per_pixel
        return (x + (width - drawn_w) / 2, y + (height - drawn_h) / 2, drawn_w, drawn_h)

    def point(self, anchor: Point) -> Point:
        _numbers(anchor, 2, "anchor")
        left, top, right, bottom = self.crop
        x, y = anchor
        if not (left <= x <= right and top <= y <= bottom):
            raise PhotographyError("anchor: outside photograph viewport")
        x, y = x - left, y - top
        width, height = right - left, bottom - top
        if self.rotate == 90:
            x, y = height - y, x
        elif self.rotate == 180:
            x, y = width - x, height - y
        elif self.rotate == 270:
            x, y = y, width - x
        bx, by, _, bh = self.bounds
        return (bx + x * self.points_per_pixel, by + bh - y * self.points_per_pixel)


@dataclass(frozen=True)
class Landmark:
    label: str
    anchor: Point
    target_id: str
    kind: str = "connector"
    side: str | None = None


@dataclass(frozen=True)
class Callout:
    label: str
    target_id: str
    kind: str
    anchor: Point
    label_box: Box
    leader: tuple[Point, ...]


def layout_callouts(
    transform: PhotoTransform,
    landmarks: list[Landmark],
    panel: Box,
    measure_text: Callable[[str], float],
    *,
    font_size: float = 9,
    padding: float = 4,
    gap: float = 10,
) -> list[Callout]:
    """Place complete labels in external gutters, or fail instead of clipping.

    ``measure_text`` must use the font and size used by the eventual renderer.
    Leader lines terminate at the supplied anchor. No physical identity is inferred.
    """
    _box(panel, "panel")
    _numbers((font_size, padding, gap), 3, "callout spacing")
    if min(font_size, gap) <= 0 or padding < 0:
        raise PhotographyError(
            "callout spacing: positive font/gap and nonnegative padding required"
        )
    if not _contains(panel, transform.bounds):
        raise PhotographyError("panel: photograph must fit inside annotation panel")
    if len({m.target_id for m in landmarks}) != len(landmarks):
        raise PhotographyError("landmarks: duplicate target_id")
    px, py, pw, ph = panel
    bx, _, bw, _ = transform.bounds
    rows = {"left": [], "right": []}
    height = font_size + 2 * padding
    for landmark in landmarks:
        if not landmark.label.strip() or "\n" in landmark.label or not landmark.target_id.strip():
            raise PhotographyError("landmark: nonblank single-line label and target_id required")
        if landmark.kind not in ("connector", "pin1") or landmark.side not in (
            None,
            "left",
            "right",
        ):
            raise PhotographyError("landmark: invalid kind or side")
        anchor = transform.point(landmark.anchor)
        side = landmark.side or ("left" if anchor[0] < bx + bw / 2 else "right")
        text_width = measure_text(landmark.label)
        _numbers((text_width,), 1, "text width")
        if text_width <= 0:
            raise PhotographyError("text width: must be positive")
        width = text_width + 2 * padding
        available = bx - px - gap if side == "left" else px + pw - bx - bw - gap
        if width > available:
            raise PhotographyError(
                f"landmark {landmark.target_id}: insufficient {side} label gutter"
            )
        rows[side].append((anchor, landmark, width))
    result = []
    for side, entries in rows.items():
        entries.sort(key=lambda row: (row[0][1], row[1].target_id))
        if entries and len(entries) * height + (len(entries) - 1) * gap > ph:
            raise PhotographyError(f"landmarks: insufficient {side} vertical label space")
        previous_top = py - gap
        for index, (anchor, landmark, width) in enumerate(entries):
            remaining = len(entries) - index - 1
            highest_bottom = py + ph - height - remaining * (height + gap)
            y = max(previous_top + gap, min(anchor[1] - height / 2, highest_bottom))
            x = bx - gap - width if side == "left" else bx + bw + gap
            endpoint = (x + width if side == "left" else x, y + height / 2)
            elbow = (bx - gap / 2 if side == "left" else bx + bw + gap / 2, anchor[1])
            result.append(
                Callout(
                    landmark.label,
                    landmark.target_id,
                    landmark.kind,
                    anchor,
                    (x, y, width, height),
                    (anchor, elbow, endpoint),
                )
            )
            previous_top = y + height
    return result


@dataclass(frozen=True)
class ScaleBar:
    start: Point
    end: Point
    length_mm: float


def scale_bar(
    transform: PhotoTransform,
    pixels_per_mm: float,
    length_mm: float,
    origin: Point,
    available_box: Box,
) -> ScaleBar:
    """Return a bar from documented calibration in the original photo plane."""
    _numbers((pixels_per_mm, length_mm), 2, "scale calibration")
    if min(pixels_per_mm, length_mm) <= 0:
        raise PhotographyError("scale calibration: pixels_per_mm and length_mm must be positive")
    _numbers(origin, 2, "scale origin")
    _box(available_box, "scale available_box")
    width = pixels_per_mm * length_mm * transform.points_per_pixel
    if not _contains(available_box, (*origin, width, 0)):
        raise PhotographyError("scale bar: does not fit available_box")
    return ScaleBar(origin, (origin[0] + width, origin[1]), length_mm)
