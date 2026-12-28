"""The photograph with its outline, markers and spots, and everything done with the
mouse. All of it can be edited at any time: there are no steps to switch between.

Positions are kept in the photograph's own coordinates (see domain/geometry.py) and
turned into window positions only to draw them, so zooming cannot move a marker.
The canvas never changes the count itself: it reports what was done, and the window
answers with `show_work`.
"""

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace

from PIL import Image
from PySide6.QtCore import QLineF, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QCursor,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QTransform,
)
from PySide6.QtWidgets import QApplication, QLabel, QWidget

from petri.domain.corrections import Marker, Point
from petri.domain.geometry import Ellipse, contains
from petri.domain.tuning import Spot, Tuning
from petri.gui import outline as edits

BACKGROUND = QColor("#2b2d30")
SHADE = QColor(0, 0, 0, 90)
# The same colors as the exported image (reporting/annotate.py).
HALO = QColor(0, 0, 0, 190)
OUTLINE = QColor("#ffe45c")
MARKER = QColor("#ff6ee0")
SHAPE = QColor("#4fe3ff")
SELECTED = QColor("#ffffff")
# Only on the screen: places where the researcher showed the agar and the colonies.
SPOTS = {"agar": QColor("#8dff7a"), "colony": QColor("#ffa04d")}

# Sizes in screen pixels, whatever the zoom.
MARKER_ARM = 9.0
SMALLEST_ARM = 4.0
SPOT_RADIUS = 6.0
HANDLE_REACH = 14
HANDLE_SIZE = 11
LINE_REACH = 6
ROTATE_DISTANCE = 30
# While counting, the handles are shown only when the pointer is this close to one of
# them or to the outline, so that they do not hide colonies.
HANDLES_FROM = 48
SMALLEST_RADIUS = 20
# Room around the fitted photograph, for the handles of an outline at its edge.
FIT_MARGIN = 40
# Travel that separates a drag from a click with an unsteady hand.
CLICK_TRAVEL = 6

MAX_SCALE = 16.0
# One notch of a mouse wheel reports 120 and zooms by about 20%.
WHEEL_SPEED = 0.0015
NOTICE_MS = 5000

# What can be grabbed on the outline, besides its sides and corners.
WHOLE = "whole"
ROTATE = "rotate"
SIDES = [(x, y) for x in (-1, 0, 1) for y in (-1, 0, 1) if x or y]
RESIZE_CURSORS = [
    Qt.CursorShape.SizeHorCursor,
    Qt.CursorShape.SizeFDiagCursor,
    Qt.CursorShape.SizeVerCursor,
    Qt.CursorShape.SizeBDiagCursor,
]


@dataclass
class Gesture:
    button: Qt.MouseButton
    start: QPointF
    # The point of the photograph that was grabbed. It stays under the pointer.
    grabbed: tuple[float, float]
    # What is being dragged. With neither, the photograph is panned.
    marker: Marker | None = None
    outline_part: edits.Side | str | None = None
    # A click without a drag adds a marker or a spot, also on the outline's handles. A
    # colony is counted even if there is a spot on it.
    adds_marker: bool = False
    moved: bool = False


class Canvas(QWidget):
    clicked = Signal(float, float)
    marker_moved = Signal(object, float, float)
    marker_removed = Signal(object)
    outline_changed = Signal(object)
    zoom_changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setMinimumSize(320, 240)

        self._levels: list[QPixmap] = []
        self._size = (1, 1)
        self.scale = 1.0
        self._x = self._y = 0.0
        self._fitted = True

        self._outline: Ellipse | None = None
        self._markers: Sequence[Marker] = ()
        self._spots: Sequence[Marker] = ()
        self._shapes: list[QPolygonF] = []  # in the photograph's own coordinates
        self._always_handles = False
        self._tuning = Tuning()
        self._pointer: QPointF | None = None
        self.selected: str | None = None
        # What a click is for. Markers are out of reach while placing spots, as a spot
        # often belongs on a colony that has one.
        self.placing_spots = False
        # The circles with the smallest and largest size, and while a slider moves.
        self.sizes_at_pointer = False
        self._changing_sizes = False

        self._gesture: Gesture | None = None
        # Shown while dragging, and gone unless the window accepts the change.
        self._dragged_to: tuple[float, float] | None = None
        self._reshaped: Ellipse | None = None
        self._space = False
        # How solid everything drawn over the photograph is, and whether H is held.
        self._opacity = 1.0
        self._hiding = False

        self._notice = QLabel(self)
        self._notice.setObjectName("notice")
        self._notice.hide()
        self._notice_timer = QTimer(self, singleShot=True)
        self._notice_timer.timeout.connect(self._notice.hide)

    # What is shown

    def show_photograph(self, pixels: Image.Image) -> None:
        width, height = self._size = pixels.size
        image = QImage(
            pixels.tobytes(), width, height, 3 * width, QImage.Format.Format_RGB888
        )
        # Smaller copies, so that a reduced photograph stays sharp and free of shimmer.
        self._levels = [QPixmap.fromImage(image)]
        while min(width, height) > 500:
            width, height = (width + 1) // 2, (height + 1) // 2
            self._levels.append(
                self._levels[-1].scaled(
                    width,
                    height,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        self.selected = None
        self._notice.hide()
        self.fit()

    def show_work(
        self,
        outline: Ellipse,
        markers: Sequence[Marker],
        shapes: Iterable[Sequence[Point]],
        tuning: Tuning,
        always_handles: bool,
    ) -> None:
        self._outline = outline
        self._markers = markers
        self._shapes = [QPolygonF([QPointF(x, y) for x, y in edge]) for edge in shapes]
        self._tuning = tuning
        self._spots = tuning.spots
        self._always_handles = always_handles
        self._changing_sizes = False
        self._cancel_gesture()
        if self._selected_marker() is None:
            self.selected = None
        self._update_cursor()
        self.update()

    def preview(self, tuning: Tuning, sizes: bool) -> None:
        """Show the usable agar, or the sizes, while a slider moves."""
        self._tuning = tuning
        self._changing_sizes = sizes
        self.update()

    def set_opacity(self, opacity: float) -> None:
        """Fade everything drawn over the photograph. At 0 it is as if H were held."""
        self._opacity = opacity
        self._update_cursor()
        self.update()

    @property
    def _overlay_hidden(self) -> bool:
        """What cannot be seen is not edited either."""
        return self._hiding or not self._opacity

    def notify(self, text: str) -> None:
        self._notice.setText(text)
        self._notice.adjustSize()
        self._place_notice()
        self._notice.show()
        self._notice_timer.start(NOTICE_MS)

    def _cancel_gesture(self) -> None:
        self._gesture = self._dragged_to = self._reshaped = None

    def _place_notice(self) -> None:
        self._notice.move(
            (self.width() - self._notice.width()) // 2,
            self.height() - self._notice.height() - 16,
        )

    def _selected_marker(self) -> Marker | None:
        everything = (*self._markers, *self._spots)
        return next((m for m in everything if m.id == self.selected), None)

    # Viewport: `scale` is window pixels per photograph pixel

    def to_window(self, x: float, y: float) -> QPointF:
        return QPointF(x * self.scale + self._x, y * self.scale + self._y)

    def to_photograph(self, point: QPointF) -> tuple[float, float]:
        return (point.x() - self._x) / self.scale, (point.y() - self._y) / self.scale

    def _fit_scale(self) -> float:
        width, height = self._size
        return min(
            max(self.width() - 2 * FIT_MARGIN, 1) / width,
            max(self.height() - 2 * FIT_MARGIN, 1) / height,
        )

    def fit(self) -> None:
        self.scale = self._fit_scale()
        self._x = (self.width() - self._size[0] * self.scale) / 2
        self._y = (self.height() - self._size[1] * self.scale) / 2
        self._fitted = True
        self._viewport_changed()

    def zoom(self, factor: float, anchor: QPointF | None = None) -> None:
        """Zoom while the point under `anchor` stays where it is."""
        anchor = anchor or QPointF(self.width() / 2, self.height() / 2)
        x, y = self.to_photograph(anchor)
        smallest = min(self._fit_scale() / 2, 1.0)
        self.scale = min(MAX_SCALE, max(smallest, self.scale * factor))
        self._pan_to(anchor.x() - x * self.scale, anchor.y() - y * self.scale)

    def _pan_to(self, x: float, y: float) -> None:
        # Keep some of the photograph in the middle, so that it cannot get lost.
        middle_x, middle_y = self.width() / 2, self.height() / 2
        self._x = min(middle_x, max(middle_x - self._size[0] * self.scale, x))
        self._y = min(middle_y, max(middle_y - self._size[1] * self.scale, y))
        self._fitted = False
        self._viewport_changed()

    def _viewport_changed(self) -> None:
        self.zoom_changed.emit()
        self.update()

    def resizeEvent(self, event) -> None:
        self._place_notice()
        if self._fitted:
            self.fit()
        else:
            old = event.oldSize()
            self._pan_to(
                self._x + (self.width() - old.width()) / 2,
                self._y + (self.height() - old.height()) / 2,
            )

    # Drawing

    def paintEvent(self, _) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), BACKGROUND)
        if not self._levels:
            return
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        self._draw_photograph(painter)
        if self._outline and not self._overlay_hidden:
            painter.setOpacity(self._opacity)
            self._draw_outline(painter, self._reshaped or self._outline)
            self._draw_shapes(painter)
            self._draw_markers(painter)
            self._draw_spots(painter)
            self._draw_selection(painter)
            if self._changing_sizes or (self.sizes_at_pointer and self._pointer):
                self._draw_sizes(painter)

    def _draw_photograph(self, painter: QPainter) -> None:
        reduction = 1 / (self.scale * self.devicePixelRatioF())
        level = int(math.log2(reduction)) if reduction > 1 else 0
        pixmap = self._levels[min(level, len(self._levels) - 1)]
        # Only the visible part. Qt draws very large targets inaccurately.
        step_x = pixmap.width() / self._size[0]
        step_y = pixmap.height() / self._size[1]
        left, top = self.to_photograph(QPointF(0, 0))
        right, bottom = self.to_photograph(QPointF(self.width(), self.height()))
        x0 = max(0, math.floor(left * step_x) - 2)
        y0 = max(0, math.floor(top * step_y) - 2)
        x1 = min(pixmap.width(), math.ceil(right * step_x) + 2)
        y1 = min(pixmap.height(), math.ceil(bottom * step_y) + 2)
        target = QRectF(
            self.to_window(x0 / step_x, y0 / step_y),
            self.to_window(x1 / step_x, y1 / step_y),
        )
        painter.drawPixmap(target, pixmap, QRectF(x0, y0, x1 - x0, y1 - y0))

    def _draw_outline(self, painter: QPainter, outline: Ellipse) -> None:
        usable = self._tuning.usable
        ellipse = self._ellipse(outline)
        counted = self._ellipse(
            replace(outline, rx=outline.rx * usable, ry=outline.ry * usable)
        )
        if not self._reshaped:
            # Darken what is not counted: the photograph minus the ellipse.
            photograph = QRectF(self.to_window(0, 0), self.to_window(*self._size))
            visible = photograph.intersected(QRectF(self.rect()))
            outside = QPainterPath(counted)
            outside.addRect(visible)
            painter.setClipRect(visible)
            painter.fillPath(outside, SHADE)
            painter.setClipping(False)
        _stroke(painter, ellipse, OUTLINE)
        painter.strokePath(counted, QPen(HALO, 3))
        painter.strokePath(counted, QPen(OUTLINE, 1.5, Qt.PenStyle.DashLine))
        if self._handles_shown():
            self._draw_handles(painter, outline)

    def _handles_shown(self) -> bool:
        if self._gesture:
            return self._always_handles or self._reshaped is not None
        if self._always_handles or not self._pointer:
            return self._always_handles
        # The handles at the corners are further from the outline than the others.
        places = self._handles(self._outline).values()
        away = min(QLineF(self._pointer, place).length() for place in places)
        return min(away, self._from_outline(self._pointer)) <= HANDLES_FROM

    def _from_outline(self, point: QPointF) -> float:
        """About how far a point of the window is from the line of the outline."""
        outline = self._outline
        x, y = self.to_photograph(point)
        angle = math.radians(outline.angle_deg)
        dx, dy = x - outline.cx, y - outline.cy
        along_x = (dx * math.cos(angle) + dy * math.sin(angle)) / outline.rx
        along_y = (dy * math.cos(angle) - dx * math.sin(angle)) / outline.ry
        share = math.hypot(along_x, along_y)
        if share < 0.1:  # the middle, from where every direction is far
            return min(outline.rx, outline.ry) * self.scale
        return abs(1 - 1 / share) * math.hypot(dx, dy) * self.scale

    def _ellipse(self, outline: Ellipse) -> QPainterPath:
        center = self.to_window(outline.cx, outline.cy)
        level = QPainterPath()
        level.addEllipse(
            QPointF(0, 0), outline.rx * self.scale, outline.ry * self.scale
        )
        turn = QTransform().translate(center.x(), center.y()).rotate(outline.angle_deg)
        return turn.map(level)

    def _draw_sizes(self, painter: QPainter) -> None:
        """The smallest and largest colony, to be held against those in the photograph."""
        center = self._pointer or QPointF(self.width() / 2, self.height() / 2)
        dish = math.sqrt(self._outline.rx * self._outline.ry) * self.scale
        circles = QPainterPath()
        for size in (self._tuning.smallest, self._tuning.largest):
            circles.addEllipse(center, size * dish, size * dish)
        _stroke(painter, circles, SELECTED, 1)

    def _draw_handles(self, painter: QPainter, outline: Ellipse) -> None:
        handles = self._handles(outline)
        stem = QPainterPath(handles[0, -1])
        stem.lineTo(handles[ROTATE])
        _stroke(painter, stem, SELECTED)
        painter.setPen(QPen(QColor("#202020"), 1.5))
        painter.setBrush(SELECTED)
        half = HANDLE_SIZE / 2
        for side, center in handles.items():
            if side == ROTATE:
                painter.drawEllipse(center, half + 1.5, half + 1.5)
                continue
            painter.save()
            painter.translate(center)
            painter.rotate(outline.angle_deg)
            square = QRectF(-half, -half, HANDLE_SIZE, HANDLE_SIZE)
            painter.drawRoundedRect(square, 2, 2)
            painter.restore()
        painter.setBrush(Qt.BrushStyle.NoBrush)

    def _draw_shapes(self, painter: QPainter) -> None:
        # One by one: a single path with a thousand colonies takes a second to draw.
        window = QRectF(self.rect())
        place = QTransform(self.scale, 0, 0, self.scale, self._x, self._y)
        shapes = [place.map(shape) for shape in self._shapes]
        shapes = [s for s in shapes if s.boundingRect().intersects(window)]
        for pen in (QPen(HALO, 3.5), QPen(SHAPE, 1.5)):
            painter.setPen(pen)
            for shape in shapes:
                painter.drawPolygon(shape)

    def _draw_markers(self, painter: QPainter) -> None:
        arm = self._marker_arm()
        crosses = QPainterPath()
        for marker in self._markers:
            center = self._marker_position(marker)
            x, y = center.x(), center.y()
            crosses.moveTo(x - arm, y)
            crosses.lineTo(x + arm, y)
            crosses.moveTo(x, y - arm)
            crosses.lineTo(x, y + arm)
        _stroke(painter, crosses, MARKER, 1 + 1.5 * arm / MARKER_ARM)

    def _draw_spots(self, painter: QPainter) -> None:
        """Rings, to tell them from the markers that are counted."""
        for kind, color in SPOTS.items():
            rings = QPainterPath()
            for spot in self._spots:
                if spot.kind == kind:
                    center = self._marker_position(spot)
                    rings.addEllipse(center, SPOT_RADIUS, SPOT_RADIUS)
            _stroke(painter, rings, color, 2.5)

    def _draw_selection(self, painter: QPainter) -> None:
        if selected := self._selected_marker():
            ring = QPainterPath()
            reach = self._marker_arm() + 6
            ring.addEllipse(self._marker_position(selected), reach, reach)
            _stroke(painter, ring, SELECTED)

    def _marker_arm(self) -> float:
        """Smaller on a crowded plate, where markers would hide the colonies."""
        if not self._markers:
            return MARKER_ARM
        area = math.pi * self._outline.rx * self._outline.ry
        spacing = math.sqrt(area / len(self._markers)) * self.scale
        return min(MARKER_ARM, max(SMALLEST_ARM, 0.3 * spacing))

    def _marker_position(self, marker: Marker) -> QPointF:
        """Where to draw a marker, which may be on its way to another place."""
        if self._dragged_to and self._gesture and self._gesture.marker.id == marker.id:
            return self.to_window(*self._dragged_to)
        return self.to_window(marker.x, marker.y)

    # Hit testing

    def marker_at(self, point: QPointF) -> Marker | None:
        """The marker or spot that a click here would take."""
        if self.placing_spots:
            return self._nearest(self._spots, point, SPOT_RADIUS)
        marker = self._nearest(self._markers, point, self._marker_arm())
        return marker or self._nearest(self._spots, point, SPOT_RADIUS)

    def _nearest(
        self, markers: Sequence[Marker], point: QPointF, reach: float
    ) -> Marker | None:
        x, y = self.to_photograph(point)

        def distance(marker: Marker) -> float:
            return math.hypot(marker.x - x, marker.y - y)

        nearest = min(markers, key=distance, default=None)
        if nearest and distance(nearest) * self.scale <= reach + 2:
            return nearest
        return None

    def _handles(self, outline: Ellipse) -> dict[edits.Side | str, QPointF]:
        center = self.to_window(outline.cx, outline.cy)
        angle = math.radians(outline.angle_deg)
        cos, sin = math.cos(angle), math.sin(angle)

        def place(u: float, v: float) -> QPointF:
            return center + QPointF(u * cos - v * sin, u * sin + v * cos)

        rx, ry = outline.rx * self.scale, outline.ry * self.scale
        handles: dict = {(x, y): place(x * rx, y * ry) for x, y in SIDES}
        handles[ROTATE] = place(0, -ry - ROTATE_DISTANCE)
        return handles

    def outline_part_at(self, point: QPointF) -> edits.Side | str | None:
        handles = self._handles(self._outline)
        part = min(handles, key=lambda key: QLineF(point, handles[key]).length())
        if QLineF(point, handles[part]).length() <= HANDLE_REACH:
            return part
        return WHOLE if self._from_outline(point) <= LINE_REACH else None

    # Mouse. Dragging anything that cannot be edited moves the photograph.

    def mousePressEvent(self, event) -> None:
        # Qt also reports the second press of a double click here, so that quick
        # clicks on two colonies mark both.
        if self._gesture or not self._outline:
            return
        point, button = event.position(), event.button()
        notice = self._notice
        if notice.isVisible() and notice.geometry().contains(point.toPoint()):
            # A marker placed under the notice could not be seen. It stays for the
            # second press of a double click.
            self._notice_timer.start(QApplication.doubleClickInterval())
            return
        gesture = Gesture(button, point, self.to_photograph(point))
        editable = not self._overlay_hidden and not self._space
        if button == Qt.MouseButton.RightButton:
            marker = self.marker_at(point)
            if marker and editable:
                self.marker_removed.emit(marker)
            return
        if button == Qt.MouseButton.LeftButton and editable:
            gesture.marker = self.marker_at(point)
            self.selected = gesture.marker.id if gesture.marker else None
            if isinstance(gesture.marker, Spot):
                gesture.adds_marker = not self.placing_spots
            elif gesture.marker is None:
                gesture.outline_part = self.outline_part_at(point)
                inside = contains(self._outline, *gesture.grabbed)
                gesture.adds_marker = inside or gesture.outline_part is None
        elif button not in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            return
        self._gesture = gesture
        self._update_cursor(point)
        self.update()

    def leaveEvent(self, event) -> None:
        self._pointer = None
        self.update()
        super().leaveEvent(event)

    def mouseMoveEvent(self, event) -> None:
        handles = self._handles_shown() if self._outline else False
        self._pointer = event.position()
        if self.sizes_at_pointer or (
            self._outline and handles != self._handles_shown()
        ):
            self.update()
        self._drag(event.position())
        self._update_cursor(event.position())

    def _drag(self, point: QPointF) -> None:
        gesture = self._gesture
        if gesture is None:
            return
        if QLineF(gesture.start, point).length() > CLICK_TRAVEL:
            gesture.moved = True
        if not gesture.moved:
            return
        x, y = self.to_photograph(point)
        dx, dy = x - gesture.grabbed[0], y - gesture.grabbed[1]
        if gesture.marker:
            self._dragged_to = (gesture.marker.x + dx, gesture.marker.y + dy)
        elif gesture.outline_part:
            self._reshaped = self._reshape(gesture, x, y)
        else:
            self._pan_to(self._x + dx * self.scale, self._y + dy * self.scale)
        self.update()

    def _reshape(self, gesture: Gesture, x: float, y: float) -> Ellipse | None:
        """The outline as it would be if the pointer were released at (x, y)."""
        outline, part = self._outline, gesture.outline_part
        from_x, from_y = gesture.grabbed
        if part == WHOLE:
            return edits.move(outline, x - from_x, y - from_y, self._size)
        if part == ROTATE:
            before = math.atan2(from_y - outline.cy, from_x - outline.cx)
            after = math.atan2(y - outline.cy, x - outline.cx)
            turned = edits.rotate(outline, math.degrees(after - before), self._size)
            return turned or self._reshaped
        smallest = SMALLEST_RADIUS / self.scale
        return edits.resize(outline, part, x - from_x, y - from_y, self._size, smallest)

    def mouseReleaseEvent(self, event) -> None:
        gesture = self._gesture
        if gesture is None or event.button() != gesture.button:
            return
        self._drag(event.position())
        dragged_to = self._dragged_to
        self._gesture = self._dragged_to = None
        self._update_cursor(event.position())
        self.update()
        if dragged_to:
            self.marker_moved.emit(gesture.marker, *dragged_to)
        elif self._reshaped:
            # Still drawn while the colonies are counted again.
            self.outline_changed.emit(self._reshaped)
        elif gesture.adds_marker and not gesture.moved:
            self.clicked.emit(*gesture.grabbed)

    def wheelEvent(self, event) -> None:
        turned = max(-240, min(240, event.angleDelta().y()))
        if turned:
            self.zoom(math.exp(turned * WHEEL_SPEED), event.position())
            self._drag(event.position())
            self._update_cursor(event.position())
        event.accept()

    # Keyboard

    def keyPressEvent(self, event) -> None:
        key = event.key()
        if key == Qt.Key.Key_Space:
            self._hold(space=True)
        elif key == Qt.Key.Key_H and not event.modifiers():
            self._hold(hidden=True)
        elif key == Qt.Key.Key_Delete:
            marker = self._selected_marker()
            if marker and not self._overlay_hidden:
                self.marker_removed.emit(marker)
        else:
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event) -> None:
        # A held key repeats, and each repetition reports a release as well.
        if event.isAutoRepeat():
            return
        if event.key() == Qt.Key.Key_Space:
            self._hold(space=False)
        elif event.key() == Qt.Key.Key_H:
            self._hold(hidden=False)
        else:
            super().keyReleaseEvent(event)

    def focusOutEvent(self, event) -> None:
        self._hold(space=False, hidden=False)
        super().focusOutEvent(event)

    def _hold(self, space: bool | None = None, hidden: bool | None = None) -> None:
        if space is not None:
            self._space = space
        if hidden is not None and hidden != self._hiding:
            self._hiding = hidden
            self._cancel_gesture()
        self._update_cursor()
        self.update()

    def _update_cursor(self, point: QPointF | None = None) -> None:
        point = point or QPointF(self.mapFromGlobal(QCursor.pos()))
        self.setCursor(self._cursor_at(point))

    def _cursor_at(self, point: QPointF) -> Qt.CursorShape:
        gesture = self._gesture
        part = marker = None
        if gesture:
            part, marker = gesture.outline_part, gesture.marker
            if not (part or marker) and (gesture.moved or not gesture.adds_marker):
                return Qt.CursorShape.ClosedHandCursor
        elif self._outline and not self._space and not self._overlay_hidden:
            marker = self.marker_at(point)
            part = None if marker else self.outline_part_at(point)
        if part == WHOLE:
            return Qt.CursorShape.SizeAllCursor
        if marker or part == ROTATE:
            return Qt.CursorShape.PointingHandCursor
        if part:
            direction = math.degrees(math.atan2(part[1], part[0]))
            eighth = round((direction + self._outline.angle_deg) / 45)
            return RESIZE_CURSORS[eighth % 4]
        adds = not (self._space or self._overlay_hidden)
        if adds and self._outline:
            if contains(self._outline, *self.to_photograph(point)):
                return Qt.CursorShape.CrossCursor
        return Qt.CursorShape.OpenHandCursor


def _stroke(
    painter: QPainter, path: QPainterPath, color: QColor, width: float = 2
) -> None:
    """A light line on a dark halo, visible on pale and dark plates alike."""
    painter.strokePath(path, QPen(HALO, width + 3))
    painter.strokePath(path, QPen(color, width))
