"""SegTabs (分段分頁): a row of equal segments with a line under all of them - the chosen one filled, thin dividers between.
A component the panels use for their categories and sources. A segment moves as a button does (motion.Fader): white with black ink
under the mouse, grey when pressed, the "on" grey when chosen, each fading with the same curve and times. No lines between segments.

    tabs = SegTabs([("params", "參數"), ("look", "外觀")], current="params")
    tabs.changed.connect(lambda key: ...)      # a click, or Left / Right while it has the focus
    tabs.set_current("look")                   # (no signal)
"""
from PySide6.QtCore import QEvent, QRect, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QCursor, QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget

from .. import theme
from . import motion

HEIGHT = 30
LINE = 2                                  # the line under the segments


class SegTabs(QWidget):
    changed = Signal(str)

    def __init__(self, items=(), current=None, parent=None):
        super().__init__(parent)
        self.items = []
        self.current = None
        self.hover = -1
        self.down = -1
        self.col = {}                     # key -> [bg, ink] now
        self.anims = {}                   # key -> (animation, from, to)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.TabFocus | Qt.ClickFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.set_items(items, current)

    def set_items(self, items, current=None):
        self.items = [(k, str(t)) for k, t in items]
        keys = [k for k, _t in self.items]
        self.current = current if current in keys else (keys[0] if keys else None)
        for a in self.anims.values():
            a[0].stop()
        self.col, self.anims = {}, {}
        self.updateGeometry()
        self.update()

    def set_current(self, key):
        if key != self.current and any(k == key for k, _t in self.items):
            self.current = key
            self._sync()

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

    def _want(self, i, key):
        """(fill, ink, ms) of segment i as a button of the same state has them (motion.Fader.want)."""
        if i == self.down:
            return motion.GREY, motion.WHITE, motion.PRESS_MS
        if i == self.hover:
            return motion.WHITE, motion.BLACK, 0
        if key == self.current:
            return motion.ACTIVE, motion.WHITE, motion.FADE_MS
        return motion.GONE, motion.WHITE, motion.FADE_MS

    def _sync(self):
        for i, (k, _t) in enumerate(self.items):
            bg, ink, ms = self._want(i, k)
            have = self.col.get(k)
            if have is None or ms == 0 or not self.isVisible():
                self.col[k] = [bg, ink]
                continue
            a = self.anims.get(k)
            if a is not None and a[2] == (bg, ink):
                continue
            if a is not None:
                a[0].stop()
            anim = QVariantAnimation(self)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setDuration(ms)
            anim.setEasingCurve(motion.out_curve())
            src = (have[0], have[1])
            anim.valueChanged.connect(lambda v, k=k, src=src, dst=(bg, ink): (
                self.col.__setitem__(k, [motion.mix(src[0], dst[0], float(v)), motion.mix(src[1], dst[1], float(v))]), self.update()))
            self.anims[k] = (anim, src, (bg, ink))
            anim.start()
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        for i, (k, text) in enumerate(self.items):
            r = self._slot(i)
            bg, ink = self.col.get(k) or self._want(i, k)[:2]
            if bg.alpha():
                p.fillRect(r, bg)
            p.setPen(ink)
            p.drawText(r, Qt.AlignCenter, text)
        p.fillRect(QRect(0, self.height() - LINE, self.width(), LINE), theme.q("text"))

    def mouseMoveEvent(self, e):
        i = self._at(e.position().toPoint())
        if i != self.hover:
            self.hover = i
            self._sync()

    def enterEvent(self, e):
        self.mouseMoveEvent(e)

    def leaveEvent(self, _e):
        self.hover = -1
        self._sync()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.down = self._at(e.position().toPoint())
            self._sync()

    def mouseReleaseEvent(self, e):
        i = self._at(e.position().toPoint())
        was, self.down = self.down, -1
        if e.button() == Qt.LeftButton and i >= 0 and i == was:
            self._choose(self.items[i][0])
        self._sync()

    def keyPressEvent(self, e):
        keys = [k for k, _t in self.items]
        if e.key() in (Qt.Key_Left, Qt.Key_Right) and self.current in keys:
            self._choose(keys[(keys.index(self.current) + (1 if e.key() == Qt.Key_Right else -1)) % len(keys)])
        else:
            super().keyPressEvent(e)

    def _choose(self, key):
        if key != self.current:
            self.current = key
            self._sync()
            self.changed.emit(key)
