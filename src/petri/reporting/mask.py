"""The colonies as a black and white image, for other programs."""

import io
from collections.abc import Iterable, Sequence

from PIL import Image, ImageDraw

from petri.domain.corrections import Point
from petri.reporting.annotate import PIXEL_CENTER


def mask_png(size: tuple[int, int], shapes: Iterable[Sequence[Point]]) -> bytes:
    """White colonies on black, pixel for pixel over the upright photograph.

    Each has a black edge, so that colonies that touch are still separate and another
    program counts as many as petri.
    """
    mask = Image.new("L", size)
    draw = ImageDraw.Draw(mask)
    for edge in shapes:
        corners = [(x - PIXEL_CENTER, y - PIXEL_CENTER) for x, y in edge]
        draw.polygon(corners, fill=255, outline=0)
    buffer = io.BytesIO()
    mask.save(buffer, "PNG")
    return buffer.getvalue()
