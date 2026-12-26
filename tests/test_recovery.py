"""Interrupted writes and full disks: a change is saved completely or not at all."""

import errno
import os
import sqlite3
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest
from conftest import IMAGES

from petri.domain.corrections import Correction
from petri.storage.database import Database
from petri.storage.repository import Repository

# Replaces the second operation, but dies after writing to the database.
DIE_BEFORE_COMMIT = """
import os, sys
from pathlib import Path
from petri.domain.corrections import Correction
from petri.storage import repository
from petri.storage.database import Database

def die(*args, **kwargs):
    os._exit(9)

repository._advance = die
path, revision_id, sequence = sys.argv[1], sys.argv[2], int(sys.argv[3])
append = [Correction(f"e{n}", "add", f"m{n}", None, (60.0, 40.0)) for n in (3, 4)]
repository.Repository(Database(Path(path))).save_edits(revision_id, sequence, 1, append)
"""


@pytest.fixture
def two_markers(draft):
    draft.add(60, 40)
    draft.add(55, 40)
    return draft


def saved(photograph):
    """What a restart would show, next to what is shown now."""
    before = photograph.revision
    photograph.reload()
    return photograph.revision, before


def test_a_killed_save_leaves_the_previous_state(settings, two_markers):
    row = two_markers.revision.row
    killed = subprocess.run(
        [
            sys.executable,
            "-c",
            DIE_BEFORE_COMMIT,
            settings.workspace / "petri.sqlite3",
            row["id"],
            str(row["save_sequence"]),
        ],
        capture_output=True,
        text=True,
    )
    assert killed.returncode == 9, killed.stderr
    after, before = saved(two_markers)
    assert after == before

    two_markers.add(50, 40)
    after, before = saved(two_markers)
    assert after == before and len(after.markers) == 3


def test_a_full_disk_keeps_the_previous_state(library, two_markers, monkeypatch):
    row = two_markers.revision.row
    append = [
        Correction(f"e{n}", "add", f"m{n}", None, (60.0, 40.0)) for n in range(2000)
    ]

    def save():
        return library.repository.save_edits(row["id"], row["save_sequence"], 0, append)

    connect = Database._connect

    @contextmanager
    def without_free_space(self):
        with connect(self) as connection:
            pages = connection.execute("PRAGMA page_count").fetchone()[0]
            connection.execute(f"PRAGMA max_page_count = {pages}")
            yield connection

    with monkeypatch.context() as patch:
        patch.setattr(Database, "_connect", without_free_space)
        with pytest.raises(sqlite3.OperationalError, match="full"):
            save()
        after, before = saved(two_markers)
        assert after == before

    assert len(save().markers) == 2000


def no_space(*args, **kwargs):
    raise OSError(errno.ENOSPC, "No space left on device")


def no_space_for_the_original(source, target, replace=os.replace):
    """Fail only after the preview has been written."""
    if Path(target).parent.name == "originals":
        no_space()
    replace(source, target)


def database_full(*args, **kwargs):
    raise sqlite3.OperationalError("database or disk is full")


@pytest.mark.parametrize(
    ("target", "name", "failure"),
    [(os, "fsync", no_space), (os, "replace", no_space),
     (os, "replace", no_space_for_the_original),
     (Repository, "add_plate", database_full)],
)  # fmt: skip
def test_a_failed_import_leaves_nothing_behind(
    library, settings, monkeypatch, target, name, failure
):
    photograph = IMAGES / "orientation_none.jpg"
    with monkeypatch.context() as patch:
        patch.setattr(target, name, failure)
        with pytest.raises((OSError, sqlite3.OperationalError)):
            library.add(photograph)
    assert library.recent() == []
    for folder in ("originals", "staging"):
        assert not list((settings.workspace / folder).iterdir())
    assert not list(settings.cache.iterdir())
    library.add(photograph)
    assert len(library.recent()) == 1
