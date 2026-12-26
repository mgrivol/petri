"""How much each candidate looks like exactly one colony, from 0 to about 1.

The score estimates how well the region overlaps the box that a person drew around a
colony, so a region with two colonies or half of one scores less. It comes from boosted
decision trees made by tools/train_detector.py. They are stored as plain arrays, so
petri needs no machine learning library and no particular version of one.
"""

from dataclasses import asdict, dataclass
from functools import cache
from importlib.resources import files
from typing import BinaryIO

import numpy as np

from petri.detection.candidates import LARGEST_AREA, Candidates
from petri.detection.contrast import Contrast
from petri.detection.features import describe

MODEL = "model.npz"


@dataclass(frozen=True)
class Trees:
    """Nodes of all trees, one after another. A leaf leads to itself."""

    base: np.ndarray
    roots: np.ndarray
    feature: np.ndarray
    threshold: np.ndarray
    left: np.ndarray
    right: np.ndarray
    value: np.ndarray

    def predict(self, rows: np.ndarray) -> np.ndarray:
        node = np.tile(self.roots, (len(rows), 1))
        row = np.arange(len(rows))[:, None]
        while True:
            lower = rows[row, self.feature[node]] <= self.threshold[node]
            following = np.where(lower, self.left[node], self.right[node])
            if np.array_equal(following, node):
                return self.base + self.value[node].sum(1)
            node = following

    def save(self, target: BinaryIO) -> None:
        np.savez_compressed(target, **asdict(self))

    @classmethod
    def load(cls, source: BinaryIO) -> Trees:
        with np.load(source) as arrays:
            return cls(**arrays)


@cache
def _model() -> Trees:
    with (files("petri.detection") / MODEL).open("rb") as source:
        return Trees.load(source)


def score(candidates: Candidates, contrast: Contrast) -> np.ndarray:
    scores = _model().predict(describe(candidates, contrast))
    scores[candidates.area > LARGEST_AREA] = 0
    return scores
