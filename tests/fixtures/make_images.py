"""Regenerate the synthetic images: `uv run python tests/fixtures/make_images.py`.

Every image shows the same asymmetric 120 x 80 scene once orientation is applied:
a red, a green and a blue square centered on LANDMARKS.
"""

from pathlib import Path

from PIL import Image, ImageDraw

TARGET = Path(__file__).parent / "images"
SIZE = (120, 80)
LANDMARKS = {"red": (20.5, 15.5), "lime": (100.5, 20.5), "blue": (30.5, 60.5)}

# Stored pixels are the inverse of what a viewer must apply for each EXIF value.
INVERSE = {
    2: Image.Transpose.FLIP_LEFT_RIGHT,
    3: Image.Transpose.ROTATE_180,
    4: Image.Transpose.FLIP_TOP_BOTTOM,
    5: Image.Transpose.TRANSPOSE,
    6: Image.Transpose.ROTATE_90,
    7: Image.Transpose.TRANSVERSE,
    8: Image.Transpose.ROTATE_270,
}


def scene() -> Image.Image:
    image = Image.new("RGB", SIZE, "gray")
    draw = ImageDraw.Draw(image)
    for color, (x, y) in LANDMARKS.items():
        draw.rectangle((x - 5.5, y - 5.5, x + 4.5, y + 4.5), fill=color)
    return image


def main() -> None:
    TARGET.mkdir(exist_ok=True)
    scene().save(TARGET / "orientation_none.jpg", quality=95, subsampling=0)
    for orientation in range(1, 9):
        stored = scene()
        if orientation in INVERSE:
            stored = stored.transpose(INVERSE[orientation])
        exif = Image.Exif()
        exif[0x0112] = orientation
        stored.save(
            TARGET / f"orientation_{orientation}.jpg",
            quality=95,
            subsampling=0,
            exif=exif,
        )

    # A larger plate for browser tests, with a landmark at (900.5, 500.5).
    plate = Image.new("RGB", (1200, 1000), "#222")
    draw = ImageDraw.Draw(plate)
    draw.ellipse((150, 50, 1050, 950), fill="#d8d2b0", outline="#888", width=6)
    draw.rectangle((895, 495, 905, 505), fill="red")
    plate.save(TARGET / "plate.png", optimize=True)


if __name__ == "__main__":
    main()
