"""Colors, fonts and the icon. The same on every system, whatever its theme."""

from functools import cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication

STYLE = """
QMainWindow, #panel, #header { background: #ffffff; }
QWidget { color: #212529; font-size: 14px; }
QToolTip { color: #212529; background: #ffffff; border: 1px solid #ced4da; }
#header { border-bottom: 1px solid #dee2e6; }
#panel { border-left: 1px solid #dee2e6; }

#scrolling { border: none; background: #ffffff; }
#view { border-top: 1px solid #dee2e6; }

#title { font-size: 34px; font-weight: 600; }
#intro { font-size: 16px; }
#heading { font-size: 17px; font-weight: 600; }
#subheading { font-weight: 600; }
#muted { color: #5c636a; font-size: 13px; }
#name { font-weight: 600; padding: 0 10px; }
#zoom { color: #5c636a; }
#help {
    color: #5c636a;
    font-size: 12px;
    font-weight: 600;
    border: 1px solid #adb5bd;
    border-radius: 9px;
}
#help:hover { color: #0b7a6b; border-color: #0b7a6b; background: #e6f4f1; }
#count { font-size: 40px; font-weight: 600; }

QPushButton {
    padding: 9px 16px;
    border: 1px solid #ced4da;
    border-radius: 6px;
    background: #ffffff;
}
QPushButton:hover { background: #f1f3f5; }
QPushButton:focus { border-color: #0b7a6b; }
QPushButton#primary {
    color: #ffffff;
    font-weight: 600;
    border-color: #0b7a6b;
    background: #0b7a6b;
}
QPushButton#primary:hover { background: #096558; }
QPushButton#primary:focus { border-color: #053a33; }

QPushButton:disabled { color: #adb5bd; border-color: #e9ecef; }
QPushButton#primary:disabled { color: #ffffff; border-color: #a9cfc9; background: #a9cfc9; }
QPushButton#small { padding: 7px 8px; font-size: 13px; }
QPushButton#check { padding: 3px 6px; border: none; color: #5c636a; font-size: 13px; }
QPushButton#check:disabled { color: #ced4da; }

QPushButton#language { padding: 6px 10px; border: none; color: #5c636a; }
QPushButton#language:checked { color: #0b7a6b; background: #e6f4f1; }

QPushButton#tool { padding: 7px 4px; font-size: 13px; }
QPushButton#tool:checked { border: 2px solid #0b7a6b; background: #e6f4f1; }

QToolButton {
    padding: 6px 10px;
    border: 1px solid #ced4da;
    border-radius: 6px;
    background: #ffffff;
}
QToolButton:hover { background: #f1f3f5; }
QToolButton:disabled { color: #adb5bd; border-color: #e9ecef; }

QListWidget {
    border: none;
    background: transparent;
    outline: none;
    activate-on-singleclick: 1;
}
QListWidget::item { padding: 6px; border: 1px solid transparent; border-radius: 6px; }
QListWidget::item:hover { background: #e6f4f1; }
QListWidget::item:selected { color: #212529; border-color: #0b7a6b; background: #e6f4f1; }

QToolButton#more {
    padding: 0;
    border-color: #ced4da;
    border-radius: 13px;
    font-size: 9px;
}
QToolButton#more:hover { border-color: #0b7a6b; background: #e6f4f1; }

QMenu { background: #ffffff; border: 1px solid #ced4da; padding: 4px; }
QMenu::item { padding: 7px 18px; border-radius: 4px; }
QMenu::item:selected { background: #e6f4f1; }

QScrollBar:vertical { width: 12px; background: transparent; }
QScrollBar::handle:vertical {
    min-height: 32px;
    margin: 1px;
    border-radius: 5px;
    background: #ced4da;
}
QScrollBar::handle:vertical:hover { background: #adb5bd; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

#notice {
    padding: 9px 16px;
    color: #ffffff;
    background: #16181a;
    border: 1px solid #868e96;
    border-radius: 6px;
}
"""


def apply_style(app: QApplication) -> None:
    app.setStyle("Fusion")
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setStyleSheet(STYLE)
    app.setWindowIcon(app_icon())


@cache
def check_icon(checked: bool) -> QIcon:
    """An empty ring, or a tick once the researcher checked something."""
    ink = QColor("#0b7a6b")
    pixmap = QPixmap(72, 72)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(ink, 6))
    painter.setBrush(ink if checked else Qt.BrushStyle.NoBrush)
    painter.drawEllipse(QRectF(5, 5, 62, 62))
    if checked:
        painter.setPen(
            QPen(
                QColor("#ffffff"),
                9,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        painter.drawPolyline([QPointF(21, 37), QPointF(32, 48), QPointF(52, 26)])
    painter.end()
    return QIcon(pixmap)


def app_icon() -> QIcon:
    """A dish with four colonies, one of them marked."""
    pixmap = QPixmap(256, 256)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#0b7a6b"), 14))
    painter.setBrush(QColor("#d8efe9"))
    painter.drawEllipse(QRectF(14, 14, 228, 228))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#0b7a6b"))
    for x, y, radius in ((88, 92, 17), (92, 170, 13), (178, 176, 19)):
        painter.drawEllipse(QPointF(x, y), radius, radius)
    painter.setPen(
        QPen(QColor("#d6338a"), 17, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    )
    painter.drawLine(QPointF(138, 98), QPointF(192, 98))
    painter.drawLine(QPointF(165, 71), QPointF(165, 125))
    painter.end()
    return QIcon(pixmap)
