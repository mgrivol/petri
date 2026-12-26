"""Train the scoring of candidates and measure the whole detector.

    uv run --group train python tools/train_detector.py             # train, then test
    uv run --group train python tools/train_detector.py --test      # only test

It reads the photographs in datasets/, which are not in the repository, and writes
src/petri/detection/model.npz. The test photographs are never used for training. The
test calls only `find_dish` and `find_colonies`, so it also measures a detector with
different steps. Increase VERSION in pipeline.py with every new model.
"""

import argparse
import csv
import json
import multiprocessing
import random
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from petri.detection.candidates import LARGEST_AREA, propose
from petri.detection.contrast import measure_contrast
from petri.detection.features import describe
from petri.detection.pipeline import find_colonies, find_dish
from petri.detection.plate import SIZE, flatten
from petri.detection.scoring import MODEL, Trees
from petri.imaging.images import open_oriented

ROOT = Path(__file__).parents[1]
AGAR = ROOT / "datasets" / "ds_agar" / "data" / "dataset"
SOLYMOSI = ROOT / "datasets" / "ds_solymosi"
MODEL_FILE = ROOT / "src" / "petri" / "detection" / MODEL

# Photographs with a complete count, from AGAR_id_list.md. Those called uncountable
# have no labels at all, so they would teach that colonies are background.
COUNTED = {
    "AGAR bright": range(309, 1303),
    "AGAR dark": range(2712, 8710),
    "AGAR vague": range(11761, 12618),
    "AGAR low": range(12994, 17418),
}
EMPTY = (range(1, 309), range(2089, 2712), range(11738, 11761), range(12732, 12994))
NOT_COLONIES = ("Defect", "Contamination")
# One in this many AGAR photographs and solymosi species is for the test.
TEST_SHARE = 4

# Most candidates are not colonies. A sample of them stands for the rest.
CLEARLY_WRONG = 0.2
SAMPLED = 0.25
# Small colonies are rare in the photographs, and otherwise mistaken for dust.
# Largest size, relative to the diameter of the dish, and the weight.
SMALL_COLONIES = ((0.008, 8.0), (0.012, 4.0), (0.02, 1.5))


@dataclass(frozen=True)
class Example:
    group: str
    path: Path
    boxes: np.ndarray  # left, top, width, height in the oriented photograph


def examples(test: bool, per_group: int) -> list[Example]:
    chance = random.Random(0)

    def pick(numbers: range, count: int) -> list[int]:
        usable = [n for n in numbers if (n % TEST_SHARE == 0) == test]
        return chance.sample(usable, min(count, len(usable)))

    found = [
        _agar_example(group, number)
        for group, numbers in COUNTED.items()
        for number in pick(numbers, per_group)
    ]
    found += [
        _agar_example("AGAR empty", number)
        for numbers in EMPTY
        for number in pick(numbers, per_group // 5)
    ]
    boxes = defaultdict(list)
    with (SOLYMOSI / "annot_tab.csv").open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            size = int(row["bbox_width"]), int(row["bbox_height"])
            if min(size) > 2:  # a few boxes are a slip of the mouse
                corner = int(row["bbox_x"]), int(row["bbox_y"])
                boxes[row["label_name"], row["image_name"]].append(corner + size)
    # Whole species are left for the test, as the lab will have others too.
    found += [
        Example("solymosi", SOLYMOSI / name, np.array(rows, float))
        for (species, name), rows in sorted(boxes.items())
        if (int(species[2:]) % TEST_SHARE == 0) == test
    ]
    chance.shuffle(found)
    return found


def _agar_example(group: str, number: int) -> Example:
    labels = json.loads((AGAR / f"{number}.json").read_text("utf-8"))["labels"]
    boxes = [
        (label["x"], label["y"], label["width"], label["height"])
        for label in labels
        if label["class"] not in NOT_COLONIES
    ]
    return Example(group, AGAR / f"{number}.jpg", np.array(boxes, float).reshape(-1, 4))


# Training


def training_rows(example: Example) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    """Features, how well each candidate overlaps a colony, and weights."""
    pixels = open_oriented(example.path).pixels
    outline = find_dish(pixels)
    if outline is None:
        return None
    plate = flatten(np.asarray(pixels), outline)
    contrast = measure_contrast(plate)
    candidates = propose(contrast)
    if not len(candidates):
        return None

    box = candidates.box.astype(float)
    edges = np.array([[0, 0], [1, 1]])[None] * box[:, None, 2:] + box[:, None, :2]
    corners = plate.to_photograph(edges.reshape(-1, 2)).reshape(-1, 4)
    overlap = _overlaps(corners, example.boxes)
    target = overlap.max(1, initial=0)

    weight = np.full(len(target), 1 / SAMPLED)
    if len(example.boxes):
        size = np.sqrt(example.boxes[:, 2] * example.boxes[:, 3]) / (2 * outline.rx)
        of_box = np.ones(len(size))
        for largest, value in reversed(SMALL_COLONIES):
            of_box[size <= largest] = value
        weight = np.where(target > CLEARLY_WRONG, of_box[overlap.argmax(1)], weight)
    sampled = np.random.default_rng(0).random(len(target)) < SAMPLED
    use = (candidates.area <= LARGEST_AREA) & ((target > CLEARLY_WRONG) | sampled)
    return describe(candidates, contrast)[use], target[use], weight[use]


def _overlaps(corners: np.ndarray, boxes: np.ndarray) -> np.ndarray:
    """Intersection over union of each region with each box."""
    low = np.maximum(corners[:, None, :2], boxes[None, :, :2])
    high = np.minimum(corners[:, None, 2:], boxes[None, :, :2] + boxes[None, :, 2:])
    shared = np.clip(high - low, 0, None).prod(2)
    region = (corners[:, 2:] - corners[:, :2]).prod(1)
    return shared / (region[:, None] + boxes[None, :, 2:].prod(2) - shared)


def train(photographs: list[Example], pool) -> Trees:
    from sklearn.ensemble import HistGradientBoostingRegressor

    found = [rows for rows in _progress(pool, training_rows, photographs) if rows]
    rows, target, weight = (np.concatenate(parts) for parts in zip(*found))
    print(f"Training on {len(rows)} candidates in {len(found)} photographs", flush=True)
    model = HistGradientBoostingRegressor(
        max_iter=200, min_samples_leaf=40, early_stopping=False, random_state=0
    )
    model.fit(rows, target, sample_weight=weight)
    trees = _to_arrays(model)
    # The arrays come from private parts of scikit-learn, so check them.
    difference = np.abs(trees.predict(rows[:5000]) - model.predict(rows[:5000]))
    assert difference.max() < 1e-4, difference.max()
    return trees


def _to_arrays(model) -> Trees:
    roots, parts, start = [], [], 0
    for (predictor,) in model._predictors:
        nodes = predictor.nodes
        itself = np.arange(len(nodes))
        leaf = nodes["is_leaf"].astype(bool)
        parts.append(
            (
                np.where(leaf, 0, nodes["feature_idx"]),
                np.where(leaf, 0, nodes["num_threshold"]),
                np.where(leaf, itself, nodes["left"]) + start,
                np.where(leaf, itself, nodes["right"]) + start,
                np.where(leaf, nodes["value"], 0),
            )
        )
        roots.append(start)
        start += len(nodes)
    feature, threshold, left, right, value = (np.concatenate(p) for p in zip(*parts))
    return Trees(
        np.float64(model._baseline_prediction.item()),
        np.array(roots, np.int32),
        feature.astype(np.uint8),
        threshold.astype(np.float64),
        left.astype(np.int32),
        right.astype(np.int32),
        value.astype(np.float32),
    )


# Test


def test_result(example: Example) -> tuple[str, str, int, int, int, bool]:
    """Group, name, colonies found, labeled and matched, and whether there is a dish."""
    pixels = open_oriented(example.path).pixels
    outline = find_dish(pixels)
    found = find_colonies(pixels, outline) if outline else []
    centers = np.array([(colony.x, colony.y) for colony in found]).reshape(-1, 2)
    boxes = example.boxes
    offset = centers[:, None] - (boxes[None, :, :2] + boxes[None, :, 2:] / 2)
    reach = np.sqrt(boxes[:, 2] * boxes[:, 3]) / 2
    slack = 2 * (2 * outline.rx if outline else 0) / SIZE
    distance = np.hypot(offset[..., 0], offset[..., 1]) / (reach + slack)
    # The closest pairs first, each colony and each box once.
    matched_centers, matched_boxes = set(), set()
    for center, box in np.argwhere(distance <= 1)[np.argsort(distance[distance <= 1])]:
        if center not in matched_centers and box not in matched_boxes:
            matched_centers.add(center)
            matched_boxes.add(box)
    return (
        example.group,
        example.path.name,
        len(found),
        len(boxes),
        len(matched_boxes),
        outline is not None,
    )


def report(photographs: list[Example], pool) -> None:
    results = list(_progress(pool, test_result, photographs))

    def line(name: str, rows: list) -> None:
        found, labeled, matched = (np.array([r[i] for r in rows]) for i in (2, 3, 4))
        error = np.abs(found - labeled)
        print(
            f"{name:<14}{len(rows):>7}{matched.sum() / max(found.sum(), 1):>11.2f}"
            f"{matched.sum() / max(labeled.sum(), 1):>8.2f}"
            f"{np.median(error):>9.0f}{error.mean():>8.1f}"
        )

    print(f"\n{'':<14}{'photos':>7}{'precision':>11}{'recall':>8}{'median':>9}", end="")
    print(f"{'mean':>8}  error of the count")
    for group in sorted({result[0] for result in results}):
        line(group, [result for result in results if result[0] == group])
    print("By number of labeled colonies:")
    for low, high in ((0, 10), (11, 50), (51, 150), (151, 300), (301, 10**6)):
        rows = [result for result in results if low <= result[3] <= high]
        if rows:
            line(f"{low}-{high}" if high < 10**6 else f"over {low - 1}", rows)
    missing = [result[1] for result in results if not result[5]]
    print(f"No dish found in {len(missing)}: {', '.join(sorted(missing)[:10])}")


def _progress(pool, work, photographs: list[Example]):
    for number, result in enumerate(pool.imap(work, photographs), start=1):
        if number % 100 == 0 or number == len(photographs):
            print(f"{number} of {len(photographs)} photographs", flush=True)
        yield result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--test", action="store_true", help="do not train")
    parser.add_argument("--train-photographs", type=int, default=150)
    parser.add_argument("--test-photographs", type=int, default=50)
    options = parser.parse_args()

    # More are no faster: memory is the limit, not arithmetic.
    workers = max(1, multiprocessing.cpu_count() // 2)
    with multiprocessing.Pool(workers, cv2.setNumThreads, (1,)) as pool:
        if not options.test:
            trees = train(examples(False, options.train_photographs), pool)
            with MODEL_FILE.open("wb") as target:
                trees.save(target)
    # New processes, so that none has the earlier model in memory.
    with multiprocessing.Pool(workers, cv2.setNumThreads, (1,)) as pool:
        report(examples(True, options.test_photographs), pool)


if __name__ == "__main__":
    main()
