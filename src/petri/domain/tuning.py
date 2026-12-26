"""What the researcher tells petri about a plate, for the next automatic count.

Every value has a default, with which the count is the one petri makes on its own.
"""

from dataclasses import dataclass
from typing import Literal

from petri.domain.corrections import Marker, Point

SpotKind = Literal["agar", "colony"]


@dataclass(frozen=True)
class Spot(Marker):
    """A place in the photograph that shows bare agar, or a colony."""

    kind: SpotKind


@dataclass(frozen=True)
class Tuning:
    # The share of the outline's radius with usable agar. The outline follows the outer
    # rim of the dish, and nothing grows on the rim.
    usable: float = 0.97
    # Diameters of a colony, relative to the diameter of the dish. The model has not
    # learned from smaller or larger regions, so these are also the widest limits.
    smallest: float = 0.003
    largest: float = 0.17
    spots: tuple[Spot, ...] = ()

    def places(self, kind: SpotKind) -> list[Point]:
        return [(spot.x, spot.y) for spot in self.spots if spot.kind == kind]
