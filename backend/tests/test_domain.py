import json
import math
from pathlib import Path

import pytest

from petri.domain.corrections import Correction, CorrectionError, Marker, replay
from petri.domain.geometry import Ellipse, contains, roi_problem

FIXTURES = Path(__file__).parents[2] / "tests" / "fixtures"
ROIS = json.loads((FIXTURES / "roi.json").read_text("utf-8"))
CORRECTIONS = json.loads((FIXTURES / "corrections.json").read_text("utf-8"))


def by_name(cases):
    return pytest.mark.parametrize("case", cases, ids=lambda case: case["name"])


def ellipse(data):
    return Ellipse(**{key: value for key, value in data.items() if key != "type"})


def run(case):
    ops = [
        Correction(
            op["id"],
            op["action"],
            op["marker_id"],
            tuple(op["before"]) if "before" in op else None,
            tuple(op["after"]) if "after" in op else None,
        )
        for op in case["corrections"]
    ]
    return replay([Marker(**m) for m in case["starting"]], ops, ellipse(case["roi"]))


@by_name(ROIS["contains"])
def test_contains(case):
    for point in case["points"]:
        assert (
            contains(ellipse(case["roi"]), point["x"], point["y"]) is point["inside"]
        ), point


@by_name(ROIS["validity"])
def test_roi_validity(case):
    assert (
        roi_problem(ellipse(case["roi"]), case["width"], case["height"])
        == case["problem"]
    )


def test_non_finite_roi():
    assert roi_problem(Ellipse(math.nan, 5, 2, 2, 0), 10, 10) == "non_finite"


@by_name(CORRECTIONS["valid"])
def test_replay(case):
    state = run(case)
    assert vars(state.counts) == case["counts"]
    if "active" in case:
        assert [vars(marker) for marker in state.active] == case["active"]


@by_name(CORRECTIONS["invalid"])
def test_replay_rejects(case):
    with pytest.raises(CorrectionError):
        run(case)
