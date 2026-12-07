"""A picture of the keyboard for the 快速鍵 page, like Premiere's: every key shows the command it has (in
the colour of the command's group) for the modifiers on show (Shift / Ctrl / Alt / Win: click them on
the picture, or hold them on the real keyboard). Hover a key to read its command, click it to pick the
command, drag a command (from the list, or from another key) onto a key to give it that key."""
from functools import lru_cache

from PySide6.QtCore import QEvent, QMimeData, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QDrag, QFont, QFontMetricsF, QKeySequence, QPainter, QPen
from PySide6.QtWidgets import QApplication, QToolTip, QWidget

from .. import shortcuts
from ..i18n import tr

MIME_PREFIX = "kiasecut-key:"
MOD_NAMES = ("Meta", "Ctrl", "Alt", "Shift")
_FLAGS = {"Meta": Qt.MetaModifier, "Ctrl": Qt.ControlModifier, "Alt": Qt.AltModifier, "Shift": Qt.ShiftModifier}

_LETTERS = "QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM"


def _layout():
    """[(label, base key text or None, modifier name or None, x, y, w)] in key units."""
    cells = []

    def key(label, base, x, y, w=1.0, mod=None):
        cells.append((label, base, mod, x, y, w))

    key("Esc", "Esc", 0, 0)
    for i in range(12):
        key(f"F{i + 1}", f"F{i + 1}", 2 + i + (i // 4) * 0.5, 0)
    top = 1.4
    for i, ch in enumerate("`1234567890-="):
        key(ch, ch, i, top)
    key("⌫", "Backspace", 13, top, 2)
    key("Tab", "Tab", 0, top + 1, 1.5)
    for i, ch in enumerate(_LETTERS[0] + "[]"):
        key(ch, ch, 1.5 + i, top + 1)
    key("\\", "\\", 13.5, top + 1, 1.5)
    key("Caps", None, 0, top + 2, 1.75)
    for i, ch in enumerate(_LETTERS[1] + ";'"):
        key(ch, ch, 1.75 + i, top + 2)
    key("Enter", "Return", 12.75, top + 2, 2.25)
    key("Shift", None, 0, top + 3, 2.25, "Shift")
    for i, ch in enumerate(_LETTERS[2] + ",./"):
        key(ch, ch, 2.25 + i, top + 3)
    key("Shift", None, 12.25, top + 3, 2.75, "Shift")
    key("Ctrl", None, 0, top + 4, 1.25, "Ctrl")
    key("Win", None, 1.25, top + 4, 1.25, "Meta")
    key("Alt", None, 2.5, top + 4, 1.25, "Alt")
    key("Space", "Space", 3.75, top + 4, 6.25)
    key("Alt", None, 10, top + 4, 1.25, "Alt")
    key("Win", None, 11.25, top + 4, 1.25, "Meta")
    key("Menu", None, 12.5, top + 4, 1.25)
    key("Ctrl", None, 13.75, top + 4, 1.25, "Ctrl")
    for i, (a, b) in enumerate((("Ins", "Ins"), ("Home", "Home"), ("PgUp", "PgUp"))):
        key(a, b, 15.5 + i, top)
    for i, (a, b) in enumerate((("Del", "Del"), ("End", "End"), ("PgDn", "PgDown"))):
        key(a, b, 15.5 + i, top + 1)
    key("↑", "Up", 16.5, top + 3)
    for i, (a, b) in enumerate((("←", "Left"), ("↓", "Down"), ("→", "Right"))):
        key(a, b, 15.5 + i, top + 4)
    return cells


CELLS = _layout()
UNITS_W, UNITS_H = 18.5, 6.4
MAX_UNIT = 76.0                  # (px of one key: the picture does not grow past this)


@lru_cache(maxsize=None)
def combo(mods, base):
    """The portable key text of base with the modifiers (a tuple of names), "" when it is none."""
    return shortcuts.norm("+".join([m for m in MOD_NAMES if m in mods] + [base]))


@lru_cache(maxsize=None)
def code_of(base):
    return QKeySequence(base, QKeySequence.PortableText)[0].key()


def mods_of(key):
    """The modifier names of a portable key text."""
    seq = QKeySequence(key, QKeySequence.PortableText)
    if seq.isEmpty():
        return frozenset()
    flags = seq[0].keyboardModifiers()
    return frozenset(n for n, f in _FLAGS.items() if flags & f)


def zone_of(cell):
    """Which block of the keyboard a key is in: 0 function row, 1 main block, 2 insert/home block, 3 arrows."""
    _l, _b, _m, x, y, _w = cell
    if y < 1:
        return 0
    if x < 15:
        return 1
    return 2 if y < 4 else 3


def short(label):
    """The command's name, cut to what fits a key: no bracketed remark, no ellipsis."""
    return label.split("（")[0].split("(")[0].rstrip("…. ")


def fit_lines(text, fm, width, lines):
    """The text cut into at most `lines` lines that fit `width` (by characters, so Chinese breaks anywhere); the last ends in …
    when something did not fit."""
    out, cur = [], ""
    rest = list(text)
    while rest and len(out) < lines:
        ch = rest[0]
        if cur and fm.horizontalAdvance(cur + ch) > width:
            out.append(cur)
            cur = ""
            continue
        cur += ch
        rest.pop(0)
    if cur and len(out) < lines:
        out.append(cur)
    if rest and out:
        last = out[-1]
        while last and fm.horizontalAdvance(last + "…") > width:
            last = last[:-1]
        out[-1] = last + "…"
    return out


class KeyboardView(QWidget):
    picked = Signal(str)                    # a command id: its key was clicked
    dropped = Signal(str, str, str)         # command id, key text it was dropped on, key text it was dragged from ("")
    layer_changed = Signal()

    def __init__(self):
        super().__init__()
        self.scope = "main"
        self.index = {}                     # key text -> [command ids] of the scope
        self.any_codes = set()              # key codes some command of the scope uses with any modifiers
        self.toggled = set()
        self.held = set()
        self.selected = None
        self.hover = None
        self.drop_cell = None
        self._press = None
        self.setMinimumHeight(150)
        self.setMaximumHeight(int(MAX_UNIT * UNITS_H) + 4)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.NoFocus)
        self._colors = {}
        policy = self.sizePolicy()
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    def sizeHint(self):
        return QSize(720, self.heightForWidth(720))

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return max(150, int(min((w - 4) / UNITS_W, MAX_UNIT) * UNITS_H) + 4)

    # --- what is shown ----------------------------------------------------------------------------
    def set_data(self, scope, full):
        """Show the commands of the scope with these keys (id -> keys)."""
        self.scope = scope
        self.index, self.any_codes = {}, set()
        for cmd in shortcuts.COMMANDS:
            if cmd.scope != scope:
                continue
            for k in full.get(cmd.id, ()):
                self.index.setdefault(k, []).append(cmd.id)
                seq = QKeySequence(k, QKeySequence.PortableText)
                if not seq.isEmpty():
                    self.any_codes.add(seq[0].key())
        self.update()

    def mods(self):
        return tuple(m for m in MOD_NAMES if m in self.toggled or m in self.held)

    def set_mods(self, names):
        self.toggled = set(names)
        self.update()
        self.layer_changed.emit()

    def set_held(self, names):
        names = set(names)
        if names != self.held:
            self.held = names
            self.update()
            self.layer_changed.emit()

    def select(self, cid, follow=True):
        """Outline the command's keys; show the layer of its first key when none is on the one shown."""
        self.selected = cid
        if follow and cid:
            keys = [k for k, ids in self.index.items() if cid in ids]
            if keys and not any(combo(self.mods(), self._base_of(k)) == k for k in keys if self._base_of(k)):
                self.toggled = set(mods_of(keys[0]))
                self.layer_changed.emit()
        self.update()

    @staticmethod
    def _base_of(key):
        """The key text without its modifiers (the cell it is on), "" when the picture has none for it."""
        code = QKeySequence(key, QKeySequence.PortableText)[0].key()
        for _l, base, _m, _x, _y, _w in CELLS:
            if base and code_of(base) == code:
                return base
        return ""

    def cell_commands(self, cell):
        base = cell[1]
        return self.index.get(combo(self.mods(), base), []) if base else []

    def key_text(self, cell):
        return combo(self.mods(), cell[1]) if cell[1] else ""

    def color(self, cid):
        group = shortcuts.BY_ID[cid].group
        if group not in self._colors:
            self._colors[group] = QColor.fromHsv((len(self._colors) * 47 + 10) % 360, 120, 150)
        return self._colors[group]

    # --- geometry ---------------------------------------------------------------------------------
    def unit(self):
        return max(8.0, min((self.width() - 4) / UNITS_W, (self.height() - 4) / UNITS_H, MAX_UNIT))

    def rect_of(self, cell):
        u = self.unit()
        ox = (self.width() - UNITS_W * u) / 2
        oy = (self.height() - UNITS_H * u) / 2
        _l, _b, _m, x, y, w = cell
        gap = max(3.0, u * 0.09)
        return QRectF(ox + x * u + gap, oy + y * u + gap, w * u - 2 * gap, u - 2 * gap)

    def cell_at(self, pos):
        for cell in CELLS:
            if self.rect_of(cell).contains(QPointF(pos)):
                return cell
        return None

    # --- painting ---------------------------------------------------------------------------------
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        u = self.unit()
        small, tiny = QFont(self.font()), QFont(self.font())
        small.setPixelSize(max(6, int(u * 0.22)))
        tiny.setPixelSize(max(5, int(u * 0.19)))
        mods = set(self.mods())
        gap = max(3.0, u * 0.09)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#1d1d21"))                               # (a plate under each block: tells them apart)
        for zone in range(4):
            box = None
            for cell in CELLS:
                if zone_of(cell) == zone:
                    box = self.rect_of(cell) if box is None else box.united(self.rect_of(cell))
            p.drawRect(box.adjusted(-gap, -gap, gap, gap))
        for cell in CELLS:
            label, base, mod, _x, _y, _w = cell
            r = self.rect_of(cell)
            ids = self.cell_commands(cell)
            if mod:
                on = mod in mods
                fill = QColor("#5a78c8") if on else QColor("#38383f")
            elif ids:
                fill = self.color(ids[0])
            elif base and len(base) == 1:                          # (letters, digits, signs: lighter than the rest)
                fill = QColor("#45464e")
            else:
                fill = QColor("#2c2c32") if base else QColor("#26262b")
            if cell is self.drop_cell:
                fill = fill.lighter(150)
            elif cell is self.hover and (base or mod):
                fill = fill.lighter(125)
            p.setBrush(fill)
            p.setPen(QPen(QColor("#5a5a64"), 1))
            p.drawRect(r)
            if self.selected and self.selected in ids:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor("#ffffff"), 2))
                p.drawRect(r.adjusted(1, 1, -1, -1))
            p.setFont(small)
            p.setPen(QColor("#f2f2f4") if (ids or mod in mods and mod) else QColor("#b0b0ba"))
            p.drawText(r.adjusted(3, 1, -2, 0), Qt.AlignTop | Qt.AlignLeft, label)
            if ids:
                p.setFont(tiny)
                p.setPen(QColor("#ffffff"))
                top = r.top() + QFontMetricsF(small).height() * 0.85          # (under the key's own letter, never over it)
                fm = QFontMetricsF(tiny)
                room = max(1, int((r.bottom() - top) // (fm.height() * 0.9)))
                lines = fit_lines(short(tr(shortcuts.BY_ID[ids[0]].label)), fm, r.width() - 6, min(3, room))
                p.drawText(QRectF(r.left() + 3, top, r.width() - 6, fm.height() * len(lines) + 2),
                           Qt.AlignHCenter | Qt.AlignTop, "\n".join(lines))
            elif base and code_of(base) in self.any_codes:        # (it has commands with other modifiers)
                p.setBrush(QColor("#9a9aa6"))
                p.setPen(Qt.NoPen)
                p.drawEllipse(QPointF(r.right() - 5, r.bottom() - 5), 2, 2)

    # --- the pointer ------------------------------------------------------------------------------
    def tip(self, cell):
        ids = self.cell_commands(cell)
        if not ids:
            return ""
        key = QKeySequence(self.key_text(cell), QKeySequence.PortableText).toString(QKeySequence.NativeText)
        return "\n".join(f"{key}: {tr(shortcuts.BY_ID[c].label)}" for c in ids)

    def event(self, e):
        if e.type() == QEvent.ToolTip:
            cell = self.cell_at(e.pos())
            text = self.tip(cell) if cell else ""
            if text:
                QToolTip.showText(e.globalPos(), text, self)
            else:
                QToolTip.hideText()
            return True
        return super().event(e)

    def leaveEvent(self, e):
        self.hover = None
        self.update()
        super().leaveEvent(e)

    def mouseMoveEvent(self, e):
        cell = self.cell_at(e.position().toPoint())
        if cell is not self.hover:
            self.hover = cell
            self.update()
        if self._press and (e.buttons() & Qt.LeftButton) \
                and (e.position().toPoint() - self._press[1]).manhattanLength() >= QApplication.startDragDistance():
            cell0 = self._press[0]
            self._press = None
            ids = self.cell_commands(cell0)
            if ids:
                mime = QMimeData()
                mime.setText(f"{MIME_PREFIX}{ids[0]}\n{self.key_text(cell0)}")
                drag = QDrag(self)
                drag.setMimeData(mime)
                drag.exec(Qt.MoveAction)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            cell = self.cell_at(e.position().toPoint())
            self._press = (cell, e.position().toPoint()) if cell else None

    def mouseReleaseEvent(self, e):
        press, self._press = self._press, None
        if e.button() != Qt.LeftButton or not press or self.cell_at(e.position().toPoint()) is not press[0]:
            return
        cell = press[0]
        if cell[2]:
            self.toggled ^= {cell[2]}
            self.update()
            self.layer_changed.emit()
            return
        ids = self.cell_commands(cell)
        if ids:
            self.picked.emit(ids[0])

    # --- dropping ---------------------------------------------------------------------------------
    @staticmethod
    def parse_drop(mime):
        """(command id, key it came from) of what is dragged, or None."""
        if not mime.hasText() or not mime.text().startswith(MIME_PREFIX):
            return None
        cid, _, old = mime.text()[len(MIME_PREFIX):].partition("\n")
        return (cid, old) if cid in shortcuts.BY_ID else None

    def _target(self, e):
        got = self.parse_drop(e.mimeData())
        cell = self.cell_at(e.position().toPoint())
        if not got or not cell or not cell[1] or shortcuts.BY_ID[got[0]].scope != self.scope:
            return None, None
        return got, cell

    def dragEnterEvent(self, e):
        if self.parse_drop(e.mimeData()):
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        got, cell = self._target(e)
        if cell is not self.drop_cell:
            self.drop_cell = cell
            self.update()
        e.acceptProposedAction() if got else e.ignore()

    def dragLeaveEvent(self, e):
        self.drop_cell = None
        self.update()

    def dropEvent(self, e):
        got, cell = self._target(e)
        self.drop_cell = None
        self.update()
        if got:
            e.acceptProposedAction()
            self.dropped.emit(got[0], self.key_text(cell), got[1])
