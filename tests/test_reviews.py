"""Saving outlines and markers, without the window."""

import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest
from conftest import IMAGES, OUTLINE, finish

from petri.domain.corrections import Correction, Marker
from petri.domain.geometry import Ellipse
from petri.domain.tuning import Tuning
from petri.errors import PetriError
from petri.gui.photographs import Library


def add(number, x=60.0, y=40.0):
    return Correction(f"e{number}", "add", f"m{number}", None, (x, y))


def marker_ids(revision):
    return [marker.id for marker in revision.markers]


def refused(code):
    return pytest.raises(PetriError, check=lambda error: error.code == code)


def test_outline_must_be_inside_the_image(photograph):
    with refused("roi_outside_image"):
        photograph.set_outline(Ellipse(60, 40, 61, 38, 0))
    assert photograph.revision is None


def test_a_confirmed_outline_is_not_a_count(library, photograph):
    photograph.set_outline(OUTLINE)
    row = photograph.revision.row
    assert (row["status"], row["source"], row["save_sequence"]) == (
        "unstarted",
        None,
        1,
    )
    assert not photograph.counting
    with refused("wrong_status"):
        library.repository.save_edits(row["id"], 1, 0, [])


def test_save_undo_and_branch(library, draft):
    repository, revision_id = library.repository, draft.revision.row["id"]
    assert draft.revision.row["source"] == "manual"
    first = repository.save_edits(revision_id, 1, 0, [add(1), add(2)])
    assert first.row["save_sequence"] == 2
    repository.save_edits(revision_id, 2, 1, [])  # undo
    repository.save_edits(revision_id, 3, 1, [add(2)])  # redo, same operation
    last = repository.save_edits(revision_id, 4, 1, [add(3)])  # undo and branch

    assert marker_ids(last) == ["m1", "m3"]
    assert last.row["save_sequence"] == 5
    assert repository.revision(revision_id) == last


def test_rejected_saves_change_nothing(library, draft):
    repository, revision_id = library.repository, draft.revision.row["id"]
    before = repository.save_edits(revision_id, 1, 0, [add(1)])

    with refused("stale_sequence"):
        repository.save_edits(revision_id, 1, 0, [add(2)])
    for keep, append in (
        (5, []),
        (1, [add(2), add(3, x=1, y=1)]),
        (1, [add(1)]),
    ):
        with refused("invalid_edit"):
            repository.save_edits(revision_id, 2, keep, append)
    assert repository.revision(revision_id) == before


def test_correcting_a_finished_count_keeps_it_unchanged(library, settings, draft):
    draft.add(60, 40)
    finish(settings, draft)
    parent = draft.revision
    with refused("wrong_status"):
        library.repository.save_edits(
            parent.row["id"], parent.row["save_sequence"], 1, []
        )

    draft.add(50, 40)
    child = draft.revision
    assert (child.row["parent_revision_id"], child.row["status"]) == (
        parent.row["id"],
        "draft",
    )
    assert child.corrections[:1] == parent.corrections and len(child.markers) == 2
    assert library.repository.revision(parent.row["id"]) == parent
    with refused("wrong_status"):
        library.repository.correct_revision(child.row["id"])


def test_an_outline_finished_before_counting_can_still_be_counted(settings, photograph):
    photograph.set_outline(OUTLINE)
    finish(settings, photograph, "unreviewable")
    assert not photograph.counting
    photograph.start_counting()
    photograph.add(60, 40)
    assert photograph.outline == OUTLINE and len(photograph.markers) == 1


def test_every_kind_of_change_can_be_undone_after_a_restart(settings, photograph):
    def state(shown):
        places = [(marker.x, marker.y) for marker in shown.markers]
        return shown.outline, shown.tuning, shown.counting, places, checked(shown)

    photograph.set_outline(OUTLINE)
    photograph.start_counting()
    changes = [
        lambda: photograph.add(60, 40),
        lambda: photograph.add(30, 40),
        lambda: photograph.set_outline(Ellipse(60, 40, 20, 38, 0)),
        lambda: photograph.set_tuning(Tuning(usable=0.9)),
        lambda: photograph.add_spot("agar", 60, 45),
        lambda: photograph.add(60, 50),
        photograph.stop_counting,
        lambda: photograph.add(50, 40),
    ]
    states = [state(photograph)]
    for change in changes:
        change()
        states.append(state(photograph))
    again = Library(settings).open(photograph.plate["id"])
    for expected in reversed(states[:-1]):
        again.undo()
        assert state(again) == expected
    for expected in states[1:]:
        again.redo()
        assert state(again) == expected
    assert not again.can_redo
    assert state(Library(settings).open(photograph.plate["id"])) == states[-1]


def test_a_tick_made_between_undo_and_redo_is_kept(photograph):
    photograph.set_outline(OUTLINE)
    photograph.undo()
    photograph.set_checked("outline", True)
    photograph.redo()
    photograph.undo()
    assert photograph.is_checked("outline")


def test_undoing_past_a_finished_count_leaves_it_as_it_was(settings, draft):
    draft.add(60, 40)
    finish(settings, draft)
    finished = draft.revision
    draft.set_outline(Ellipse(60, 40, 40, 38, 0))
    assert len(draft.markers) == 1 and draft.revision.row["status"] == "draft"
    draft.undo()
    assert draft.revision == finished


def test_restart_restores_the_last_commit(settings, draft):
    draft.add(60.123456789, 40.1)
    restarted = Library(settings).open(draft.plate["id"])
    assert restarted.revision == draft.revision
    assert (restarted.markers[0].x, restarted.markers[0].y) == (60.123456789, 40.1)


def test_photographs_of_the_web_interface_are_kept_but_not_listed(settings, library):
    """Its projects share the database, and one of them may be the newest."""
    ours = library.add(IMAGES / "orientation_1.jpg")
    repository = library.repository
    other = repository.create_project("Demo")["id"]
    with (IMAGES / "orientation_3.jpg").open("rb") as source:
        stored = library.images.add("web", source)
    repository.add_plate("web", other, "web.jpg", stored)

    again = Library(settings)
    assert [plate["id"] for plate, _ in again.recent()] == [ours]
    assert [plate["id"] for plate, _ in repository.plates(other)] == ["web"]


def test_a_data_folder_from_before_automatic_counts_opens(settings, draft):
    draft.add(60, 40)
    plate_id, before = draft.plate["id"], draft.markers
    # Take the database back to how the first version of petri left it.
    connection = sqlite3.connect(settings.workspace / "petri.sqlite3")
    connection.executescript("""ALTER TABLE revisions DROP COLUMN detector;
           ALTER TABLE revisions DROP COLUMN shapes;
           ALTER TABLE revisions DROP COLUMN tuning;
           ALTER TABLE plates DROP COLUMN tuning;
           ALTER TABLE plates DROP COLUMN reset_at;
           ALTER TABLE plates DROP COLUMN outline_checked;
           ALTER TABLE plates DROP COLUMN tuning_checked;
           ALTER TABLE revisions DROP COLUMN checked;
           ALTER TABLE revisions DROP COLUMN undo;
           PRAGMA user_version = 1;""")
    connection.close()

    photograph = Library(settings).open(plate_id)
    assert photograph.markers == before and photograph.counting
    assert not photograph.automatic and photograph.revision.shapes() == {}
    # Work from before the steps could be ticked still shows.
    assert photograph.is_checked("count") and not photograph.is_checked("plate")
    photograph.add(50, 40)
    assert len(photograph.markers) == 2


def test_an_automatic_count_is_saved_whole(library, settings, photograph):
    found = {
        Marker("a", 60.0, 40.0): [(58.0, 38.0), (62.0, 38.0), (60.0, 43.0)],
        Marker("b", 50.0, 40.0): [(49.0, 39.0), (51.0, 39.0), (50.0, 41.5)],
    }
    create = library.repository.create_revision
    count = {"counting": True, "detector": "test", "shapes": found}
    with refused("roi_outside_image"):
        create(photograph.plate["id"], Ellipse(60, 40, 61, 38, 0), **count)
    create(photograph.plate["id"], OUTLINE, **count)

    again = Library(settings).open(photograph.plate["id"])
    assert again.automatic and again.counting and not again.can_undo
    assert again.markers == tuple(found)
    assert again.revision.shapes() == {m.id: edge for m, edge in found.items()}
    # A count by hand has nothing to do with the detector.
    again.stop_counting()
    again.start_counting()
    assert not again.automatic and again.markers == ()


def test_what_is_known_about_a_plate_is_saved_with_it(settings, photograph):
    assert photograph.tuning == Tuning()
    spot = photograph.add_spot("agar", 60, 40)
    photograph.add_spot("colony", 50, 40)
    assert photograph.add_spot("agar", 1, 1) is None
    photograph.move_spot(photograph.tuning.spots[0], 65, 40)
    photograph.set_tuning(replace(photograph.tuning, usable=0.9, smallest=0.01))
    # It belongs to the photograph, so another outline or count keeps it.
    photograph.set_outline(OUTLINE)
    photograph.start_counting()

    again = Library(settings).open(photograph.plate["id"])
    assert again.tuning == photograph.tuning
    assert (again.tuning.usable, again.tuning.smallest) == (0.9, 0.01)
    assert again.tuning.places("agar") == [(65, 40)]
    assert again.tuning.places("colony") == [(50, 40)]
    assert again.tuning.spots[0].id == spot
    again.remove_spot(again.tuning.spots[0])
    assert again.tuning.places("agar") == []


def checked(photograph):
    return [s for s in ("outline", "plate", "count") if photograph.is_checked(s)]


def test_checked_steps_are_saved(settings, library, photograph):
    def restarted():
        return Library(settings).open(photograph.plate["id"])

    # Counting on the outline that was proposed does not check it.
    photograph.start_counting()
    assert checked(photograph) == []
    photograph.set_checked("outline", True)
    photograph.set_checked("plate", True)
    photograph.set_checked("count", True)
    assert checked(restarted()) == ["outline", "plate", "count"]
    # What the researcher said stands, whatever they change afterwards.
    photograph.set_checked("plate", False)
    photograph.set_checked("count", False)
    photograph.add_spot("agar", 60, 40)
    photograph.add(60, 40)
    assert checked(restarted()) == ["outline"]

    library.reset(photograph.plate["id"])
    assert checked(restarted()) == []
    # An outline that is right as it was proposed is saved with the tick.
    again = restarted()
    again.set_checked("outline", True)
    assert restarted().revision.roi == again.outline
    library.reset(photograph.plate["id"])
    restarted().set_checked("plate", True)
    assert listed(library) == [[photograph.plate["id"]], []]


def test_checking_a_finished_count_opens_a_new_draft(settings, draft):
    finish(settings, draft)
    finished = draft.revision.row["id"]
    draft.set_checked("count", True)
    assert draft.is_checked("count") and draft.revision.row["id"] != finished


def listed(library):
    return [[plate["id"] for plate, _ in section] for section in library.sections()]


@pytest.mark.parametrize("finished", [False, True])
def test_a_reset_forgets_everything_but_the_photograph(settings, draft, finished):
    plate_id = draft.plate["id"]
    draft.add(60, 40)
    draft.add_spot("agar", 60, 40)
    if finished:  # with a later draft that refers to it
        finish(settings, draft)
        draft.add(50, 40)
    library = Library(settings)
    other = library.add(IMAGES / "orientation_3.jpg")
    kept = library.open(other)
    kept.set_outline(OUTLINE)
    assert listed(library) == [[other, plate_id], []]

    library.reset(plate_id)
    library = Library(settings)
    assert listed(library) == [[other], [plate_id]]
    again = library.open(plate_id)
    assert again.revision is None and again.tuning == Tuning()
    assert again.oriented().pixels.size == (120, 80)
    assert library.open(other).revision == kept.revision
    connection = sqlite3.connect(settings.workspace / "petri.sqlite3")
    assert connection.execute("SELECT count(*) FROM corrections").fetchone() == (0,)
    connection.close()

    # Looking at it changes nothing, but any saved work starts it again.
    again.add_spot("agar", 60, 40)
    assert listed(library) == [[plate_id, other], []]
    library.reset(plate_id)
    library.open(plate_id).set_outline(OUTLINE)
    assert listed(library) == [[plate_id, other], []]


@pytest.mark.parametrize("reset_first", [True, False])
def test_removing_deletes_only_the_copy(settings, library, tmp_path, reset_first):
    source = tmp_path / "datasets" / "plate.jpg"
    source.parent.mkdir()
    source.write_bytes((IMAGES / "orientation_1.jpg").read_bytes())
    before = source.read_bytes(), source.stat().st_mtime_ns
    plate_id = library.add(source)
    photograph = library.open(plate_id)
    photograph.set_outline(OUTLINE)
    photograph.start_counting()
    photograph.add(60, 40)

    if reset_first:
        library.reset(plate_id)
    library.remove(plate_id)
    assert listed(Library(settings)) == [[], []]
    assert not list((settings.workspace / "originals").iterdir())
    assert not list(settings.cache.iterdir())
    assert (source.read_bytes(), source.stat().st_mtime_ns) == before
    with refused("not_found"):
        library.open(plate_id)
    # It can be opened again, as a new photograph.
    again = library.add(source)
    assert listed(library) == [[again], []]


def test_a_photograph_that_cannot_be_deleted_stays_listed(library, monkeypatch):
    def in_use(*args, **kwargs):
        raise PermissionError("in use")

    plate_id = library.add(IMAGES / "orientation_1.jpg")
    library.reset(plate_id)
    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", in_use)
        with pytest.raises(PermissionError):
            library.remove(plate_id)
    assert listed(library) == [[], [plate_id]]
    library.remove(plate_id)
    assert listed(library) == [[], []]


def test_newer_workspace_is_refused(settings, library):
    connection = sqlite3.connect(settings.workspace / "petri.sqlite3")
    connection.execute("PRAGMA user_version = 999")
    connection.close()
    with refused("newer_workspace"):
        Library(settings)


def test_unknown_ids(library):
    for find in (library.open, library.repository.revision, library.repository.plates):
        with refused("not_found"):
            find("nope")
