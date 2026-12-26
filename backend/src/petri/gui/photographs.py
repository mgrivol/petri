"""The photographs on this computer and the count on each one. No Qt here.

Every change is saved before it is visible, so what is on screen is what a restart
brings back. A save takes a few milliseconds, even with a thousand markers.
"""

import hashlib
import os
import sqlite3
from collections.abc import Sequence
from pathlib import Path

from petri.config import Settings
from petri.domain.corrections import Correction, Marker
from petri.domain.geometry import Ellipse, contains
from petri.errors import Conflict
from petri.gui.outline import first_guess
from petri.imaging.images import open_oriented
from petri.reporting.annotate import annotated_png
from petri.storage.database import Database
from petri.storage.images import ImageStore
from petri.storage.repository import FROZEN, Repository, Revision, new_id

# Storage needs a project for every photograph. This one is never shown.
PROJECT = "petri desktop"


class Library:
    def __init__(self, settings: Settings) -> None:
        self.repository = Repository(Database(settings.workspace / "petri.sqlite3"))
        self.images = ImageStore(settings.workspace, settings.cache)
        projects = [row for row in self.repository.projects() if row["name"] == PROJECT]
        project = projects[-1] if projects else self.repository.create_project(PROJECT)
        self._project_id: str = project["id"]

    def recent(self) -> list[tuple[sqlite3.Row, Revision | None]]:
        """Every photograph, the last one worked on first."""

        def last_change(item: tuple[sqlite3.Row, Revision | None]) -> str:
            plate, revision = item
            return revision.row["updated_at"] if revision else plate["created_at"]

        plates = reversed(self.repository.plates(self._project_id))
        return sorted(plates, key=last_change, reverse=True)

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
        return self.images.derived(
            plate["id"], plate["file_ref"], plate["sha256"], "preview"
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

    # Outline

    @property
    def outline(self) -> Ellipse:
        return self.revision.roi if self.revision else first_guess(self.size)

    def set_outline(self, outline: Ellipse) -> None:
        """Save a different outline. This starts a new, empty count."""
        if self.revision and outline == self.revision.roi:
            return
        self._require_latest()
        receipt = self._repository.create_revision(new_id(), self.plate["id"], outline)
        self.revision = self._repository.revision(receipt.revision_id)
        self._undone.clear()

    # Counting

    @property
    def counting(self) -> bool:
        """False until a count is started, when there is no result, not even zero."""
        return self.revision is not None and self.revision.row["source"] is not None

    @property
    def markers(self) -> tuple[Marker, ...]:
        return self.revision.state.active if self.revision else ()

    def start_counting(self) -> None:
        if self.revision is None:
            self.set_outline(self.outline)
        if not self.counting:
            self._require_latest()
            row = self._unfinished().row
            receipt = self._repository.start_manual(
                new_id(), row["id"], row["save_sequence"]
            )
            self.revision = self._repository.revision(receipt.revision_id)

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
        receipt = self._repository.save_edits(
            new_id(), row["id"], row["save_sequence"], keep, append
        )
        self.revision = self._repository.revision(receipt.revision_id)

    def _require_latest(self) -> None:
        """Refuse to build on a count that the web interface has since replaced.

        Storage would accept markers on it, but the next start shows only the latest.
        """
        _, latest = self._repository.plate(self.plate["id"])
        if _version(latest) != _version(self.revision):
            raise Conflict(
                "stale_sequence",
                "This count was changed elsewhere since it was opened.",
            )

    def _unfinished(self) -> Revision:
        """A count finished in the web version continues as a new draft."""
        if self.revision.row["status"] in FROZEN:
            receipt = self._repository.correct_revision(
                new_id(), self.revision.row["id"]
            )
            self.revision = self._repository.revision(receipt.revision_id)
        return self.revision

    def export(self, target: Path) -> None:
        image = annotated_png(self.oriented(), self.revision)
        # Replace an earlier image only once the new one is complete.
        partial = target.with_name(f"{target.name}.partial")
        try:
            partial.write_bytes(image)
            os.replace(partial, target)
        finally:
            partial.unlink(missing_ok=True)


def _version(revision: Revision | None) -> tuple[str, int] | None:
    return (revision.row["id"], revision.row["save_sequence"]) if revision else None
