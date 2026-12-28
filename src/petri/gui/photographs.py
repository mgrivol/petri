"""The photographs on this computer and the count on each one. No Qt here.

Every change is saved before it is visible, so what is on screen is what a restart
brings back. A save takes a few milliseconds, and about 25 with a thousand markers.

Every change can be undone, also after a restart. An automatic count follows the outline
and what is known about the plate: when they change it is made again, which takes about
a second, and the corrections are brought along.
"""

import hashlib
import json
import os
import sqlite3
from collections.abc import Sequence
from dataclasses import asdict, replace
from pathlib import Path

from PIL import Image

from petri.config import Settings
from petri.detection import pipeline as detector
from petri.domain.corrections import Correction, Marker, carry_over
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

# What the researcher takes part in, and can tick as checked.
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
        # Either one correction, or a whole revision with the plate as it was.
        self._undone: list[Correction | tuple[sqlite3.Row, Revision]] = []
        self._detector: detector.Detector | None = None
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

    # What the researcher checked

    def is_checked(self, step: str) -> bool:
        """What the researcher said, or else whether they changed anything there."""
        if step == OUTLINE:
            return bool(self.plate["outline_checked"])  # also set by a change
        if step == PLATE:
            said, changed = self.plate["tuning_checked"], self.plate["tuning"]
        elif self.counting:
            # Corrections brought along were not checked against this count.
            said, changed = self.revision.row["checked"], self._corrected_here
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
            self.revision = self._repository.create_revision(
                self.plate["id"], self.outline
            )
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

    def set_outline(self, outline: Ellipse, by_hand: bool = True) -> int:
        """Save a different outline. Returns how many markers placed by hand are now
        outside, and were removed.

        One that petri found has not been checked, whatever was there before.
        """
        if self.revision and outline == self.revision.roi:
            return 0
        found = set(self.revision.starting) if self.revision else ()
        own = [marker for marker in self.markers if marker not in found]
        self._change(outline=outline, outline_by_hand=by_hand)
        return sum(not contains(outline, marker.x, marker.y) for marker in own)

    # What the researcher knows about the plate. Only an automatic count uses it.

    @property
    def tuning(self) -> Tuning:
        return parsed_tuning(self.plate)

    def set_tuning(self, tuning: Tuning) -> None:
        if tuning != self.tuning:
            self._change(tuning=tuning)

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

    @property
    def automatic(self) -> bool:
        return self.revision is not None and self.revision.automatic

    @property
    def outdated(self) -> bool:
        """Whether an automatic count was made with other settings than those shown.
        Only one from before counts followed the settings can be.
        """
        return self.automatic and parsed_tuning(self.revision.row) != self.tuning

    def start_counting(self) -> None:
        """Count by hand, from zero."""
        if not self.counting:
            self._change(counting=True)

    def count_automatically(self) -> None:
        """Find the colonies inside the outline. Markers placed by hand stay."""
        self._change(counting=True, automatic=True)

    def stop_counting(self) -> None:
        """Return to a plate that was not counted, without any correction."""
        if self.counting:
            self._change(counting=False, automatic=False)

    def _change(
        self,
        counting: bool | None = None,
        automatic: bool | None = None,
        outline: Ellipse | None = None,
        outline_by_hand: bool = True,
        tuning: Tuning | None = None,
        added: Correction | None = None,
    ) -> None:
        """Save one change as a new revision, with the rest as it was. Undoing it
        returns to the revision before.
        """
        self._require_latest()
        counting = self.counting if counting is None else counting
        automatic = self.automatic if automatic is None else automatic
        plate_changes: dict[str, str | int | None] = {}
        if outline not in (None, self.outline):
            # A change counts as checked, unless the researcher said otherwise.
            said = self.plate["outline_checked"]
            ticked = 1 if said is None else said
            plate_changes["outline_checked"] = ticked if outline_by_hand else None
        if tuning is not None:
            plate_changes["tuning"] = json.dumps(asdict(tuning))
        outline, tuning = outline or self.outline, tuning or self.tuning
        found = self._find_colonies(outline, tuning) if automatic else {}
        checked = True if added else None
        if counting and self.counting and not (automatic or self.automatic):
            # A count by hand is still the same one.
            checked = self.is_checked(COUNT) or self.revision.row["checked"]
        corrections = []
        if counting and self.revision:
            found, corrections = carry_over(
                self.revision.edges(), self.markers, found, outline
            )
        plate_id = self.plate["id"]
        self.revision = self._repository.create_revision(
            plate_id,
            outline,
            counting=counting,
            detector=detector.VERSION if automatic else None,
            shapes=found,
            corrections=[*corrections, added] if added else corrections,
            checked=checked,
            tuning=tuning,
            plate_changes=plate_changes,
            before=self.outline,
        )
        self.plate, _ = self._repository.plate(plate_id)
        self._undone.clear()

    def _find_colonies(self, outline: Ellipse, tuning: Tuning) -> dict:
        if self._detector is None:
            self._detector = detector.Detector(self.oriented().pixels)
        colonies = self._detector.find_colonies(outline, tuning)
        return {
            Marker(new_id(), colony.x, colony.y): colony.edge for colony in colonies
        }

    def add(self, x: float, y: float) -> str | None:
        """Return the new marker's ID, or None for a point outside the outline."""
        if not contains(self.outline, x, y):
            return None
        marker_id = new_id()
        correction = Correction(new_id(), "add", marker_id, None, (x, y))
        if self.counting:
            self._append(correction)
        else:
            # The first marker starts the count. Undoing it leaves no count, not zero.
            self._change(counting=True, added=correction)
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
    def _corrected_here(self) -> bool:
        revision = self.revision
        return revision is not None and len(revision.corrections) > revision.carried

    @property
    def can_undo(self) -> bool:
        return self._corrected_here or bool(self.revision and self.revision.undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._undone)

    def undo(self) -> None:
        plate, revision = self.plate, self.revision
        if self._corrected_here:
            self._save(len(revision.corrections) - 1, [])
            self._undone.append(revision.corrections[-1])
            return
        self._require_latest()
        row = revision.row
        self._repository.undo_revision(row["id"], row["save_sequence"])
        self.plate, self.revision = self._repository.plate(plate["id"])
        self._undone.append((plate, revision))

    def redo(self) -> None:
        undone = self._undone[-1]
        if isinstance(undone, Correction):
            self._save(len(self.revision.corrections), [undone])
        else:
            self._require_latest()
            self._repository.redo_revision(*undone)
            self.plate, self.revision = self._repository.plate(self.plate["id"])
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
