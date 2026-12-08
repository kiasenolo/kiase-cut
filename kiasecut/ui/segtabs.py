"""SegTabs (分段分頁): a row of equal buttons with a line under all of them. The buttons are the program's own (checkable QPushButtons,
so they move, light and press as every button does); this only lays them side by side with no gaps and draws the line.
A component the panels use for their categories and sources.

    tabs = SegTabs([("params", "參數"), ("look", "外觀")], current="params")
    tabs.changed.connect(lambda key: ...)      # a click
    tabs.set_current("look")                   # (no signal)
"""
from PySide6.QtCore import QRect, Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QSizePolicy, QWidget

from .. import theme

LINE = 2                                  # the line under the buttons


class SegTabs(QWidget):
    changed = Signal(str)

    def __init__(self, items=(), current=None, parent=None):
        super().__init__(parent)
        self.items, self.current, self.buttons = [], None, {}
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.lay = QHBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, LINE)
        self.lay.setSpacing(0)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.set_items(items, current)

    def set_items(self, items, current=None):
        for b in self.buttons.values():
            self.group.removeButton(b)
            self.lay.removeWidget(b)
            b.deleteLater()
        self.items = [(k, str(t)) for k, t in items]
        self.buttons = {}
        keys = [k for k, _t in self.items]
        self.current = current if current in keys else (keys[0] if keys else None)
        for k, text in self.items:
            b = QPushButton(text)
            b.setObjectName("sourcebtn")
            b.setCheckable(True)
            b.setChecked(k == self.current)
            b.setFocusPolicy(Qt.TabFocus | Qt.ClickFocus)
            b.clicked.connect(lambda _=False, k=k: self._choose(k))
            self.group.addButton(b)
            self.buttons[k] = b
            self.lay.addWidget(b, 1)

    def set_current(self, key):
        if key in self.buttons:
            self.current = key
            self.buttons[key].setChecked(True)

    def _choose(self, key):
        if key != self.current:
            self.current = key
            self.changed.emit(key)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.fillRect(QRect(0, self.height() - LINE, self.width(), LINE), theme.q("text"))
