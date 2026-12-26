"""The detector, on drawn plates. tools/train_detector.py measures it on photographs."""

import io
import math

import cv2
import numpy as np
import pytest
from drawn_plate import COLONIES, DISH, draw_plate
from PIL import Image, ImageDraw

from petri.detection.candidates import Candidates, Layer, propose
from petri.detection.contrast import measure_contrast
from petri.detection.pipeline import _colony, find_colonies, find_dish
from petri.detection.plate import SIZE, Plate, flatten
from petri.detection.scoring import Trees
from petri.detection.selection import select
from petri.domain.geometry import Ellipse, contains, roi_problem
from petri.domain.tuning import Spot, Tuning
from petri.reporting.mask import mask_png


@pytest.mark.parametrize(
    "dish, outline",
    [
        (DISH, DISH),
        # Cut off at the left, top and bottom of a photograph of 820 by 780.
        (Ellipse(380, 385, 400, 400, 0), Ellipse(390, 390, 390, 390, 0)),
    ],
    ids=["whole", "cut off"],
)
def test_the_outer_edge_of_the_dish_is_found(dish, outline):
    found = find_dish(draw_plate(dish=dish))
    assert (found.cx, found.cy, found.rx) == pytest.approx(
        (outline.cx, outline.cy, outline.rx), abs=3
    )
    assert roi_problem(found, 820, 780) is None


def test_no_dish_is_invented():
    assert find_dish(Image.new("RGB", (400, 300), "white")) is None
    table = Image.new("RGB", (800, 600), "white")
    for left, top in ((50, 60), (420, 90), (200, 350), (600, 400)):
        table.paste((60, 90, 120), (left, top, left + 150, top + 100))
    assert find_dish(table) is None


def test_every_colony_is_found_where_it_is():
    found = find_colonies(draw_plate(), DISH)
    assert len(found) == len(COLONIES)
    for x, y, radius in COLONIES:
        nearest = min(found, key=lambda c: math.hypot(c.x - x, c.y - y))
        assert (nearest.x, nearest.y) == pytest.approx((x, y), abs=2)
        area = cv2.contourArea(np.array(nearest.edge, np.float32))
        assert math.sqrt(area / math.pi) == pytest.approx(radius, abs=1.5)


def test_the_edge_goes_around_the_whole_region():
    # Two squares that touch at a corner are one region.
    labels = np.zeros((SIZE, SIZE), np.int32)
    labels[10:20, 10:20] = labels[20:28, 20:28] = 1
    box = np.array([[10, 10, 18, 18]])
    layer = Layer(4, False, labels, np.array([164]), box, np.array([-1]))
    plate = Plate(labels, labels > 0, np.eye(2), np.zeros(2))
    edge = np.array(_colony(Candidates([layer]), 0, plate).edge)
    assert edge.min(0).tolist() == [10, 10] and edge.max(0).tolist() == [28, 28]


def test_a_mask_has_as_many_colonies_as_the_count():
    photograph = draw_plate()
    found = find_colonies(photograph, DISH)
    mask = mask_png(photograph.size, [colony.edge for colony in found])
    pixels = np.asarray(Image.open(io.BytesIO(mask)))
    regions, _ = cv2.connectedComponents(pixels)
    assert regions - 1 == len(COLONIES)


def test_an_empty_plate_has_no_colonies():
    assert find_colonies(draw_plate([]), DISH) == []


def test_only_colonies_inside_the_outline_count():
    outline = Ellipse(410, 390, 200, 150, 30)
    found = find_colonies(draw_plate(), outline)
    assert 0 < len(found) < len(COLONIES)
    assert all(contains(outline, colony.x, colony.y) for colony in found)


def test_a_plate_keeps_the_coordinates_of_the_photograph():
    photograph = Image.new("RGB", (900, 700), "black")
    photograph.paste("white", (500, 200, 520, 210))
    outline = Ellipse(450, 350, 400, 250, 25)
    plate = flatten(np.asarray(photograph), outline)
    y, x = np.nonzero(plate.lab[..., 0] > 50)
    middle = np.array([[x.mean() + 0.5, y.mean() + 0.5]])
    assert plate.to_photograph(middle)[0] == pytest.approx((510, 205), abs=0.5)
    rim = np.array([[SIZE / 2, 0], [SIZE, SIZE / 2]], float)
    for x, y in plate.to_photograph(rim):
        away = Ellipse(450, 350, 400 * 0.99, 250 * 0.99, 25)
        assert contains(outline, x, y) or contains(
            Ellipse(450, 350, 400.1, 250.1, 25), x, y
        )
        assert not contains(away, x, y)


def test_rings_are_not_contrast():
    contrast = measure_contrast(flatten(np.asarray(draw_plate([])), DISH))
    assert np.percentile(contrast.distance, 99.9) < 12


def test_candidates_are_nested():
    contrast = measure_contrast(flatten(np.asarray(draw_plate()), DISH))
    candidates = propose(contrast)
    assert len(candidates) > len(COLONIES)
    assert candidates.is_piece.any()
    for index, parent in enumerate(candidates.parent):
        if parent < 0:
            continue
        assert parent < index
        left, top, right, bottom = candidates.box[index]
        around = candidates.box[parent]
        assert left >= around[0] and top >= around[1]
        assert right <= around[2] and bottom <= around[3]


# Region 0 contains 1 and 2, and can be cut into 3 and 4. Region 5 is on its own.
PARENT = np.array([-1, 0, 0, 0, 0, -1])
IS_PIECE = np.array([False, False, False, True, True, False])


@pytest.mark.parametrize(
    "scores, chosen",
    [
        ([0.9, 0.5, 0.5, 0.5, 0.5, 0.2], [0]),
        ([0.5, 0.8, 0.8, 0.5, 0.5, 0.9], [1, 2, 5]),
        ([0.5, 0.5, 0.1, 0.8, 0.8, 0.9], [3, 4, 5]),
        ([0.1, 0.1, 0.1, 0.1, 0.1, 0.1], []),
    ],
    ids=["whole", "nested", "pieces", "nothing"],
)
def test_the_best_candidates_that_do_not_overlap(scores, chosen):
    assert select(PARENT, IS_PIECE, np.array(scores)) == chosen


def test_trees_are_the_same_after_saving():
    # One split on the second feature, then one that adds a constant.
    trees = Trees(
        base=np.float64(0.5),
        roots=np.array([0, 3]),
        feature=np.array([1, 0, 0, 0]),
        threshold=np.array([2.0, 0, 0, 0]),
        left=np.array([1, 1, 2, 3]),
        right=np.array([2, 1, 2, 3]),
        value=np.array([0, -0.25, 0.25, 0.125]),
    )
    rows = np.array([[0, 2.0], [0, 2.1]])
    assert trees.predict(rows).tolist() == [0.375, 0.875]
    saved = io.BytesIO()
    trees.save(saved)
    saved.seek(0)
    assert Trees.load(saved).predict(rows).tolist() == [0.375, 0.875]


# What the researcher knows about the plate


def spots(kind, *places):
    return tuple(Spot(f"{kind} {x} {y}", x, y, kind) for x, y in places)


def places(colonies):
    return sorted((round(c.x, -1), round(c.y, -1)) for c in colonies)


def test_only_the_usable_agar_is_counted():
    near_the_rim = (410 + 0.88 * DISH.rx, 390, 8)
    photograph = draw_plate([*COLONIES, near_the_rim])
    assert len(find_colonies(photograph, DISH)) == len(COLONIES) + 1
    found = find_colonies(photograph, DISH, Tuning(usable=0.82))
    assert len(found) == len(COLONIES)


def test_only_colonies_of_a_plausible_size_are_counted():
    # The diameters of the colonies are 12, 16, 24, 28, 28 and 36 in a dish of 680.
    found = find_colonies(draw_plate(), DISH, Tuning(smallest=20 / 680))
    assert len(found) == 4
    found = find_colonies(draw_plate(), DISH, Tuning(largest=20 / 680))
    assert places(found) == [(250, 450), (520, 280)]


def test_only_the_colors_of_the_colonies_count():
    # Pale colonies, and green spots of about the same size.
    photograph = draw_plate()
    green = [(400, 200, 12), (330, 400, 9), (480, 400, 14)]
    drawing = ImageDraw.Draw(photograph)
    for x, y, radius in green:
        drawing.circle((x, y), radius, (80, 130, 60))
    assert len(find_colonies(photograph, DISH)) == len(COLONIES) + len(green)
    pale = find_colonies(photograph, DISH, Tuning(spots=spots("colony", (300, 300))))
    assert places(pale) == places(find_colonies(draw_plate(), DISH))
    both = Tuning(spots=spots("colony", (300, 300), (400, 200)))
    assert len(find_colonies(photograph, DISH, both)) == len(COLONIES) + len(green)


def test_the_color_of_a_tiny_colony_needs_no_exact_click():
    tiny = [(200 + 100 * x, 200 + 90 * y, 2) for x in range(5) for y in range(5)]
    photograph = draw_plate(tiny)
    drawing = ImageDraw.Draw(photograph)
    for x, y in ((350, 335), (450, 425), (250, 515)):
        drawing.circle((x, y), 6, (80, 130, 60))
    assert len(find_colonies(photograph, DISH)) == len(tiny) + 3
    beside = Tuning(spots=spots("colony", (402.5, 380)))
    assert len(find_colonies(photograph, DISH, beside)) == len(tiny)


def test_spots_that_say_nothing_change_nothing():
    photograph = draw_plate()
    # Agar taken for a colony, and spots outside an outline that was moved.
    agar = [(400, 400), (200, 380), (600, 350), (350, 600), (480, 380)]
    useless = spots("colony", *agar, (20, 20)) + spots("agar", (20, 20))
    found = find_colonies(photograph, DISH, Tuning(spots=useless))
    assert found == find_colonies(photograph, DISH)


def test_spots_of_agar_help_where_colonies_cover_most_of_it():
    crowd = [
        (300 + 23 * column + 11.5 * (row % 2), 300 + 20 * row, 10)
        for column in range(10)
        for row in range(11)
    ]
    photograph = draw_plate(crowd)
    gaps = [(x + 11.5, y + 6.5) for x, y, _ in crowd[1::4]]
    without = find_colonies(photograph, DISH)
    found = find_colonies(photograph, DISH, Tuning(spots=spots("agar", *gaps)))
    assert len(without) < 0.8 * len(crowd) < 0.9 * len(crowd) < len(found)
    assert len(found) <= len(crowd)


def test_a_place_returns_to_the_photograph():
    outline = Ellipse(450, 350, 400, 250, 25)
    plate = flatten(np.zeros((700, 900, 3), np.uint8), outline)
    points = np.array([[450, 350], [510, 205], [300, 400]], float)
    assert plate.to_photograph(plate.from_photograph(points)) == pytest.approx(points)
