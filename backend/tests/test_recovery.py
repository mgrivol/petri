"""Interrupted writes and full disks: a change is saved completely or not at all."""

import errno
import json
import os
import sqlite3
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest
from conftest import ROI

from petri.storage.database import Database
from petri.storage.repository import Repository

# Saves like the service does, but dies after writing the operations.
DIE_BEFORE_COMMIT = """
import json, os, sys
from pathlib import Path
from petri.domain.corrections import Correction
from petri.storage import repository
from petri.storage.database import Database

def die(*args, **kwargs):
    os._exit(9)

repository._advance = die
path, revision_id, body = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
append = [Correction(**{**op, "after": tuple(op["after"])}) for op in body["append"]]
repository.Repository(Database(Path(path))).save_edits(
    body["request_id"], revision_id, body["expected_sequence"], body["keep"], append
)
"""


def add(number):
    return {
        "id": f"e{number}",
        "action": "add",
        "marker_id": f"m{number}",
        "before": None,
        "after": [60.0, 40.0],
    }


@pytest.fixture
def draft(client, plate):
    outline = client.post(
        f"/api/plates/{plate['id']}/revisions", json={"request_id": "a", "roi": ROI}
    ).json()
    path = f"/api/revisions/{outline['id']}"
    client.post(
        f"{path}/start-manual", json={"request_id": "b", "expected_sequence": 1}
    )
    body = {"expected_sequence": 2, "keep": 0, "append": [add(1), add(2)]}
    client.post(f"{path}/edits", json={"request_id": "c", **body})
    return client.get(path).json()


def test_a_killed_save_leaves_the_previous_state(client, settings, draft):
    path = f"/api/revisions/{draft['id']}"
    # Replaces the second operation, so a partial write would lose work.
    body = {
        "request_id": "killed",
        "expected_sequence": 3,
        "keep": 1,
        "append": [add(3), add(4)],
    }
    database = settings.workspace / "petri.sqlite3"
    killed = subprocess.run(
        [
            sys.executable,
            "-c",
            DIE_BEFORE_COMMIT,
            database,
            draft["id"],
            json.dumps(body),
        ],
        capture_output=True,
        text=True,
    )
    assert killed.returncode == 9, killed.stderr
    assert client.get(path).json() == draft

    for _ in range(2):
        receipt = client.post(f"{path}/edits", json=body).json()
        assert receipt["save_sequence"] == 4
    saved = client.get(path).json()
    assert [op["id"] for op in saved["corrections"]] == ["e1", "e3", "e4"]


def test_a_full_disk_keeps_the_previous_state(client, draft, monkeypatch):
    path = f"/api/revisions/{draft['id']}"
    body = {
        "request_id": "large",
        "expected_sequence": 3,
        "keep": 0,
        "append": [add(number) for number in range(10, 2010)],
    }
    connect = Database._connect

    @contextmanager
    def without_free_space(self):
        with connect(self) as connection:
            pages = connection.execute("PRAGMA page_count").fetchone()[0]
            connection.execute(f"PRAGMA max_page_count = {pages}")
            yield connection

    with monkeypatch.context() as patch:
        patch.setattr(Database, "_connect", without_free_space)
        failed = client.post(f"{path}/edits", json=body)
        assert (failed.status_code, failed.json()["code"]) == (503, "storage_failed")
        assert client.get(path).json() == draft

    assert client.post(f"{path}/edits", json=body).json()["save_sequence"] == 4
    assert len(client.get(path).json()["corrections"]) == 2000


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
    client, project, send, settings, monkeypatch, target, name, failure
):
    with monkeypatch.context() as patch:
        patch.setattr(target, name, failure)
        failed = send()
        assert (failed.status_code, failed.json()["code"]) == (503, "storage_failed")
    assert client.get(f"/api/projects/{project}/plates").json() == []
    for folder in ("originals", "staging"):
        assert not list((settings.workspace / folder).iterdir())
    assert not list(settings.cache.iterdir())
    assert send().status_code == 201
