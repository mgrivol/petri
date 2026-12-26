"""A drawing of a plate whose colonies are known exactly."""

import cv2
import numpy as np
from PIL import Image

from petri.domain.geometry import Ellipse

DISH = Ellipse(410, 390, 340, 340, 0)
# Position and radius. The last two touch.
COLONIES = [
    (300, 300, 12),
    (520, 280, 8),
    (450, 520, 18),
    (250, 450, 6),
    (560, 450, 14),
    (582, 450, 14),
]


def draw_plate(colonies=COLONIES, dish=DISH, size=(820, 780)) -> Image.Image:
    """Pale colonies on darker agar, with the rings of a dish and some noise."""
    fine = 4  # drawn larger and reduced, for soft edges
    width, height = size
    image = np.full((height * fine, width * fine, 3), 40, np.uint8)

    def disk(x, y, radius, color, thickness=-1):
        center = (round(x * fine), round(y * fine))
        cv2.circle(image, center, round(radius * fine), color, thickness)

    disk(dish.cx, dish.cy, dish.rx, (150, 150, 145))
    disk(dish.cx, dish.cy, 0.95 * dish.rx, (120, 100, 80))
    disk(dish.cx, dish.cy, 0.92 * dish.rx, (190, 180, 170), 2 * fine)
    for x, y, radius in colonies:
        disk(x, y, radius, (225, 220, 200))
    image = cv2.resize(image, size, interpolation=cv2.INTER_AREA).astype(float)
    image += np.random.default_rng(0).normal(0, 2, image.shape)
    return Image.fromarray(np.clip(image, 0, 255).astype(np.uint8))
