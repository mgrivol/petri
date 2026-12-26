"""Numbers that describe each candidate: its shape, contrast, color and neighbors."""

import cv2
import numpy as np
from scipy.spatial import cKDTree

from petri.detection.candidates import LARGEST_AREA, Candidates, Layer
from petri.detection.contrast import Contrast
from petri.detection.plate import RADIUS, SIZE

NAMES = (
    "log_area", "roundness", "ellipse_fill", "box_fill", "perimeter",
    "contrast", "contrast_spread", "edge_contrast", "edge_steepness",
    "relative_threshold", "threshold",
    "difference_l", "difference_a", "difference_b", "agar_l", "agar_a", "agar_b",
    "from_center", "crowding_near", "crowding_far", "nearest", "similar_nearby",
    "is_piece",
)  # fmt: skip
CROWDING_WINDOWS = (41, 107)
NEIGHBORS = 6
NEARBY = 34


def describe(candidates: Candidates, contrast: Contrast) -> np.ndarray:
    """One row for each candidate, one column for each of NAMES."""
    across = cv2.Sobel(contrast.distance, cv2.CV_32F, 1, 0)
    down = cv2.Sobel(contrast.distance, cv2.CV_32F, 0, 1)
    steepness = np.hypot(across, down) / 8
    rows = [_describe(layer, contrast, steepness) for layer in candidates.layers]
    return np.concatenate([np.empty((0, len(NAMES)), np.float32), *rows])


def _describe(layer: Layer, contrast: Contrast, steepness: np.ndarray) -> np.ndarray:
    count = len(layer.area)
    labels = layer.labels.ravel()
    pixels = np.flatnonzero(labels)
    region = labels[pixels] - 1
    # Too large for a colony, and most of the work. Their rows mean nothing.
    measured = layer.area <= LARGEST_AREA
    pixels, region = pixels[measured[region]], region[measured[region]]
    area = np.where(measured, layer.area, 1)

    def mean(values: np.ndarray) -> np.ndarray:
        return np.bincount(region, values, count) / area

    y, x = (values.astype(float) for values in np.divmod(pixels, SIZE))
    center_x, center_y = mean(x), mean(y)
    # The ellipse with the same second moments. 1/12 is the extent of one pixel.
    xx = mean(x * x) - center_x**2 + 1 / 12
    yy = mean(y * y) - center_y**2 + 1 / 12
    xy = mean(x * y) - center_x * center_y
    half_trace = (xx + yy) / 2
    determinant = np.maximum(xx * yy - xy**2, 1e-9)
    root = np.sqrt(np.maximum(half_trace**2 - determinant, 0))
    roundness = np.sqrt(np.maximum(half_trace - root, 1e-9) / (half_trace + root))

    distance = contrast.distance.ravel()[pixels]
    strength = np.maximum(mean(distance), 1e-3)
    spread = np.sqrt(np.maximum(mean(distance**2) - strength**2, 0))

    last = labels.size - 1
    on_edge = np.zeros(len(pixels), bool)
    for step in (-1, 1, -SIZE, SIZE):
        on_edge |= labels[np.clip(pixels + step, 0, last)] != region + 1
    perimeter = np.maximum(np.bincount(region[on_edge], minlength=count), 1)

    def edge_mean(values: np.ndarray) -> np.ndarray:
        return np.bincount(region[on_edge], values[on_edge], count) / perimeter

    foreground = (layer.labels > 0).astype(np.float32)
    middle = (
        np.clip(center_y, 0, SIZE - 1).astype(int),
        np.clip(center_x, 0, SIZE - 1).astype(int),
    )
    crowding = [
        cv2.blur(foreground, (window, window))[middle] for window in CROWDING_WINDOWS
    ]
    nearest, similar = _neighbors(center_x, center_y, area, measured)
    difference = contrast.difference.reshape(-1, 3)[pixels]
    agar = contrast.agar.reshape(-1, 3)[pixels]
    columns = (
        np.log(area),
        roundness,
        area / (4 * np.pi * np.sqrt(determinant)),
        area / (layer.box[:, 2] * layer.box[:, 3]),
        perimeter / np.sqrt(area),
        strength,
        spread / strength,
        edge_mean(distance) / strength,
        edge_mean(steepness.ravel()[pixels]) / strength,
        layer.threshold / strength,
        np.full(count, layer.threshold),
        *(mean(difference[:, channel]) for channel in range(3)),
        *(mean(agar[:, channel]) for channel in range(3)),
        np.hypot(center_x + 0.5 - RADIUS, center_y + 0.5 - RADIUS) / RADIUS,
        *crowding,
        nearest,
        similar,
        np.full(count, layer.pieces),
    )
    return np.column_stack(columns).astype(np.float32)


def _neighbors(
    x: np.ndarray, y: np.ndarray, area: np.ndarray, measured: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Distance to the nearest region, and how many of similar size are nearby.

    Printed text is a row of dots that otherwise look like small colonies.
    """
    nearest, similar = np.zeros(len(x)), np.zeros(len(x))
    known = np.flatnonzero(measured)
    if len(known) > 1:
        centers = np.column_stack((x, y))[known]
        size = np.log(area[known])
        # The first neighbor of each region is the region itself.
        found = min(NEIGHBORS + 1, len(known))
        distance, other = cKDTree(centers).query(centers, k=found)
        alike = np.abs(size[other] - size[:, None]) < 0.5
        nearest[known] = distance[:, 1]
        similar[known] = (alike & (distance < NEARBY)).sum(1)
    return nearest, similar
