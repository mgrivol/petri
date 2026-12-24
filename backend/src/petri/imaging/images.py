import os
import warnings
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from PIL import Image, ImageOps

from petri.errors import Invalid

PREVIEW_EDGE = 2048
ORIENTATION_TAG = 0x0112


@dataclass(frozen=True)
class ImageInfo:
    extension: str
    exif_orientation: int | None
    width: int
    height: int


@dataclass(frozen=True)
class OrientedImage:
    """Full-resolution RGB pixels in the canonical frame."""

    pixels: Image.Image
    icc_profile: bytes | None
    info: ImageInfo


def open_oriented(original: Path) -> OrientedImage:
    """Decode an original and apply its EXIF orientation. Nothing else may apply it."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            with Image.open(original, formats=["JPEG", "PNG"]) as source:
                extension = ".png" if source.format == "PNG" else ".jpg"
                orientation = source.getexif().get(ORIENTATION_TAG)
                profile = _rgb_profile(source.info.get("icc_profile"))
                image = _to_rgb(ImageOps.exif_transpose(source))
    except Image.UnidentifiedImageError as error:
        raise Invalid(
            "unsupported_image", "This is not a readable JPEG or PNG file."
        ) from error
    except Image.DecompressionBombError as error:
        raise Invalid(
            "image_too_large", "This image has too many pixels to open."
        ) from error
    except (OSError, SyntaxError, ValueError) as error:
        raise Invalid(
            "corrupt_image", "The image data is damaged or incomplete."
        ) from error

    info = ImageInfo(extension, orientation, image.width, image.height)
    return OrientedImage(image, profile, info)


def write_derived(
    original: Path, preview: Path | None = None, full: Path | None = None
) -> ImageInfo:
    """Write display images. They carry no orientation tag, so it is never reapplied."""
    oriented = open_oriented(original)
    image, profile = oriented.pixels, oriented.icc_profile
    if full:
        _save(image, full, profile, quality=95, subsampling=0)
    if preview:
        image.thumbnail((PREVIEW_EDGE, PREVIEW_EDGE), Image.Resampling.LANCZOS)
        _save(image, preview, profile, quality=88)
    return oriented.info


def _rgb_profile(profile: bytes | None) -> bytes | None:
    """Drop a gray or CMYK profile, which would misdescribe the converted pixels."""
    # The ICC header names the color space of the pixels in bytes 16 to 19.
    return profile if profile and profile[16:20] == b"RGB " else None


def _to_rgb(image: Image.Image) -> Image.Image:
    if image.mode.startswith("I"):  # 16-bit grayscale PNG
        image = image.convert("I").point(lambda value: value * (1 / 256)).convert("L")
    if image.has_transparency_data:
        rgba = image.convert("RGBA")
        image = Image.new("RGB", rgba.size, "white")
        image.paste(rgba, mask=rgba.getchannel("A"))
    return image.convert("RGB")


def _save(
    image: Image.Image, target: Path, profile: bytes | None, **options: int
) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(f"{uuid4().hex}.partial")
    try:
        image.save(partial, "JPEG", icc_profile=profile, **options)
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)
