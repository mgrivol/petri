import hashlib
import shutil

import pytest
from conftest import IMAGES
from PIL import Image

from petri.errors import PetriError
from petri.imaging.images import open_oriented

LANDMARKS = {(20, 15): (255, 0, 0), (100, 20): (0, 255, 0), (30, 60): (0, 0, 255)}


@pytest.mark.parametrize("orientation", ["none", *range(1, 9)])
def test_orientation_is_applied_once(library, open_photograph, settings, orientation):
    name = f"orientation_{orientation}.jpg"
    photograph = open_photograph(name)
    plate = photograph.plate
    original = (IMAGES / name).read_bytes()

    assert photograph.size == (120, 80)
    assert plate["exif_orientation"] == (None if orientation == "none" else orientation)
    assert plate["sha256"] == hashlib.sha256(original).hexdigest()
    stored = settings.workspace / "originals" / f"{plate['id']}.jpg"
    assert stored.read_bytes() == original

    with Image.open(library.preview(plate)) as preview:
        assert 0x0112 not in preview.getexif()
        for image in (preview, photograph.oriented().pixels):
            assert image.size == (120, 80)
            for position, expected in LANDMARKS.items():
                actual = image.getpixel(position)
                assert all(abs(a - b) < 40 for a, b in zip(actual, expected)), position


def test_bad_files_do_not_affect_good_ones(library, settings, tmp_path):
    good = (IMAGES / "orientation_6.jpg").read_bytes()
    (tmp_path / "broken.jpg").write_bytes(good[: len(good) // 2])
    (tmp_path / "notes.txt").write_bytes(b"hello")

    first = library.add(IMAGES / "orientation_6.jpg")
    for name, code in (
        ("broken.jpg", "corrupt_image"),
        ("notes.txt", "unsupported_image"),
    ):
        with pytest.raises(PetriError) as failure:
            library.add(tmp_path / name)
        assert failure.value.code == code
    second = library.add(IMAGES / "orientation_1.jpg")

    assert {plate["id"] for plate, _ in library.recent()} == {first, second}
    assert len(list((settings.workspace / "originals").iterdir())) == 2
    assert not list((settings.workspace / "staging").iterdir())


def test_transparent_and_16_bit_png(library, tmp_path):
    for mode, color in (("RGBA", (255, 0, 0, 0)), ("I;16", 65535)):
        path = tmp_path / f"{mode[0]}.png"
        Image.new(mode, (30, 20), color).save(path)
        photograph = library.open(library.add(path))
        with Image.open(library.preview(photograph.plate)) as preview:
            assert min(preview.getpixel((5, 5))) > 245
        assert min(photograph.oriented().pixels.getpixel((5, 5))) > 245


def test_missing_and_modified_originals_are_identified(library, photograph, settings):
    # The preview exists, but it does not stand in for the photograph.
    original = settings.workspace / "originals" / photograph.plate["file_ref"]
    shutil.copy(IMAGES / "orientation_3.jpg", original)
    with pytest.raises(PetriError) as failure:
        photograph.oriented()
    assert failure.value.code == "image_changed"
    original.unlink()
    with pytest.raises(PetriError) as failure:
        photograph.oriented()
    assert failure.value.code == "image_missing"

    # Opening the file again makes a new copy instead of finding the lost one.
    again = library.add(IMAGES / "orientation_none.jpg")
    assert again != photograph.plate["id"]


def test_cache_can_be_cleared(library, photograph, settings):
    shutil.rmtree(settings.cache)
    assert library.preview(photograph.plate).is_file()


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
