import hashlib
import io
import shutil

import pytest
from conftest import IMAGES
from PIL import Image

from petri.imaging.images import open_oriented

LANDMARKS = {(20, 15): (255, 0, 0), (100, 20): (0, 255, 0), (30, 60): (0, 0, 255)}


@pytest.mark.parametrize("orientation", ["none", *range(1, 9)])
def test_orientation_is_applied_once(client, send, settings, orientation):
    name = f"orientation_{orientation}.jpg"
    plate = send(name).json()
    original = (IMAGES / name).read_bytes()

    assert (plate["width"], plate["height"]) == (120, 80)
    assert plate["exif_orientation"] == (None if orientation == "none" else orientation)
    assert plate["sha256"] == hashlib.sha256(original).hexdigest()
    assert (
        settings.workspace / "originals" / f"{plate['id']}.jpg"
    ).read_bytes() == original

    for variant in ("preview", "full"):
        response = client.get(f"/api/plates/{plate['id']}/image/{variant}")
        image = Image.open(io.BytesIO(response.content))
        assert image.size == (120, 80)
        assert 0x0112 not in image.getexif()
        for position, expected in LANDMARKS.items():
            actual = image.getpixel(position)
            assert all(abs(a - b) < 40 for a, b in zip(actual, expected)), (
                variant,
                position,
            )


def test_bad_files_do_not_affect_good_ones(client, project, send, settings):
    good = (IMAGES / "orientation_6.jpg").read_bytes()
    assert send("a.jpg", good).status_code == 201
    corrupt = send("broken.jpg", good[: len(good) // 2])
    assert (corrupt.status_code, corrupt.json()["code"]) == (422, "corrupt_image")
    unsupported = send("notes.txt", b"hello")
    assert (unsupported.status_code, unsupported.json()["code"]) == (
        422,
        "unsupported_image",
    )
    assert send("a.jpg", good).status_code == 201

    plates = client.get(f"/api/projects/{project}/plates").json()
    assert [plate["label"] for plate in plates] == ["a.jpg", "a.jpg"]
    assert plates[0]["id"] != plates[1]["id"]
    assert len(list((settings.workspace / "originals").iterdir())) == 2
    assert not list((settings.workspace / "staging").iterdir())


def test_filename_is_only_a_label(send):
    assert (
        send(
            "..\\..\\C:\\été 1.jpg", (IMAGES / "orientation_1.jpg").read_bytes()
        ).json()["filename"]
        == "été 1.jpg"
    )


def test_transparent_and_16_bit_png(client, send):
    for mode, color in (("RGBA", (255, 0, 0, 0)), ("I;16", 65535)):
        buffer = io.BytesIO()
        Image.new(mode, (30, 20), color).save(buffer, "PNG")
        plate = send("image.png", buffer.getvalue()).json()
        preview = client.get(f"/api/plates/{plate['id']}/image/preview").content
        assert min(Image.open(io.BytesIO(preview)).getpixel((5, 5))) > 245


def test_missing_and_modified_originals_are_identified(
    client, project, plate, settings
):
    url = f"/api/plates/{plate['id']}/image/full"
    original = settings.workspace / "originals" / f"{plate['id']}.jpg"
    shutil.copy(IMAGES / "orientation_3.jpg", original)
    assert client.get(url).json()["code"] == "image_changed"
    original.unlink()
    assert client.get(url).json()["code"] == "image_missing"
    assert (
        client.get(f"/api/projects/{project}/plates").json()[0]["image_available"]
        is False
    )


def test_cache_can_be_cleared(client, plate, settings):
    shutil.rmtree(settings.cache)
    assert client.get(f"/api/plates/{plate['id']}/image/preview").status_code == 200


@pytest.mark.parametrize(
    ("mode", "format", "space", "kept"),
    [
        ("RGB", "JPEG", b"RGB ", True),
        ("CMYK", "JPEG", b"CMYK", False),
        ("L", "PNG", b"GRAY", False),
    ],
)
def test_only_an_rgb_color_profile_is_kept(tmp_path, mode, format, space, kept):
    # A profile header names its color space at byte 16.
    profile = bytes(16) + space + bytes(108)
    original = tmp_path / "original"
    Image.new(mode, (20, 16)).save(original, format, icc_profile=profile)
    oriented = open_oriented(original)
    assert oriented.pixels.mode == "RGB"
    assert oriented.icc_profile == (profile if kept else None)
