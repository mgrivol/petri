"""Replay of ordered corrections over an immutable starting marker set.

Keep in step with frontend/src/domain/corrections.ts; both run
tests/fixtures/corrections.json.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from petri.domain.geometry import Ellipse, contains

Point = tuple[float, float]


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


@dataclass(frozen=True)
class Counts:
    start: int
    net_added: int
    net_removed: int
    current: int


@dataclass(frozen=True)
class ReviewState:
    active: tuple[Marker, ...]
    counts: Counts


def replay(
    starting: Iterable[Marker], corrections: Iterable[Correction], roi: Ellipse
) -> ReviewState:
    starting = tuple(starting)
    start_ids = {marker.id for marker in starting}
    active = {marker.id: marker for marker in starting}
    used_marker_ids = set(start_ids)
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

    return ReviewState(
        active=tuple(active.values()),
        counts=Counts(
            start=len(start_ids),
            net_added=len(active.keys() - start_ids),
            net_removed=len(start_ids - active.keys()),
            current=len(active),
        ),
    )
