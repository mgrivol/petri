"""Start the desktop application: `uv run petri`."""

import signal
import sys

from PySide6.QtCore import QLibraryInfo, QLockFile, QTranslator
from PySide6.QtWidgets import QApplication, QMessageBox

from petri.config import Settings
from petri.gui.photographs import Library
from petri.gui.style import apply_style
from petri.gui.text import Texts, system_is_portuguese
from petri.gui.window import PROBLEMS, MainWindow


def main() -> int:
    # Let Ctrl+C in a terminal stop the application. Everything is already saved.
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    app = QApplication(sys.argv)
    app.setApplicationName("petri")
    apply_style(app)

    portuguese = system_is_portuguese()
    text = Texts(portuguese)
    translator = QTranslator()  # the buttons in Qt's own dialogs
    if portuguese:
        folder = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
        if translator.load("qtbase_pt_BR", folder):
            app.installTranslator(translator)

    settings = Settings.from_environment()
    try:
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        # A second window on the same photograph would work on an outdated count.
        lock = QLockFile(str(settings.data_dir / "desktop.lock"))
        lock.setStaleLockTime(0)
        if not lock.tryLock(0) and lock.error() == QLockFile.LockError.LockFailedError:
            QMessageBox.information(None, "petri", text("already_open"))
            return 1
        library = Library(settings)
    except PROBLEMS as error:
        QMessageBox.critical(
            None, "petri", f"{text('start_failed')}.\n\n{text.problem(error)}"
        )
        return 1

    window = MainWindow(library, settings, text)
    window.reopen_last()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
