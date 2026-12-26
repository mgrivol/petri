"""The main window: a first screen with every photograph, and one for counting."""

import math
import sqlite3
from collections.abc import Callable, Iterator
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
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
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
    QStyledItemDelegate,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from petri.config import Settings
from petri.domain.geometry import Ellipse
from petri.domain.tuning import SpotKind, Tuning
from petri.errors import PetriError
from petri.gui import outline as edits
from petri.gui.canvas import SPOTS, Canvas
from petri.gui.photographs import (
    COUNT,
    OUTLINE,
    PLATE,
    Entry,
    Library,
    Photograph,
    has_work,
)
from petri.gui.style import app_icon, check_icon
from petri.gui.text import LANGUAGES, Texts

# What can go wrong with files and storage. Anything else is a bug.
PROBLEMS = (PetriError, sqlite3.Error, OSError)
THUMBNAIL = QSize(208, 156)
PANEL_WIDTH = 290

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
        self.step = OUTLINE
        self._memory = open_memory(settings)
        self._translator = QTranslator(self)  # the buttons in Qt's own dialogs
        self._translate_dialogs()

        self.canvas = Canvas()
        self.canvas.clicked.connect(self._add_marker)
        self.canvas.marker_moved.connect(self._move_marker)
        self.canvas.marker_removed.connect(self._remove_marker)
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
        self.setMinimumSize(780, 520)
        self._second_click = QTimer(self, singleShot=True)
        self._second_click.timeout.connect(lambda: self._ignore_mouse(False))
        self._restore_size()
        self._last_plate = self._memory.value("photograph", "")
        self.show_start()

    # Building the window

    def _build_header(self) -> QWidget:
        """Always visible: the steps the researcher takes part in, and the language."""
        bar = QFrame(objectName="header")
        row = QHBoxLayout(bar)
        row.setContentsMargins(10, 7, 10, 7)
        row.setSpacing(0)

        def step(number: int, key: str, run: Callable[[], object]) -> QPushButton:
            node = _button("", run, "step")
            node.setCheckable(True)
            node.setIconSize(QSize(18, 18))
            self.text.show(lambda text: node.setText(f" {number}   {text}"), key)
            return node

        self.outline_node = step(1, "step_outline", self._fit_outline)
        self.plate_node = step(2, "step_plate", self._describe_plate)
        self.count_node = step(3, "step_count", self._start_counting)
        self.nodes = {
            OUTLINE: self.outline_node,
            PLATE: self.plate_node,
            COUNT: self.count_node,
        }
        self.language_buttons = []
        for portuguese, name in enumerate(LANGUAGES):
            choose = partial(self._choose_language, bool(portuguese))
            language = _button(name, choose, "language")
            language.setCheckable(True)
            language.setAutoExclusive(True)
            language.setChecked(portuguese == self.text.portuguese)
            self.language_buttons.append(language)

        for number, node in enumerate(self.nodes.values()):
            if number:
                link = QFrame(objectName="link")
                link.setFixedSize(20, 2)
                row.addWidget(link)
            row.addWidget(node)
        row.addStretch(1)
        for widget in self.language_buttons:
            row.addWidget(widget)
        for widget in (*self.nodes.values(), *self.language_buttons):
            # The keyboard stays with the photograph, so that Space pans.
            widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        return bar

    def _build_work_page(self) -> QWidget:
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self._build_toolbar())
        row = QHBoxLayout()
        row.setSpacing(0)
        row.addWidget(self.canvas, 1)
        row.addWidget(self._build_panel())
        column.addLayout(row, 1)
        return page

    def _build_toolbar(self) -> QWidget:
        text = self.text
        bar = QFrame(objectName="toolbar")
        row = QHBoxLayout(bar)
        row.setContentsMargins(10, 7, 10, 7)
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
        self.name = QLabel(objectName="name")
        self.name.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        row.addWidget(self.name, 1)
        self.undo = button("undo", self._undo, "Ctrl+Z")
        self.redo = button("redo", self._redo, "Ctrl+Y", "Ctrl+Shift+Z")
        row.addSpacing(14)
        canvas = self.canvas
        button("zoom_out", lambda: canvas.zoom(1 / 1.4), "Ctrl+-", sign="−")
        self.zoom_level = QLabel(
            objectName="zoom", alignment=Qt.AlignmentFlag.AlignCenter
        )
        self.zoom_level.setFixedWidth(52)
        row.addWidget(self.zoom_level)
        button("zoom_in", lambda: canvas.zoom(1.4), "Ctrl++", "Ctrl+=", sign="+")
        button("fit", canvas.fit, "Ctrl+0")
        canvas.zoom_changed.connect(self._show_zoom)
        return bar

    def _build_panel(self) -> QWidget:
        text = self.text
        panel = QFrame(objectName="panel")
        panel.setFixedWidth(PANEL_WIDTH)
        column = QVBoxLayout(panel)
        column.setContentsMargins(20, 14, 20, 14)

        self.count_box = QWidget()
        box = QVBoxLayout(self.count_box)
        box.setContentsMargins(0, 0, 0, 6)
        box.setSpacing(0)
        box.addWidget(_label(text, "current_count", "heading"))
        self.count = QLabel(objectName="count")
        box.addWidget(self.count)
        box.addWidget(_label(text, "autosave", "muted", wrap=True))
        column.addWidget(self.count_box)

        self.outline_step = QWidget()
        step = QVBoxLayout(self.outline_step)
        step.setContentsMargins(0, 0, 0, 0)
        step.addWidget(_label(text, "outline_title", "heading"))
        step.addWidget(_scrolling(_label(text, "outline_help", wrap=True)))
        self.refit_button = _text_button(text, "outline_refit", self._refit_outline)
        step.addWidget(self.refit_button)
        step.addWidget(_text_button(text, "outline_reset", self._reset_outline))
        column.addWidget(self.outline_step, 1)

        self.plate_step = self._build_plate_step()
        column.addWidget(self.plate_step, 1)

        self.start_step = QWidget()  # below both steps that come before counting
        step = QVBoxLayout(self.start_step)
        step.setContentsMargins(0, 0, 0, 0)
        self.start_button = _button("", self._start_counting)
        step.addWidget(self.start_button)
        self.automatic_button = _text_button(
            text, "count_automatically", self._count_automatically, "primary"
        )
        step.addWidget(self.automatic_button)
        column.addWidget(self.start_step)

        self.count_step = QWidget()
        step = QVBoxLayout(self.count_step)
        step.setContentsMargins(0, 0, 0, 0)
        self.automatic_note = _label(text, "automatic_note", wrap=True)
        step.addWidget(
            _scrolling(self.automatic_note, _label(text, "count_help", wrap=True))
        )
        self.mask_button = _text_button(text, "export_mask", self.export_mask)
        text.show(self.mask_button.setToolTip, "mask_hint")
        step.addWidget(self.mask_button)
        self.export_button = _text_button(text, "export", self.export, "primary")
        step.addWidget(self.export_button)
        column.addWidget(self.count_step, 1)

        # In the same place for every step.
        self.checked_box = QCheckBox()
        text.show(self.checked_box.setText, "checked")
        text.show(self.checked_box.setToolTip, "checked_hint")
        self.checked_box.setCursor(Qt.CursorShape.PointingHandCursor)
        self.checked_box.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.checked_box.clicked.connect(self._check_step)
        column.addWidget(self.checked_box)
        return panel

    def _build_plate_step(self) -> QWidget:
        text = self.text
        self.sliders: dict[str, Slider] = {}
        self._slider_values: dict[str, QLabel] = {}

        def slider(name: str) -> QWidget:
            box = QWidget()
            column = QVBoxLayout(box)
            column.setContentsMargins(0, 0, 0, 0)
            column.setSpacing(2)
            row = QHBoxLayout()
            title = "subheading" if name == "usable" else ""
            row.addWidget(_label(text, name, title), 1)
            self._slider_values[name] = QLabel()
            row.addWidget(self._slider_values[name])
            column.addLayout(row)
            self.sliders[name] = control = Slider(*SLIDERS[name][1:])
            control.sliderMoved.connect(partial(self._preview_tuning, name))
            control.valueChanged.connect(partial(self._change_tuning, name))
            column.addWidget(control)
            return box

        self.spot_buttons: dict[SpotKind, QPushButton] = {}
        kinds = QWidget()
        row = QHBoxLayout(kinds)
        row.setContentsMargins(0, 0, 0, 0)
        for kind, color in SPOTS.items():
            button = _text_button(text, f"spot_{kind}", self._refresh, "spot")
            button.setCheckable(True)
            button.setAutoExclusive(True)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.setIcon(_dot(color))
            self.spot_buttons[kind] = button
            row.addWidget(button, 1)
        self.spot_buttons["agar"].setChecked(True)
        self.spot_help = QLabel(objectName="muted", wordWrap=True)

        self.plate_reset_button = _text_button(text, "plate_reset", self._reset_tuning)
        self.plate_reset_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        page = QWidget()
        step = QVBoxLayout(page)
        step.setContentsMargins(0, 0, 0, 0)
        step.addWidget(_label(text, "plate_title", "heading"))
        step.addWidget(
            _scrolling(
                _label(text, "plate_help", "muted", wrap=True),
                slider("usable"),
                _label(text, "usable_help", "muted", wrap=True),
                _label(text, "colors", "subheading"),
                kinds,
                self.spot_help,
                _label(text, "sizes", "subheading"),
                slider("smallest"),
                slider("largest"),
                _label(text, "sizes_help", "muted", wrap=True),
                self.plate_reset_button,
            )
        )
        return page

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
        self._set_actions_enabled(False)
        self._show_steps()
        try:
            self.start.show_plates(self.library)
        except PROBLEMS as error:
            self.warn(self.text("open_failed"), self.text.problem(error))
        self._pages.setCurrentIndex(0)

    def _reset_plate(self, plate_id: str) -> None:
        with self._changing_list():
            entry = self.library.repository.plate(plate_id)
            title = self.text("reset_title", name=entry[0]["label"])
            if not has_work(entry) or self.confirm(title, self.text("reset_body")):
                self.library.reset(plate_id)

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
        self.step = COUNT if photograph.counting else OUTLINE
        self._memory.setValue("photograph", photograph.plate["id"])
        self._memory.sync()
        label = photograph.plate["label"]
        self.name.setText(label)
        self.name.setToolTip(label)
        self.setWindowTitle(f"{label} - petri")
        self._set_actions_enabled(True)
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
        tuning = photograph.tuning
        describing = self.step == PLATE
        shapes = photograph.revision.shapes().values() if photograph.automatic else ()
        self.canvas.show_work(
            photograph.outline,
            tuning.spots if describing else photograph.markers,
            self.step == OUTLINE,
            shapes,
            tuning if describing else None,
        )
        # A plate that was not counted has no result, which is not the same as zero.
        self.count_box.setVisible(photograph.counting)
        self.count.setText(str(len(photograph.markers)))
        self.start_button.setText(
            self.text("keep_counting" if photograph.counting else "count")
        )
        # Keys such as Space must reach the photograph, not the last button pressed.
        self.canvas.setFocus()
        counting = self.step == COUNT
        self.outline_step.setVisible(self.step == OUTLINE)
        self.plate_step.setVisible(describing)
        self.start_step.setVisible(not counting)
        self.count_step.setVisible(counting)
        self.spot_help.setText(self.text(f"spot_{self._spot_kind}_help"))
        self._show_tuning(tuning)
        self.automatic_note.setVisible(photograph.automatic)
        self.mask_button.setVisible(photograph.automatic)
        self.undo.setEnabled(counting and photograph.can_undo)
        self.redo.setEnabled(counting and photograph.can_redo)
        self.checked_box.setChecked(photograph.is_checked(self.step))
        self._show_steps()

    def _show_steps(self) -> None:
        """Mark the current step and those already checked, and offer the ones that can
        be opened.
        """
        opened = self.photograph is not None
        for step, node in self.nodes.items():
            # Counting starts from the panel, by hand or automatically.
            node.setEnabled(opened and (step != COUNT or self.photograph.counting))
            node.setChecked(opened and step == self.step)
            checked = opened and self.photograph.is_checked(step)
            node.setIcon(check_icon(checked))
            hint = self.text(f"step_{step}_hint")
            if opened:
                state = self.text("step_checked" if checked else "step_not_checked")
                hint = f"{state}\n{hint}"
            node.setToolTip(hint)

    @contextmanager
    def _saving(self) -> Iterator[None]:
        """Run one change, then show what is saved, whether it worked or not."""
        try:
            yield
        except PROBLEMS as error:
            try:
                self.photograph.reload()
                if self.step == COUNT and not self.photograph.counting:
                    self.step = OUTLINE
            except PROBLEMS:
                pass  # The first problem is the one worth explaining.
            self._refresh()
            body = self.text("save_failed_body", problem=self.text.problem(error))
            self.warn(self.text("save_failed"), body)
        else:
            self._refresh()

    def _add_marker(self, x: float, y: float) -> None:
        with self._saving():
            if self.step == PLATE:
                marker_id = self.photograph.add_spot(self._spot_kind, x, y)
            else:
                marker_id = self.photograph.add(x, y)
            self.canvas.selected = marker_id
            if marker_id is None:
                self.canvas.notify(self.text("outside"))

    def _move_marker(self, marker, x: float, y: float) -> None:
        with self._saving():
            photograph = self.photograph
            move = photograph.move_spot if self.step == PLATE else photograph.move
            if not move(marker, x, y):
                self.canvas.notify(self.text("outside_returned"))

    def _remove_marker(self, marker) -> None:
        with self._saving():
            if self.step == PLATE:
                self.photograph.remove_spot(marker)
            else:
                self.photograph.remove(marker)

    def _undo(self) -> None:
        with self._saving():
            self.photograph.undo()

    def _redo(self) -> None:
        with self._saving():
            self.photograph.redo()

    def _fit_outline(self) -> None:
        self._go_to(OUTLINE)

    def _describe_plate(self) -> None:
        self._go_to(PLATE)

    def _go_to(self, step: str) -> None:
        self.step = step
        self._refresh()
        self._ignore_second_click()

    def _check_step(self, checked: bool) -> None:
        with self._saving():
            self.photograph.set_checked(self.step, checked)
        self._ignore_second_click()

    def _change_outline(self, outline: Ellipse) -> None:
        """Save the outline, unless that would discard markers worth keeping."""
        count = len(self.photograph.markers)
        if count and outline != self.photograph.outline:
            if not self._may_discard(count, "discard_body"):
                self._refresh()
                return
        with self._saving():
            self.photograph.set_outline(outline)

    def _may_discard(self, count: int, reason: str) -> bool:
        title = (
            self.text.counted("discard_title", count)
            if count
            else self.text("discard_title_none")
        )
        return self.confirm(title, self.text(reason))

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

    @property
    def _spot_kind(self) -> SpotKind:
        """What a click on the photograph shows, while describing the plate."""
        return next(k for k, button in self.spot_buttons.items() if button.isChecked())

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
        self.canvas.preview(tuning)

    def _change_tuning(self, name: str, value: int) -> None:
        with self._saving():
            self.photograph.set_tuning(self._tuned(name, value))

    def _reset_tuning(self) -> None:
        """The sliders only. Spots take work to place, and there is no undo here."""
        with self._saving():
            self.photograph.set_tuning(Tuning(spots=self.photograph.tuning.spots))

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
            self.step = COUNT
        self._ignore_second_click()

    def _count_automatically(self) -> None:
        # Trying other settings on a count that nobody corrected loses nothing.
        if self.photograph.corrected:
            count = len(self.photograph.markers)
            if not self._may_discard(count, "discard_automatic_body"):
                return
        with self._saving(), _waiting():
            self.photograph.count_automatically()
            self.step = COUNT
        self._ignore_second_click()

    def export(self) -> None:
        if target := self._ask_where("export", "export_name"):
            self.export_to(target)

    def export_mask(self) -> None:
        if target := self._ask_where("export_mask", "mask_name"):
            self.export_to(target, mask=True)

    def _ask_where(self, title: str, suggestion: str) -> Path | None:
        name = Path(self.photograph.plate["filename"]).stem
        dialog = QFileDialog(self, self.text(title).rstrip("…"), self._folder())
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialog.setNameFilter("PNG (*.png)")
        dialog.setDefaultSuffix("png")
        dialog.selectFile(self.text(suggestion, name=name) + ".png")
        if not dialog.exec():
            return None
        target = dialog.selectedFiles()[0]
        self._remember_folder(target)
        return Path(target)

    def export_to(self, target: Path, mask: bool = False) -> None:
        photograph = self.photograph
        try:
            with _waiting():
                (photograph.export_mask if mask else photograph.export)(target)
        except PROBLEMS as error:
            self.warn(self.text("export_failed"), self.text.problem(error))
        else:
            self.canvas.notify(self.text("exported", name=target.name))
        self.canvas.setFocus()

    # Dialogs

    def warn(self, title: str, body: str) -> None:
        box = QMessageBox(QMessageBox.Icon.Warning, "petri", title, parent=self)
        box.setInformativeText(body)
        box.exec()

    def confirm(self, title: str, body: str, accept: str = "discard") -> bool:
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

    def _set_actions_enabled(self, enabled: bool) -> None:
        for action in self._actions:
            action.setEnabled(enabled)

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
        column.addWidget(self.open_button, 0, center)
        column.addWidget(_label(text, "drop", "muted"), 0, center)

        # Side by side, so that both are in view however many photographs there are.
        self.plates = PlateList(
            text,
            "more_hint",
            {
                "reset_plate": self.reset_plate,
                # Without its work, a photograph is one that was not started.
                "remove_started": self.reset_plate,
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


def _scrolling(*widgets: QWidget) -> QScrollArea:
    """One below the other, for text that a small window has no room for."""
    content = QWidget(objectName="scrolling")
    column = QVBoxLayout(content)
    column.setContentsMargins(0, 0, 0, 0)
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
