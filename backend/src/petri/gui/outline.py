"""Edits to the outline of the dish. Every result is valid and inside the photograph."""

import math
from dataclasses import astuple, replace

from petri.domain.geometry import (
    EXTENT_EPSILON,
    MIN_RADIUS,
    Ellipse,
    half_extents,
    roi_problem,
)

Size = tuple[int, int]
# Which side or corner of the outline: -1, 0 or 1 along each of its two axes.
Side = tuple[int, int]


def first_guess(size: Size) -> Ellipse:
    width, height = size
    radius = 0.42 * min(size)
    return Ellipse(width / 2, height / 2, radius, radius, 0.0)


def move(roi: Ellipse, dx: float, dy: float, size: Size) -> Ellipse:
    return _inside(replace(roi, cx=roi.cx + dx, cy=roi.cy + dy), size) or roi


def rotate(roi: Ellipse, degrees: float, size: Size) -> Ellipse | None:
    """None when the outline is too long to fit at that angle."""
    angle = (roi.angle_deg + degrees + 180) % 360 - 180
    return _inside(replace(roi, angle_deg=angle), size)


def to_circle(roi: Ellipse, size: Size) -> Ellipse:
    """The same area, unless the photograph is too small for it."""
    radius = min(math.sqrt(roi.rx * roi.ry), size[0] / 2, size[1] / 2)
    circle = replace(roi, rx=radius, ry=radius, angle_deg=0.0)
    return _inside(circle, size) or roi


def resize(
    roi: Ellipse, side: Side, dx: float, dy: float, size: Size, smallest: float
) -> Ellipse:
    """Drag one side or corner by (dx, dy). The opposite one stays where it is."""
    angle = math.radians(roi.angle_deg)
    cos, sin = math.cos(angle), math.sin(angle)
    # The drag along the outline's own axes, positive when it grows.
    along_x = (dx * cos + dy * sin) * side[0]
    along_y = (dy * cos - dx * sin) * side[1]
    if all(side):
        # Corners keep the proportions.
        diagonal = math.hypot(roi.rx, roi.ry)
        growth = (along_x * roi.rx + along_y * roi.ry) / (2 * diagonal**2)
        lowest = smallest / min(roi.rx, roi.ry) - 1
        growth = max(growth, min(lowest, 0.0))
        grow_x, grow_y = growth * roi.rx, growth * roi.ry
    else:
        grow_x = max(along_x / 2, min(smallest - roi.rx, 0.0))
        grow_y = max(along_y / 2, min(smallest - roi.ry, 0.0))
    shift_x, shift_y = side[0] * grow_x, side[1] * grow_y
    wanted = replace(
        roi,
        cx=roi.cx + shift_x * cos - shift_y * sin,
        cy=roi.cy + shift_x * sin + shift_y * cos,
        rx=max(MIN_RADIUS, roi.rx + grow_x),
        ry=max(MIN_RADIUS, roi.ry + grow_y),
    )
    return _furthest(roi, wanted, size)


def _furthest(valid: Ellipse, wanted: Ellipse, size: Size) -> Ellipse:
    """As far towards `wanted` as the photograph allows, so a drag stops at its edge."""
    if roi_problem(wanted, *size) is None:
        return wanted
    low, high = 0.0, 1.0
    for _ in range(40):
        middle = (low + high) / 2
        if roi_problem(_between(valid, wanted, middle), *size) is None:
            low = middle
        else:
            high = middle
    return _between(valid, wanted, low)


def _between(start: Ellipse, end: Ellipse, part: float) -> Ellipse:
    pairs = zip(astuple(start), astuple(end))
    return Ellipse(*(a + (b - a) * part for a, b in pairs))


def _inside(roi: Ellipse, size: Size) -> Ellipse | None:
    """Move the outline back into the photograph, or None if it is too large."""
    half_width, half_height = half_extents(roi)
    width, height = size
    if (
        2 * half_width > width + EXTENT_EPSILON
        or 2 * half_height > height + EXTENT_EPSILON
    ):
        return None
    return replace(
        roi,
        cx=min(max(roi.cx, half_width), width - half_width),
        cy=min(max(roi.cy, half_height), height - half_height),
    )
