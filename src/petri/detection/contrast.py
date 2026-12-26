"""How much each pixel differs from the agar around it, whether lighter or darker.

The researcher can point at bare agar, where the estimate of it is wrong, and at
colonies, so that only differences towards their colors count.
"""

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
# The color of a spot is the median this far around it. A spot of agar corrects the
# estimate about as far around it as the window above reaches.
SPOT = 4
SPOT_REACH = 0.5 * WINDOW * SIZE / SMALL
# What differs less than this from the agar has no color of its own. Fewer pixels than
# in the smallest candidate are noise.
FAINTEST = 2.5
FEWEST = 12
# How closely a pixel must differ from the agar in the same direction as a colony: the
# cosine of the angle in L, a and b. How strongly it differs does not matter, as small
# colonies are faint. On labeled photographs 0.8 loses no colonies, and 0.9 does.
ALIKE = 0.8
NONE = np.empty((0, 2))


@dataclass(frozen=True)
class Contrast:
    # The length of `difference`: the usual color difference, dE. With spots of colonies,
    # only the part of it towards one of their colors, and 0 for any other color.
    distance: np.ndarray
    difference: np.ndarray  # in L, a and b
    agar: np.ndarray


def measure_contrast(
    plate: Plate, agar_spots: np.ndarray = NONE, colony_spots: np.ndarray = NONE
) -> Contrast:
    """The spots are (x, y) rows, in pixels of the plate."""
    agar = _agar(plate)
    rings = _rings(np.where(plate.inside[..., None], plate.lab - agar, 0))
    share = np.clip(
        (distance_from_center() - RINGS_FROM) / (RINGS_FULL - RINGS_FROM), 0, 1
    )
    agar = agar + share[..., None] * rings
    # After the rings, which would take a crowded edge for one of them.
    agar = _through(agar_spots, plate.lab, agar)
    difference = plate.lab - agar
    colors = _colors(difference, colony_spots, FAINTEST)
    difference[~plate.inside] = 0
    distance = np.sqrt((difference**2).sum(2))
    strength = np.linalg.norm(colors, axis=1)
    colors = colors[strength > FAINTEST] / strength[strength > FAINTEST, None]
    if len(colors):
        towards = (difference @ colors.T).max(2)
        distance = np.where(towards >= ALIKE * distance, towards, 0)
    return Contrast(distance, difference, agar)


def _colors(image: np.ndarray, spots: np.ndarray, faintest: float = 0) -> np.ndarray:
    """One row for each spot, with the median color around it.

    Pixels up to `faintest` are left out, as a small colony has more agar around it.
    """
    colors = np.empty((len(spots), 3), np.float32)
    for row, (x, y) in enumerate(np.clip(spots, 0, SIZE - 1).astype(int)):
        around = image[max(0, y - SPOT) : y + SPOT + 1, max(0, x - SPOT) : x + SPOT + 1]
        around = around.reshape(-1, 3)
        strong = around[np.linalg.norm(around, axis=1) > faintest]
        colors[row] = np.median(strong, axis=0) if len(strong) >= FEWEST else 0
    return colors


def _through(spots: np.ndarray, lab: np.ndarray, agar: np.ndarray) -> np.ndarray:
    """The agar, corrected around spots where its color is known."""
    if not len(spots):
        return agar
    errors = _colors(lab - agar, spots)
    place = np.arange(SIZE, dtype=np.float32) + 0.5
    total = np.zeros((SIZE, SIZE, 1), np.float32)
    correction = np.zeros_like(agar)
    for (x, y), error in zip(spots, errors):
        away = ((place - x) ** 2)[None, :] + ((place - y) ** 2)[:, None]
        weight = np.exp(-away / (2 * (SPOT_REACH / 2) ** 2))[..., None]
        weight = weight.astype(np.float32)
        total += weight
        correction += weight * error
    # Spots close together share the correction. One on its own fades with distance.
    return agar + correction / np.maximum(total, 1)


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
