"""The annotated image."""

import io
import json
import sqlite3

import pytest
from conftest import IMAGES, OUTLINE, finish
from drawn_plate import DISH
from PIL import Image, ImageChops

from petri.detection.pipeline import VERSION
from petri.domain.geometry import Ellipse
from petri.imaging.images import open_oriented
from petri.reporting.annotate import annotated_png, caption


def exported(photograph) -> Image.Image:
    return Image.open(
        io.BytesIO(annotated_png(photograph.oriented(), photograph.revision))
    )


def changed_center(before, after, x, y, reach=8):
    """Center of the pixels that differ around a point, in canonical coordinates."""
    box = (int(x) - reach, int(y) - reach, int(x) + reach + 1, int(y) + reach + 1)
    difference = ImageChops.difference(before.crop(box), after.crop(box))
    left, top, right, bottom = difference.convert("L").getbbox()
    return box[0] + (left + right) / 2, box[1] + (top + bottom) / 2


# test_import.py has every orientation, and only decoding applies it.
@pytest.mark.parametrize("orientation", ["none", 6])
def test_overlay_is_aligned_with_the_photograph(open_photograph, orientation):
    name = f"orientation_{orientation}.jpg"
    # The first marker is on the blue landmark.
    points = [(30.5, 60.5), (60.25, 40.75)]
    photograph = open_photograph(name)
    photograph.set_outline(OUTLINE)
    photograph.start_counting()
    unmarked = exported(photograph)
    for x, y in points:
        photograph.add(x, y)

    image = exported(photograph)
    assert image.format == "PNG"
    assert image.width == 120 and image.height > 80
    assert 0x0112 not in image.getexif()

    pixels = open_oriented(IMAGES / name).pixels
    annotated = image.crop((0, 0, 120, 80))
    for x, y in points:
        center = changed_center(unmarked, annotated, x, y)
        assert center == pytest.approx((x, y), abs=1)
    # Outside the outline, inside it, and the corner of the marked landmark.
    for box in ((0, 0, 15, 12), (70, 30, 100, 50), (32, 55, 35, 58)):
        assert annotated.crop(box).tobytes() == pixels.crop(box).tobytes()


def drawn(photograph, angle_deg):
    """What the export changes in the photograph, for an outline at this angle."""
    photograph.set_outline(Ellipse(60, 40, 38, 20, angle_deg))
    photograph.start_counting()
    annotated = exported(photograph).crop((0, 0, 120, 80))
    return ImageChops.difference(photograph.oriented().pixels, annotated)


def test_rotated_outline(photograph):
    # Taller than wide: 20 to each side and 38 up and down, plus the line itself.
    box = drawn(photograph, 90).convert("L").getbbox()
    assert box == pytest.approx((40, 2, 80, 78), abs=3)


def test_outline_rotates_clockwise(photograph):
    # Unlike 90 degrees, an oblique angle looks different when turned the other way.
    difference = drawn(photograph, 30)

    def drawn_near(x, y):
        return difference.crop((x - 3, y - 3, x + 4, y + 4)).getbbox() is not None

    # Ends of the long axis: y points down, so clockwise takes the right end lower.
    assert drawn_near(93, 59) and drawn_near(27, 21)
    assert not drawn_near(93, 21) and not drawn_near(27, 59)


def test_captions(settings, draft):
    assert caption(draft.revision) == [
        "Final count: 0 | Automatic: 0 | Manual: 0",
        "Manual count",
        f"Revision {draft.revision.row['id']}, save 1",
    ]
    finish(settings, draft)
    assert caption(draft.revision)[1] == "Manual count | Reviewed"
    finish(settings, draft, "unreviewable")
    # Without a count, not even zero.
    assert caption(draft.revision)[:-1] == ["Manual count | Unreviewable - no count"]


def test_caption_of_an_automatic_count(library, plate_file):
    photograph = library.open(library.add(plate_file))
    photograph.set_outline(DISH)
    photograph.count_automatically()
    source = f"Automatic count ({VERSION})"
    found = len(photograph.markers)
    assert caption(photograph.revision)[:2] == [
        f"Final count: {found} | Automatic: {found} | Manual: 0",
        source,
    ]
    # An added marker and a moved one were placed by hand. A removed one is not counted.
    moved, removed = photograph.markers[:2]
    photograph.add(400, 400)
    photograph.move(moved, moved.x + 1, moved.y)
    photograph.remove(removed)
    assert caption(photograph.revision)[:2] == [
        f"Final count: {found} | Automatic: {found - 2} | Manual: 2",
        f"{source}, corrected by hand",
    ]


def test_simulated_source_and_shapes(settings, draft):
    # Simulation does not exist yet, so give the draft a simulated starting set.
    connection = sqlite3.connect(settings.workspace / "petri.sqlite3")
    with connection:
        connection.execute(
            "UPDATE revisions SET source = 'simulated', starting_markers = ? WHERE id = ?",
            (
                json.dumps([{"id": "s1", "x": 45.5, "y": 40.5}]),
                draft.revision.row["id"],
            ),
        )
    connection.close()
    draft.reload()
    draft.add(75.5, 40.5)
    assert caption(draft.revision)[1] == "Simulated"

    image, pixels = exported(draft), draft.oriented().pixels
    # A suggestion is hollow; an addition is a plus sign, solid in the middle.
    assert image.getpixel((45, 40)) == pixels.getpixel((45, 40))
    assert image.getpixel((75, 40)) == (0xFF, 0x6E, 0xE0)
