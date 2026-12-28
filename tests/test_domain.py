import json
import math
from pathlib import Path

import pytest

from petri.domain.corrections import (
    Correction,
    CorrectionError,
    Marker,
    carry_over,
    replay,
)
from petri.domain.geometry import Ellipse, contains, roi_problem, surrounds

FIXTURES = Path(__file__).parent / "fixtures"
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
    markers = run(case)
    assert len(markers) == case["count"]
    if "active" in case:
        assert [vars(marker) for marker in markers] == case["active"]


@by_name(CORRECTIONS["invalid"])
def test_replay_rejects(case):
    with pytest.raises(CorrectionError):
        run(case)


# Bringing corrections along to another count

DISH = Ellipse(500, 500, 400, 400, 0)


def colony(name, x, y, half=10):
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    return {Marker(name, x, y): [(x + half * i, y + half * j) for i, j in corners]}


def counted_again(before, corrected, found, roi=DISH):
    """Where the markers of the second count are, checking that it can be saved."""
    starting, corrections = carry_over(before, corrected, found, roi)
    return sorted((m.x, m.y) for m in replay(starting, corrections, roi)), starting


def test_a_point_in_a_polygon():
    corner = [(0, 0), (10, 0), (10, 10), (5, 5), (0, 10)]
    assert surrounds(corner, 5, 4) and not surrounds(corner, 5, 7)
    assert not surrounds(corner, 11, 5) and not surrounds([], 0, 0)


def test_what_nobody_corrected_follows_the_new_count():
    before = colony("a", 300, 300) | colony("b", 500, 500)
    found = colony("c", 302, 300) | colony("d", 600, 600)
    assert counted_again(before, before, found)[0] == [(302, 300), (600, 600)]


def test_a_removed_colony_stays_removed_even_if_it_was_not_found_in_between():
    before = colony("a", 300, 300) | colony("b", 500, 500)
    corrected = [Marker("b", 500, 500)]
    places, between = counted_again(before, corrected, colony("c", 500, 500))
    assert places == [(500, 500)]
    found = colony("d", 303, 300, half=12) | colony("e", 500, 500)
    places, after = counted_again(between, [Marker("c", 500, 500)], found)
    # And is not remembered once more with each count.
    assert places == [(500, 500)] and len(after) == 2


def test_markers_placed_by_hand_stay_and_are_not_counted_twice():
    before = colony("a", 300, 300) | colony("b", 500, 500)
    corrected = [
        Marker("a", 700, 500),  # moved, so nothing is where it was
        Marker("b", 500, 500),
        Marker("own", 400, 600),
        Marker("beside", 504, 500),  # b is two colonies
        Marker("outside", 890, 500),
    ]
    found = (
        colony("c", 300, 300)
        | colony("d", 500, 500)
        | colony("e", 403, 600, half=2)  # the click missed it by a little
        | colony("f", 700, 500)
    )
    roi = Ellipse(500, 500, 380, 380, 0)
    places, _ = counted_again(before, corrected, found, roi)
    assert places == [(400, 600), (500, 500), (504, 500), (700, 500)]


def test_a_clump_marked_as_two_colonies_stays_two_when_it_is_found_in_two_parts():
    before = colony("clump", 500, 500, half=20)
    corrected = [*before, Marker("own", 512, 500)]
    assert len(counted_again(before, corrected, colony("c", 501, 500, half=20))[0]) == 2
    parts = colony("left", 492, 500) | colony("right", 512, 500)
    assert counted_again(before, corrected, parts)[0] == [(492, 500), (512, 500)]
