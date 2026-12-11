"""The colour picker, Lunacy's: a popup from a swatch.

    [■ solid][▤ linear][◎ radial][◴ angular][◇ diamond][▣ image]        [💧][×]
    ┌──────── saturation / value ────────┐
    └────────────────────────────────────┘
    [滴管]  ═════ hue ═════
            ▒▒▒▒ opacity ▒▒▒▒
    [Hex ⌄] [ff8800      ] [100 %]
    [ 建立顏色變數 ]

KiaseCut's own picker (ui/colorpick.py ColorPopup) is a fixed layout (a row of preset colours, the recent ones, the square
with an upright hue strip, alpha, hex) with no fill types, and its hue strip only stands upright (_Field "h"), so this is a
popup of its own (inside the window: cards.Floating). It reuses colorpick._Field for the saturation / value square (it only asks pop.h / s / v / color()) and
colorpick._checker for the opacity slider's checkerboard (WALLS.md #16).

Fill types map onto a built-in asset's fill_type / fill_gtype (assets.PAINT_TYPES, GRADIENT_TYPES): solid, linear, radial
and image exist; angular and diamond do not (disabled). 建立顏色變數 makes a colour of the 全局參數架 (edit.add_rack_param).
"""
from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QComboBox, QHBoxLayout, QLineEdit, QPushButton, QSpinBox, QToolButton,
                               QVBoxLayout, QWidget)

from kiasecut.i18n import N_, tr
from kiasecut.ui.colorpick import _checker, _Field

from .cards import Floating, drawn_icon

TYPES = (("solid", N_("純色"), True), ("linear", N_("線性漸變"), True), ("radial", N_("放射漸變"), True),
         ("angular", N_("角度漸變（KiaseCut 沒有）"), False), ("diamond", N_("菱形漸變（KiaseCut 沒有）"), False),
         ("image", N_("圖片"), True))
FORMATS = ("Hex", "RGB", "HSL", "HSB")
WIDTH = 248                                     # (the square, the sliders' row and every other row: one width)
DROPPER = 26


class _Slider(QWidget):
    """A flat slider: hue (kind "h") or opacity ("a"), lying."""
    moved = Signal()

    def __init__(self, pop, kind):
        super().__init__()
        self.pop, self.kind = pop, kind
        self.setFixedHeight(12)
        self.setFixedWidth(WIDTH - DROPPER - 6)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, _e):
        p = QPainter(self)
        r = QRectF(self.rect())
        g = QLinearGradient(0, 0, self.width(), 0)
        if self.kind == "h":
            for k in range(7):
                g.setColorAt(k / 6, QColor.fromHsvF(min(k / 6, 0.9999), 1, 1))
            x = self.pop.h
        else:
            _checker(p, r, 4)
            c = self.pop.color()
            g.setColorAt(0, QColor(c.red(), c.green(), c.blue(), 0))
            g.setColorAt(1, QColor(c.red(), c.green(), c.blue(), 255))
            x = self.pop.a
        p.fillRect(r, g)
        p.setRenderHint(QPainter.Antialiasing)
        cx = 6 + x * (self.width() - 12)
        p.setPen(QPen(QColor("#000000"), 2.5))
        p.drawEllipse(QPointF(cx, self.height() / 2), 5, 5)
        p.setPen(QPen(QColor("#ffffff"), 1.5))
        p.drawEllipse(QPointF(cx, self.height() / 2), 5, 5)

    def _at(self, e):
        f = min(max((e.position().x() - 6) / max(1, self.width() - 12), 0.0), 1.0)
        if self.kind == "h":
            self.pop.h = min(f, 0.9999)
        else:
            self.pop.a = f
        self.moved.emit()

    def mousePressEvent(self, e):
        self._at(e)

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton:
            self._at(e)


class ColorPicker(Floating):
    """changed(QColor) as it is moved; typeChosen(str) for a fill type; variableRequested(QColor) for 建立顏色變數."""
    changed = Signal(QColor)
    typeChosen = Signal(str)
    variableRequested = Signal(QColor)

    def __init__(self, color, anchor, alpha=True, fill_type="solid", types=True):
        super().__init__(anchor, "colorpicker")
        c = QColor(color)
        self.h, self.s, self.v, self.a = max(0.0, c.hsvHueF()), c.hsvSaturationF(), c.valueF(), c.alphaF()
        self.alpha = alpha
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 10)
        self.setFixedWidth(WIDTH + 20 + 2)
        lay.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(2)
        self.types = {}
        for key, name, works in TYPES:
            b = QToolButton()
            b.setIcon(drawn_icon(key))
            b.setAutoRaise(True)
            b.setCheckable(True)
            b.setChecked(key == fill_type)
            b.setToolTip(tr(name))
            b.setEnabled(works and types)
            b.clicked.connect(lambda _=False, k=key: self._type(k))
            top.addWidget(b)
            self.types[key] = b
        top.addStretch(1)
        drop = QToolButton()
        drop.setIcon(drawn_icon("drop"))
        drop.setAutoRaise(True)
        drop.setToolTip(tr("滴管：從畫面上取一個顏色"))
        drop.clicked.connect(self.start_dropper)
        top.addWidget(drop)
        close = QToolButton()
        close.setIcon(drawn_icon("close"))
        close.setAutoRaise(True)
        close.clicked.connect(self.close)
        top.addWidget(close)
        lay.addLayout(top)
        self.sv = _Field(self, "sv", QSize(WIDTH, 150))
        self.sv.moved.connect(self._moved)
        lay.addWidget(self.sv)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.dropper = QToolButton()
        self.dropper.setFixedSize(DROPPER, DROPPER)
        self.dropper.setIcon(drawn_icon("drop"))
        self.dropper.setToolTip(tr("滴管"))
        self.dropper.clicked.connect(self.start_dropper)
        row.addWidget(self.dropper)
        bars = QVBoxLayout()
        bars.setSpacing(6)
        self.hue = _Slider(self, "h")
        self.hue.moved.connect(self._moved)
        bars.addWidget(self.hue)
        self.op = _Slider(self, "a")
        self.op.moved.connect(self._moved)
        self.op.setVisible(alpha)
        bars.addWidget(self.op)
        row.addLayout(bars, 1)
        lay.addLayout(row)
        row = QHBoxLayout()
        self.format = QComboBox()
        for f in FORMATS:
            self.format.addItem(f)
        self.format.activated.connect(lambda _i: self._show())
        row.addWidget(self.format)
        self.value = QLineEdit()
        self.value.editingFinished.connect(self._typed)
        row.addWidget(self.value, 1)
        self.pct = QSpinBox()
        self.pct.setRange(0, 100)
        self.pct.setSuffix(" %")
        self.pct.setButtonSymbols(QSpinBox.NoButtons)
        self.pct.setVisible(alpha)
        self.pct.valueChanged.connect(self._pct)
        row.addWidget(self.pct)
        lay.addLayout(row)
        var = QPushButton(tr("建立顏色變數"))
        var.setToolTip(tr("把這個顏色存成全局參數架的顏色變數"))
        var.clicked.connect(lambda: self.variableRequested.emit(self.color()))
        self.variable = var
        lay.addWidget(var)
        self._picking = False
        self._show()

    # -- the colour ------------------------------------------------------------------------------------
    def color(self):
        c = QColor.fromHsvF(self.h, self.s, self.v)
        c.setAlphaF(self.a if self.alpha else 1.0)
        return c

    def set_color(self, c):
        c = QColor(c)
        self.h, self.s, self.v = max(0.0, c.hsvHueF()), c.hsvSaturationF(), c.valueF()
        if self.alpha:
            self.a = c.alphaF()
        self._moved()

    def _moved(self):
        self.sv._img = None if self.sv._img_h != self.h else self.sv._img
        self._show()
        self.sv.update()
        self.hue.update()
        self.op.update()
        self.changed.emit(self.color())

    def _show(self):
        c = self.color()
        f = self.format.currentText()
        text = {"Hex": c.name()[1:], "RGB": f"{c.red()}, {c.green()}, {c.blue()}",
                "HSL": f"{max(0, c.hslHue())}, {round(c.hslSaturationF() * 100)}%, {round(c.lightnessF() * 100)}%",
                "HSB": f"{max(0, c.hsvHue())}, {round(c.hsvSaturationF() * 100)}%, {round(c.valueF() * 100)}%"}[f]
        if not self.value.hasFocus():
            self.value.setText(text)
        self.pct.blockSignals(True)
        self.pct.setValue(round(self.a * 100))
        self.pct.blockSignals(False)

    def _typed(self):
        t = self.value.text().strip()
        f = self.format.currentText()
        try:
            if f == "Hex":
                c = QColor("#" + t.lstrip("#"))
            else:
                n = [float(x.strip().rstrip("%")) for x in t.split(",")]
                c = (QColor(*[round(v) for v in n[:3]]) if f == "RGB" else
                     QColor.fromHslF(n[0] / 360, n[1] / 100, n[2] / 100) if f == "HSL" else
                     QColor.fromHsvF(n[0] / 360, n[1] / 100, n[2] / 100))
        except (ValueError, IndexError):
            return
        if c.isValid():
            c.setAlphaF(self.a)
            self.set_color(c)

    def _pct(self, v):
        self.a = v / 100
        self._moved()

    def _type(self, key):
        for k, b in self.types.items():
            b.setChecked(k == key)
        self.typeChosen.emit(key)

    # -- 滴管 ------------------------------------------------------------------------------------------
    def start_dropper(self):
        """Take a colour from the window: the next click anywhere in it (Esc: none)."""
        win = self.parentWidget()
        self._shot = win.grab().toImage()
        self._win = win
        self._picking = self._paused = True
        self.hide()
        QApplication.setOverrideCursor(QCursor(Qt.CrossCursor))

    def pick_at(self, global_pos):
        """The colour under global_pos in the window's picture (the dropper's click)."""
        p = self._win.mapFromGlobal(global_pos)
        dpr = self._shot.devicePixelRatio()
        x, y = round(p.x() * dpr), round(p.y() * dpr)
        if 0 <= x < self._shot.width() and 0 <= y < self._shot.height():
            c = QColor(self._shot.pixel(x, y))
            c.setAlphaF(self.a)
            self.set_color(c)

    def _end_dropper(self):
        self._picking = self._paused = False
        QApplication.restoreOverrideCursor()
        self.show()

    def eventFilter(self, obj, e):
        if getattr(self, "_picking", False) and e.type() == QEvent.MouseButtonPress:
            if e.button() == Qt.LeftButton:
                self.pick_at(e.globalPosition().toPoint())
            self._end_dropper()
            return True
        if getattr(self, "_picking", False) and e.type() == QEvent.KeyPress and e.key() == Qt.Key_Escape:
            self._end_dropper()
            return True
        return super().eventFilter(obj, e)


def popup(anchor, color, beside=None, **kw):
    """A ColorPicker for the widget anchor (a swatch), shown; returns it. beside: a widget (the right panel) it opens to the
    left of, never over (Lunacy's way), its top level with the anchor's; it is kept inside the window (shifted up when it
    would run past the bottom, to the anchor's right when there is no room on the left)."""
    pick = ColorPicker(color, anchor, **kw)
    pick.adjustSize()
    pick.place_beside(anchor, beside)
    return pick
