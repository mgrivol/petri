"""Black and white images of what petri found in a photograph, for other programs.

All are pixel for pixel over the upright photograph.
"""

import io
from collections.abc import Iterable, Sequence

from PIL import Image, ImageDraw

from petri.domain.corrections import Point
from petri.domain.geometry import Ellipse
from petri.reporting.annotate import PIXEL_CENTER, outline_points


def region_mask_png(size: tuple[int, int], region: Ellipse) -> bytes:
    """One ellipse in white on black: the dish, or its searchable agar."""
    mask = Image.new("L", size)
    ImageDraw.Draw(mask).polygon(outline_points(region), fill=255)
    return _png(mask)


def mask_png(size: tuple[int, int], shapes: Iterable[Sequence[Point]]) -> bytes:
    """White colonies on black.

    Each has a black edge, so that colonies that touch are still separate and another
    program counts as many as petri.
    """
    mask = Image.new("L", size)
    draw = ImageDraw.Draw(mask)
    for edge in shapes:
        corners = [(x - PIXEL_CENTER, y - PIXEL_CENTER) for x, y in edge]
        draw.polygon(corners, fill=255, outline=0)
    return _png(mask)


def _png(mask: Image.Image) -> bytes:
    buffer = io.BytesIO()
    mask.save(buffer, "PNG")
    return buffer.getvalue()
