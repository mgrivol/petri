"""The desktop interface, driven with the mouse and keyboard like a person would."""

import random
import re
import sqlite3
from pathlib import Path
from string import Formatter

import pytest
from conftest import IMAGES, finish
from drawn_plate import COLONIES, DISH, draw_plate
from PIL import Image, ImageChops
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QTimer, QUrl
from PySide6.QtGui import QDropEvent, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QLabel,
    QMessageBox,
    QScrollArea,
    QWidget,
)

from petri.domain.geometry import Ellipse, roi_problem
from petri.domain.tuning import Tuning
from petri.gui import app
from petri.gui import outline as edits
from petri.gui.photographs import Library
from petri.gui.style import apply_style, check_icon
from petri.gui.text import TEXT, Texts
from petri.gui.window import MainWindow
from petri.storage.repository import Repository, parsed_tuning

LEFT, RIGHT = Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton
MIDDLE = Qt.MouseButton.MiddleButton
# Center of the blue landmark in every fixture photograph, in its own coordinates.
LANDMARK = (30.5, 60.5)
BLUE, PINK, CYAN = (0, 0, 255), (255, 110, 224), (79, 227, 255)


@pytest.fixture
def start(qtbot, qapp, settings, monkeypatch):
    """Open the application on the test's own data folder, as often as needed."""

    def unexpected(self, title, body, *_):
        pytest.fail(f"Unexpected warning: {title} {body}")

    monkeypatch.setattr(MainWindow, "warn", unexpected)
    monkeypatch.setattr(MainWindow, "confirm", unexpected)

    apply_style(qapp)

    def start():
        window = MainWindow(Library(settings), settings, Texts(portuguese=False))
        qtbot.addWidget(window)
        window.resize(1100, 700)
        window.reopen_last()
        window.show()
        return window

    return start


@pytest.fixture
def window(start):
    return start()


@pytest.fixture
def counting(window):
    """A photograph with its outline accepted, ready for markers."""
    window.open_file(IMAGES / "orientation_6.jpg")
    QTest.mouseClick(window.start_button, LEFT)
    return window


def at(window, x, y):
    return window.canvas.to_window(x, y).toPoint()


def click(window, x, y, button=LEFT):
    QTest.mouseClick(window.canvas, button, pos=at(window, x, y))


def drag(window, start: QPoint, end: QPoint, button=LEFT):
    QTest.mousePress(window.canvas, button, pos=start)
    for step in range(1, 5):
        QTest.mouseMove(window.canvas, start + (end - start) * step / 4)
    QTest.mouseRelease(window.canvas, button, pos=end)


def wheel(window, point: QPoint, notches=1):
    for _ in range(abs(notches)):
        turned = QPoint(0, 120 if notches > 0 else -120)
        event = QWheelEvent(
            QPointF(point),
            QPointF(window.canvas.mapToGlobal(point)),
            QPoint(),
            turned,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        window.canvas.wheelEvent(event)


def marked(window):
    return [(marker.x, marker.y) for marker in window.photograph.markers]


def shown_count(window):
    return window.count.text() if window.count_box.isVisible() else None


def on_screen(window, color) -> tuple[float, float]:
    """Center of a color in window coordinates, whatever the scaling of the screen."""
    ratio = window.canvas.devicePixelRatioF()
    x, y = center_of(screenshot(window), color)
    return x / ratio, y / ratio


def center_of(image: Image.Image, color) -> tuple[float, float]:
    """Center of the pixels of about one color, from the top left corner."""
    close = Image.new("L", image.size, 255)
    for band, wanted in zip(image.split(), color):
        near = band.point([255 * (abs(value - wanted) < 70) for value in range(256)])
        close = ImageChops.darker(close, near)
    left, top, right, bottom = close.getbbox()
    return (left + right) / 2, (top + bottom) / 2


def screenshot(window) -> Image.Image:
    grabbed = window.canvas.grab().toImage()
    grabbed = grabbed.convertToFormat(grabbed.Format.Format_RGB888)
    return Image.frombuffer(
        "RGB",
        (grabbed.width(), grabbed.height()),
        bytes(grabbed.constBits()),
        "raw",
        "RGB",
        grabbed.bytesPerLine(),
        1,
    )


def landmark_on_screen(window):
    """Where the photograph shows the landmark, without the markers in the way."""
    QTest.keyPress(window.canvas, Qt.Key.Key_H)
    center = on_screen(window, BLUE)
    QTest.keyRelease(window.canvas, Qt.Key.Key_H)
    return center


# Alignment


@pytest.mark.parametrize("orientation", ["none", *range(1, 9)])
def test_a_marker_stays_on_its_colony(window, tmp_path, orientation):
    window.open_file(IMAGES / f"orientation_{orientation}.jpg")
    window._change_outline(Ellipse(60, 40, 50, 38, 0))
    QTest.mouseClick(window.start_button, LEFT)
    x, y = landmark_on_screen(window)
    QTest.mouseClick(window.canvas, LEFT, pos=QPoint(round(x), round(y)))
    assert marked(window) == [pytest.approx(LANDMARK, abs=0.2)]
    window.canvas.selected = None

    def check():
        drawn = on_screen(window, PINK)
        # Within a tenth of a photograph pixel, plus rounding to screen pixels.
        tolerance = 1.5 + 0.1 * window.canvas.scale
        assert drawn == pytest.approx(landmark_on_screen(window), abs=tolerance)

    check()
    pointer = QPoint(round(x) + 40, round(y) - 30)
    for notches in (2, 3, 2, -6):
        wheel(window, pointer, notches)
        check()
    drag(window, QPoint(500, 300), QPoint(560, 260), MIDDLE)
    check()
    window.resize(900, 600)
    check()

    window.export_to(tmp_path / "result.png")
    exported = Image.open(tmp_path / "result.png")
    assert exported.width == 120
    drawn = center_of(exported.crop((0, 0, 120, 80)), PINK)
    assert drawn == pytest.approx(LANDMARK, abs=1)


def test_zoom_keeps_the_point_under_the_pointer(counting):
    canvas = counting.canvas
    pointer = at(counting, 45, 50)
    before = canvas.to_photograph(QPointF(pointer))
    scale = canvas.scale
    wheel(counting, pointer, 3)
    assert canvas.scale > 1.5 * scale
    assert canvas.to_photograph(QPointF(pointer)) == pytest.approx(before)


def test_reduced_copies_line_up_with_the_photograph(window, tmp_path):
    # Large and with odd sides, so that a much smaller copy is the one drawn.
    photograph = Image.new("RGB", (3001, 2215), "white")
    photograph.paste((0, 0, 255), (2400, 1500, 2500, 1600))
    photograph.save(tmp_path / "large.png")
    window.open_file(tmp_path / "large.png")
    canvas = window.canvas
    for factor in (1, 2, 2, 3):
        canvas.zoom(factor, canvas.to_window(2450, 1550))
        expected = canvas.to_window(2450, 1550).toTuple()
        assert landmark_on_screen(window) == pytest.approx(expected, abs=1)


# Markers


def test_click_drag_and_delete(counting):
    assert shown_count(counting) == "0"
    click(counting, 60, 40)
    click(counting, 70, 40)
    assert shown_count(counting) == "2"

    drag(counting, at(counting, 60, 40), at(counting, 50, 30))
    assert marked(counting)[0] == pytest.approx((50, 30), abs=0.2)
    assert shown_count(counting) == "2"

    click(counting, 50, 30)
    QTest.keyClick(counting.canvas, Qt.Key.Key_Delete)
    assert marked(counting) == [pytest.approx((70, 40), abs=0.2)]
    click(counting, 70, 40, RIGHT)
    assert shown_count(counting) == "0"


def test_keys_reach_the_photograph_after_using_the_buttons(counting):
    assert counting.focusWidget() is counting.canvas
    QTest.mouseClick(counting.outline_node, LEFT)
    assert counting.focusWidget() is counting.canvas


def test_quick_clicks_on_neighbors_mark_both(counting):
    QTest.mouseClick(counting.canvas, LEFT, pos=at(counting, 60, 40))
    # Qt reports this press as a double click.
    QTest.mouseDClick(counting.canvas, LEFT, pos=at(counting, 66, 40))
    QTest.mouseRelease(counting.canvas, LEFT, pos=at(counting, 66, 40))
    assert len(marked(counting)) == 2


def test_panning_does_not_add_markers(counting):
    canvas = counting.canvas
    click(counting, 60, 40)
    for button, key in ((LEFT, None), (MIDDLE, None), (LEFT, Qt.Key.Key_Space)):
        grabbed = at(counting, 70, 45)
        before = canvas.to_photograph(QPointF(grabbed))
        if key:
            QTest.keyPress(canvas, key)
            # Space also moves the photograph when a marker is under the pointer.
            grabbed = at(counting, 60, 40)
            before = canvas.to_photograph(QPointF(grabbed))
        target = grabbed + QPoint(40, 25)
        drag(counting, grabbed, target, button)
        if key:
            QTest.keyRelease(canvas, key)
        assert canvas.to_photograph(QPointF(target)) == pytest.approx(before)
        assert marked(counting) == [pytest.approx((60, 40), abs=0.2)]


def test_points_outside_the_outline_are_refused(counting):
    click(counting, 3, 3)
    assert shown_count(counting) == "0"
    assert "outside" in counting.canvas._notice.text()
    click(counting, 60, 40)
    drag(counting, at(counting, 60, 40), at(counting, 3, 3))
    assert marked(counting) == [pytest.approx((60, 40), abs=0.2)]


def test_nothing_is_edited_while_the_overlay_is_hidden(counting):
    click(counting, 60, 40)
    QTest.keyPress(counting.canvas, Qt.Key.Key_H)
    click(counting, 70, 40)
    click(counting, 60, 40, RIGHT)
    QTest.keyClick(counting.canvas, Qt.Key.Key_Delete)
    QTest.keyRelease(counting.canvas, Qt.Key.Key_H)
    assert shown_count(counting) == "1"


def test_undo_and_redo(counting):
    def press(key):
        QTest.keyClick(counting.canvas, key, Qt.KeyboardModifier.ControlModifier)

    states = [marked(counting)]
    click(counting, 60, 40)
    states.append(marked(counting))
    click(counting, 70, 40)
    states.append(marked(counting))
    drag(counting, at(counting, 60, 40), at(counting, 50, 30))
    states.append(marked(counting))
    click(counting, 70, 40, RIGHT)
    states.append(marked(counting))

    for expected in reversed(states[:-1]):
        press(Qt.Key.Key_Z)
        assert sorted(marked(counting)) == sorted(expected)
    assert not counting.undo.isEnabled()
    press(Qt.Key.Key_Z)
    for expected in states[1:]:
        press(Qt.Key.Key_Y)
        assert sorted(marked(counting)) == sorted(expected)
    assert not counting.redo.isEnabled()

    press(Qt.Key.Key_Z)
    click(counting, 80, 40)
    assert not counting.redo.isEnabled()


# Saving


def test_work_survives_a_restart(start, counting):
    click(counting, 60, 40)
    click(counting, 70, 40)
    drag(counting, at(counting, 70, 40), at(counting, 75, 45))
    before, outline = marked(counting), counting.photograph.outline
    # Not closed: a crash or a power cut must not lose anything either.

    again = start()
    assert marked(again) == before
    assert again.photograph.outline == outline
    assert shown_count(again) == "2"
    again.undo.trigger()
    assert marked(again)[1] == pytest.approx((70, 40), abs=0.2)


def test_an_unfinished_outline_survives_a_restart(start, window):
    window.open_file(IMAGES / "orientation_6.jpg")
    drag(window, at(window, 60, 40), at(window, 65, 42))
    outline = window.photograph.outline
    assert (outline.cx, outline.cy) == pytest.approx((65, 42), abs=0.3)

    again = start()
    assert again.photograph.outline == outline
    assert again.step == "outline" and shown_count(again) is None


def test_opening_the_same_file_again_continues_the_count(counting):
    click(counting, 60, 40)
    counting.show_start()
    assert counting.start.plates.count() == 1
    plates = counting.start.plates
    assert "1 colony" in plates.item(0).text()
    QTest.mouseClick(
        plates.viewport(), LEFT, pos=plates.visualItemRect(plates.item(0)).center()
    )
    assert shown_count(counting) == "1"

    counting.open_file(IMAGES / "orientation_6.jpg")
    assert shown_count(counting) == "1"
    counting.open_file(IMAGES / "orientation_3.jpg")
    assert shown_count(counting) is None
    counting.show_start()
    assert counting.start.plates.count() == 2


def double_click(window, widget, point: QPoint):
    """Through the window, so that each press goes to whatever is there by then."""
    QTest.qWait(QApplication.doubleClickInterval() + 50)
    place = widget.mapTo(window, point)
    for _ in range(2):
        QTest.mouseClick(window.windowHandle(), LEFT, pos=place)
        QTest.qWait(0)


def test_a_double_click_does_not_act_on_what_it_opens(counting, monkeypatch):
    exported = []
    counting.export_button.clicked.disconnect()
    counting.export_button.clicked.connect(lambda: exported.append(True))
    counting.open_file(IMAGES / "orientation_3.jpg")
    double_click(counting, counting.start_button, counting.start_button.rect().center())
    assert shown_count(counting) == "0" and not exported

    counting.show_start()
    plates = counting.start.plates
    # The second photograph in the list is where the dish appears.
    double_click(
        counting, plates.viewport(), plates.visualItemRect(plates.item(1)).center()
    )
    assert shown_count(counting) == "0"

    # A moment later the photograph answers to clicks.
    QTest.qWait(QApplication.doubleClickInterval() + 50)
    middle = counting.canvas.mapTo(counting, at(counting, 60, 40))
    QTest.mouseClick(counting.windowHandle(), LEFT, pos=middle)
    assert shown_count(counting) == "1"


def test_a_file_can_be_dropped_anywhere(counting):
    def drop(window):
        window.show_start()
        # Qt gives a file to the innermost widget that accepts one.
        inside = window.findChildren(QWidget)
        assert not [widget for widget in inside if widget.acceptDrops()]
        files = QMimeData()
        files.setUrls([QUrl.fromLocalFile(str(IMAGES / "orientation_6.jpg"))])
        event = QDropEvent(
            QPointF(50, 50),
            Qt.DropAction.CopyAction,
            files,
            LEFT,
            Qt.KeyboardModifier.NoModifier,
        )
        window.dropEvent(event)

    click(counting, 60, 40)
    drop(counting)
    assert shown_count(counting) == "1"


# Resetting and removing photographs


def names(plates):
    return [plates.item(row).toolTip() for row in range(plates.count())]


def choose(plates, name):
    """Click a photograph's button, then a line of the menu that it opens."""
    QTest.mouseClick(plates.itemWidget(plates.item(0)), LEFT)
    menu = QApplication.activePopupWidget()
    action = next(action for action in menu.actions() if action.text() == name)
    QTest.mouseClick(menu, LEFT, pos=menu.actionGeometry(action).center())


@pytest.mark.parametrize("reset_first", [True, False])
def test_a_photograph_is_reset_or_removed(start, counting, monkeypatch, reset_first):
    asked = []

    def confirm(self, title, body, *_):
        asked.append(title)
        return answer

    monkeypatch.setattr(MainWindow, "confirm", confirm)
    page, photograph = counting.start, "orientation_6.jpg"
    click(counting, 60, 40)
    counting.show_start()
    assert (names(page.plates), names(page.waiting)) == ([photograph], [])

    section = page.plates
    if reset_first:
        answer = False
        choose(section, "Reset photograph")
        assert "1 colony" in section.item(0).text()
        answer = True
        choose(section, "Reset photograph")
        assert (names(page.plates), names(page.waiting)) == ([], [photograph])
        assert asked == [f"Erase all work on {photograph}?"] * 2
        again = start().start
        assert (names(again.plates), names(again.waiting)) == ([], [photograph])
        asked.clear()
        section = page.waiting

    answer = False
    choose(section, "Remove from petri")
    assert names(section) == [photograph]
    answer = True
    choose(section, "Remove from petri")
    assert asked == [f"Remove {photograph} from petri?"] * 2
    # It is gone from both sections, also after a restart.
    for shown in (page, start().start):
        assert (names(shown.plates), names(shown.waiting)) == ([], [])


def test_a_reset_photograph_can_be_started_again(window):
    window.open_file(IMAGES / "orientation_6.jpg")
    window.show_start()
    page = window.start
    choose(page.plates, "Reset photograph")  # nothing to lose, so nothing to confirm
    QTest.qWait(QApplication.doubleClickInterval() + 50)
    waiting = page.waiting
    place = waiting.visualItemRect(waiting.item(0)).center()
    QTest.mouseClick(waiting.viewport(), LEFT, pos=place)
    assert window.photograph and window.step == "outline"
    window.show_start()
    assert names(page.waiting) == ["orientation_6.jpg"]

    window.open_plate(waiting.item(0).data(Qt.ItemDataRole.UserRole))
    QTest.mouseClick(window.start_button, LEFT)
    window.show_start()
    assert names(page.plates) == ["orientation_6.jpg"] and not names(page.waiting)


def test_a_right_click_opens_the_menu_and_not_the_photograph(window):
    window.open_file(IMAGES / "orientation_6.jpg")
    window.show_start()
    plates = window.start.plates
    place = plates.visualItemRect(plates.item(0)).center()
    QTest.mouseClick(plates.viewport(), RIGHT, pos=place)
    assert window.photograph is None
    plates.customContextMenuRequested.emit(place)
    menu = QApplication.activePopupWidget()
    assert len(menu.actions()) == 2
    menu.close()


def test_both_sections_are_always_shown(window):
    def headings():
        labels = window.start.findChildren(QLabel, "heading")
        return [label.text() for label in labels if label.isVisible()]

    both = ["Continue where you left off", "Not started yet"]
    assert headings() == both
    window.open_file(IMAGES / "orientation_6.jpg")
    window.show_start()
    assert headings() == both


def test_a_photograph_that_cannot_be_removed_is_reported(window, monkeypatch):
    def in_use(*_):
        raise PermissionError("in use")

    warnings = []
    monkeypatch.setattr(MainWindow, "warn", lambda self, *text: warnings.append(text))
    monkeypatch.setattr(MainWindow, "confirm", lambda *_: True)
    monkeypatch.setattr(Library, "remove", in_use)
    window.library.reset(window.library.add(IMAGES / "orientation_6.jpg"))
    window.show_start()
    choose(window.start.waiting, "Remove from petri")
    assert len(warnings) == 1 and "in use" in warnings[0][1]
    assert names(window.start.waiting) == ["orientation_6.jpg"]


def test_a_count_changed_elsewhere_is_reloaded(counting, monkeypatch):
    warnings = []
    monkeypatch.setattr(MainWindow, "warn", lambda self, *text: warnings.append(text))
    click(counting, 60, 40)
    # Another window confirms another outline and starts counting on it.
    elsewhere = counting.library.open(counting.photograph.plate["id"])
    elsewhere.set_outline(Ellipse(60, 40, 40, 30, 0))
    elsewhere.start_counting()
    elsewhere.add(50, 40)
    elsewhere.add(55, 40)

    click(counting, 70, 40)
    assert len(warnings) == 1 and "changed elsewhere" in warnings[0][1]
    assert marked(counting) == [(50, 40), (55, 40)]
    click(counting, 70, 40)
    assert shown_count(counting) == "3"

    elsewhere.reload()
    elsewhere.add(60, 50)
    counting._fit_outline()
    monkeypatch.setattr(MainWindow, "confirm", lambda *_: True)
    drag(counting, at(counting, 60, 30), at(counting, 65, 30))
    assert len(warnings) == 2 and shown_count(counting) == "4"


def test_the_buttons_open_and_save_files(window, tmp_path, monkeypatch):
    chosen = str(IMAGES / "orientation_6.jpg")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_: (chosen, ""))
    QTest.mouseClick(window.start.open_button, LEFT)
    QTest.mouseClick(window.start_button, LEFT)
    window._ignore_mouse(False)

    window._remember_folder(str(tmp_path / "any"))
    suggested = []

    def accept():
        dialog = QApplication.activeModalWidget()
        suggested.extend(Path(name) for name in dialog.selectedFiles())
        dialog.accept()

    QTimer.singleShot(100, accept)
    QTest.mouseClick(window.export_button, LEFT)
    assert suggested == [tmp_path / "orientation_6 count.png"]
    with Image.open(suggested[0]) as exported:
        assert exported.width == 120


def test_a_failed_export_keeps_the_earlier_image(counting, tmp_path, monkeypatch):
    warnings = []
    monkeypatch.setattr(MainWindow, "warn", lambda self, *text: warnings.append(text))
    target = tmp_path / "result.png"
    counting.export_to(target)
    earlier = target.read_bytes()

    def disk_full(path, content, write=Path.write_bytes):
        write(path, content[:100])
        raise OSError("No space left on device")

    monkeypatch.setattr(Path, "write_bytes", disk_full)
    counting.export_to(target)
    assert len(warnings) == 1
    assert target.read_bytes() == earlier
    assert [path.name for path in tmp_path.glob("*.p*")] == ["result.png"]


def test_a_click_on_a_notice_only_dismisses_it(qtbot, counting):
    counting.canvas.zoom(4)
    counting.canvas.notify("Image saved")
    notice = counting.canvas._notice
    for _ in range(2):
        QTest.mouseClick(counting.canvas, LEFT, pos=notice.geometry().center())
    qtbot.waitUntil(lambda: not notice.isVisible(), timeout=2000)
    assert shown_count(counting) == "0"


def test_a_failed_save_is_reported_and_not_shown(counting, monkeypatch):
    click(counting, 60, 40)
    warnings = []
    monkeypatch.setattr(MainWindow, "warn", lambda self, *text: warnings.append(text))

    def disk_full(*_):
        raise sqlite3.OperationalError("database or disk is full")

    with monkeypatch.context() as patch:
        patch.setattr(Repository, "save_edits", disk_full)
        click(counting, 70, 40)
        counting.undo.trigger()
    assert len(warnings) == 2 and "disk is full" in warnings[0][1]
    assert shown_count(counting) == "1"

    click(counting, 70, 40)
    assert shown_count(counting) == "2" and len(warnings) == 2


def test_an_unreadable_file_keeps_the_current_photograph(
    counting, tmp_path, monkeypatch
):
    warnings = []
    monkeypatch.setattr(MainWindow, "warn", lambda self, *text: warnings.append(text))
    click(counting, 60, 40)
    (tmp_path / "notes.jpg").write_text("not a photograph")
    counting.open_file(tmp_path / "notes.jpg")
    counting.open_file(tmp_path / "missing.jpg")
    assert len(warnings) == 2
    assert shown_count(counting) == "1"
    click(counting, 70, 40)
    assert shown_count(counting) == "2"


def test_a_count_finished_in_the_web_interface_continues_in_a_new_draft(
    start, settings, counting
):
    click(counting, 60, 40)
    finish(settings, counting.photograph)
    finished = counting.photograph.revision.row["id"]
    again = start()
    assert shown_count(again) == "1"
    click(again, 70, 40)
    assert shown_count(again) == "2"
    assert len(counting.library.repository.revision(finished).markers) == 1


# Automatic counts


@pytest.fixture
def automatic(window, plate_file):
    """A drawn plate, counted automatically."""
    window.open_file(plate_file)
    QTest.mouseClick(window.automatic_button, LEFT)
    window._ignore_mouse(False)
    return window


def test_an_automatic_count_can_be_corrected(start, automatic):
    assert shown_count(automatic) == str(len(COLONIES))
    assert automatic.automatic_note.isVisible()
    x, y, _ = COLONIES[0]
    click(automatic, x, y, RIGHT)
    click(automatic, 400, 400)
    drag(automatic, at(automatic, *COLONIES[1][:2]), at(automatic, 400, 200))
    before = marked(automatic)
    # Only the colonies that were found and left alone have a known edge.
    shapes = automatic.photograph.revision.shapes()
    assert len(before) == len(COLONIES) and len(shapes) == len(COLONIES) - 2

    again = start()
    assert marked(again) == before
    assert again.photograph.revision.shapes() == shapes
    for _ in range(3):
        again.undo.trigger()
    assert len(again.photograph.revision.shapes()) == len(COLONIES)
    assert not again.undo.isEnabled()


def test_the_edge_of_a_colony_is_drawn_around_it(window, tmp_path):
    draw_plate([(300, 330, 20)]).save(tmp_path / "one.png")
    window.open_file(tmp_path / "one.png")
    QTest.mouseClick(window.automatic_button, LEFT)
    for zoom in (1, 3):
        window.canvas.zoom(zoom, QPointF(at(window, 300, 330)))
        expected = window.canvas.to_window(300, 330).toTuple()
        assert on_screen(window, CYAN) == pytest.approx(expected, abs=4 * zoom)

    window.export_to(tmp_path / "result.png")
    with Image.open(tmp_path / "result.png") as exported:
        drawn = center_of(exported.crop((0, 0, 820, 780)), CYAN)
    assert drawn == pytest.approx((300, 330), abs=2)


def test_counting_again_asks_before_discarding_markers(automatic, monkeypatch):
    click(automatic, 400, 400)
    before = marked(automatic)
    automatic._fit_outline()
    automatic._ignore_mouse(False)
    for answer in (False, True):
        monkeypatch.setattr(MainWindow, "confirm", lambda *_: answer)
        QTest.mouseClick(automatic.automatic_button, LEFT)
        automatic._ignore_mouse(False)
        assert (marked(automatic) == before) is not answer
    assert shown_count(automatic) == str(len(COLONIES))


def test_the_mask_has_the_colonies_that_were_found(automatic, tmp_path, monkeypatch):
    click(automatic, *COLONIES[0][:2], RIGHT)
    automatic._remember_folder(str(tmp_path / "any"))
    suggested = []

    def accept():
        dialog = QApplication.activeModalWidget()
        suggested.extend(Path(name) for name in dialog.selectedFiles())
        dialog.accept()

    QTimer.singleShot(100, accept)
    QTest.mouseClick(automatic.mask_button, LEFT)
    assert suggested == [tmp_path / "plate mask.png"]
    with Image.open(suggested[0]) as mask:
        assert mask.size == automatic.photograph.size
        assert {value for _, value in mask.getcolors()} == {0, 255}
        values = [mask.getpixel((x, y)) for x, y, _ in COLONIES]
        assert values == [0] + [255] * (len(COLONIES) - 1)
        assert mask.getpixel((400, 400)) == 0


def test_a_manual_count_has_no_mask(counting):
    assert not counting.mask_button.isVisible()
    assert not counting.automatic_note.isVisible()


def test_the_dish_is_proposed_when_a_photograph_is_opened(window, plate_file):
    window.open_file(plate_file)
    outline = window.photograph.outline
    assert (outline.cx, outline.cy, outline.rx) == pytest.approx(
        (DISH.cx, DISH.cy, DISH.rx), abs=3
    )
    assert not window.canvas._notice.isVisible()
    # Nothing is saved before the user accepts it.
    assert window.photograph.revision is None and shown_count(window) is None

    window.open_file(IMAGES / "orientation_6.jpg")
    assert window.photograph.outline == edits.first_guess((120, 80))
    assert "not found" in window.canvas._notice.text()


# Outline


def test_the_outline_can_be_fitted_automatically_again(window, plate_file, monkeypatch):
    window.open_file(plate_file)
    found = window.photograph.outline
    window._change_outline(edits.move(found, 40, -30, window.photograph.size))
    assert window.photograph.outline != found
    QTest.mouseClick(window.refit_button, LEFT)
    assert window.photograph.outline == found

    # Markers are lost only if the researcher agrees, and only if the outline changes.
    QTest.mouseClick(window.start_button, LEFT)
    window._ignore_mouse(False)
    click(window, 400, 400)
    window._fit_outline()
    window._ignore_mouse(False)
    QTest.mouseClick(window.refit_button, LEFT)
    assert len(marked(window)) == 1

    moved = edits.move(found, 40, -30, window.photograph.size)
    monkeypatch.setattr(MainWindow, "confirm", lambda *_: True)
    window._change_outline(moved)
    window.photograph.start_counting()
    window.photograph.add(400, 400)
    for answer, outline in ((False, moved), (True, found)):
        monkeypatch.setattr(MainWindow, "confirm", lambda *_: answer)
        QTest.mouseClick(window.refit_button, LEFT)
        assert window.photograph.outline == outline
        assert len(marked(window)) == (not answer)


def test_the_outline_stays_when_the_dish_is_not_found(window, plate_file, monkeypatch):
    window.open_file(plate_file)
    moved = edits.move(window.photograph.outline, 40, -30, window.photograph.size)
    window._change_outline(moved)
    monkeypatch.setattr("petri.detection.pipeline.find_dish", lambda _: None)
    notices = []
    monkeypatch.setattr(window.canvas, "notify", notices.append)
    QTest.mouseClick(window.refit_button, LEFT)
    assert window.photograph.outline == moved
    assert notices == [TEXT["dish_not_found"][0]]


def test_changing_the_outline_warns_before_discarding_markers(counting, monkeypatch):
    click(counting, 60, 40)
    before, outline = marked(counting), counting.photograph.outline
    questions = []

    def answer(value):
        def confirm(self, title, body):
            questions.append(title)
            return value

        monkeypatch.setattr(MainWindow, "confirm", confirm)

    counting._fit_outline()
    answer(False)
    drag(counting, at(counting, 50, 50), at(counting, 60, 50))
    assert questions == ["Discard 1 marker?"]
    assert (marked(counting), counting.photograph.outline) == (before, outline)

    # Looking at the outline without changing it loses nothing.
    QTest.mouseClick(counting.start_button, LEFT)
    assert shown_count(counting) == "1"

    counting._fit_outline()
    answer(True)
    drag(counting, at(counting, 50, 50), at(counting, 60, 50))
    assert counting.photograph.outline.cx == pytest.approx(outline.cx + 10, abs=0.3)
    # A plate that is not counted yet has no result, not even zero.
    assert marked(counting) == [] and shown_count(counting) is None
    drag(counting, at(counting, 60, 50), at(counting, 55, 50))
    assert len(questions) == 2


def test_outline_handles(window):
    window.open_file(IMAGES / "orientation_6.jpg")
    canvas = window.canvas

    def pull(part, dx, dy):
        handle = canvas._handles(window.photograph.outline)[part].toPoint()
        drag(window, handle, handle + QPoint(dx, dy))
        return window.photograph.outline

    before = window.photograph.outline
    wider = pull((1, 0), 40, 0)
    assert wider.rx > before.rx and wider.ry == before.ry
    assert wider.cx - wider.rx == pytest.approx(before.cx - before.rx)
    smaller = pull((-1, -1), 60, 60)
    assert smaller.rx / smaller.ry == pytest.approx(wider.rx / wider.ry)
    turned = pull("rotate", 80, 20)
    assert 10 < turned.angle_deg < 90
    assert (turned.rx, turned.ry) == (smaller.rx, smaller.ry)


def test_reset_to_circle(window):
    window.open_file(IMAGES / "orientation_6.jpg")
    window._change_outline(Ellipse(60, 40, 45, 20, 10))
    window._reset_outline()
    assert window.photograph.outline == Ellipse(60, 40, 30, 30, 0)


def test_every_edit_keeps_the_outline_inside_the_photograph():
    chance = random.Random(1)
    size = (400, 300)
    outline = edits.first_guess(size)
    for _ in range(3000):
        dx, dy = chance.uniform(-250, 250), chance.uniform(-250, 250)
        kind = chance.choice(["move", "rotate", "circle", *edits_sides()])
        if kind == "move":
            outline = edits.move(outline, dx, dy, size)
        elif kind == "rotate":
            outline = edits.rotate(outline, dx, size) or outline
        elif kind == "circle":
            outline = edits.to_circle(outline, size)
        else:
            outline = edits.resize(outline, kind, dx, dy, size, smallest=5)
        assert roi_problem(outline, *size) is None, (kind, outline)
        assert min(outline.rx, outline.ry) > 4.99


def edits_sides():
    return [(x, y) for x in (-1, 0, 1) for y in (-1, 0, 1) if x or y]


def test_a_drag_stops_at_the_edge_of_the_photograph():
    circle = Ellipse(100, 100, 50, 50, 0)
    assert edits.move(circle, 500, 0, (300, 200)).cx == 250
    stretched = edits.resize(circle, (1, 0), 500, 0, (300, 200), 5)
    assert stretched.cx + stretched.rx == pytest.approx(300)
    assert stretched.cx - stretched.rx == pytest.approx(50)


# Steps


def steps(window):
    """The current step, then those that a click can open."""
    nodes = window.nodes
    assert all(node.isVisible() for node in nodes.values())
    current = [name for name, node in nodes.items() if node.isChecked()]
    return current, [name for name, node in nodes.items() if node.isEnabled()]


def test_the_steps_show_where_we_are_and_lead_back(window):
    assert steps(window) == ([], [])
    window.open_file(IMAGES / "orientation_6.jpg")
    # A count has to be started from the panel, by hand or automatically.
    assert steps(window) == (["outline"], ["outline", "plate"])
    QTest.mouseClick(window.count_node, LEFT)
    assert shown_count(window) is None
    QTest.mouseClick(window.start_button, LEFT)
    assert steps(window) == (["count"], ["outline", "plate", "count"])
    window._ignore_mouse(False)
    click(window, 60, 40)
    before = marked(window)

    # Going back and forth, or clicking the current step, changes nothing.
    panels = {
        "outline": window.outline_step,
        "plate": window.plate_step,
        "count": window.count_step,
    }
    for name in ("outline", "outline", "plate", "plate", "count", "count"):
        QTest.mouseClick(window.nodes[name], LEFT)
        assert steps(window) == ([name], ["outline", "plate", "count"])
        assert [n for n, panel in panels.items() if panel.isVisible()] == [name]
        assert marked(window) == before

    window.show_start()
    assert steps(window) == ([], [])


def test_a_new_outline_closes_the_count_step(counting):
    QTest.mouseClick(counting.outline_node, LEFT)
    counting._change_outline(Ellipse(60, 40, 45, 30, 0))
    assert steps(counting) == (["outline"], ["outline", "plate"])


def ticked(window):
    """The steps shown as checked, which the box in the panel must agree with."""
    names = []
    for name, node in window.nodes.items():
        if node.toolTip().startswith(TEXT["step_checked"][window.text.portuguese]):
            names.append(name)
        shown = node.icon().cacheKey()
        assert shown == check_icon(name in names).cacheKey()
    if window.photograph:
        assert window.checked_box.isVisible()
        assert window.checked_box.isChecked() == (window.step in names)
    return names


def test_a_change_ticks_its_step(start, automatic, monkeypatch):
    # petri did everything so far.
    assert ticked(automatic) == []
    x, y, _ = COLONIES[0]
    click(automatic, x, y, RIGHT)
    assert ticked(automatic) == ["count"]
    QTest.mouseClick(automatic.plate_node, LEFT)
    automatic._ignore_mouse(False)
    assert ticked(automatic) == ["count"]
    click(automatic, 400, 400)
    assert ticked(automatic) == ["plate", "count"]

    # Another count has not been checked, but the plate is the same.
    monkeypatch.setattr(MainWindow, "confirm", lambda *_: True)
    QTest.mouseClick(automatic.automatic_button, LEFT)
    assert ticked(automatic) == ["plate"]
    QTest.mouseClick(automatic.outline_node, LEFT)
    automatic._ignore_mouse(False)
    drag(automatic, at(automatic, 400, 400), at(automatic, 440, 370))
    assert ticked(automatic) == ["outline", "plate"]

    assert ticked(start()) == ["outline", "plate"]
    automatic.show_start()
    assert ticked(automatic) == []


def test_undoing_every_correction_unticks_the_count(counting):
    click(counting, 60, 40)
    assert ticked(counting) == ["count"]
    counting.undo.trigger()
    assert ticked(counting) == []


def test_a_step_that_needs_no_change_can_be_ticked(automatic):
    before = marked(automatic)
    for name in ("outline", "plate", "count"):
        QTest.mouseClick(automatic.nodes[name], LEFT)
        automatic._ignore_mouse(False)
        # The second click of a double click must not take the tick away.
        for _ in range(2):
            click_box(automatic)
        assert name in ticked(automatic)
    assert ticked(automatic) == ["outline", "plate", "count"]
    assert marked(automatic) == before
    assert automatic.focusWidget() is automatic.canvas
    QTest.mouseClick(automatic.language_buttons[1], LEFT)
    assert ticked(automatic) == ["outline", "plate", "count"]
    automatic._ignore_mouse(False)
    click_box(automatic)
    assert ticked(automatic) == ["outline", "plate"]


def click_box(window):
    """Through the window, which may be ignoring the mouse."""
    box = window.checked_box
    place = box.mapTo(window, QPoint(10, box.height() // 2))
    QTest.mouseClick(window.windowHandle(), LEFT, pos=place)


# Describing the plate


@pytest.fixture
def describing(automatic):
    QTest.mouseClick(automatic.plate_node, LEFT)
    automatic._ignore_mouse(False)
    return automatic


def pull_slider(window, name, value):
    """Drag the handle of a slider with the mouse, to about this value."""
    slider = window.sliders[name]
    window.plate_step.findChild(QScrollArea).ensureWidgetVisible(slider)
    QTest.qWait(0)

    def place(value):
        share = (value - slider.minimum()) / (slider.maximum() - slider.minimum())
        handle = 14  # about its width, which the ends of the track leave out
        x = handle / 2 + share * (slider.width() - handle)
        return QPoint(round(x), slider.height() // 2)

    start, end = place(slider.value()), place(value)
    QTest.mousePress(slider, LEFT, pos=start)
    for step in range(1, 5):
        QTest.mouseMove(slider, start + (end - start) * step / 4)
    yield
    QTest.mouseRelease(slider, LEFT, pos=end)
    yield


def test_spots_are_placed_moved_and_removed(start, describing):
    before = marked(describing)
    click(describing, 400, 400)
    QTest.mouseClick(describing.spot_buttons["colony"], LEFT)
    x, y, _ = COLONIES[0]
    click(describing, x, y)
    drag(describing, at(describing, 400, 400), at(describing, 420, 380))
    click(describing, 3, 3)
    assert "outside" in describing.canvas._notice.text()
    tuning = describing.photograph.tuning
    assert tuning.places("agar") == [pytest.approx((420, 380), abs=1)]
    assert tuning.places("colony") == [pytest.approx((x, y), abs=1)]
    # The count waits for the button, and undo is only for markers.
    assert marked(describing) == before and shown_count(describing) == "6"
    assert not describing.undo.isEnabled()

    again = start()
    assert again.photograph.tuning == tuning
    QTest.mouseClick(again.plate_node, LEFT)
    click(again, 420, 380, RIGHT)
    click(again, x, y)
    QTest.keyClick(again.canvas, Qt.Key.Key_Delete)
    assert again.photograph.tuning == Tuning() and marked(again) == before


def test_a_slider_is_shown_while_dragged_and_saved_when_released(describing):
    dragging = pull_slider(describing, "usable", 85)
    next(dragging)
    assert describing.photograph.tuning == Tuning()
    shown = describing.canvas._tuning.usable
    assert shown == pytest.approx(0.85, abs=0.02)
    assert describing._slider_values["usable"].text() == f"{shown:.0%}"
    next(dragging)
    assert describing.photograph.tuning.usable == shown
    assert describing.focusWidget() is describing.canvas
    # Resetting the sliders keeps the spots, which take more work.
    click(describing, 400, 400)
    spots = describing.photograph.tuning.spots
    QTest.mouseClick(describing.plate_reset_button, LEFT)
    assert describing.photograph.tuning == Tuning(spots=spots) and len(spots) == 1
    assert describing.sliders["usable"].value() == 97
    assert not describing.plate_reset_button.isEnabled()


def test_the_sizes_always_leave_room_for_colonies(describing):
    list(pull_slider(describing, "largest", 20))
    largest = describing.photograph.tuning.largest
    assert largest == pytest.approx(0.02, abs=0.005)
    list(pull_slider(describing, "smallest", 40))
    tuning = describing.photograph.tuning
    assert tuning.largest >= 1.5 * tuning.smallest > largest
    list(pull_slider(describing, "largest", 10))
    tuning = describing.photograph.tuning
    assert tuning.largest / tuning.smallest > 1.49 and tuning.largest < largest
    for name, value in (("largest", 0), ("smallest", 50)):
        list(pull_slider(describing, name, value))
        tuning = describing.photograph.tuning
        assert tuning.largest / tuning.smallest > 1.49
        assert tuning.smallest >= 0.003 and tuning.largest <= 0.17


def test_an_untouched_count_can_be_tried_again_with_other_settings(describing):
    # The test fails if this asks to discard the markers.
    list(pull_slider(describing, "smallest", 30))
    QTest.mouseClick(describing.automatic_button, LEFT)
    assert shown_count(describing) == "4"
    assert steps(describing)[0] == ["count"]
    # The count remembers what it was made with.
    revision = describing.photograph.revision
    assert parsed_tuning(revision.row) == describing.photograph.tuning


def test_counting_again_asks_about_every_kind_of_correction(automatic, monkeypatch):
    questions = []

    def confirm(self, title, body):
        questions.append(title)
        return False

    monkeypatch.setattr(MainWindow, "confirm", confirm)
    for x, y, _ in COLONIES:
        click(automatic, x, y, RIGHT)
    automatic._count_automatically()
    for _ in COLONIES:
        automatic.undo.trigger()
    automatic._count_automatically()
    assert questions == ["Discard your corrections?", "Discard 6 markers?"]
    assert automatic.redo.isEnabled()


# Language


def test_changing_the_language_keeps_the_work_on_screen(qtbot, counting):
    english, portuguese = counting.language_buttons
    assert english.isChecked() and not portuguese.isChecked()
    click(counting, 60, 40)
    click(counting, 70, 40)
    counting.canvas.zoom(3, QPointF(at(counting, 60, 40)))
    before, place = marked(counting), at(counting, 60, 40)

    QTest.mouseClick(portuguese, LEFT)
    assert "Salvar imagem" in counting.export_button.text()
    assert "Contar" in counting.count_node.text()
    assert counting.language_buttons[1].isChecked()
    assert marked(counting) == before and shown_count(counting) == "2"
    assert steps(counting) == (["count"], ["outline", "plate", "count"])
    QTest.qWait(50)  # The layout settles.
    assert at(counting, 60, 40) == place
    assert counting.focusWidget() is counting.canvas
    QTest.keyClick(counting.canvas, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert shown_count(counting) == "1"
    click(counting, 65, 40)
    assert shown_count(counting) == "2"

    counting.show_start()
    assert "2 colônias" in counting.start.plates.item(0).text()
    QTest.mouseClick(counting.language_buttons[0], LEFT)
    assert "2 colonies" in counting.start.plates.item(0).text()
    assert counting.start.isVisible()


def test_the_buttons_of_qt_follow_the_language(window):
    def cancel():
        return QApplication.translate("QPlatformTheme", "Cancel")

    assert cancel() == "Cancel"
    QTest.mouseClick(window.language_buttons[1], LEFT)
    assert cancel() == "Cancelar"
    QTest.mouseClick(window.language_buttons[0], LEFT)
    assert cancel() == "Cancel"


def test_the_chosen_language_is_remembered(qapp, settings, monkeypatch):
    monkeypatch.setenv("PETRI_DATA_DIR", str(settings.data_dir))
    monkeypatch.setattr(app, "QApplication", lambda _: qapp)
    monkeypatch.setattr(app.signal, "signal", lambda *_: None)
    monkeypatch.setattr(app, "system_is_portuguese", lambda: True)
    shown = []

    def run():
        windows = [w for w in qapp.topLevelWidgets() if isinstance(w, MainWindow)]
        window = next(w for w in windows if w.isVisible())
        shown.append(window.start.open_button.text())
        QTest.mouseClick(window.language_buttons[0], LEFT)
        window.close()
        return 0

    monkeypatch.setattr(qapp, "exec", run)
    # The language of the system, until another one is chosen.
    for _ in range(2):
        assert app.main() == 0
    assert shown == ["Abrir fotografia…", "Open photograph…"]


# Starting


def test_starting_petri_twice_opens_one_window(qapp, settings, monkeypatch):
    messages, texts = [], []
    monkeypatch.setenv("PETRI_DATA_DIR", str(settings.data_dir))
    monkeypatch.setattr(app, "QApplication", lambda _: qapp)
    monkeypatch.setattr(app.signal, "signal", lambda *_: None)
    monkeypatch.setattr(app, "system_is_portuguese", lambda: True)
    monkeypatch.setattr(
        QMessageBox, "information", lambda *text: messages.append(text[-1])
    )

    def run():
        # The event loop of the first window, during which petri is started again.
        assert app.main() == 1
        opened = [w for w in qapp.topLevelWidgets() if isinstance(w, MainWindow)]
        texts.extend(w.start.open_button.text() for w in opened if w.isVisible())
        return 0

    monkeypatch.setattr(qapp, "exec", run)
    assert app.main() == 0
    assert messages == ["O petri já está aberto."]
    assert texts == ["Abrir fotografia…"]


# Text


def test_both_languages_have_the_same_values():
    def fields(text):
        return {name for _, name, _, _ in Formatter().parse(text) if name}

    for key, (english, portuguese) in TEXT.items():
        assert english and portuguese, key
        assert fields(english) == fields(portuguese), key
        tags = [re.findall(r"</?\w+>", text) for text in (english, portuguese)]
        assert sorted(tags[0]) == sorted(tags[1]), key
