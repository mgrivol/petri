import os
import warnings
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from PIL import Image, ImageOps

from petri.errors import PetriError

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
        raise PetriError(
            "unsupported_image", "This is not a readable JPEG or PNG file."
        ) from error
    except Image.DecompressionBombError as error:
        raise PetriError(
            "image_too_large", "This image has too many pixels to open."
        ) from error
    except (OSError, SyntaxError, ValueError) as error:
        raise PetriError(
            "corrupt_image", "The image data is damaged or incomplete."
        ) from error

    info = ImageInfo(extension, orientation, image.width, image.height)
    return OrientedImage(image, profile, info)


def write_preview(original: Path, target: Path) -> ImageInfo:
    """Write a smaller copy. It has no orientation tag, so it is never reapplied."""
    oriented = open_oriented(original)
    image = oriented.pixels
    image.thumbnail((PREVIEW_EDGE, PREVIEW_EDGE), Image.Resampling.LANCZOS)
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(f"{uuid4().hex}.partial")
    try:
        image.save(partial, "JPEG", icc_profile=oriented.icc_profile, quality=88)
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)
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
