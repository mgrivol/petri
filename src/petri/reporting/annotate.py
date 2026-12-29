"""The photograph with its outline, markers and a caption, as saved for the lab."""

import io
import math

from PIL import Image, ImageDraw, ImageFont

from petri.domain.corrections import Marker
from petri.domain.geometry import Ellipse
from petri.imaging.images import OrientedImage
from petri.storage.repository import Revision

# The same colors as the window (gui/canvas.py).
HALO = "#202020"
OUTLINE = "#ffe45c"
SUGGESTED = "#4fe3ff"
MANUAL = "#ff6ee0"

# Pillow counts from the center of the first pixel, the canonical frame from its corner.
PIXEL_CENTER = 0.5
OUTLINE_STEPS = 720
# A 12 MP photograph takes a third of the time of the default level, for 2% more bytes.
COMPRESS_LEVEL = 3

SOURCES = {"manual": "Manual count", "simulated": "Simulated"}
AUTOMATIC = "Automatic count"


def annotated_png(photograph: OrientedImage, revision: Revision) -> bytes:
    """Draw the outline and active markers, with a caption below the photograph.

    The caption extends the image downward: it covers nothing, and every pixel of
    the photograph keeps its canonical position.
    """
    image = photograph.pixels.copy()
    _draw_overlay(image, revision)
    strip = _caption_strip(caption(revision), image.width, max(image.size))
    result = Image.new("RGB", (image.width, image.height + strip.height))
    result.paste(image, (0, 0))
    result.paste(strip, (0, image.height))
    buffer = io.BytesIO()
    result.save(
        buffer,
        "PNG",
        icc_profile=photograph.icc_profile,
        compress_level=COMPRESS_LEVEL,
    )
    return buffer.getvalue()


def caption(revision: Revision) -> list[str]:
    """The counts, and how they came about.

    ASCII only: Pillow's built-in font lacks most other characters.
    """
    row = revision.row
    source = SOURCES[row["source"]]
    if revision.automatic:
        source = f"{AUTOMATIC} ({row['detector']})"
        if revision.corrections:
            source += ", corrected by hand"
    saved = f"Revision {row['id']}, save {row['save_sequence']}"
    # Only the former web interface could finish a count. Those are still opened.
    if row["status"] == "unreviewable":
        return [f"{source} | Unreviewable - no count", saved]
    if row["status"] == "reviewed":
        source += " | Reviewed"
    total = len(revision.markers)
    automatic = len(_found(revision))
    counts = (
        f"Final count: {total} | Automatic: {automatic} | Manual: {total - automatic}"
    )
    return [counts, source, saved]


def _found(revision: Revision) -> set[Marker]:
    """The markers that are where petri put them. One that was moved, like one that
    was added, was placed by hand.
    """
    return set(revision.markers) & set(revision.starting)


def _draw_overlay(image: Image.Image, revision: Revision) -> None:
    draw = ImageDraw.Draw(image)
    # Sizes follow the image, so the overlay looks alike at any resolution.
    unit = max(image.size) / 1000
    line = max(1, round(2 * unit))
    halo = line + 2 * max(1, round(unit))
    radius = max(3, round(8 * unit))

    outline = _outline_points(revision.roi)
    for width, color in ((halo, HALO), (line, OUTLINE)):
        draw.line(outline, fill=color, width=width, joint="curve")

    shapes = revision.shapes()
    for edge in shapes.values():
        corners = [(x - PIXEL_CENTER, y - PIXEL_CENTER) for x, y in edge]
        corners += corners[:2]  # close it, with a proper joint at the first corner
        for width, color in ((halo, HALO), (line, SUGGESTED)):
            draw.line(corners, fill=color, width=width, joint="curve")

    found = _found(revision)
    for marker in revision.markers:
        if marker.id in shapes:
            continue
        x, y = marker.x - PIXEL_CENTER, marker.y - PIXEL_CENTER
        suggested = marker in found
        for width, color in ((halo, HALO), (line, SUGGESTED if suggested else MANUAL)):
            if suggested:
                r = radius + width / 2
                draw.ellipse((x - r, y - r, x + r, y + r), outline=color, width=width)
            else:
                r = radius + (width - line) / 2
                draw.line((x - r, y, x + r, y), fill=color, width=width)
                draw.line((x, y - r, x, y + r), fill=color, width=width)


def _outline_points(roi: Ellipse) -> list[tuple[float, float]]:
    angle = math.radians(roi.angle_deg)
    points = []
    for step in range(OUTLINE_STEPS + 1):
        t = 2 * math.pi * step / OUTLINE_STEPS
        u, v = roi.rx * math.cos(t), roi.ry * math.sin(t)
        x = roi.cx + u * math.cos(angle) - v * math.sin(angle)
        y = roi.cy + u * math.sin(angle) + v * math.cos(angle)
        points.append((x - PIXEL_CENTER, y - PIXEL_CENTER))
    return points


def _caption_strip(lines: list[str], width: int, long_edge: int) -> Image.Image:
    # Measure once at a known size, then shrink the text if it would not fit.
    reference = ImageFont.load_default(100)
    longest = max(reference.getlength(text) for text in lines) / 100
    size = max(1.0, min(long_edge / 45, 0.94 * width / longest))
    font = ImageFont.load_default(size)
    margin = round(0.03 * width)
    spacing = math.ceil(1.4 * size)

    strip = Image.new(
        "RGB", (width, spacing * len(lines) + math.ceil(0.8 * size)), "white"
    )
    draw = ImageDraw.Draw(strip)
    for number, text in enumerate(lines):
        draw.text(
            (margin, 0.4 * size + number * spacing), text, fill="black", font=font
        )
    return strip
