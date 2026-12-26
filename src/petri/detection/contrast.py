"""How much each pixel differs from the agar around it, whether lighter or darker."""

from dataclasses import dataclass

import cv2
import numpy as np
from scipy import ndimage

from petri.detection.plate import RADIUS, SIZE, Plate, distance_from_center

# The agar is the median around each pixel, on a small copy because it changes slowly.
SMALL = 192
WINDOW = 41
# The rings of the rim are removed as the median along each circle, over 90 degrees.
ANGLES = 720
SECTORS = 60
SAMPLES = 120
REACH = 15
RINGS_FROM, RINGS_FULL = 0.5, 0.6


@dataclass(frozen=True)
class Contrast:
    distance: np.ndarray  # the length of `difference`: the usual color difference, dE
    difference: np.ndarray  # in L, a and b
    agar: np.ndarray


def measure_contrast(plate: Plate) -> Contrast:
    agar = _agar(plate)
    rings = _rings(np.where(plate.inside[..., None], plate.lab - agar, 0))
    share = np.clip(
        (distance_from_center() - RINGS_FROM) / (RINGS_FULL - RINGS_FROM), 0, 1
    )
    agar = agar + share[..., None] * rings
    difference = plate.lab - agar
    difference[~plate.inside] = 0
    distance = np.sqrt((difference**2).sum(2))
    return Contrast(distance, difference, agar)


def _agar(plate: Plate) -> np.ndarray:
    small = (SMALL, SMALL)
    inside = cv2.resize(
        plate.inside.astype(np.uint8), small, interpolation=cv2.INTER_NEAREST
    ).astype(bool)
    if not inside.any():
        return plate.lab.copy()
    # Outside the dish, repeat the nearest pixel of the dish.
    nearest = ndimage.distance_transform_edt(
        ~inside, return_distances=False, return_indices=True
    )
    channels = []
    for channel in cv2.split(plate.lab):
        values = cv2.resize(channel, small, interpolation=cv2.INTER_AREA)
        low, high = np.percentile(values[inside], (0.1, 99.9))
        high = max(high, low + 1)
        # OpenCV's median takes whole numbers only for a window this large.
        levels = np.clip((values[tuple(nearest)] - low) / (high - low) * 255, 0, 255)
        median = cv2.medianBlur(levels.astype(np.uint8), WINDOW).astype(np.float32)
        median = cv2.GaussianBlur(median, (0, 0), 3) / 255 * (high - low) + low
        channels.append(cv2.resize(median.astype(np.float32), (SIZE, SIZE)))
    return cv2.merge(channels)


def _rings(difference: np.ndarray) -> np.ndarray:
    """What is common to a long stretch of the same circle around the center."""
    center = (RADIUS - 0.5, RADIUS - 0.5)
    how = cv2.WARP_POLAR_LINEAR | cv2.WARP_FILL_OUTLIERS
    # One row for each angle, one column for each distance from the center.
    polar = cv2.warpPolar(
        difference.astype(np.float32), (RADIUS, ANGLES), center, RADIUS, how
    )
    samples = polar[:: ANGLES // SAMPLES]
    around = np.concatenate((samples[-REACH:], samples, samples[:REACH]))
    step = SAMPLES // SECTORS
    medians = np.stack(
        [
            np.median(around[start : start + 2 * REACH + 1], axis=0)
            for start in range(0, SAMPLES, step)
        ]
    )
    # Back to one row for each angle, blending neighboring sectors.
    position = np.arange(ANGLES) * SECTORS / ANGLES
    before = position.astype(int)
    blend = (position - before)[:, None, None]
    smooth = medians[before] * (1 - blend) + medians[(before + 1) % SECTORS] * blend
    return cv2.warpPolar(
        smooth.astype(np.float32),
        (SIZE, SIZE),
        center,
        RADIUS,
        how | cv2.WARP_INVERSE_MAP,
    )
