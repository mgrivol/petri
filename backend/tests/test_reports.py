import io
import json
import shutil
import sqlite3
from itertools import count

import pytest
from conftest import IMAGES, ROI
from fastapi.testclient import TestClient
from PIL import Image, ImageChops

from petri.api import create_app
from petri.config import Settings
from petri.imaging.images import open_oriented
from petri.reporting.annotate import annotated_png, caption
from petri.storage.database import Database
from petri.storage.repository import Repository

ids = count(1)


def post(client, path, **body):
    response = client.post(f"/api{path}", json={"request_id": f"x{next(ids)}", **body})
    assert response.is_success, response.text
    return response.json()


def add(marker_id, x, y):
    return {
        "id": f"add-{marker_id}",
        "action": "add",
        "marker_id": marker_id,
        "after": [x, y],
    }


def start(client, plate):
    outline = post(client, f"/plates/{plate['id']}/revisions", roi=ROI)
    return post(client, f"/revisions/{outline['id']}/start-manual", expected_sequence=1)


def save(client, revision, *append):
    sequence = revision["save_sequence"]
    path = f"/revisions/{revision['id']}/edits"
    post(client, path, expected_sequence=sequence, keep=0, append=append)
    return client.get(f"/api/revisions/{revision['id']}").json()


def complete(client, revision, **body):
    path = f"/revisions/{revision['id']}/complete"
    return post(client, path, expected_sequence=revision["save_sequence"], **body)


def export(client, revision):
    return client.get(
        f"/api/revisions/{revision['id']}/annotated.png",
        params={"sequence": revision["save_sequence"]},
    )


def stored(settings: Settings, revision):
    """The revision as the report code receives it."""
    repository = Repository(Database(settings.workspace / "petri.sqlite3"))
    return repository.snapshot(revision["id"], revision["save_sequence"])[1]


def changed_center(before, after, x, y, reach=8):
    """Center of the pixels that differ around a point, in canonical coordinates."""
    box = (int(x) - reach, int(y) - reach, int(x) + reach + 1, int(y) + reach + 1)
    difference = ImageChops.difference(before.crop(box), after.crop(box))
    left, top, right, bottom = difference.convert("L").getbbox()
    return box[0] + (left + right) / 2, box[1] + (top + bottom) / 2


@pytest.mark.parametrize("orientation", ["none", *range(1, 9)])
def test_overlay_is_aligned_with_the_photograph(client, send, orientation):
    name = f"orientation_{orientation}.jpg"
    # The first marker is on the blue landmark.
    points = [(30.5, 60.5), (60.25, 40.75)]
    draft = start(client, send(name).json())
    unmarked = Image.open(io.BytesIO(export(client, draft).content))
    draft = save(client, draft, *(add(f"m{int(x)}", x, y) for x, y in points))

    response = export(client, draft)
    assert response.headers["content-type"] == "image/png"
    image = Image.open(io.BytesIO(response.content))
    assert image.width == 120 and image.height > 80
    assert 0x0112 not in image.getexif()

    photograph = open_oriented(IMAGES / name).pixels
    annotated = image.crop((0, 0, 120, 80))
    for x, y in points:
        center = changed_center(unmarked, annotated, x, y)
        assert center == pytest.approx((x, y), abs=1)
    # Outside the outline, inside it, and the corner of the marked landmark.
    for box in ((0, 0, 15, 12), (70, 30, 100, 50), (32, 55, 35, 58)):
        assert annotated.crop(box).tobytes() == photograph.crop(box).tobytes()


def test_rotated_outline(client, plate):
    roi = {**ROI, "rx": 38, "ry": 20, "angle_deg": 90}
    outline = post(client, f"/plates/{plate['id']}/revisions", roi=roi)
    path = f"/revisions/{outline['id']}/start-manual"
    draft = post(client, path, expected_sequence=1)

    annotated = Image.open(io.BytesIO(export(client, draft).content))
    photograph = open_oriented(IMAGES / "orientation_none.jpg").pixels
    difference = ImageChops.difference(photograph, annotated.crop((0, 0, 120, 80)))
    # Taller than wide: 20 to each side and 38 up and down, plus the line itself.
    assert difference.convert("L").getbbox() == pytest.approx((40, 2, 80, 78), abs=3)


def test_outline_rotates_clockwise(client, plate):
    # Unlike 90 degrees, an oblique angle looks different when turned the other way.
    roi = {**ROI, "rx": 38, "ry": 20, "angle_deg": 30}
    outline = post(client, f"/plates/{plate['id']}/revisions", roi=roi)
    path = f"/revisions/{outline['id']}/start-manual"
    draft = post(client, path, expected_sequence=1)

    annotated = Image.open(io.BytesIO(export(client, draft).content))
    photograph = open_oriented(IMAGES / "orientation_none.jpg").pixels
    difference = ImageChops.difference(photograph, annotated.crop((0, 0, 120, 80)))

    def drawn_near(x, y):
        return difference.crop((x - 3, y - 3, x + 4, y + 4)).getbbox() is not None

    # Ends of the long axis: y points down, so clockwise takes the right end lower.
    assert drawn_near(93, 59) and drawn_near(27, 21)
    assert not drawn_near(93, 21) and not drawn_near(27, 59)


def test_captions(client, settings, plate):
    draft = start(client, plate)
    assert caption(stored(settings, draft)) == [
        "Manual count | Draft - not a final count",
        f"Revision {draft['id']}, save 2",
    ]
    zero = complete(client, draft, confirm_zero=True)
    assert caption(stored(settings, zero))[0] == (
        "Manual count | Reviewed - final count 0"
    )
    child = post(client, f"/revisions/{zero['id']}/correct")
    path = f"/revisions/{child['id']}/unreviewable"
    unreviewable = post(client, path, expected_sequence=1)
    assert caption(stored(settings, unreviewable))[0] == (
        "Manual count | Unreviewable - no count"
    )
    outline = post(client, f"/plates/{plate['id']}/revisions", roi={**ROI, "rx": 40})
    path = f"/revisions/{outline['id']}/unreviewable"
    uncounted = post(client, path, expected_sequence=1)
    assert caption(stored(settings, uncounted))[0] == (
        "Not counted | Unreviewable - no count"
    )


def test_simulated_source_and_shapes(client, settings, plate):
    draft = start(client, plate)
    # Simulation does not exist yet, so give the draft a simulated starting set.
    connection = sqlite3.connect(settings.workspace / "petri.sqlite3")
    with connection:
        connection.execute(
            "UPDATE revisions SET source = 'simulated', starting_markers = ? WHERE id = ?",
            (json.dumps([{"id": "s1", "x": 45.5, "y": 40.5}]), draft["id"]),
        )
    connection.close()
    revision = stored(settings, save(client, draft, add("m1", 75.5, 40.5)))
    assert caption(revision)[0].startswith("Simulated | ")

    photograph = open_oriented(IMAGES / "orientation_none.jpg")
    image = Image.open(io.BytesIO(annotated_png(photograph, revision)))
    # A suggestion is hollow; an addition is a plus sign, solid in the middle.
    assert image.getpixel((45, 40)) == photograph.pixels.getpixel((45, 40))
    assert image.getpixel((75, 40)) == (0xFF, 0x6E, 0xE0)


def test_only_the_requested_version_is_exported(client, plate):
    outline = post(client, f"/plates/{plate['id']}/revisions", roi=ROI)
    refused = export(client, outline)
    assert (refused.status_code, refused.json()["code"]) == (409, "wrong_status")

    draft = post(
        client, f"/revisions/{outline['id']}/start-manual", expected_sequence=1
    )
    save(client, draft, add("m1", 60, 40))
    stale = export(client, draft)
    assert (stale.status_code, stale.json()["code"]) == (409, "stale_sequence")


def test_original_is_checked_even_when_display_copies_exist(client, settings, plate):
    draft = start(client, plate)
    for variant in ("preview", "full"):
        client.get(f"/api/plates/{plate['id']}/image/{variant}")
    assert export(client, draft).status_code == 200

    original = settings.workspace / "originals" / f"{plate['id']}.jpg"
    shutil.copy(IMAGES / "orientation_3.jpg", original)
    changed = export(client, draft)
    assert (changed.status_code, changed.json()["code"]) == (409, "image_changed")
    original.unlink()
    missing = export(client, draft)
    assert (missing.status_code, missing.json()["code"]) == (409, "image_missing")


def test_a_reviewed_result_is_reproducible(client, settings, plate):
    draft = save(client, start(client, plate), add("m1", 60, 40))
    reviewed = complete(client, draft)
    before = export(client, reviewed).content

    client.patch(f"/api/plates/{plate['id']}", json={"label": "Renamed"})
    child = post(client, f"/revisions/{reviewed['id']}/correct")
    save(client, child, add("m2", 50, 40))
    with TestClient(
        create_app(settings), base_url="http://127.0.0.1:8000"
    ) as restarted:
        assert export(restarted, reviewed).content == before
