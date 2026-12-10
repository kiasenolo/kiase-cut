"""The small timeline on the 使用習慣 page: try the zoom centre right there. The wheel (with or without Ctrl) zooms it as the
timeline would with the choice on the page; the dashed line is where it zooms around (the pointer's place, or the fixed
place, which a drag moves: atChanged). Shift+wheel or a sideways wheel moves it in time; a double click shows it all."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from . import habits, wheel

LENGTH_S = 20.0
RULER = 18
CLIPS = ((0, 0.0, 6.5, "#4f7cc9"), (0, 6.5, 13.0, "#6b5fc4"), (0, 13.0, 20.0, "#4f7cc9"),
         (1, 1.5, 9.0, "#3f9a7a"), (1, 11.0, 18.0, "#3f9a7a"))


class ZoomPreview(QWidget):
    atChanged = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.mode, self.at = habits.POINTER, 0
        self.pointer = None
        self.dragging = False
        self.setMouseTracking(True)
        self.setMinimumHeight(84)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.show_all()

    def sizeHint(self):
        from PySide6.QtCore import QSize
        return QSize(360, 84)

    def set_mode(self, mode, at):
        self.mode, self.at = mode, int(at)
        self.update()

    def show_all(self):
        self.scroll_s = 0.0
        self.px_per_s = None                        # (the width, once known)
        self.update()

    def _fit(self):
        return max(1.0, (self.width() - 2) / LENGTH_S)

    def _px(self):
        if self.px_per_s is None:
            self.px_per_s = self._fit()
        return self.px_per_s

    def _x(self, s):
        return 1 + (s - self.scroll_s) * self._px()

    def _sec(self, x):
        return self.scroll_s + (x - 1) / self._px()

    def anchor_x(self):
        """Where it zooms around now (None: the pointer is not over it)."""
        if self.mode == habits.FIXED:
            return 1 + (self.width() - 2) * self.at / 100.0
        return self.pointer

    def zoom(self, f, x):
        at = self._sec(x)
        self.px_per_s = min(400.0, max(self._fit() / 4, self._px() * f))
        self.scroll_s = max(0.0, at - (x - 1) / self.px_per_s)
        self.update()

    def wheelEvent(self, e):
        n = wheel.notch(e)
        if e.modifiers() & Qt.ShiftModifier or abs(e.angleDelta().x()) > abs(e.angleDelta().y()):
            self.scroll_s = max(0.0, self.scroll_s - n * 40 / self._px())
            self.update()
        else:
            x = self.anchor_x()
            self.zoom(1.25 ** n, e.position().x() if x is None else x)
        e.accept()

    def _set_at(self, x):
        at = int(round(max(0.0, min(100.0, (x - 1) / max(1.0, self.width() - 2) * 100))))
        if at != self.at:
            self.at = at
            self.atChanged.emit(at)
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.mode == habits.FIXED:
            self.dragging = True
            self._set_at(e.position().x())

    def mouseMoveEvent(self, e):
        self.pointer = e.position().x()
        if self.dragging:
            self._set_at(e.position().x())
        self.setCursor(Qt.SizeHorCursor if self.mode == habits.FIXED else Qt.ArrowCursor)
        self.update()

    def mouseReleaseEvent(self, e):
        self.dragging = False

    def mouseDoubleClickEvent(self, e):
        self.show_all()

    def leaveEvent(self, e):
        self.pointer = None
        self.update()

    def resizeEvent(self, e):
        if self.px_per_s is not None and self.px_per_s < self._fit() / 4:
            self.px_per_s = self._fit() / 4
        super().resizeEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#1e1e22"))
        p.fillRect(QRectF(0, 0, w, RULER), QColor("#28282d"))
        px = self._px()
        step = next(s for s in (0.1, 0.25, 0.5, 1, 2, 5, 10, 20, 60) if s * px >= 40)
        s = math.floor(self.scroll_s / step) * step
        p.setFont(self.font())
        while True:
            x = self._x(s)
            if x > w:
                break
            if s >= 0:
                p.setPen(QColor("#6a6a70"))
                p.drawLine(QPointF(x, RULER - 6), QPointF(x, RULER))
                p.setPen(QColor("#9a9aa0"))
                label = f"{s:g}s" if step < 1 else f"{int(round(s))}s"
                p.drawText(QRectF(x + 3, 0, 60, RULER - 2), Qt.AlignLeft | Qt.AlignVCenter, label)
            s += step
        lane = (h - RULER - 8) / 2
        for row, a, b, colour in CLIPS:
            r = QRectF(self._x(a) + 1, RULER + 3 + row * (lane + 2), (b - a) * px - 2, lane)
            if r.right() < 0 or r.left() > w:
                continue
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(colour))
            p.drawRoundedRect(r, 3, 3)
        end = self._x(LENGTH_S)
        if end < w:
            p.fillRect(QRectF(end, RULER, w - end, h - RULER), QColor(0, 0, 0, 90))
        x = self.anchor_x()
        if x is not None:
            pen = QPen(QColor("#e8a33d"), 1.5, Qt.DashLine)
            p.setPen(pen)
            p.drawLine(QPointF(x, 0), QPointF(x, h))
        p.setPen(QColor("#3a3a40"))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(0.5, 0.5, w - 1, h - 1))
        p.end()
