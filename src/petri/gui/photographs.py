"""The photographs on this computer and the count on each one. No Qt here.

Every change is saved before it is visible, so what is on screen is what a restart
brings back. A save takes a few milliseconds, and about 25 with a thousand markers.
"""

import hashlib
import os
import sqlite3
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from PIL import Image

from petri.config import Settings
from petri.detection import pipeline as detector
from petri.domain.corrections import Correction, Marker
from petri.domain.geometry import Ellipse, contains
from petri.domain.tuning import Spot, SpotKind, Tuning
from petri.errors import PetriError
from petri.gui.outline import first_guess
from petri.imaging.images import open_oriented
from petri.reporting.annotate import annotated_png
from petri.reporting.mask import mask_png
from petri.storage.database import Database
from petri.storage.images import ImageStore
from petri.storage.repository import (
    FROZEN,
    Repository,
    Revision,
    new_id,
    parsed_tuning,
)

# Storage needs a project for every photograph. This one is never shown. Projects made
# in the former web interface stay in the database, but nothing lists them.
PROJECT = "petri desktop"

# The steps the researcher takes part in, in the order of the diagram.
OUTLINE, PLATE, COUNT = "outline", "plate", "count"

type Entry = tuple[sqlite3.Row, Revision | None]


class Library:
    def __init__(self, settings: Settings) -> None:
        self.repository = Repository(Database(settings.workspace / "petri.sqlite3"))
        self.images = ImageStore(settings.workspace, settings.cache)
        projects = [row for row in self.repository.projects() if row["name"] == PROJECT]
        project = projects[-1] if projects else self.repository.create_project(PROJECT)
        self._project_id: str = project["id"]

    def recent(self) -> list[Entry]:
        """Every photograph, the last one worked on first."""

        def last_change(entry: Entry) -> str:
            plate, revision = entry
            if revision:
                return revision.row["updated_at"]
            return plate["reset_at"] or plate["created_at"]

        plates = reversed(self.repository.plates(self._project_id))
        return sorted(plates, key=last_change, reverse=True)

    def sections(self) -> tuple[list[Entry], list[Entry]]:
        """The photographs to continue with, and those that were not started.

        A photograph that was reset counts as not started until something is saved
        about it. One that was only opened stays with those to continue.
        """
        started, waiting = [], []
        for entry in self.recent():
            plate, _ = entry
            reset = plate["reset_at"] is not None and not has_work(entry)
            (waiting if reset else started).append(entry)
        return started, waiting

    def reset(self, plate_id: str) -> None:
        """Forget everything about a photograph, but keep the photograph."""
        self.repository.reset_plate(plate_id)

    def remove(self, plate_id: str) -> None:
        """Delete the copy in the workspace and everything known about it. The file it
        was copied from is never touched.
        """
        plate, _ = self.repository.plate(plate_id)
        # The file first: if it cannot be deleted, the photograph is still listed and
        # can be removed again.
        self.images.discard(plate_id, plate["file_ref"])
        self.repository.delete_plate(plate_id)

    def add(self, path: Path) -> str:
        """Copy a photograph into the workspace, or find the copy made earlier."""
        with path.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
            for plate, _ in self.recent():
                if plate["sha256"] == digest and self.images.available(
                    plate["file_ref"]
                ):
                    return plate["id"]
            source.seek(0)
            plate_id = new_id()
            stored = self.images.add(plate_id, source)
        try:
            self.repository.add_plate(
                plate_id, self._project_id, path.name[:200], stored
            )
        except BaseException:
            self.images.discard(plate_id, stored.file_ref)
            raise
        return plate_id

    def open(self, plate_id: str) -> Photograph:
        return Photograph(self.repository, self.images, plate_id)

    def preview(self, plate: sqlite3.Row) -> Path:
        return self.images.preview(plate["id"], plate["file_ref"], plate["sha256"])


def has_work(entry: Entry) -> bool:
    """Whether anything was saved about a photograph."""
    plate, revision = entry
    return (
        revision is not None
        or plate["tuning"] is not None
        or plate["tuning_checked"] is not None
    )


class Photograph:
    """One photograph with its outline and markers."""

    def __init__(
        self, repository: Repository, images: ImageStore, plate_id: str
    ) -> None:
        self._repository = repository
        self._images = images
        self.plate, self.revision = repository.plate(plate_id)
        self.size: tuple[int, int] = (self.plate["width"], self.plate["height"])
        self._undone: list[Correction] = []
        # Shown until there is something saved.
        self._proposed = first_guess(self.size)

    def oriented(self):
        """The full-size photograph, with its rotation applied."""
        original = self._images.verified_original(
            self.plate["file_ref"], self.plate["sha256"]
        )
        return open_oriented(original)

    def reload(self) -> None:
        """Return to what is saved, for example after a change that failed."""
        before = self.revision
        self.plate, self.revision = self._repository.plate(self.plate["id"])
        if _version(before) != _version(self.revision):
            self._undone.clear()

    # Steps that the researcher checked

    def is_checked(self, step: str) -> bool:
        """What the researcher said, or else whether they changed anything there."""
        if step == OUTLINE:
            return bool(self.plate["outline_checked"])  # also set by a change
        if step == PLATE:
            said, changed = self.plate["tuning_checked"], self.plate["tuning"]
        elif self.counting:
            said, changed = self.revision.row["checked"], self.revision.corrections
        else:
            return False
        return bool(changed) if said is None else bool(said)

    def set_checked(self, step: str, checked: bool) -> None:
        if step == COUNT:
            self._require_latest()
            row = self._unfinished().row
            self.revision = self._repository.check_count(
                row["id"], row["save_sequence"], checked
            )
            return
        if step == OUTLINE and self.revision is None:
            # An outline that was found right is worth keeping.
            self.set_outline(self.outline)
        column = "outline_checked" if step == OUTLINE else "tuning_checked"
        self.plate = self._repository.check_plate(self.plate["id"], column, checked)

    # Outline

    @property
    def outline(self) -> Ellipse:
        return self.revision.roi if self.revision else self._proposed

    def find_dish(self, pixels: Image.Image) -> bool:
        """Propose the outline of the dish, or a first guess if it is not found."""
        found = detector.find_dish(pixels)
        self._proposed = found or first_guess(self.size)
        return found is not None

    def fitted_outline(self) -> Ellipse | None:
        """The outline found in the photograph, whatever it is now. Changes nothing."""
        return detector.find_dish(self.oriented().pixels)

    def set_outline(self, outline: Ellipse) -> None:
        """Save a different outline. This starts a new, empty count."""
        if self.revision and outline == self.revision.roi:
            return
        self._require_latest()
        # Counting saves the proposed outline too, which nobody has checked.
        adjusted = outline != self.outline
        plate_id = self.plate["id"]
        self.revision = self._repository.create_revision(plate_id, outline, adjusted)
        self.plate, _ = self._repository.plate(plate_id)
        self._undone.clear()

    # What the researcher knows about the plate. Only an automatic count uses it, so
    # changing it leaves the markers alone.

    @property
    def tuning(self) -> Tuning:
        return parsed_tuning(self.plate)

    def set_tuning(self, tuning: Tuning) -> None:
        self.plate = self._repository.save_tuning(self.plate["id"], tuning)

    def add_spot(self, kind: SpotKind, x: float, y: float) -> str | None:
        """Return the new spot's ID, or None for a point outside the outline."""
        if not contains(self.outline, x, y):
            return None
        spot = Spot(new_id(), x, y, kind)
        tuning = self.tuning
        self.set_tuning(replace(tuning, spots=(*tuning.spots, spot)))
        return spot.id

    def move_spot(self, moved: Spot, x: float, y: float) -> bool:
        if not contains(self.outline, x, y):
            return False
        tuning = self.tuning
        spots = (
            replace(spot, x=x, y=y) if spot.id == moved.id else spot
            for spot in tuning.spots
        )
        self.set_tuning(replace(tuning, spots=tuple(spots)))
        return True

    def remove_spot(self, removed: Spot) -> None:
        tuning = self.tuning
        spots = (spot for spot in tuning.spots if spot.id != removed.id)
        self.set_tuning(replace(tuning, spots=tuple(spots)))

    # Counting

    @property
    def counting(self) -> bool:
        """False until a count is started, when there is no result, not even zero."""
        return self.revision is not None and self.revision.row["source"] is not None

    @property
    def markers(self) -> tuple[Marker, ...]:
        return self.revision.markers if self.revision else ()

    def start_counting(self) -> None:
        if self.revision is None:
            self.set_outline(self.outline)
        if not self.counting:
            self._require_latest()
            row = self._unfinished().row
            self.revision = self._repository.start_manual(
                row["id"], row["save_sequence"]
            )

    @property
    def automatic(self) -> bool:
        return self.revision is not None and self.revision.automatic

    @property
    def corrected(self) -> bool:
        """Whether counting again would lose something that a person did."""
        by_hand = bool(self.markers) and not self.automatic
        return by_hand or self.can_undo or self.can_redo

    def count_automatically(self) -> None:
        """Find the colonies inside the outline. This starts a new count."""
        self._require_latest()
        outline, tuning = self.outline, self.tuning
        colonies = detector.find_colonies(self.oriented().pixels, outline, tuning)
        self.revision = self._repository.create_automatic(
            self.plate["id"],
            outline,
            detector.VERSION,
            {Marker(new_id(), colony.x, colony.y): colony.edge for colony in colonies},
            tuning,
        )
        self._undone.clear()

    def add(self, x: float, y: float) -> str | None:
        """Return the new marker's ID, or None for a point outside the outline."""
        if not contains(self.outline, x, y):
            return None
        marker_id = new_id()
        self._append(Correction(new_id(), "add", marker_id, None, (x, y)))
        return marker_id

    def move(self, marker: Marker, x: float, y: float) -> bool:
        if not contains(self.outline, x, y):
            return False
        before = (marker.x, marker.y)
        self._append(Correction(new_id(), "move", marker.id, before, (x, y)))
        return True

    def remove(self, marker: Marker) -> None:
        self._append(
            Correction(new_id(), "remove", marker.id, (marker.x, marker.y), None)
        )

    @property
    def can_undo(self) -> bool:
        return self.revision is not None and bool(self.revision.corrections)

    @property
    def can_redo(self) -> bool:
        return bool(self._undone)

    def undo(self) -> None:
        last = self.revision.corrections[-1]
        self._save(len(self.revision.corrections) - 1, [])
        self._undone.append(last)

    def redo(self) -> None:
        self._save(len(self.revision.corrections), [self._undone[-1]])
        self._undone.pop()

    def _append(self, correction: Correction) -> None:
        self._save(len(self.revision.corrections), [correction])
        self._undone.clear()

    def _save(self, keep: int, append: Sequence[Correction]) -> None:
        self._require_latest()
        row = self._unfinished().row
        self.revision = self._repository.save_edits(
            row["id"], row["save_sequence"], keep, append
        )

    def _require_latest(self) -> None:
        """Refuse to build on a count that another window has since replaced.

        The lock in app.py normally prevents a second window, but not every disk
        supports it. Storage would accept markers on the replaced count, but the next
        start shows only the latest.
        """
        _, latest = self._repository.plate(self.plate["id"])
        if _version(latest) != _version(self.revision):
            raise PetriError(
                "stale_sequence",
                "This count was changed elsewhere since it was opened.",
            )

    def _unfinished(self) -> Revision:
        """A count finished in the former web interface continues as a new draft."""
        if self.revision.row["status"] in FROZEN:
            self.revision = self._repository.correct_revision(self.revision.row["id"])
        return self.revision

    # Files for the lab

    def export(self, target: Path) -> None:
        _write(target, annotated_png(self.oriented(), self.revision))

    def export_mask(self, target: Path) -> None:
        _write(target, mask_png(self.size, self.revision.shapes().values()))


def _write(target: Path, image: bytes) -> None:
    """Replace an earlier image only once the new one is complete."""
    partial = target.with_name(f"{target.name}.partial")
    try:
        partial.write_bytes(image)
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)


def _version(revision: Revision | None) -> tuple[str, int] | None:
    return (revision.row["id"], revision.row["save_sequence"]) if revision else None
