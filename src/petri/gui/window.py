"""The main window: a first screen with every photograph, and one for counting."""

import math
import re
import sqlite3
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import replace
from functools import partial
from pathlib import Path

from PySide6.QtCore import (
    QLibraryInfo,
    QPoint,
    QSettings,
    QSize,
    QStandardPaths,
    Qt,
    QTimer,
    QTranslator,
    Signal,
    SignalInstance,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QIcon,
    QImageReader,
    QKeySequence,
    QPainter,
    QPen,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QStackedWidget,
    QStyle,
    QStyleOptionSlider,
    QStyledItemDelegate,
    QToolButton,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from petri.config import Settings
from petri.domain.corrections import Marker
from petri.domain.geometry import Ellipse
from petri.domain.tuning import Spot, Tuning
from petri.errors import PetriError
from petri.gui import outline as edits
from petri.gui.canvas import MARKER, SPOTS, Canvas
from petri.gui.photographs import (
    MASKS,
    Entry,
    Library,
    Output,
    Photograph,
    has_work,
)
from petri.gui.style import app_icon
from petri.gui.text import LANGUAGES, Texts

# What can go wrong with files and storage. Anything else is a bug.
PROBLEMS = (PetriError, sqlite3.Error, OSError)
THUMBNAIL = QSize(208, 156)
PANEL_WIDTH = 356

# A slider has whole numbers: how many make 1, the lowest and the highest.
SLIDERS = {
    "usable": (100, 80, 100),
    "smallest": (1000, round(1000 * Tuning.smallest), 50),
    "largest": (1000, 5, round(1000 * Tuning.largest)),
}
# The largest colony is at least this many times the smallest, as no two are the same.
SIZE_RANGE = 1.5
# The most common dish. Sizes in millimeters are only a guide.
DISH_MM = 90
# What a click on the photograph can place: a counted colony, or a spot that shows petri
# the color of something. The keys 1, 2 and 3 choose one, in this order.
COLONY = "marker"
TOOLS = {COLONY: MARKER, **SPOTS}


def open_memory(settings: Settings) -> QSettings:
    """Window position, language and last photograph. Counts are never kept here."""
    path = settings.data_dir / "desktop.ini"
    return QSettings(str(path), QSettings.Format.IniFormat)


class MainWindow(QMainWindow):
    def __init__(self, library: Library, settings: Settings, text: Texts) -> None:
        super().__init__()
        self.library = library
        self.text = text
        self.photograph: Photograph | None = None
        self._actions: list[QAction] = []
        self._memory = open_memory(settings)
        self._translator = QTranslator(self)  # the buttons in Qt's own dialogs
        self._translate_dialogs()

        self.canvas = Canvas()
        self.canvas.clicked.connect(self._add)
        self.canvas.marker_moved.connect(self._move)
        self.canvas.marker_removed.connect(self._remove)
        self.canvas.outline_changed.connect(self._change_outline)
        self.start = StartPage(text)
        self.start.open_file.connect(self.choose_file)
        self.start.open_plate.connect(self.open_plate)
        self.start.reset_plate.connect(self._reset_plate)
        self.start.remove_plate.connect(self._remove_plate)

        self._pages = QStackedWidget()
        self._pages.addWidget(self.start)
        self._pages.addWidget(self._build_work_page())
        content = QWidget()
        column = QVBoxLayout(content)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self._build_header())
        column.addWidget(self._pages, 1)
        self.setCentralWidget(content)
        self.setAcceptDrops(True)
        self.setMinimumSize(860, 620)
        self._second_click = QTimer(self, singleShot=True)
        self._second_click.timeout.connect(lambda: self._ignore_mouse(False))
        self._restore_size()
        self._last_plate = self._memory.value("photograph", "")
        self.show_start()

    # Building the window

    def _build_header(self) -> QWidget:
        """One bar: what applies to the whole photograph, and the language."""
        text, canvas = self.text, self.canvas
        bar = QFrame(objectName="header")
        whole = QHBoxLayout(bar)
        whole.setContentsMargins(10, 7, 10, 7)
        whole.setSpacing(6)
        # Hidden on the first screen, where only the language applies.
        self.tools = QWidget()
        row = QHBoxLayout(self.tools)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)

        def button(
            key: str, run: Callable[[], object], *shortcuts: str, sign: str = ""
        ) -> QAction:
            action = QAction(sign, self)
            if not sign:
                text.show(action.setText, key)
            text.show(action.setToolTip, f"{key}_hint")
            action.setShortcuts([QKeySequence(keys) for keys in shortcuts])
            action.triggered.connect(lambda: run())
            self._actions.append(action)
            tool = QToolButton()
            tool.setDefaultAction(action)
            # The keyboard stays with the photograph, so that Space pans.
            tool.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            row.addWidget(tool)
            return action

        button("photographs", self.show_start)
        # The name of the photograph. A click on it renames it.
        self.name = _button("", self._rename, "name")
        self.name.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        # As wide as the name, but a long one must not widen the window.
        self.name.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.name.setMinimumWidth(1)
        row.addWidget(self.name)
        row.addStretch(1)
        self.undo = button("undo", self._undo, "Ctrl+Z")
        self.redo = button("redo", self._redo, "Ctrl+Y", "Ctrl+Shift+Z")
        self.reset = button("reset", self._reset_opened)
        row.addSpacing(14)
        button("zoom_out", lambda: canvas.zoom(1 / 1.4), "Ctrl+-", sign="−")
        self.zoom_level = QLabel(
            objectName="zoom", alignment=Qt.AlignmentFlag.AlignCenter
        )
        self.zoom_level.setFixedWidth(52)
        row.addWidget(self.zoom_level)
        button("zoom_in", lambda: canvas.zoom(1.4), "Ctrl++", "Ctrl+=", sign="+")
        button("fit", canvas.fit, "Ctrl+0")
        canvas.zoom_changed.connect(self._show_zoom)
        whole.addWidget(self.tools, 1)
        # Takes the place of the tools while they are hidden.
        self._no_tools = QWidget()
        whole.addWidget(self._no_tools, 1)

        self.language_buttons = []
        for portuguese, name in enumerate(LANGUAGES):
            choose = partial(self._choose_language, bool(portuguese))
            language = _button(name, choose, "language")
            language.setCheckable(True)
            language.setAutoExclusive(True)
            language.setChecked(portuguese == self.text.portuguese)
            language.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.language_buttons.append(language)
            whole.addWidget(language)
        return bar

    def _build_work_page(self) -> QWidget:
        page = QWidget()
        row = QHBoxLayout(page)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addWidget(self.canvas, 1)
        row.addWidget(self._build_panel())
        return page

    def _build_panel(self) -> QWidget:
        """Everything about the photograph in one place: the count, what a click does,
        what the count depends on, and the files for the lab.
        """
        text = self.text
        panel = QFrame(objectName="panel")
        panel.setFixedWidth(PANEL_WIDTH)
        column = QVBoxLayout(panel)
        column.setContentsMargins(20, 14, 20, 14)
        column.setSpacing(8)

        self.count = QLabel(objectName="count")
        self.count_help = Help()
        column.addWidget(self._heading("count_title", self.count_help, self.count))
        self.count_note = QLabel(objectName="muted", wordWrap=True)
        self.automatic_button = _text_button(
            text, "count_automatically", self._count_automatically, "primary"
        )
        self.start_button = _text_button(text, "count", self._start_counting)
        self.settings = _scrolling(
            self.count_note,
            self.automatic_button,
            self.start_button,
            self._build_click_tools(),
            *self._build_dish(),
            *self._build_plate(),
        )
        column.addWidget(self.settings, 1)
        column.addWidget(self._build_opacity())

        self.export_button = _text_button(text, "export", self.export, "primary")
        column.addWidget(self.export_button)
        self.clear_button = _text_button(text, "clear", self._stop_counting, "small")
        text.show(self.clear_button.setToolTip, "clear_hint")
        column.addWidget(self.clear_button)
        for button in panel.findChildren(QPushButton):
            # The keyboard stays with the photograph, so that Space pans.
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        return panel

    def _build_opacity(self) -> QWidget:
        """Fades the marks, to see what is under them. Only the view: nothing is saved."""
        box = QFrame(objectName="view")  # a line above, apart from what is counted
        row = QHBoxLayout(box)
        row.setContentsMargins(0, 8, 0, 2)
        row.setSpacing(8)
        row.addWidget(_label(self.text, "opacity"))
        self.opacity = JumpSlider(0, 100)
        self.opacity.setTracking(True)  # follow the handle while it is dragged
        self.opacity.setPageStep(10)
        row.addWidget(self.opacity, 1)
        value = QLabel(alignment=Qt.AlignmentFlag.AlignRight)
        value.setFixedWidth(40)
        row.addWidget(value)

        def fade(percent: int) -> None:
            value.setText(f"{percent}%")
            self.canvas.set_opacity(percent / 100)

        self.opacity.valueChanged.connect(fade)
        self.opacity.setValue(100)
        self.text.show(box.setToolTip, "opacity_hint")
        return box

    def _heading(self, key: str, *extras: QWidget) -> QWidget:
        bar = QWidget()
        row = QHBoxLayout(bar)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(_label(self.text, key, "heading"))
        for extra in extras:
            row.addWidget(extra)
        row.addStretch(1)
        return bar

    def _build_click_tools(self) -> QWidget:
        """What a click on the photograph places."""
        text = self.text
        box = QWidget()
        column = QVBoxLayout(box)
        column.setContentsMargins(0, 4, 0, 4)
        column.setSpacing(6)
        self.tool_help = Help()
        title = QHBoxLayout()
        title.addWidget(_label(text, "click_marks", "subheading"))
        title.addWidget(self.tool_help)
        title.addStretch(1)
        column.addLayout(title)
        choices = QWidget()
        row = QHBoxLayout(choices)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self.tool_buttons: dict[str, QPushButton] = {}
        for number, (tool, color) in enumerate(TOOLS.items(), start=1):
            button = _button("", self._choose_tool, "tool")
            button.setCheckable(True)
            button.setAutoExclusive(True)
            button.setIcon(_dot(color))
            # Not the button's own shortcut, which presses it a moment later.
            QShortcut(QKeySequence(str(number)), button, button.click)
            text.show(button.setText, f"tool_{tool}")
            text.show(button.setToolTip, f"tool_{tool}_hint")
            self.tool_buttons[tool] = button
            row.addWidget(button, 1)
        self.tool_buttons[COLONY].setChecked(True)
        column.addWidget(choices)
        return box

    def _build_dish(self) -> list[QWidget]:
        text = self.text
        buttons = QWidget()
        row = QHBoxLayout(buttons)
        row.setContentsMargins(0, 0, 0, 0)
        self.refit_button = _text_button(
            text, "outline_refit", self._refit_outline, "small"
        )
        self.circle_button = _text_button(
            text, "outline_reset", self._reset_outline, "small"
        )
        row.addWidget(self.refit_button, 1)
        row.addWidget(self.circle_button, 1)
        return [self._heading("outline_title", _help(text, "outline_help")), buttons]

    def _build_plate(self) -> list[QWidget]:
        text = self.text
        self.sliders: dict[str, Slider] = {}
        self._slider_values: dict[str, QLabel] = {}

        def slider(name: str) -> QWidget:
            box = QWidget()
            column = QVBoxLayout(box)
            column.setContentsMargins(0, 0, 0, 0)
            column.setSpacing(2)
            row = QHBoxLayout()
            row.addWidget(_label(text, name), 1)
            self._slider_values[name] = QLabel()
            row.addWidget(self._slider_values[name])
            column.addLayout(row)
            self.sliders[name] = control = Slider(*SLIDERS[name][1:])
            control.sliderMoved.connect(partial(self._preview_tuning, name))
            control.sliderReleased.connect(self._end_preview)
            control.valueChanged.connect(partial(self._change_tuning, name))
            column.addWidget(control)
            return box

        self.sizes_box = QCheckBox()
        text.show(self.sizes_box.setText, "sizes_at_pointer")
        text.show(self.sizes_box.setToolTip, "sizes_at_pointer_hint")
        self.sizes_box.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sizes_box.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.sizes_box.toggled.connect(self._show_sizes_at_pointer)
        self.plate_reset_button = _text_button(
            text, "plate_reset", self._reset_tuning, "small"
        )
        return [
            self._heading("plate_title", _help(text, "plate_help")),
            slider("usable"),
            slider("smallest"),
            slider("largest"),
            self.sizes_box,
            self.plate_reset_button,
        ]

    # Language

    def _choose_language(self, portuguese: bool) -> None:
        self._memory.setValue("language", "pt" if portuguese else "en")
        self._memory.sync()
        self.text.change_language(portuguese)
        self._translate_dialogs()
        # Some texts depend on the photographs.
        if self.photograph:
            self._refresh()
        else:
            self.show_start()

    def _translate_dialogs(self) -> None:
        QApplication.removeTranslator(self._translator)
        folder = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
        if self.text.portuguese and self._translator.load("qtbase_pt_BR", folder):
            QApplication.installTranslator(self._translator)

    # Opening photographs

    def show_start(self) -> None:
        self.photograph = None
        self._memory.setValue("photograph", "")
        self.setWindowTitle("petri")
        self._show_tools(False)
        try:
            self.start.show_plates(self.library)
        except PROBLEMS as error:
            self.warn(self.text("open_failed"), self.text.problem(error))
        self._pages.setCurrentIndex(0)

    def _reset_plate(self, plate_id: str) -> None:
        with self._changing_list():
            self._confirm_reset(plate_id)

    def _reset_opened(self) -> None:
        """Reset the photograph on screen, and show it as if opened for the first time."""
        plate_id = self.photograph.plate["id"]
        try:
            reset = self._confirm_reset(plate_id)
        except PROBLEMS as error:
            self.warn(self.text("list_failed"), self.text.problem(error))
            return
        if reset and not self._open(lambda: self.library.open(plate_id)):
            self.show_start()  # What is on screen no longer exists.

    def _confirm_reset(self, plate_id: str) -> bool:
        """Asked first, as it is the one change to a photograph without an undo."""
        entry = self.library.repository.plate(plate_id)
        title = self.text("reset_title", name=entry[0]["label"])
        if has_work(entry) and not self.confirm(
            title, self.text("reset_body"), "erase"
        ):
            return False
        self.library.reset(plate_id)
        return True

    def _remove_plate(self, plate_id: str) -> None:
        with self._changing_list():
            plate, _ = self.library.repository.plate(plate_id)
            title = self.text("remove_title", name=plate["label"])
            # Always asked: the copy may be the only one left.
            if self.confirm(title, self.text("remove_body"), "remove"):
                self.library.remove(plate_id)

    @contextmanager
    def _changing_list(self) -> Iterator[None]:
        """Run one change to the photographs, then list them again."""
        try:
            yield
        except PROBLEMS as error:
            self.warn(self.text("list_failed"), self.text.problem(error))
        self.show_start()
        self._ignore_second_click()

    def reopen_last(self) -> None:
        """Continue with the photograph that was open when petri was closed."""
        if self._last_plate:
            self.open_plate(self._last_plate)

    def choose_file(self) -> None:
        patterns = "*.jpg *.jpeg *.png *.JPG *.JPEG *.PNG"
        path, _ = QFileDialog.getOpenFileName(
            self,
            self.text("open").rstrip("…"),
            self._folder(),
            f"{self.text('file_filter')} ({patterns})",
        )
        if path:
            self._remember_folder(path)
            self.open_file(Path(path))

    def open_file(self, path: Path) -> None:
        def add_and_open() -> Photograph:
            return self.library.open(self.library.add(path))

        if self._open(add_and_open) and self.photograph.revision:
            self.canvas.notify(self.text("reopened"))

    def open_plate(self, plate_id: str) -> None:
        self._open(lambda: self.library.open(plate_id))

    def _open(self, load: Callable[[], Photograph]) -> bool:
        """Show a photograph. If it cannot be read, stay where we are."""
        try:
            with _waiting():
                photograph = load()
                pixels = photograph.oriented().pixels
                dish_found = photograph.revision or photograph.find_dish(pixels)
                self.canvas.show_photograph(pixels)
        except PROBLEMS as error:
            self.warn(self.text("open_failed"), self.text.problem(error))
            return False
        self.photograph = photograph
        # What a click does must not depend on the photograph seen before.
        self.tool_buttons[COLONY].setChecked(True)
        self.opacity.setValue(100)
        self._memory.setValue("photograph", photograph.plate["id"])
        self._memory.sync()
        self._show_tools(True)
        self._pages.setCurrentIndex(1)
        self._refresh()
        if not dish_found:
            self.canvas.notify(self.text("dish_not_found"))
        self._ignore_second_click()
        return True

    def dragEnterEvent(self, event) -> None:
        if _dropped_file(event):
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        if path := _dropped_file(event):
            event.acceptProposedAction()
            self.open_file(path)

    # Working on a photograph

    def _refresh(self) -> None:
        """Show what is saved."""
        photograph = self.photograph
        label = photograph.plate["label"]
        self.name.setText(label.replace("&", "&&"))  # not a keyboard shortcut
        self.name.setToolTip(f"{label}\n{self.text('rename_hint')}")
        self.setWindowTitle(f"{label} - petri")
        counting, automatic = photograph.counting, photograph.automatic
        tuning = photograph.tuning
        tool = self._tool
        self.canvas.placing_spots = tool != COLONY
        self.canvas.show_work(
            photograph.outline,
            photograph.markers,
            photograph.revision.shapes().values() if automatic else (),
            tuning,
            always_handles=not counting,
        )
        # A plate that was not counted has no result, which is not the same as zero.
        self.count.setVisible(counting)
        self.count.setText(str(len(photograph.markers)))
        state = "automatic" if automatic else "manual" if counting else "not_counted"
        self.count_note.setText(self.text(f"{state}_note"))
        self.count_help.setVisible(state != "manual")  # nothing to explain
        if state != "manual":
            self.count_help.explain(self.text(f"{state}_help"))
        self.automatic_button.setVisible(not automatic or photograph.outdated)
        self.start_button.setVisible(not counting)
        self.tool_help.explain(self.text(f"tool_{tool}_help"))
        self._show_tuning(tuning)
        self.export_button.setEnabled(counting)
        self.clear_button.setEnabled(counting)
        self.undo.setEnabled(photograph.can_undo)
        self.redo.setEnabled(photograph.can_redo)
        self.reset.setEnabled(has_work((photograph.plate, photograph.revision)))
        # Keys such as Space must reach the photograph, not the last button pressed.
        self.canvas.setFocus()

    @contextmanager
    def _saving(self) -> Iterator[None]:
        """Run one change, then show what is saved, whether it worked or not."""
        try:
            yield
        except PROBLEMS as error:
            try:
                self.photograph.reload()
            except PROBLEMS:
                pass  # The first problem is the one worth explaining.
            self._refresh()
            body = self.text("save_failed_body", problem=self.text.problem(error))
            self.warn(self.text("save_failed"), body)
        else:
            self._refresh()

    @contextmanager
    def _counting_again(self) -> Iterator[None]:
        """A change that an automatic count follows, which can take a second."""
        with self._saving(), _waiting():
            if self.photograph.automatic:
                self._show_counting()
            yield

    def _show_counting(self) -> None:
        self.count.setText("…")
        self.count.repaint()

    @property
    def _tool(self) -> str:
        """What a click on the photograph places."""
        return next(t for t, button in self.tool_buttons.items() if button.isChecked())

    def _choose_tool(self) -> None:
        self.canvas.selected = None
        self._refresh()

    def _add(self, x: float, y: float) -> None:
        tool = self._tool
        with self._saving() if tool == COLONY else self._counting_again():
            photograph = self.photograph
            added = (
                photograph.add(x, y)
                if tool == COLONY
                else photograph.add_spot(tool, x, y)
            )
            self.canvas.selected = added
            if added is None:
                self.canvas.notify(self.text("outside"))

    def _move(self, marker: Marker, x: float, y: float) -> None:
        spot = isinstance(marker, Spot)
        with self._counting_again() if spot else self._saving():
            photograph = self.photograph
            if not (photograph.move_spot if spot else photograph.move)(marker, x, y):
                self.canvas.notify(self.text("outside_returned"))

    def _remove(self, marker: Marker) -> None:
        if isinstance(marker, Spot):
            with self._counting_again():
                self.photograph.remove_spot(marker)
        else:
            with self._saving():
                self.photograph.remove(marker)

    def _undo(self) -> None:
        with self._saving():
            self.photograph.undo()

    def _redo(self) -> None:
        with self._saving():
            self.photograph.redo()

    def _rename(self) -> None:
        name = self.ask_name(self.photograph.name_parts[0])
        if name is not None:
            with self._saving():
                self.photograph.rename(name)

    def _change_outline(self, outline: Ellipse) -> None:
        with self._counting_again():
            left_out = self.photograph.set_outline(outline)
            if left_out:
                self.canvas.notify(self.text.counted("left_out", left_out))

    def _refit_outline(self) -> None:
        """Find the dish again, as when the photograph was first opened."""
        try:
            with _waiting():
                outline = self.photograph.fitted_outline()
        except PROBLEMS as error:
            self.warn(self.text("open_failed"), self.text.problem(error))
            return
        if outline is None:
            # Unlike on opening, there is an outline worth keeping.
            self._refresh()
            self.canvas.notify(self.text("dish_not_found"))
            return
        self._change_outline(outline)

    def _reset_outline(self) -> None:
        photograph = self.photograph
        self._change_outline(edits.to_circle(photograph.outline, photograph.size))

    def _tuned(self, name: str, value: int) -> Tuning:
        """With one slider at another place. The smallest size pushes the largest one,
        and the other way round.
        """
        steps = SLIDERS[name][0]
        tuning = replace(self.photograph.tuning, **{name: value / steps})
        if name == "smallest":
            least = math.ceil(value * SIZE_RANGE) / steps
            return replace(tuning, largest=max(least, tuning.largest))
        if name == "largest":
            most = math.floor(value / SIZE_RANGE) / steps
            return replace(tuning, smallest=min(most, tuning.smallest))
        return tuning

    def _preview_tuning(self, name: str, value: int) -> None:
        """Follow a slider that is being dragged. It is saved when released."""
        tuning = self._tuned(name, value)
        self._show_tuning(tuning)
        self.canvas.preview(tuning, sizes=name != "usable")

    def _end_preview(self) -> None:
        """Before the new value is reported, or without one if it did not change."""
        self.canvas.preview(self.photograph.tuning, sizes=False)

    def _change_tuning(self, name: str, value: int) -> None:
        with self._counting_again():
            self.photograph.set_tuning(self._tuned(name, value))

    def _reset_tuning(self) -> None:
        """The sliders only. Spots take work to place."""
        with self._counting_again():
            self.photograph.set_tuning(Tuning(spots=self.photograph.tuning.spots))

    def _show_sizes_at_pointer(self, shown: bool) -> None:
        self.canvas.sizes_at_pointer = shown
        self.canvas.update()

    def _show_tuning(self, tuning: Tuning) -> None:
        for name, slider in self.sliders.items():
            share = getattr(tuning, name)
            if not slider.isSliderDown():
                slider.show_value(round(share * SLIDERS[name][0]))
            value = f"{share:.0%}" if name == "usable" else f"{share * DISH_MM:.1f} mm"
            if self.text.portuguese:
                value = value.replace(".", ",")
            self._slider_values[name].setText(value)
        self.plate_reset_button.setEnabled(tuning != Tuning(spots=tuning.spots))

    def _start_counting(self) -> None:
        with self._saving():
            self.photograph.start_counting()
        self._ignore_second_click()

    def _count_automatically(self) -> None:
        with self._saving(), _waiting():
            self._show_counting()
            self.photograph.count_automatically()
        self._ignore_second_click()

    def _stop_counting(self) -> None:
        with self._saving():
            self.photograph.stop_counting()
        self._ignore_second_click()

    def export(self) -> None:
        folder = Path(self._folder())
        if not folder.is_dir():  # such as a USB stick that was taken out
            folder = Path.home()
        automatic = self.photograph.automatic
        dialog = SaveDialog(self, self.text, folder, automatic, self._targets)
        # Keeping the earlier files returns to the choices.
        while dialog.exec():
            if self.export_to(dialog.folder, dialog.outputs):
                break
        dialog.deleteLater()
        self.canvas.setFocus()

    def _targets(self, folder: Path, outputs: Sequence[Output]) -> dict[Output, Path]:
        """Each file has the name of the photograph, followed by what it shows."""
        name = _file_name(self.photograph.plate["label"])
        image = self.text("export_name", name=name)
        mask = self.text("mask_name", name=name)
        stems = {
            output: (
                image if output == "image" else f"{mask} {self.text(f'mask_{output}')}"
            )
            for output in outputs
        }
        return {output: folder / f"{stem}.png" for output, stem in stems.items()}

    def export_to(self, folder: Path, outputs: Sequence[Output]) -> bool:
        """False if there were earlier files, which are to be kept."""
        targets = self._targets(folder, outputs)
        # Asked even though the popup warns: it is easy to click past a warning, and a
        # replaced file cannot be brought back.
        if existing := _existing(targets):
            body = self.text("replace_body", names=existing)
            if not self.confirm(self.text("replace_title"), body, "replace"):
                return False
        self._memory.setValue("folder", str(folder))
        try:
            with _waiting():
                self.photograph.export(targets)
        except PROBLEMS as error:
            self.warn(self.text("export_failed"), self.text.problem(error))
        else:
            names = ", ".join(path.name for path in targets.values())
            self.canvas.notify(self.text("exported", name=names))
        self.canvas.setFocus()
        return True

    # Dialogs

    def warn(self, title: str, body: str) -> None:
        box = QMessageBox(QMessageBox.Icon.Warning, "petri", title, parent=self)
        box.setInformativeText(body)
        box.exec()

    def ask_name(self, current: str) -> str | None:
        """Return the new name of the photograph, without its extension, or None if it
        was cancelled.
        """
        name, accepted = QInputDialog.getText(
            self, "petri", self.text("rename_body"), text=current
        )
        return name if accepted else None

    def confirm(self, title: str, body: str, accept: str) -> bool:
        box = QMessageBox(QMessageBox.Icon.Warning, "petri", title, parent=self)
        box.setInformativeText(body)
        accepted = box.addButton(
            self.text(accept), QMessageBox.ButtonRole.DestructiveRole
        )
        keep = box.addButton(self.text("keep"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(keep)
        box.setEscapeButton(keep)
        box.exec()
        return box.clickedButton() is accepted

    # Window

    def _ignore_second_click(self) -> None:
        """Many people double-click everything. The second click must not land on what
        the first one brought up, where it could add a marker or press a button.
        """
        self._ignore_mouse(True)
        self._second_click.start(QApplication.doubleClickInterval())

    def _ignore_mouse(self, ignore: bool) -> None:
        self._pages.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, ignore
        )

    def _show_zoom(self) -> None:
        percent = self.canvas.scale * self.canvas.devicePixelRatioF() * 100
        self.zoom_level.setText(f"{percent:.0f}%")

    def _show_tools(self, shown: bool) -> None:
        self.tools.setVisible(shown)
        self._no_tools.setHidden(shown)
        for action in self._actions:
            action.setEnabled(shown)  # with its keyboard shortcut

    def _folder(self) -> str:
        pictures = QStandardPaths.StandardLocation.PicturesLocation
        fallback = QStandardPaths.writableLocation(pictures)
        return self._memory.value("folder", "") or fallback

    def _remember_folder(self, path: str) -> None:
        self._memory.setValue("folder", str(Path(path).parent))

    def _restore_size(self) -> None:
        if geometry := self._memory.value("geometry"):
            self.restoreGeometry(geometry)
        else:
            available = self.screen().availableSize()
            self.resize(QSize(1280, 820).boundedTo(available * 0.9))

    def closeEvent(self, event) -> None:
        self._memory.setValue("geometry", self.saveGeometry())
        self._memory.sync()
        super().closeEvent(event)


class SaveDialog(QDialog):
    """Where to save, and what: the annotated image, and any masks with it."""

    def __init__(
        self,
        parent: QWidget,
        text: Texts,
        folder: Path,
        automatic: bool,
        targets: Callable[[Path, Sequence[Output]], dict[Output, Path]],
    ) -> None:
        super().__init__(parent)
        self._text = text
        self._targets = targets
        # Made anew each time, and no language button can be reached while it is open,
        # so the texts are set once.
        self.setWindowTitle(text("export").rstrip("…"))
        self.setMinimumWidth(420)
        column = QVBoxLayout(self)
        column.setSpacing(8)

        column.addWidget(QLabel(text("save_in"), objectName="subheading"))
        row = QHBoxLayout()
        self.location = QLineEdit(str(folder), readOnly=True)
        self.location.setToolTip(str(folder))
        row.addWidget(self.location, 1)
        self.browse_button = QToolButton()
        icon = self.style().standardIcon(QStyle.StandardPixmap.SP_DirOpenIcon)
        self.browse_button.setIcon(icon)
        self.browse_button.setToolTip(text("choose_folder"))
        self.browse_button.setAccessibleName(text("choose_folder"))
        self.browse_button.clicked.connect(self._browse)
        row.addWidget(self.browse_button)
        column.addLayout(row)
        column.addSpacing(6)

        self.boxes: dict[Output, QCheckBox] = {}
        for output in ("image", *MASKS):
            box = self.boxes[output] = QCheckBox(text(f"check_{output}"))
            box.setChecked(output == "image")
            box.setEnabled(output == "image" or automatic)
            box.toggled.connect(self._follow_choices)
        column.addWidget(self.boxes["image"])
        column.addSpacing(6)
        title = QHBoxLayout()
        title.addWidget(QLabel(text("masks"), objectName="subheading"))
        title.addWidget(_help(text, "mask_hint"))
        title.addStretch(1)
        column.addLayout(title)
        for mask in MASKS:
            column.addWidget(self.boxes[mask])
        column.addSpacing(6)
        self.warning = QLabel(objectName="warning", wordWrap=True)
        column.addWidget(self.warning)

        buttons = QDialogButtonBox()
        self.save_button = QPushButton(text("save"), objectName="primary")
        self.cancel_button = QPushButton(text("cancel"))
        buttons.addButton(self.save_button, QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(self.cancel_button, QDialogButtonBox.ButtonRole.RejectRole)
        self.save_button.setDefault(True)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        column.addWidget(buttons)
        self._follow_choices()

    @property
    def folder(self) -> Path:
        return Path(self.location.text())

    @property
    def outputs(self) -> list[Output]:
        return [output for output, box in self.boxes.items() if box.isChecked()]

    def _browse(self) -> None:
        title = self._text("choose_folder")
        if chosen := QFileDialog.getExistingDirectory(self, title, str(self.folder)):
            self.location.setText(str(Path(chosen)))
            self.location.setToolTip(str(Path(chosen)))
            self._follow_choices()

    def _follow_choices(self) -> None:
        """Allow saving if anything is chosen, and warn of files it would replace."""
        self.save_button.setEnabled(bool(self.outputs))
        existing = _existing(self._targets(self.folder, self.outputs))
        self.warning.setText(self._text("will_replace", names=existing))
        self.warning.setVisible(bool(existing))
        self.adjustSize()  # The warning needs room of its own.


class Slider(QSlider):
    """Reports a new value when released, and `sliderMoved` on the way there."""

    def __init__(self, lowest: int, highest: int) -> None:
        super().__init__(Qt.Orientation.Horizontal)
        self.setRange(lowest, highest)
        self.setPageStep(1)  # a click beside the handle, for small adjustments
        self.setTracking(False)
        # The keyboard stays with the photograph.
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def show_value(self, value: int) -> None:
        self.blockSignals(True)
        self.setValue(value)
        self.blockSignals(False)

    def wheelEvent(self, event) -> None:
        event.ignore()  # Scroll the panel instead of changing a value by accident.


class JumpSlider(Slider):
    """A click moves the handle to the pointer, from where it can be dragged."""

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            option = QStyleOptionSlider()
            self.initStyleOption(option)

            def part(control: QStyle.SubControl):
                slider = QStyle.ComplexControl.CC_Slider
                return self.style().subControlRect(slider, option, control, self)

            groove = part(QStyle.SubControl.SC_SliderGroove)
            handle = part(QStyle.SubControl.SC_SliderHandle).width()
            self.setValue(
                QStyle.sliderValueFromPosition(
                    self.minimum(),
                    self.maximum(),
                    round(event.position().x()) - groove.x() - handle // 2,
                    groove.width() - handle,
                )
            )
        super().mousePressEvent(event)  # now on the handle, so it starts a drag


class Help(QLabel):
    """A question mark that explains what is beside it, while the mouse is over it."""

    def __init__(self) -> None:
        super().__init__("?", objectName="help")
        self.setFixedSize(18, 18)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setCursor(Qt.CursorShape.WhatsThisCursor)

    def explain(self, text: str) -> None:
        # Qt only wraps the lines of a tooltip that is rich text.
        self.setToolTip(f"<qt>{text}</qt>")

    def _show(self) -> None:
        QToolTip.showText(
            self.mapToGlobal(self.rect().bottomLeft()), self.toolTip(), self
        )

    def enterEvent(self, event) -> None:
        self._show()  # at once, as there is no other reason to come here
        super().enterEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._show()  # Qt hides it on a click, which many people try first.


class StartPage(QWidget):
    open_file = Signal()
    open_plate = Signal(str)
    reset_plate = Signal(str)
    remove_plate = Signal(str)

    def __init__(self, text: Texts) -> None:
        super().__init__()
        self.text = text
        self._thumbnails: dict[str, QIcon] = {}

        column = QVBoxLayout(self)
        column.setContentsMargins(40, 28, 40, 20)
        column.setSpacing(10)
        column.addStretch(1)
        center = Qt.AlignmentFlag.AlignHCenter
        self.logo = QLabel()
        self.logo.setPixmap(app_icon().pixmap(QSize(72, 72), self.devicePixelRatioF()))
        column.addWidget(self.logo, 0, center)
        column.addWidget(QLabel("petri", objectName="title"), 0, center)
        self.intro = _label(text, "intro", "intro")
        column.addWidget(self.intro, 0, center)
        column.addSpacing(8)
        self.open_button = _text_button(text, "open", self.open_file.emit, "primary")
        opening = QHBoxLayout()
        opening.setSpacing(8)
        opening.addStretch(1)
        opening.addSpacing(26)  # as wide as the help, to keep the button centered
        opening.addWidget(self.open_button)
        opening.addWidget(_help(text, "open_help"))
        opening.addStretch(1)
        column.addLayout(opening)

        # Side by side, so that both are in view however many photographs there are.
        self.plates = PlateList(
            text,
            "more_hint",
            {
                "reset_plate": self.reset_plate,
                "remove_plate": self.remove_plate,
            },
        )
        self.waiting = PlateList(
            text, "more_waiting_hint", {"remove_plate": self.remove_plate}
        )
        sections = QHBoxLayout()
        sections.setContentsMargins(0, 8, 0, 0)
        sections.setSpacing(24)
        for name, plates, share in (
            ("recent", self.plates, 3),
            ("waiting", self.waiting, 1),
        ):
            plates.open_plate.connect(self.open_plate)
            section = QVBoxLayout()
            section.setSpacing(6)
            section.addWidget(_label(text, name, "heading"))
            empty = _label(text, f"{name}_empty", "muted", wrap=True)
            empty.setAlignment(Qt.AlignmentFlag.AlignTop)
            plates.filled.connect(empty.setHidden)
            section.addWidget(empty, 1)
            section.addWidget(plates, 1)
            sections.addLayout(section, share)
        column.addLayout(sections, 100)

    def show_plates(self, library: Library) -> None:
        started, waiting = library.sections()
        self.plates.fill([self._item(library, entry) for entry in started])
        self.waiting.fill([self._item(library, entry) for entry in waiting])
        # The introduction gives way to the photographs once there are any.
        some = bool(started or waiting)
        self.logo.setVisible(not some)
        self.intro.setVisible(not some)

    def _item(self, library: Library, entry: Entry) -> QListWidgetItem:
        plate, revision = entry
        counted = revision is not None and revision.row["source"] is not None
        status = (
            self.text.counted("colonies", len(revision.markers))
            if counted
            else self.text("not_counted")
        )
        if plate["id"] not in self._thumbnails:
            self._thumbnails[plate["id"]] = _thumbnail(library, plate)
        icon = self._thumbnails[plate["id"]]
        if not library.images.available(plate["file_ref"]):
            status = self.text("missing")
        item = QListWidgetItem(icon, f"{plate['label']}\n{status}")
        item.setToolTip(plate["label"])
        item.setData(Qt.ItemDataRole.UserRole, plate["id"])
        return item


class PlateList(QListWidget):
    """Photographs to open, each with a menu of what else can be done with it."""

    open_plate = Signal(str)
    filled = Signal(bool)  # whether there is any photograph

    def __init__(self, text: Texts, hint: str, choices: dict[str, SignalInstance]):
        super().__init__()
        self.text = text
        self._hint = hint
        self._choices = choices
        self.setViewMode(QListWidget.ViewMode.IconMode)
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.setMovement(QListWidget.Movement.Static)
        self.setIconSize(THUMBNAIL)
        self.setGridSize(THUMBNAIL + QSize(24, 60))
        self.setMinimumWidth(self.gridSize().width() + 18)  # and the scroll bar
        self.setWordWrap(True)
        self.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.setItemDelegate(CornerButton(self))
        self.setAcceptDrops(False)  # Leave dropped files to the window.
        # Enter, or a single click because of the style sheet.
        self.itemActivated.connect(lambda item: self.open_plate.emit(_plate_id(item)))
        # A right click, or the menu key.
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_menu_at)

    def fill(self, items: list[QListWidgetItem]) -> None:
        # Stay in place when the list changes while it is on screen.
        scrolled = self.verticalScrollBar().value() if self.isVisible() else 0
        self.clear()
        for item in items:
            self.addItem(item)
            more = QToolButton(objectName="more", text="•••")
            more.setFixedSize(34, 26)
            more.setToolTip(self.text(self._hint))
            more.setAccessibleName(self.text(self._hint))
            more.setCursor(Qt.CursorShape.PointingHandCursor)
            more.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            more.clicked.connect(partial(self._show_menu_below, item, more))
            self.setItemWidget(item, more)
        self.setVisible(bool(items))
        self.filled.emit(bool(items))
        self.doItemsLayout()
        self.verticalScrollBar().setValue(scrolled)

    def _show_menu_at(self, point: QPoint) -> None:
        if item := self.itemAt(point):
            self._show_menu(item, self.viewport().mapToGlobal(point))

    def _show_menu_below(self, item: QListWidgetItem, more: QToolButton) -> None:
        self._show_menu(item, more.mapToGlobal(more.rect().bottomLeft()))

    def _show_menu(self, item: QListWidgetItem, place: QPoint) -> None:
        self.setCurrentItem(item)
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        for key, chosen in self._choices.items():
            action = menu.addAction(self.text(key))
            action.triggered.connect(partial(chosen.emit, _plate_id(item)))
        menu.popup(place)

    # Qt opens a photograph with any button. On Windows the menu comes only after the
    # right button is released, when the photograph would already be open.

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.RightButton:
            super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.RightButton:
            super().mouseReleaseEvent(event)


class CornerButton(QStyledItemDelegate):
    """Puts the button of a photograph in its top right corner."""

    def updateEditorGeometry(self, button, option, index) -> None:
        corner = option.rect.topRight() - QPoint(button.width() + 13, -10)
        button.move(corner)


def _plate_id(item: QListWidgetItem) -> str:
    return item.data(Qt.ItemDataRole.UserRole)


def _thumbnail(library: Library, plate: sqlite3.Row) -> QIcon:
    size = THUMBNAIL * 2  # sharp on high-density screens
    try:
        reader = QImageReader(str(library.preview(plate)))
    except PROBLEMS:
        blank = QPixmap(size)
        blank.fill(QColor("#d5d9de"))
        return QIcon(blank)
    reader.setScaledSize(reader.size().scaled(size, Qt.AspectRatioMode.KeepAspectRatio))
    return QIcon(QPixmap.fromImageReader(reader))


def _existing(targets: dict[Output, Path]) -> str:
    """The names of the files that are there already, one on each line."""
    return "\n".join(path.name for path in targets.values() if path.exists())


def _file_name(label: str) -> str:
    """A photograph's name as part of a file name, which Windows must accept."""
    name = re.sub(r"\.(jpe?g|png)$", "", label, flags=re.IGNORECASE)
    return re.sub(r'[<>:"/\\|?*]', "-", name)


def _dot(color: QColor) -> QIcon:
    pixmap = QPixmap(32, 32)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#495057"), 2))
    painter.setBrush(color)
    painter.drawEllipse(5, 5, 22, 22)
    painter.end()
    return QIcon(pixmap)


def _button(label: str, run: Callable[[], object], name: str = "") -> QPushButton:
    button = QPushButton(label, objectName=name)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.clicked.connect(lambda: run())
    return button


def _text_button(
    text: Texts, key: str, run: Callable[[], object], name: str = ""
) -> QPushButton:
    button = _button("", run, name)
    text.show(button.setText, key)
    return button


def _label(text: Texts, key: str, name: str = "", wrap: bool = False) -> QLabel:
    label = QLabel(objectName=name, wordWrap=wrap)
    text.show(label.setText, key)
    return label


def _help(text: Texts, key: str) -> Help:
    mark = Help()
    text.show(mark.explain, key)
    return mark


def _scrolling(*widgets: QWidget) -> QScrollArea:
    """One below the other, as a small window has no room for all of them."""
    content = QWidget(objectName="scrolling")
    column = QVBoxLayout(content)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(7)
    for widget in widgets:
        column.addWidget(widget)
    column.addStretch()
    area = QScrollArea(objectName="scrolling", widgetResizable=True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    # The keyboard stays with the photograph.
    area.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    area.setWidget(content)
    return area


def _dropped_file(event) -> Path | None:
    files = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
    return Path(files[0]) if files else None


@contextmanager
def _waiting() -> Iterator[None]:
    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        yield
    finally:
        QApplication.restoreOverrideCursor()
