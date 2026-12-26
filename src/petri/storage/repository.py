"""Projects, plates and their counts, kept as revisions."""

import json
import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from functools import lru_cache
from typing import Literal
from uuid import uuid4

from petri.domain.corrections import (
    Correction,
    CorrectionError,
    Marker,
    Point,
    replay,
)
from petri.domain.geometry import Ellipse, roi_problem
from petri.domain.tuning import Spot, Tuning
from petri.errors import PetriError
from petri.storage.database import Database
from petri.storage.images import StoredImage

# Finished in the former web interface. They never change; corrections go in a copy.
FROZEN = ("reviewed", "unreviewable")


@dataclass(frozen=True)
class Revision:
    row: sqlite3.Row
    roi: Ellipse
    starting: list[Marker]
    corrections: list[Correction]
    markers: tuple[Marker, ...]

    @property
    def automatic(self) -> bool:
        return self.row["detector"] is not None

    def shapes(self) -> dict[str, list[Point]]:
        """The edges of the colonies found automatically, by marker ID.

        A marker that was moved is no longer on the colony it came with.
        """
        found = _parsed_shapes(self.row["shapes"])
        starting = set(self.starting)
        return {
            marker.id: found[marker.id]
            for marker in self.markers
            if marker in starting and marker.id in found
        }


@lru_cache(maxsize=1)
def _parsed_shapes(text: str) -> dict[str, list[Point]]:
    """Read only when needed, as the list of photographs loads every count, and once,
    as every edit loads the count again.
    """
    return {
        marker_id: [(x, y) for x, y in edge]
        for marker_id, edge in json.loads(text).items()
    }


def parsed_tuning(row: sqlite3.Row) -> Tuning:
    """From a plate or a revision."""
    if row["tuning"] is None:
        return Tuning()
    values = json.loads(row["tuning"])
    spots = tuple(Spot(**spot) for spot in values.pop("spots"))
    return Tuning(**values, spots=spots)


def new_id() -> str:
    return uuid4().hex


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Repository:
    def __init__(self, database: Database) -> None:
        self._db = database

    # Projects and plates

    def create_project(self, name: str) -> sqlite3.Row:
        project_id = new_id()
        with self._db.write() as db:
            db.execute(
                "INSERT INTO projects VALUES (?, ?, ?)", (project_id, name, _now())
            )
            return _one(db, "projects", project_id)

    def projects(self) -> list[sqlite3.Row]:
        with self._db.read() as db:
            return db.execute(
                "SELECT * FROM projects ORDER BY created_at DESC"
            ).fetchall()

    def plates(self, project_id: str) -> list[tuple[sqlite3.Row, Revision | None]]:
        with self._db.read() as db:
            _one(db, "projects", project_id)
            rows = db.execute(
                "SELECT * FROM plates WHERE project_id = ? ORDER BY seq", (project_id,)
            ).fetchall()
            return [(row, _latest(db, row["id"])) for row in rows]

    def plate(self, plate_id: str) -> tuple[sqlite3.Row, Revision | None]:
        with self._db.read() as db:
            return _one(db, "plates", plate_id), _latest(db, plate_id)

    def add_plate(
        self, plate_id: str, project_id: str, filename: str, image: StoredImage
    ) -> None:
        info = image.info
        with self._db.write() as db:
            db.execute(
                """INSERT INTO plates (id, project_id, label, filename, file_ref, sha256,
                                       exif_orientation, width, height, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (plate_id, project_id, filename, filename, image.file_ref, image.sha256,
                 info.exif_orientation, info.width, info.height, _now()),
            )  # fmt: skip

    def save_tuning(self, plate_id: str, tuning: Tuning) -> sqlite3.Row:
        with self._db.write() as db:
            db.execute(
                "UPDATE plates SET tuning = ? WHERE id = ?",
                (json.dumps(asdict(tuning)), plate_id),
            )
            return _one(db, "plates", plate_id)

    def check_plate(
        self,
        plate_id: str,
        step: Literal["outline_checked", "tuning_checked"],
        checked: bool,
    ) -> sqlite3.Row:
        with self._db.write() as db:
            db.execute(
                f"UPDATE plates SET {step} = ? WHERE id = ?", (int(checked), plate_id)
            )
            return _one(db, "plates", plate_id)

    def reset_plate(self, plate_id: str) -> None:
        """Erase everything known about a photograph, except the photograph itself."""
        with self._db.write() as db:
            _erase_revisions(db, plate_id)
            db.execute(
                """UPDATE plates SET tuning = NULL, outline_checked = NULL,
                          tuning_checked = NULL, notes = '', reset_at = ?
                   WHERE id = ?""",
                (_now(), plate_id),
            )

    def delete_plate(self, plate_id: str) -> None:
        with self._db.write() as db:
            _erase_revisions(db, plate_id)
            db.execute("DELETE FROM plates WHERE id = ?", (plate_id,))

    # Revisions

    def revision(self, revision_id: str) -> Revision:
        with self._db.read() as db:
            return _load(db, _one(db, "revisions", revision_id))

    def create_revision(
        self, plate_id: str, roi: Ellipse, adjusted: bool = False
    ) -> Revision:
        """Save an outline. Nothing is carried over from earlier revisions.

        An adjusted outline counts as checked, unless the researcher said otherwise.
        """
        with self._db.write() as db:
            _require_valid(db, plate_id, roi)
            if adjusted:
                db.execute(
                    """UPDATE plates SET outline_checked = coalesce(outline_checked, 1)
                       WHERE id = ?""",
                    (plate_id,),
                )
            return _insert(
                db, plate_id=plate_id, status="unstarted", roi=json.dumps(asdict(roi))
            )

    def create_automatic(
        self,
        plate_id: str,
        roi: Ellipse,
        detector: str,
        shapes: Mapping[Marker, Sequence[Point]],
        tuning: Tuning = Tuning(),
    ) -> Revision:
        """Save the colonies found automatically as a draft that can be corrected."""
        with self._db.write() as db:
            _require_valid(db, plate_id, roi)
            return _insert(
                db,
                plate_id=plate_id,
                status="draft",
                source="manual",
                detector=detector,
                tuning=json.dumps(asdict(tuning)),
                roi=json.dumps(asdict(roi)),
                starting_markers=json.dumps([asdict(marker) for marker in shapes]),
                shapes=json.dumps({m.id: edge for m, edge in shapes.items()}),
            )

    def correct_revision(self, revision_id: str) -> Revision:
        """Open a child draft that keeps the parent's markers, corrections and source."""
        with self._db.write() as db:
            parent = _one(db, "revisions", revision_id)
            _require_status(parent, FROZEN)
            child_id = new_id()
            _insert(
                db,
                id=child_id,
                plate_id=parent["plate_id"],
                parent_revision_id=revision_id,
                # An outline marked unreviewable before counting has no source yet.
                status="draft" if parent["source"] else "unstarted",
                source=parent["source"],
                roi=parent["roi"],
                starting_markers=parent["starting_markers"],
            )
            db.execute(
                """INSERT INTO corrections
                   SELECT ?, position, id, action, marker_id, before_x, before_y, after_x, after_y
                   FROM corrections WHERE revision_id = ?""",
                (child_id, revision_id),
            )
            return _load(db, _one(db, "revisions", child_id))

    def start_manual(self, revision_id: str, expected: int) -> Revision:
        with self._db.write() as db:
            _expect(db, revision_id, expected, ("unstarted",))
            return _advance(db, revision_id, expected, status="draft", source="manual")

    def check_count(self, revision_id: str, expected: int, checked: bool) -> Revision:
        with self._db.write() as db:
            _expect(db, revision_id, expected, ("draft",))
            return _advance(db, revision_id, expected, checked=int(checked))

    def save_edits(
        self,
        revision_id: str,
        expected: int,
        keep: int,
        append: Sequence[Correction],
    ) -> Revision:
        """Keep the first `keep` applied operations, then append. Undo is a smaller `keep`."""
        with self._db.write() as db:
            revision = _expect(db, revision_id, expected, ("draft",))
            if keep > len(revision.corrections):
                raise PetriError(
                    "invalid_edit", "The edit refers to operations that were not saved."
                )
            try:
                replay(
                    revision.starting,
                    [*revision.corrections[:keep], *append],
                    revision.roi,
                )
            except CorrectionError as error:
                raise PetriError("invalid_edit", str(error)) from error
            db.execute(
                "DELETE FROM corrections WHERE revision_id = ? AND position >= ?",
                (revision_id, keep),
            )
            db.executemany(
                "INSERT INTO corrections VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (revision_id, position, op.id, op.action, op.marker_id,
                     *(op.before or (None, None)), *(op.after or (None, None)))
                    for position, op in enumerate(append, start=keep)
                ],
            )  # fmt: skip
            return _advance(db, revision_id, expected)


def _one(db: sqlite3.Connection, table: str, record_id: str) -> sqlite3.Row:
    row = db.execute(f"SELECT * FROM {table} WHERE id = ?", (record_id,)).fetchone()
    if row is None:
        raise PetriError("not_found", f"This {table.removesuffix('s')} does not exist.")
    return row


def _require_valid(db: sqlite3.Connection, plate_id: str, roi: Ellipse) -> None:
    plate = _one(db, "plates", plate_id)
    if problem := roi_problem(roi, plate["width"], plate["height"]):
        raise PetriError(
            f"roi_{problem}",
            "The outline is not a valid ellipse inside the image.",
        )


def _erase_revisions(db: sqlite3.Connection, plate_id: str) -> None:
    for table in ("receipts", "corrections"):
        db.execute(
            f"""DELETE FROM {table} WHERE revision_id IN
                (SELECT id FROM revisions WHERE plate_id = ?)""",
            (plate_id,),
        )
    db.execute("DELETE FROM revisions WHERE plate_id = ?", (plate_id,))


def _latest(db: sqlite3.Connection, plate_id: str) -> Revision | None:
    row = db.execute(
        "SELECT * FROM revisions WHERE plate_id = ? ORDER BY seq DESC LIMIT 1",
        (plate_id,),
    ).fetchone()
    return _load(db, row) if row else None


def _load(db: sqlite3.Connection, row: sqlite3.Row) -> Revision:
    def point(x: float | None, y: float | None) -> Point | None:
        return None if x is None or y is None else (x, y)

    roi = Ellipse(**json.loads(row["roi"]))
    starting = [Marker(**marker) for marker in json.loads(row["starting_markers"])]
    corrections = [
        Correction(
            op["id"],
            op["action"],
            op["marker_id"],
            point(op["before_x"], op["before_y"]),
            point(op["after_x"], op["after_y"]),
        )
        for op in db.execute(
            "SELECT * FROM corrections WHERE revision_id = ? ORDER BY position",
            (row["id"],),
        )
    ]
    return Revision(row, roi, starting, corrections, replay(starting, corrections, roi))


def _insert(db: sqlite3.Connection, **values: str | None) -> Revision:
    now = _now()
    record = {
        "id": new_id(),
        "save_sequence": 1,
        "created_at": now,
        "updated_at": now,
        **values,
    }
    columns = ", ".join(record)
    marks = ", ".join("?" * len(record))
    db.execute(
        f"INSERT INTO revisions ({columns}) VALUES ({marks})", tuple(record.values())
    )
    return _load(db, _one(db, "revisions", record["id"]))


def _require_status(row: sqlite3.Row, statuses: tuple[str, ...]) -> None:
    if row["status"] not in statuses:
        raise PetriError(
            "wrong_status", f"This is not possible while the count is {row['status']}."
        )


def _expect(
    db: sqlite3.Connection, revision_id: str, expected: int, statuses: tuple[str, ...]
) -> Revision:
    row = _one(db, "revisions", revision_id)
    if row["save_sequence"] != expected:
        raise PetriError(
            "stale_sequence", "This count was changed elsewhere since it was opened."
        )
    _require_status(row, statuses)
    return _load(db, row)


def _advance(
    db: sqlite3.Connection, revision_id: str, expected: int, **changes: str | int | None
) -> Revision:
    values = {"save_sequence": expected + 1, "updated_at": _now(), **changes}
    assignments = ", ".join(f"{column} = ?" for column in values)
    db.execute(
        f"UPDATE revisions SET {assignments} WHERE id = ?",
        (*values.values(), revision_id),
    )
    return _load(db, _one(db, "revisions", revision_id))
