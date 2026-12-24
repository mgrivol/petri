"""Projects, plates and review revisions."""

import hashlib
import json
import sqlite3
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from uuid import uuid4

from petri.domain.corrections import (
    Correction,
    CorrectionError,
    Marker,
    Point,
    ReviewState,
    replay,
)
from petri.domain.geometry import Ellipse, roi_problem
from petri.errors import Conflict, Invalid, NotFound
from petri.storage.database import Database
from petri.storage.images import StoredImage

FROZEN = ("reviewed", "unreviewable")


@dataclass(frozen=True)
class Revision:
    row: sqlite3.Row
    roi: Ellipse
    starting: list[Marker]
    corrections: list[Correction]
    state: ReviewState


@dataclass(frozen=True)
class Receipt:
    revision_id: str
    save_sequence: int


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
                """SELECT p.*, (SELECT count(*) FROM plates WHERE project_id = p.id) AS plate_count
                   FROM projects p ORDER BY created_at DESC"""
            ).fetchall()

    def require_project(self, project_id: str) -> None:
        with self._db.read() as db:
            _one(db, "projects", project_id)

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

    def update_plate(self, plate_id: str, label: str | None, notes: str | None) -> None:
        with self._db.write() as db:
            _one(db, "plates", plate_id)
            db.execute(
                "UPDATE plates SET label = coalesce(?, label), notes = coalesce(?, notes) WHERE id = ?",
                (label, notes, plate_id),
            )

    # Revisions

    def revisions(self, plate_id: str) -> list[Revision]:
        with self._db.read() as db:
            _one(db, "plates", plate_id)
            rows = db.execute(
                "SELECT * FROM revisions WHERE plate_id = ? ORDER BY seq DESC",
                (plate_id,),
            ).fetchall()
            return [_load(db, row) for row in rows]

    def revision(self, revision_id: str) -> Revision:
        with self._db.read() as db:
            return _load(db, _one(db, "revisions", revision_id))

    def snapshot(self, revision_id: str, sequence: int) -> tuple[sqlite3.Row, Revision]:
        """The plate and exactly the saved version asked for, never a newer one."""
        with self._db.read() as db:
            row = _one(db, "revisions", revision_id)
            _require_sequence(row, sequence)
            return _one(db, "plates", row["plate_id"]), _load(db, row)

    def create_revision(self, request_id: str, plate_id: str, roi: Ellipse) -> Receipt:
        """Snapshot a confirmed outline. Nothing is carried over from earlier revisions."""

        def commit(db: sqlite3.Connection) -> Receipt:
            plate = _one(db, "plates", plate_id)
            if problem := roi_problem(roi, plate["width"], plate["height"]):
                raise Invalid(
                    f"roi_{problem}",
                    "The outline is not a valid ellipse inside the image.",
                )
            return _insert(
                db, plate_id=plate_id, status="unstarted", roi=json.dumps(asdict(roi))
            )

        return self._once(request_id, ["create", plate_id, asdict(roi)], commit)

    def correct_revision(self, request_id: str, revision_id: str) -> Receipt:
        """Open a child draft that keeps the parent's markers, corrections and source."""

        def commit(db: sqlite3.Connection) -> Receipt:
            parent = _one(db, "revisions", revision_id)
            if parent["status"] not in FROZEN:
                raise Conflict(
                    "not_frozen",
                    "Only a finished review can be reopened for correction.",
                )
            child = _insert(
                db,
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
                (child.revision_id, revision_id),
            )
            return child

        return self._once(request_id, ["correct", revision_id], commit)

    def start_manual(self, request_id: str, revision_id: str, expected: int) -> Receipt:
        def commit(db: sqlite3.Connection) -> Receipt:
            _expect(db, revision_id, expected, ("unstarted",))
            return _advance(db, revision_id, expected, status="draft", source="manual")

        return self._once(request_id, ["start_manual", revision_id, expected], commit)

    def save_edits(
        self,
        request_id: str,
        revision_id: str,
        expected: int,
        keep: int,
        append: Sequence[Correction],
    ) -> Receipt:
        """Keep the first `keep` applied operations, then append. Undo is a smaller `keep`."""

        def commit(db: sqlite3.Connection) -> Receipt:
            revision = _expect(db, revision_id, expected, ("draft",))
            if keep > len(revision.corrections):
                raise Invalid(
                    "invalid_edit", "The edit refers to operations that were not saved."
                )
            try:
                replay(
                    revision.starting,
                    [*revision.corrections[:keep], *append],
                    revision.roi,
                )
            except CorrectionError as error:
                raise Invalid("invalid_edit", str(error)) from error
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

        content = ["save", revision_id, expected, keep, [asdict(op) for op in append]]
        return self._once(request_id, content, commit)

    def complete(
        self, request_id: str, revision_id: str, expected: int, confirm_zero: bool
    ) -> Receipt:
        def commit(db: sqlite3.Connection) -> Receipt:
            revision = _expect(db, revision_id, expected, ("draft",))
            if revision.state.counts.current == 0 and not confirm_zero:
                raise Invalid(
                    "zero_not_confirmed", "Confirm that this plate has no colonies."
                )
            return _freeze(db, revision, "reviewed")

        content = ["complete", revision_id, expected, confirm_zero]
        return self._once(request_id, content, commit)

    def mark_unreviewable(
        self, request_id: str, revision_id: str, expected: int, reason: str
    ) -> Receipt:
        def commit(db: sqlite3.Connection) -> Receipt:
            revision = _expect(db, revision_id, expected, ("unstarted", "draft"))
            return _freeze(
                db, revision, "unreviewable", unreviewable_reason=reason or None
            )

        content = ["unreviewable", revision_id, expected, reason]
        return self._once(request_id, content, commit)

    def _once(
        self,
        request_id: str,
        content: list,
        commit: Callable[[sqlite3.Connection], Receipt],
    ) -> Receipt:
        """Run a change at most once per request ID.

        The retry check comes before `commit` checks the sequence: a request whose
        acknowledgement was lost is already reflected in the sequence.
        """
        fingerprint = hashlib.sha256(json.dumps(content).encode()).hexdigest()
        with self._db.write() as db:
            earlier = db.execute(
                "SELECT * FROM receipts WHERE request_id = ?", (request_id,)
            ).fetchone()
            if earlier:
                if earlier["fingerprint"] != fingerprint:
                    raise Conflict(
                        "request_id_reused",
                        "This request ID was used for another change.",
                    )
                return Receipt(earlier["revision_id"], earlier["save_sequence"])
            receipt = commit(db)
            db.execute(
                "INSERT INTO receipts VALUES (?, ?, ?, ?)",
                (request_id, fingerprint, receipt.revision_id, receipt.save_sequence),
            )
            return receipt


def _one(db: sqlite3.Connection, table: str, record_id: str) -> sqlite3.Row:
    row = db.execute(f"SELECT * FROM {table} WHERE id = ?", (record_id,)).fetchone()
    if row is None:
        raise NotFound("not_found", f"This {table.removesuffix('s')} does not exist.")
    return row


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


def _insert(db: sqlite3.Connection, **values: str | None) -> Receipt:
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
    return Receipt(record["id"], 1)


def _require_sequence(row: sqlite3.Row, expected: int) -> None:
    if row["save_sequence"] != expected:
        raise Conflict(
            "stale_sequence", "This review was changed elsewhere since it was opened."
        )


def _expect(
    db: sqlite3.Connection, revision_id: str, expected: int, statuses: tuple[str, ...]
) -> Revision:
    row = _one(db, "revisions", revision_id)
    _require_sequence(row, expected)
    if row["status"] not in statuses:
        raise Conflict(
            "wrong_status", f"This is not possible while the review is {row['status']}."
        )
    return _load(db, row)


def _advance(
    db: sqlite3.Connection, revision_id: str, expected: int, **changes: str | None
) -> Receipt:
    values = {"save_sequence": expected + 1, "updated_at": _now(), **changes}
    assignments = ", ".join(f"{column} = ?" for column in values)
    db.execute(
        f"UPDATE revisions SET {assignments} WHERE id = ?",
        (*values.values(), revision_id),
    )
    return Receipt(revision_id, expected + 1)


def _freeze(
    db: sqlite3.Connection, revision: Revision, status: str, **changes: str | None
) -> Receipt:
    plate = _one(db, "plates", revision.row["plate_id"])
    return _advance(
        db,
        revision.row["id"],
        revision.row["save_sequence"],
        status=status,
        label=plate["label"],
        notes=plate["notes"],
        reviewed_at=_now(),
        **changes,
    )
