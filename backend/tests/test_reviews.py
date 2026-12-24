import sqlite3
from itertools import count

import pytest
from conftest import ROI
from fastapi.testclient import TestClient

from petri.api import create_app
from petri.errors import Conflict

ids = count(1)


def post(client, path, **body):
    return client.post(f"/api{path}", json={"request_id": f"r{next(ids)}", **body})


def add(number, x=60, y=40):
    return {
        "id": f"e{number}",
        "action": "add",
        "marker_id": f"m{number}",
        "after": [x, y],
    }


@pytest.fixture
def outline(client, plate):
    return post(client, f"/plates/{plate['id']}/revisions", roi=ROI).json()


@pytest.fixture
def draft(client, outline):
    return post(
        client, f"/revisions/{outline['id']}/start-manual", expected_sequence=1
    ).json()


def test_outline_must_be_inside_the_image(client, plate):
    response = post(client, f"/plates/{plate['id']}/revisions", roi={**ROI, "rx": 61})
    assert (response.status_code, response.json()["code"]) == (422, "roi_outside_image")


def test_confirmed_outline_is_unstarted(client, outline):
    assert (outline["status"], outline["source"], outline["save_sequence"]) == (
        "unstarted",
        None,
        1,
    )
    save = post(
        client,
        f"/revisions/{outline['id']}/edits",
        expected_sequence=1,
        keep=0,
        append=[],
    )
    assert save.json()["code"] == "wrong_status"


def test_save_undo_and_branch(client, draft):
    path = f"/revisions/{draft['id']}/edits"
    assert draft["source"] == "manual"
    first = post(client, path, expected_sequence=2, keep=0, append=[add(1), add(2)])
    assert first.json() == {"revision_id": draft["id"], "save_sequence": 3}
    post(client, path, expected_sequence=3, keep=1, append=[])  # undo
    post(
        client, path, expected_sequence=4, keep=1, append=[add(2)]
    )  # redo, same operation
    post(client, path, expected_sequence=5, keep=1, append=[add(3)])  # undo and branch

    saved = client.get(f"/api/revisions/{draft['id']}").json()
    assert [op["marker_id"] for op in saved["corrections"]] == ["m1", "m3"]
    assert saved["save_sequence"] == 6
    assert saved["counts"]["current"] == 2
    assert saved["counts"]["final_count"] is None


def test_retry_is_recognized_before_the_sequence_is_checked(client, draft):
    path = f"/api/revisions/{draft['id']}/edits"
    body = {"request_id": "same", "expected_sequence": 2, "keep": 0, "append": [add(1)]}
    first = client.post(path, json=body)
    assert client.post(path, json=body).json() == first.json()
    assert len(client.get(f"/api/revisions/{draft['id']}").json()["corrections"]) == 1

    changed = client.post(path, json={**body, "append": [add(9)]})
    assert (changed.status_code, changed.json()["code"]) == (409, "request_id_reused")


def test_rejected_saves_change_nothing(client, draft):
    path = f"/revisions/{draft['id']}/edits"
    post(client, path, expected_sequence=2, keep=0, append=[add(1)])
    before = client.get(f"/api/revisions/{draft['id']}").json()

    stale = post(client, path, expected_sequence=2, keep=0, append=[add(2)])
    assert (stale.status_code, stale.json()["code"]) == (409, "stale_sequence")
    for body in (
        {"keep": 5, "append": []},
        {"keep": 1, "append": [add(2), add(3, x=1, y=1)]},
        {"keep": 1, "append": [add(1)]},
    ):
        assert post(client, path, expected_sequence=3, **body).status_code == 422
    assert client.get(f"/api/revisions/{draft['id']}").json() == before


def test_zero_needs_confirmation(client, draft):
    path = f"/revisions/{draft['id']}/complete"
    refused = post(client, path, expected_sequence=2)
    assert refused.json()["code"] == "zero_not_confirmed"
    done = post(client, path, expected_sequence=2, confirm_zero=True).json()
    assert (done["status"], done["counts"]["final_count"]) == ("reviewed", 0)


def test_unreviewable_has_no_count(client, draft):
    path = f"/revisions/{draft['id']}"
    post(client, f"{path}/edits", expected_sequence=2, keep=0, append=[add(1)])
    done = post(
        client, f"{path}/unreviewable", expected_sequence=3, reason="Merged growth"
    ).json()
    assert (done["status"], done["counts"]["final_count"]) == ("unreviewable", None)
    assert done["unreviewable_reason"] == "Merged growth"


def test_correcting_keeps_the_parent_unchanged(client, plate, draft):
    path = f"/revisions/{draft['id']}"
    post(client, f"{path}/edits", expected_sequence=2, keep=0, append=[add(1)])
    parent = post(client, f"{path}/complete", expected_sequence=3).json()
    assert (
        post(
            client, f"{path}/edits", expected_sequence=4, keep=1, append=[]
        ).status_code
        == 409
    )

    child = post(client, f"{path}/correct").json()
    assert (child["parent_revision_id"], child["status"]) == (parent["id"], "draft")
    assert child["corrections"] == parent["corrections"]
    client.patch(f"/api/plates/{plate['id']}", json={"label": "Renamed"})
    post(
        client,
        f"/revisions/{child['id']}/edits",
        expected_sequence=1,
        keep=1,
        append=[add(2)],
    )

    assert client.get(f"/api/revisions/{parent['id']}").json() == parent
    assert parent["label"] == plate["label"]


def test_changed_outline_starts_empty(client, plate, draft):
    post(
        client,
        f"/revisions/{draft['id']}/edits",
        expected_sequence=2,
        keep=0,
        append=[add(1)],
    )
    fresh = post(
        client, f"/plates/{plate['id']}/revisions", roi={**ROI, "rx": 40}
    ).json()
    assert (fresh["corrections"], fresh["status"]) == ([], "unstarted")
    history = client.get(f"/api/plates/{plate['id']}/revisions").json()
    assert [item["id"] for item in history] == [fresh["id"], draft["id"]]
    assert history[1]["counts"]["current"] == 1


def test_restart_restores_the_last_commit(client, settings, draft):
    post(client, f"/revisions/{draft['id']}/edits", expected_sequence=2, keep=0,
         append=[add(1, x=60.123456789, y=40.1)])  # fmt: skip
    before = client.get(f"/api/revisions/{draft['id']}").json()
    with TestClient(
        create_app(settings), base_url="http://127.0.0.1:8000"
    ) as restarted:
        assert restarted.get(f"/api/revisions/{draft['id']}").json() == before


def test_newer_workspace_is_refused(client, settings):
    connection = sqlite3.connect(settings.workspace / "petri.sqlite3")
    connection.execute("PRAGMA user_version = 999")
    connection.close()
    with (
        pytest.raises(Conflict, match="newer version"),
        TestClient(create_app(settings)),
    ):
        pass


def test_foreign_origins_are_rejected(client):
    body = {"name": "x"}
    evil = client.post(
        "/api/projects", json=body, headers={"Origin": "http://evil.example"}
    )
    assert evil.status_code == 403
    assert (
        client.get("/api/projects", headers={"Host": "evil.example"}).status_code == 403
    )
    own = client.post(
        "/api/projects", json=body, headers={"Origin": "http://127.0.0.1:8000"}
    )
    assert own.status_code == 201
    assert len(client.get("/api/projects").json()) == 1


def test_unknown_ids(client):
    for path in (
        "plates/../../etc/image/full",
        "revisions/nope",
        "projects/nope/plates",
    ):
        assert client.get(f"/api/{path}").status_code == 404
