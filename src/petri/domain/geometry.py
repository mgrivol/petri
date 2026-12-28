"""Ellipse geometry in canonical image coordinates.

Canonical frame: full-resolution image after EXIF orientation, origin at the
top-left edge, first pixel center at (0.5, 0.5), y down, angles clockwise.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

# Rounding allowance only, not a visual tolerance.
INCLUSION_EPSILON = 1e-9
EXTENT_EPSILON = 1e-6
MIN_RADIUS = 1.0

RoiProblem = Literal["non_finite", "degenerate", "outside_image"]


@dataclass(frozen=True)
class Ellipse:
    cx: float
    cy: float
    rx: float
    ry: float
    angle_deg: float


def contains(roi: Ellipse, x: float, y: float) -> bool:
    angle = math.radians(roi.angle_deg)
    dx, dy = x - roi.cx, y - roi.cy
    u = dx * math.cos(angle) + dy * math.sin(angle)
    v = -dx * math.sin(angle) + dy * math.cos(angle)
    return (u / roi.rx) ** 2 + (v / roi.ry) ** 2 <= 1 + INCLUSION_EPSILON


def surrounds(edge: Sequence[tuple[float, float]], x: float, y: float) -> bool:
    """Whether a point is inside a polygon."""
    inside = False
    for (x0, y0), (x1, y1) in zip(edge, [*edge[1:], *edge[:1]]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) / (y1 - y0) * (x1 - x0):
            inside = not inside
    return inside


def half_extents(roi: Ellipse) -> tuple[float, float]:
    """Half width and half height of the axis-aligned bounding box."""
    angle = math.radians(roi.angle_deg)
    cos, sin = math.cos(angle), math.sin(angle)
    return math.hypot(roi.rx * cos, roi.ry * sin), math.hypot(
        roi.rx * sin, roi.ry * cos
    )


def roi_problem(roi: Ellipse, width: int, height: int) -> RoiProblem | None:
    """Return why an ROI cannot be confirmed, or None when it is valid."""
    if not all(map(math.isfinite, (roi.cx, roi.cy, roi.rx, roi.ry, roi.angle_deg))):
        return "non_finite"
    if roi.rx < MIN_RADIUS or roi.ry < MIN_RADIUS:
        return "degenerate"
    half_w, half_h = half_extents(roi)
    if (
        roi.cx - half_w < -EXTENT_EPSILON
        or roi.cy - half_h < -EXTENT_EPSILON
        or roi.cx + half_w > width + EXTENT_EPSILON
        or roi.cy + half_h > height + EXTENT_EPSILON
    ):
        return "outside_image"
    return None
