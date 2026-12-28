"""All steps from a photograph to its colonies, in order."""

from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image
from skimage.measure import find_contours

from petri.detection import dish
from petri.detection.candidates import Candidates, propose
from petri.detection.contrast import measure_contrast
from petri.detection.plate import Plate, flatten
from petri.detection.scoring import limit_size, score
from petri.detection.selection import select
from petri.domain.corrections import Point
from petri.domain.geometry import Ellipse, contains
from petri.domain.tuning import SpotKind, Tuning

# Saved with every automatic count. Change it whenever the same photograph could give
# a different one.
VERSION = "trees-1"
# How far a simplified edge may be from the real one, in pixels of the plate.
TOLERANCE = 0.25


@dataclass(frozen=True)
class Colony:
    x: float
    y: float
    edge: tuple[Point, ...]  # corners of a polygon


def find_dish(photograph: Image.Image) -> Ellipse | None:
    """The outline of the dish, or None if it is not clear where it is."""
    return dish.find_dish(np.asarray(photograph))


def find_colonies(
    photograph: Image.Image, outline: Ellipse, tuning: Tuning = Tuning()
) -> list[Colony]:
    """The colonies inside the outline, in the coordinates of the photograph."""
    return Detector(photograph).find_colonies(outline, tuning)


class Detector:
    """Counts one photograph again and again, while the researcher tries settings.

    It remembers the slow steps, which the limits of the size do not change.
    """

    def __init__(self, photograph: Image.Image) -> None:
        self._pixels = np.asarray(photograph)
        self._settings: object = None
        self._scored: tuple[Plate, Candidates, np.ndarray]

    def find_colonies(self, outline: Ellipse, tuning: Tuning) -> list[Colony]:
        settings = (outline, tuning.usable, tuning.spots)
        if settings != self._settings:
            self._scored = self._score(outline, tuning)
            self._settings = settings
        plate, candidates, scores = self._scored
        scores = limit_size(scores, candidates, tuning.smallest, tuning.largest)
        chosen = select(candidates.parent, candidates.is_piece, scores)
        return [_colony(candidates, index, plate) for index in chosen]

    def _score(
        self, outline: Ellipse, tuning: Tuning
    ) -> tuple[Plate, Candidates, np.ndarray]:
        plate = flatten(self._pixels, outline, tuning.usable)

        def spots(kind: SpotKind) -> np.ndarray:
            # The outline may have changed since they were placed.
            places = [p for p in tuning.places(kind) if contains(outline, *p)]
            return plate.from_photograph(np.array(places, float).reshape(-1, 2))

        contrast = measure_contrast(plate, spots("agar"), spots("colony"))
        candidates = propose(contrast)
        return plate, candidates, score(candidates, contrast)


def _colony(candidates: Candidates, index: int, plate: Plate) -> Colony:
    region, left, top = candidates.region(index)
    y, x = np.nonzero(region)
    center = np.array([[x.mean(), y.mean()]])
    # The edge runs between the pixels inside and those outside. The longest one is the
    # outer edge, and the others surround holes. "high" keeps pixels that touch at a
    # corner together, as `candidates` does.
    edges = find_contours(np.pad(region, 1).astype(float), 0.5, "high")
    longest = max(edges, key=len)[:-1, ::-1].astype(np.float32) - 1
    edge = cv2.approxPolyDP(longest, TOLERANCE, closed=True)[:, 0]
    corner = (left + 0.5, top + 0.5)
    ((center_x, center_y),) = plate.to_photograph(center + corner)
    points = plate.to_photograph(edge + corner)
    return Colony(
        float(center_x),
        float(center_y),
        tuple((round(float(x), 1), round(float(y), 1)) for x, y in points),
    )
