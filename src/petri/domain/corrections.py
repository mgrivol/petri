"""Replay of ordered corrections over an immutable starting marker set, and how they
are brought along when that set is found again.
"""

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal
from uuid import uuid4

from petri.domain.geometry import Ellipse, contains, surrounds

Point = tuple[float, float]

# A marker placed by hand this close to the center of a colony is on that colony, even
# if it misses the edge, as the smallest colonies are hard to hit. Relative to the
# radius of the dish, of which it is about half a millimeter.
NEAR = 0.01


class CorrectionError(ValueError):
    """An operation does not apply to the state it was given."""


@dataclass(frozen=True)
class Marker:
    id: str
    x: float
    y: float


@dataclass(frozen=True)
class Correction:
    id: str
    action: Literal["add", "move", "remove"]
    marker_id: str
    before: Point | None = None
    after: Point | None = None


def replay(
    starting: Iterable[Marker], corrections: Iterable[Correction], roi: Ellipse
) -> tuple[Marker, ...]:
    """The markers that are left, or CorrectionError if an operation does not apply."""
    active = {marker.id: marker for marker in starting}
    used_marker_ids = set(active)
    used_operation_ids: set[str] = set()

    for op in corrections:
        if op.id in used_operation_ids:
            raise CorrectionError(f"Operation {op.id} appears twice")
        used_operation_ids.add(op.id)

        if op.action == "add":
            if op.before is not None or op.after is None:
                raise CorrectionError("An addition needs only an 'after' position")
            if op.marker_id in used_marker_ids:
                raise CorrectionError(f"Marker ID {op.marker_id} was already used")
            used_marker_ids.add(op.marker_id)
        else:
            current = active.get(op.marker_id)
            if current is None:
                raise CorrectionError(f"Marker {op.marker_id} is not active")
            if op.before != (current.x, current.y):
                raise CorrectionError(
                    f"Marker {op.marker_id} is not at its 'before' position"
                )
            if (op.after is None) != (op.action == "remove"):
                raise CorrectionError(f"Invalid 'after' position for {op.action}")

        if op.after is None:
            del active[op.marker_id]
        else:
            if not contains(roi, *op.after):
                raise CorrectionError("Marker center is outside the outline")
            active[op.marker_id] = Marker(op.marker_id, *op.after)

    return tuple(active.values())


def carry_over(
    starting: Mapping[Marker, Sequence[Point]],
    markers: Iterable[Marker],
    found: Mapping[Marker, Sequence[Point]],
    roi: Ellipse,
) -> tuple[dict[Marker, Sequence[Point]], list[Correction]]:
    """Bring what the researcher corrected in one count along to another.

    `starting` and `found` are the colonies found for each count, with their edges, and
    `markers` is the first count as corrected. Returns the colonies that the second one
    starts from, and the corrections to them:

    - markers placed or moved by hand stay, unless they are outside the outline now;
    - a colony that was removed stays removed, even if it is found again only later;
    - a colony that was found and left alone is there only if it is found again.
    """
    markers = list(markers)
    current = set(markers)
    own = [m for m in markers if m not in starting and contains(roi, m.x, m.y)]
    left_alone = [marker for marker in starting if marker in current]
    removed = [marker for marker in starting if marker not in current]
    edges = {**starting, **found}
    boxes = {marker: _box(edge) for marker, edge in edges.items()}

    def on(marker: Marker, colony: Marker) -> bool:
        left, top, right, bottom = boxes[colony]
        if not (left <= marker.x <= right and top <= marker.y <= bottom):
            return False
        return surrounds(edges[colony], marker.x, marker.y)

    def same(before: Marker, now: Marker) -> bool:
        return on(before, now) or on(now, before)

    near = NEAR * math.sqrt(roi.rx * roi.ry)
    marked = set()  # the colonies found where there is a marker placed by hand
    for marker in own:

        def distance(colony: Marker) -> float:
            return math.hypot(colony.x - marker.x, colony.y - marker.y)

        nearest = min(found, key=distance, default=None)
        if nearest and distance(nearest) <= near:
            marked.add(nearest)
        else:
            marked.update(colony for colony in found if on(marker, colony))

    rejected, found_again = [], set()
    for colony in found:
        earlier = [marker for marker in removed if same(marker, colony)]
        if colony not in marked and not earlier:
            continue
        # Several markers on a colony that was left alone are the researcher's choice.
        # If it is found in two parts now, that is only the part with its marker.
        if not any(on(marker, colony) for marker in left_alone):
            rejected.append(colony)
            found_again.update(earlier)
    kept = {m: starting[m] for m in removed if m not in found_again}
    corrections = [
        Correction(uuid4().hex, "remove", marker.id, (marker.x, marker.y), None)
        for marker in (*rejected, *kept)
    ]
    # With new IDs, as a marker that was moved has the ID of a colony.
    corrections += [
        Correction(uuid4().hex, "add", uuid4().hex, None, (marker.x, marker.y))
        for marker in own
    ]
    return {**found, **kept}, corrections


def _box(edge: Sequence[Point]) -> tuple[float, float, float, float]:
    if not edge:
        return math.inf, math.inf, -math.inf, -math.inf
    x, y = zip(*edge)
    return min(x), min(y), max(x), max(y)
