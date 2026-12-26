"""The dish as a square image in which it always has the same size and is a circle.

Every size in the later steps is in pixels of this image, whatever the camera was.
"""

import math
from dataclasses import dataclass

import cv2
import numpy as np

from petri.domain.geometry import Ellipse
from petri.domain.tuning import Tuning

RADIUS = 512
SIZE = 2 * RADIUS
SMOOTHING = 0.8


@dataclass(frozen=True)
class Plate:
    lab: np.ndarray  # SIZE x SIZE x 3, L from 0 to 100
    inside: np.ndarray  # where there is both dish and photograph
    _matrix: np.ndarray
    _offset: np.ndarray

    def to_photograph(self, points: np.ndarray) -> np.ndarray:
        """Turn (x, y) rows into the photograph's own coordinates."""
        return points @ self._matrix.T + self._offset

    def from_photograph(self, points: np.ndarray) -> np.ndarray:
        return (points - self._offset) @ np.linalg.inv(self._matrix).T


def flatten(
    photograph: np.ndarray, outline: Ellipse, usable: float = Tuning.usable
) -> Plate:
    """`usable` is the share of the radius that is inside, to leave out the rim."""
    angle = math.radians(outline.angle_deg)
    turn = np.array(
        [[math.cos(angle), -math.sin(angle)], [math.sin(angle), math.cos(angle)]]
    )
    matrix = turn @ np.diag([outline.rx / RADIUS, outline.ry / RADIUS]) @ turn.T
    offset = np.array([outline.cx, outline.cy]) - matrix @ (RADIUS, RADIUS)

    shrink = min(outline.rx, outline.ry) / RADIUS
    if shrink > 1.4:  # otherwise dust and noise turn into speckles
        photograph = cv2.GaussianBlur(photograph, (0, 0), 0.4 * shrink)
    # OpenCV counts from the center of the first pixel, petri from its corner.
    half = np.array([0.5, 0.5])
    to_source = np.column_stack((matrix, matrix @ half + offset - half))

    def warp(image: np.ndarray, how: int) -> np.ndarray:
        return cv2.warpAffine(
            image, to_source, (SIZE, SIZE), flags=how | cv2.WARP_INVERSE_MAP
        )

    height, width = photograph.shape[:2]
    pixels = warp(photograph, cv2.INTER_LINEAR).astype(np.float32) / 255
    covered = warp(np.ones((height, width), np.uint8), cv2.INTER_NEAREST) > 0
    lab = cv2.cvtColor(pixels, cv2.COLOR_RGB2Lab)
    lab = cv2.GaussianBlur(lab, (0, 0), SMOOTHING)
    return Plate(lab, covered & (distance_from_center() < usable), matrix, offset)


def distance_from_center() -> np.ndarray:
    """For each pixel of a plate, from 0 in the middle to 1 on the outline."""
    along = (np.arange(SIZE, dtype=np.float32) + 0.5 - RADIUS) / RADIUS
    return np.hypot(along[None, :], along[:, None])
