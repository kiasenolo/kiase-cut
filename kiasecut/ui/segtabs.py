"""SegTabs (分段分頁): a row of equal segments with a line under all of them - the chosen one filled, thin dividers between.
A component the panels use for their categories (the properties panel first). Colours are theme roles (theme.q), read at paint time.

    tabs = SegTabs([("params", "參數"), ("look", "外觀")], current="params")
    tabs.changed.connect(lambda key: ...)      # a click, or Left / Right while it has the focus
    tabs.set_current("look")                   # (no signal)
"""
from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget

from .. import theme

HEIGHT = 30
LINE = 2                                  # the line under the segments


class SegTabs(QWidget):
    changed = Signal(str)

    def __init__(self, items=(), current=None, parent=None):
        super().__init__(parent)
        self.items = []
        self.current = None
        self.hover = -1
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.TabFocus | Qt.ClickFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.set_items(items, current)

    def set_items(self, items, current=None):
        self.items = [(k, str(t)) for k, t in items]
        keys = [k for k, _t in self.items]
        self.current = current if current in keys else (keys[0] if keys else None)
        self.updateGeometry()
        self.update()

    def set_current(self, key):
        if key != self.current and any(k == key for k, _t in self.items):
            self.current = key
            self.update()

    def sizeHint(self):
        return QSize(40 * max(1, len(self.items)), HEIGHT)

    def minimumSizeHint(self):
        return QSize(20, HEIGHT)

    def _slot(self, i):
        n = len(self.items)
        x0 = round(self.width() * i / n)
        return QRect(x0, 0, round(self.width() * (i + 1) / n) - x0, self.height() - LINE)

    def _at(self, pos):
        if not self.items or pos.y() >= self.height() - LINE:
            return -1
        return min(len(self.items) - 1, max(0, pos.x() * len(self.items) // max(1, self.width())))

    def paintEvent(self, _e):
        p = QPainter(self)
        ink, grey = theme.q("text"), theme.q("handle")
        for i, (k, text) in enumerate(self.items):
            r = self._slot(i)
            if k == self.current:
                p.fillRect(r, grey)
            elif i == self.hover:
                p.fillRect(r, QColor(255, 255, 255, 18))
            if i:
                p.fillRect(QRect(r.x(), 0, 1, r.height() + LINE), grey)
            p.setPen(ink)
            p.drawText(r, Qt.AlignCenter, text)
        p.fillRect(QRect(0, self.height() - LINE, self.width(), LINE), ink)

    def mouseMoveEvent(self, e):
        i = self._at(e.position().toPoint())
        if i != self.hover:
            self.hover = i
            self.update()

    def leaveEvent(self, _e):
        self.hover = -1
        self.update()

    def mouseReleaseEvent(self, e):
        i = self._at(e.position().toPoint())
        if e.button() == Qt.LeftButton and i >= 0:
            self._choose(self.items[i][0])

    def keyPressEvent(self, e):
        keys = [k for k, _t in self.items]
        if e.key() in (Qt.Key_Left, Qt.Key_Right) and self.current in keys:
            self._choose(keys[(keys.index(self.current) + (1 if e.key() == Qt.Key_Right else -1)) % len(keys)])
        else:
            super().keyPressEvent(e)

    def _choose(self, key):
        if key != self.current:
            self.current = key
            self.update()
            self.changed.emit(key)
