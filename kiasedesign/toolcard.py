"""The vertical tool bar (a card right of the icon rail), as Lunacy v15 has it: one button a group of tools; a group with more
than one has a small triangle in its corner and opens a flyout to the right (press and hold, right-click, or a click on the
triangle) listing its tools. Pressing a tool's key again while it is in use goes on to the next tool of its group. Esc: 選取.

KiaseCut's ToolStrip (ui/toolstrip.py) could not be used: it reads MainWindow's attributes (WALLS.md #8)."""
from PySide6.QtCore import QPoint, QPointF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QPainter, QPolygonF
from PySide6.QtWidgets import QFrame, QHBoxLayout, QToolButton, QVBoxLayout, QWidget

from kiasecut import theme
from kiasecut.i18n import N_, tr
from kiasecut.ui import icons

from .cards import Card, glyph_icon

# (tool key, name, key on the keyboard or "", icon: a kit icon name or "glyph:<char>", it works)
GROUPS = [
    ("select", [("select", N_("選取"), "V", "select", True), ("zoom", N_("縮放"), "K", "glyph:⌕", True),
                ("eyedropper", N_("滴管"), "I", "glyph:⌖", False), ("hand", N_("手（空白鍵 / 滑鼠中鍵）"), "", "glyph:✋", True)]),
    ("artboard", [("artboard", N_("畫板"), "A", "outside", False), ("slice", N_("切圖"), "E", "glyph:⌗", False)]),
    ("shape", [("rect", N_("矩形"), "R", "shape:rect", True), ("line", N_("直線"), "L", "shape:line", True),
               ("arrow", N_("箭頭"), "", "shape:arrow", True), ("ellipse", N_("橢圓"), "O", "shape:circle", True),
               ("triangle", N_("三角形"), "", "shape:triangle", True), ("polygon", N_("多邊形"), "", "shape:pentagon", True),
               ("star", N_("星形"), "", "shape:star", True)]),
    ("text", [("text", N_("文字"), "T", "text", True)]),
    ("pen", [("pen", N_("鋼筆"), "P", "pen", True), ("pencil", N_("鉛筆"), "", "glyph:✎", False)]),
    ("image", [("image", N_("圖片"), "M", "glyph:▣", False)]),
]
TOOLS = {t[0]: (g, *t[1:]) for g, tools in GROUPS for t in tools}        # key -> (group, name, key, icon, works)
SHAPE_KEYS = {"rect": "shape.rect", "line": "shape.line", "arrow": "shape.arrow", "ellipse": "shape.circle",
              "triangle": "shape.triangle", "polygon": "shape.pentagon", "star": "shape.star"}
HOLD_MS = 350


def tool_icon(key):
    spec = TOOLS[key][3]
    return glyph_icon(spec[6:]) if spec.startswith("glyph:") else icons.icon(spec)


def tip(key):
    _g, name, k, _i, works = TOOLS[key]
    t = tr(name) + (f"  {k}" if k else "")
    return t if works else t + tr("（尚未實作）")


class Corner(QWidget):
    """The small triangle in a group button's corner. A child widget, not the button's paintEvent: KiaseCut's look paints
    every button itself (motion.Fader, an event filter that eats the button's Paint), so a subclass's paintEvent never runs
    (WALLS.md #15)."""

    def __init__(self, button):
        super().__init__(button)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFixedSize(10, 10)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(theme.q("text_muted"))
        p.drawPolygon(QPolygonF([QPointF(9, 2), QPointF(9, 9), QPointF(2, 9)]))


class GroupButton(QToolButton):
    """A group's button: its tool in use (the last one picked), and the corner triangle when the group has more."""
    flyoutRequested = Signal()

    def __init__(self, group, many):
        super().__init__()
        self.group, self.many = group, many
        self.setObjectName("tool")
        self.setCheckable(True)
        self.setAutoRaise(True)
        self.setFixedSize(40, 40)
        self.setIconSize(QSize(22, 22))
        self.setFocusPolicy(Qt.NoFocus)
        self.hold = QTimer(self, singleShot=True, interval=HOLD_MS)
        self.hold.timeout.connect(self._held)
        self._held_now = False
        if many:
            self.corner = Corner(self)
            self.corner.move(self.width() - 12, self.height() - 12)

    def _corner(self, pos):
        return self.many and pos.x() > self.width() - 14 and pos.y() > self.height() - 14

    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton and self.many:
            self.flyoutRequested.emit()
            return
        if e.button() == Qt.LeftButton and self._corner(e.position()):
            self.flyoutRequested.emit()
            return
        self._held_now = False
        if self.many:
            self.hold.start()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        self.hold.stop()
        if self._held_now:
            self.setDown(False)
            return
        super().mouseReleaseEvent(e)

    def _held(self):
        self._held_now = True
        self.setDown(False)
        self.flyoutRequested.emit()


class Flyout(QFrame):
    """A group's tools in a row, to the right of its button."""
    chosen = Signal(str)

    def __init__(self, group, parent=None):
        super().__init__(parent, Qt.Popup)
        self.setObjectName("flyout")
        self.setStyleSheet(theme.sheet("QFrame#flyout { background: @raised; border: 1px solid @border; border-radius: 8px; }"))
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(2)
        self.buttons = {}
        for key, *_ in dict(GROUPS)[group]:
            b = QToolButton()
            b.setObjectName("tool")
            b.setAutoRaise(True)
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setIcon(tool_icon(key))
            b.setIconSize(QSize(22, 22))
            b.setMinimumSize(52, 60)
            name, k = TOOLS[key][1], TOOLS[key][2]
            b.setText(tr(name).split("（")[0] + (f"\n{k}" if k else "\n "))
            b.setToolTip(tip(key))
            b.setEnabled(TOOLS[key][4])
            b.clicked.connect(lambda _=False, k=key: (self.chosen.emit(k), self.close()))
            lay.addWidget(b)
            self.buttons[key] = b


class ToolCard(Card):
    toolChosen = Signal(str)                    # a tool picked here (a button or its flyout)

    def __init__(self, parent=None):
        super().__init__("tools", parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 6, 4, 6)
        lay.setSpacing(2)
        self.buttons = {}
        self.current = {g: tools[0][0] for g, tools in GROUPS}          # each group's tool shown on its button
        self.flyout = None
        for g, tools in GROUPS:
            b = GroupButton(g, len(tools) > 1)
            b.clicked.connect(lambda _=False, g=g: self.toolChosen.emit(self.current[g]))
            b.flyoutRequested.connect(lambda g=g: self.open_flyout(g))
            lay.addWidget(b, 0, Qt.AlignHCenter)
            self.buttons[g] = b
        lay.addStretch(1)
        self.sync("select")

    def sizeHint(self):
        return QSize(48, 8 + 42 * len(GROUPS) + 12)

    def open_flyout(self, group):
        """The group's tools in a row to the right of its button (returns the Flyout)."""
        if self.flyout is not None:
            self.flyout.close()
        f = self.flyout = Flyout(group, self)
        f.chosen.connect(self.toolChosen)
        b = self.buttons[group]
        f.adjustSize()
        f.move(b.mapToGlobal(QPoint(b.width() + 10, 0)))
        f.show()
        return f

    def sync(self, tool):
        """Show tool in use: its group's button holds it and is checked."""
        g = TOOLS[tool][0]
        self.current[g] = tool
        for group, b in self.buttons.items():
            key = self.current[group]
            b.setIcon(tool_icon(key))
            b.setToolTip(tip(key) + (tr("\n按住、右鍵或點右下角：更多工具") if b.many else ""))
            b.setEnabled(any(t[4] for t in dict(GROUPS)[group]))
            b.setChecked(group == g)


def next_in_group(tool):
    """The tool after `tool` in its group that works (pressing its key again)."""
    g = TOOLS[tool][0]
    keys = [t[0] for t in dict(GROUPS)[g] if t[4]]
    return keys[(keys.index(tool) + 1) % len(keys)] if tool in keys else tool
