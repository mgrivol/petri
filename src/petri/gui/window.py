"""The main window: a first screen with every photograph, and one for counting."""

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import partial
from pathlib import Path

from PySide6.QtCore import (
    QLibraryInfo,
    QSettings,
    QSize,
    QStandardPaths,
    Qt,
    QTimer,
    QTranslator,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QIcon,
    QImageReader,
    QKeySequence,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from petri.config import Settings
from petri.domain.geometry import Ellipse
from petri.errors import PetriError
from petri.gui import outline as edits
from petri.gui.canvas import Canvas
from petri.gui.photographs import Library, Photograph
from petri.gui.style import app_icon
from petri.gui.text import LANGUAGES, Texts

# What can go wrong with files and storage. Anything else is a bug.
PROBLEMS = (PetriError, sqlite3.Error, OSError)
THUMBNAIL = QSize(208, 156)
PANEL_WIDTH = 290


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
        self.fitting_outline = False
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
            self.text.show(lambda text: node.setText(f"{number}   {text}"), key)
            self.text.show(node.setToolTip, f"{key}_hint")
            return node

        self.outline_node = step(1, "step_outline", self._fit_outline)
        self.count_node = step(2, "step_count", self._start_counting)
        link = QFrame(objectName="link")
        link.setFixedSize(36, 2)
        self.language_buttons = []
        for portuguese, name in enumerate(LANGUAGES):
            choose = partial(self._choose_language, bool(portuguese))
            language = _button(name, choose, "language")
            language.setCheckable(True)
            language.setAutoExclusive(True)
            language.setChecked(portuguese == self.text.portuguese)
            self.language_buttons.append(language)

        for widget in (self.outline_node, link, self.count_node):
            row.addWidget(widget)
        row.addStretch(1)
        for widget in self.language_buttons:
            row.addWidget(widget)
        for widget in (self.outline_node, self.count_node, *self.language_buttons):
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
        self.start_button = _button("", self._start_counting)
        step.addWidget(self.start_button)
        self.automatic_button = _text_button(
            text, "count_automatically", self._count_automatically, "primary"
        )
        step.addWidget(self.automatic_button)
        column.addWidget(self.outline_step, 1)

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
        return panel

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
        self.fitting_outline = not photograph.counting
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
        fitting = self.fitting_outline
        shapes = photograph.revision.shapes().values() if photograph.automatic else ()
        self.canvas.show_work(photograph.outline, photograph.markers, fitting, shapes)
        # A plate that was not counted has no result, which is not the same as zero.
        self.count_box.setVisible(photograph.counting)
        self.count.setText(str(len(photograph.markers)))
        self.start_button.setText(
            self.text("keep_counting" if photograph.counting else "count")
        )
        # Keys such as Space must reach the photograph, not the last button pressed.
        self.canvas.setFocus()
        self.outline_step.setVisible(fitting)
        self.count_step.setVisible(not fitting)
        self.automatic_note.setVisible(photograph.automatic)
        self.mask_button.setVisible(photograph.automatic)
        self.undo.setEnabled(not fitting and photograph.can_undo)
        self.redo.setEnabled(not fitting and photograph.can_redo)
        self._show_steps()

    def _show_steps(self) -> None:
        """Mark the current step, and offer the ones that can be opened."""
        opened = self.photograph is not None
        self.outline_node.setEnabled(opened)
        self.outline_node.setChecked(opened and self.fitting_outline)
        # Counting starts from the panel, by hand or automatically.
        self.count_node.setEnabled(opened and self.photograph.counting)
        self.count_node.setChecked(opened and not self.fitting_outline)

    @contextmanager
    def _saving(self) -> Iterator[None]:
        """Run one change, then show what is saved, whether it worked or not."""
        try:
            yield
        except PROBLEMS as error:
            try:
                self.photograph.reload()
                self.fitting_outline |= not self.photograph.counting
            except PROBLEMS:
                pass  # The first problem is the one worth explaining.
            self._refresh()
            body = self.text("save_failed_body", problem=self.text.problem(error))
            self.warn(self.text("save_failed"), body)
        else:
            self._refresh()

    def _add_marker(self, x: float, y: float) -> None:
        with self._saving():
            marker_id = self.photograph.add(x, y)
            self.canvas.selected = marker_id
            if marker_id is None:
                self.canvas.notify(self.text("outside"))

    def _move_marker(self, marker, x: float, y: float) -> None:
        with self._saving():
            if not self.photograph.move(marker, x, y):
                self.canvas.notify(self.text("outside_returned"))

    def _remove_marker(self, marker) -> None:
        with self._saving():
            self.photograph.remove(marker)

    def _undo(self) -> None:
        with self._saving():
            self.photograph.undo()

    def _redo(self) -> None:
        with self._saving():
            self.photograph.redo()

    def _fit_outline(self) -> None:
        self.fitting_outline = True
        self._refresh()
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
        title = self.text.counted("discard_title", count)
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

    def _start_counting(self) -> None:
        with self._saving():
            self.photograph.start_counting()
            self.fitting_outline = False
        self._ignore_second_click()

    def _count_automatically(self) -> None:
        count = len(self.photograph.markers)
        if count and not self._may_discard(count, "discard_automatic_body"):
            return
        with self._saving(), _waiting():
            self.photograph.count_automatically()
            self.fitting_outline = False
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

    def confirm(self, title: str, body: str) -> bool:
        box = QMessageBox(QMessageBox.Icon.Warning, "petri", title, parent=self)
        box.setInformativeText(body)
        discard = box.addButton(
            self.text("discard"), QMessageBox.ButtonRole.DestructiveRole
        )
        keep = box.addButton(self.text("keep"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(keep)
        box.setEscapeButton(keep)
        box.exec()
        return box.clickedButton() is discard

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


class StartPage(QWidget):
    open_file = Signal()
    open_plate = Signal(str)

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

        self.recent = QWidget()
        recent = QVBoxLayout(self.recent)
        recent.setContentsMargins(0, 8, 0, 0)
        recent.addWidget(_label(text, "recent", "heading"))
        self.plates = QListWidget()
        self.plates.setViewMode(QListWidget.ViewMode.IconMode)
        self.plates.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.plates.setMovement(QListWidget.Movement.Static)
        self.plates.setIconSize(THUMBNAIL)
        self.plates.setGridSize(THUMBNAIL + QSize(24, 60))
        self.plates.setWordWrap(True)
        self.plates.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.plates.setAcceptDrops(False)  # Leave dropped files to the window.
        # Enter, or a single click because of the style sheet.
        self.plates.itemActivated.connect(
            lambda item: self.open_plate.emit(item.data(Qt.ItemDataRole.UserRole))
        )
        recent.addWidget(self.plates)
        column.addWidget(self.recent, 100)
        column.addStretch(1)

    def show_plates(self, library: Library) -> None:
        self.plates.clear()
        for plate, revision in library.recent():
            started = revision is not None and revision.row["source"] is not None
            status = (
                self.text.counted("colonies", len(revision.markers))
                if started
                else self.text("not_started")
            )
            if plate["id"] not in self._thumbnails:
                self._thumbnails[plate["id"]] = _thumbnail(library, plate)
            icon = self._thumbnails[plate["id"]]
            if not library.images.available(plate["file_ref"]):
                status = self.text("missing")
            item = QListWidgetItem(icon, f"{plate['label']}\n{status}")
            item.setToolTip(plate["label"])
            item.setData(Qt.ItemDataRole.UserRole, plate["id"])
            self.plates.addItem(item)
        # The introduction gives way to the photographs once there are any.
        some = self.plates.count() > 0
        self.recent.setVisible(some)
        self.logo.setVisible(not some)
        self.intro.setVisible(not some)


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
