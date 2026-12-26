"""Regions that may be colonies, from several thresholds at once.

No single threshold suits both faint and strong colonies. A region at one threshold
contains those it breaks into at the next, so all of them form a tree. Regions are also
cut at their narrow places, which separates colonies that touch. Which of them are
counted is decided later.
"""

from dataclasses import dataclass

import cv2
import numpy as np
from scipy import ndimage
from skimage.segmentation import watershed

from petri.detection.contrast import Contrast
from petri.detection.plate import RADIUS, SIZE
from petri.domain.tuning import Tuning

THRESHOLDS = (2.5, 4, 6, 9, 13, 19, 28, 42)
CUT_THRESHOLDS = (4, 6, 9, 13, 19)
SMALLEST_AREA = 12
LARGEST_AREA = np.pi * (Tuning.largest * RADIUS) ** 2
LARGEST_HOLE = 0.25 * np.pi * (0.1 * RADIUS) ** 2
ROUND = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
# Two centers of a region are at least about this far apart, and this deep inside it.
CENTER_WINDOW = np.ones((7, 7), np.uint8)
CENTER_DEPTH = 1.4


@dataclass(frozen=True)
class Layer:
    """Regions that do not overlap: those at one threshold, or the pieces of them."""

    threshold: float
    pieces: bool
    labels: np.ndarray  # 0 is background. Region n of this layer has the value n + 1.
    area: np.ndarray
    box: np.ndarray  # left, top, width, height
    parent: np.ndarray  # among all candidates, or -1


@dataclass(frozen=True)
class Candidates:
    """All regions, layer after layer. A region always comes after its parent."""

    layers: list[Layer]

    def __len__(self) -> int:
        return sum(len(layer.area) for layer in self.layers)

    def _joined(self, name: str, empty: np.ndarray) -> np.ndarray:
        return np.concatenate([empty, *(getattr(layer, name) for layer in self.layers)])

    @property
    def parent(self) -> np.ndarray:
        return self._joined("parent", np.empty(0, int))

    @property
    def area(self) -> np.ndarray:
        return self._joined("area", np.empty(0, int))

    @property
    def box(self) -> np.ndarray:
        return self._joined("box", np.empty((0, 4), int))

    @property
    def is_piece(self) -> np.ndarray:
        parts = [np.full(len(layer.area), layer.pieces) for layer in self.layers]
        return np.concatenate([np.empty(0, bool), *parts])

    def region(self, index: int) -> tuple[np.ndarray, int, int]:
        """The pixels of one region within its box, and the corner of that box."""
        for layer in self.layers:
            if index < len(layer.area):
                left, top, width, height = layer.box[index]
                box = layer.labels[top : top + height, left : left + width]
                return box == index + 1, int(left), int(top)
            index -= len(layer.area)
        raise IndexError(index)


def propose(contrast: Contrast) -> Candidates:
    layers: list[Layer] = []
    total = 0
    below, below_start = None, 0
    for threshold in THRESHOLDS:
        labels, area, box = _regions(contrast.distance > threshold)
        if not len(area):
            break
        parent = np.full(len(area), -1)
        if below is not None:
            inside = below.ravel()[a_pixel_of_each(labels, len(area))]
            parent = np.where(inside > 0, inside - 1 + below_start, -1)
        layers.append(Layer(threshold, False, labels, area, box, parent))
        below, below_start = labels, total
        total += len(area)
        if threshold in CUT_THRESHOLDS:
            pieces = _cut(layers[-1], below_start)
            layers.append(pieces)
            total += len(pieces.area)
    return Candidates(layers)


def _regions(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mask = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, ROUND)
    # Fill the holes that a glint leaves in a colony, but not the middle of a ring.
    _, holes, stats, _ = cv2.connectedComponentsWithStats(1 - mask, connectivity=4)
    small = stats[:, cv2.CC_STAT_AREA] < LARGEST_HOLE
    small[0] = False
    mask[small[holes]] = 1

    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    keep = stats[:, cv2.CC_STAT_AREA] >= SMALLEST_AREA
    keep[0] = False
    return _renumber(labels, keep), stats[keep, cv2.CC_STAT_AREA], stats[keep, :4]


def _cut(layer: Layer, start: int) -> Layer:
    """Give each pixel to the center it is closest to, going around narrow places."""
    mask = (layer.labels > 0).astype(np.uint8)
    depth = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
    depth = cv2.GaussianBlur(depth, (0, 0), 1.0)
    peaks = (depth == cv2.dilate(depth, CENTER_WINDOW)) & (depth > CENTER_DEPTH)
    count, centers = cv2.connectedComponents(peaks.astype(np.uint8))
    labels = watershed(-depth, centers, mask=mask > 0)

    area = np.bincount(labels.ravel(), minlength=count)
    whole = np.zeros(count, int)
    whole[1:] = layer.labels.ravel()[a_pixel_of_each(labels, count - 1)]
    # A region with one center was not cut, and is a candidate already.
    keep = (area >= SMALLEST_AREA) & (area < np.append(0, layer.area)[whole])
    keep[0] = False
    labels = _renumber(labels, keep)
    box = [
        (across.start, down.start, across.stop - across.start, down.stop - down.start)
        for down, across in ndimage.find_objects(labels)
    ]
    return Layer(
        layer.threshold,
        True,
        labels,
        area[keep],
        np.array(box, int).reshape(-1, 4),
        whole[keep] - 1 + start,
    )


def _renumber(labels: np.ndarray, keep: np.ndarray) -> np.ndarray:
    numbers = np.zeros(len(keep), np.int32)
    numbers[keep] = np.arange(1, np.count_nonzero(keep) + 1)
    return numbers[labels]


def a_pixel_of_each(labels: np.ndarray, count: int) -> np.ndarray:
    """The position in `labels.ravel()` of one pixel of each region."""
    positions = np.flatnonzero(labels)
    # The last pixel is on the edge of the region, so never in a hole that was filled.
    last = np.zeros(count + 1, int)
    last[labels.ravel()[positions]] = positions
    return last[1:]
