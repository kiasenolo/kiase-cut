"""轉場's own panel in the inspector (transitions.py): what shows while a transition's block is picked on the timeline -
its length, where the overlap lies, how the sound crosses, and the transition's parameters as this junction's own values
(plain values: a transition's parameters take no keyframes)."""
from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QCheckBox, QFormLayout, QHBoxLayout, QLineEdit, QPushButton, QWidget

from .. import components, transitions
from ..i18n import tr
from .colorpick import hex_of, pick_color, qcolor, rgba
from .inspector import ComboBox, SpinBox, section
from .mediapick import pick_button

US = 1_000_000


def aligns():
    return (("center", tr("以接點為中心")), ("end", tr("在接點前結束")), ("start", tr("從接點開始")))


def fades():
    return (("power", tr("等功率")), ("linear", tr("線性")), ("off", tr("關閉", "transition")))


class TransitionPanel(QWidget):
    lengthChosen = Signal(str, int)              # the clip whose transition it is, the overlap's length (us)
    alignChosen = Signal(str, str)               # that clip, "center" | "end" | "start"
    fadeChosen = Signal(str, str)                # that clip, "power" | "linear" | "off"
    paramChosen = Signal(str, str, object)       # that clip, parameter id, its value (None: the transition's own)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.clip_id = None
        self.shape = None                        # what the rows were built for: the transition and its parameters
        self.widgets = {}
        self.form = QFormLayout(self)
        self.form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.hide()

    def show_join(self, j, comp, fps):
        """Show the transition of Join j (comp: its compound), or nothing (j None)."""
        if j is None or comp is None:
            self.clip_id = None
            self.hide()
            return
        self.clip_id = j.b["id"]
        params = components.params(comp)
        shape = (j.tr.get("id"), comp.get("name"), tuple((p["id"], p["kind"], p["name"]) for p in params))
        if shape != self.shape:
            self.shape = shape
            self._build(comp, params)
        w = self.widgets
        w["length"].blockSignals(True)
        w["length"].setSingleStep(1.0 / (fps or 30.0))
        w["length"].setValue((j.hi - j.lo) / US)
        w["length"].blockSignals(False)
        for key, value, choices in (("align", j.tr.get("align", "center"), aligns()),
                                    ("fade", (j.tr.get("sound") or {}).get("fade", "power"), fades())):
            w[key].blockSignals(True)
            w[key].setCurrentIndex(next((i for i, (k, _t) in enumerate(choices) if k == value), 0))
            w[key].blockSignals(False)
        own = j.tr.get("params") or {}
        index = components.layer_index(comp)
        for p in params:
            v = own[p["id"]] if p["id"] in own else components.default(comp, p, index)
            wid = w.get(("param", p["id"]))
            if wid is None:
                continue
            wid.blockSignals(True)
            if p["kind"] == "color":
                col = QColor.fromRgbF(*[min(1.0, max(0.0, float(x))) for x in v[:4]]) if isinstance(v, (list, tuple)) else qcolor(v)
                wid.setText(hex_of(col))
                wid.setStyleSheet(f"background: {col.name()}; color: {'#000' if col.lightness() > 140 else '#fff'};")
            elif p["kind"] == "number":
                wid.setValue(float(v or 0.0))
            elif p["kind"] == "visible":
                wid.setChecked(bool(v))
            else:
                if wid.text() != str(v or ""):
                    wid.setText(str(v or ""))
            wid.blockSignals(False)
            w[("reset", p["id"])].setEnabled(p["id"] in own)
        self.show()

    def _build(self, comp, params):
        while self.form.rowCount():
            self.form.removeRow(0)
        w = self.widgets = {}
        self.form.addRow(section(tr(comp.get("name") or tr("轉場"), "transition")))
        length = SpinBox()
        length.setDecimals(2)
        length.setRange(transitions.MIN_US / US, 600.0)
        length.setSuffix(tr(" 秒"))
        length.edited.connect(lambda v: self.clip_id and self.lengthChosen.emit(self.clip_id, int(round(v * US))))
        w["length"] = length
        self.form.addRow(tr("長度"), length)
        for key, label, choices, signal in (("align", tr("對齊", "transition"), aligns(), self.alignChosen),
                                            ("fade", tr("聲音交叉淡化"), fades(), self.fadeChosen)):
            box = ComboBox()
            for k, text in choices:
                box.addItem(text, k)
            box.activated.connect(lambda i, box=box, signal=signal: self.clip_id and signal.emit(self.clip_id, box.itemData(i)))
            w[key] = box
            self.form.addRow(label, box)
        for p in params:
            pid, kind = p["id"], p["kind"]
            row = QWidget()
            lay = QHBoxLayout(row)
            lay.setContentsMargins(0, 0, 0, 0)
            if kind == "color":
                wid = QPushButton()
                wid.clicked.connect(lambda _=False, p=p: self._pick_color(p))
            elif kind == "number":
                wid = SpinBox()
                wid.setDecimals(3)
                wid.setRange(-1e6, 1e6)
                wid.edited.connect(lambda v, pid=pid: self._set(pid, float(v)))
            elif kind == "visible":
                wid = QCheckBox(tr("顯示"))
                wid.clicked.connect(lambda on, pid=pid: self._set(pid, bool(on)))
            else:
                wid = QLineEdit()
                wid.editingFinished.connect(lambda wid=wid, pid=pid: self._set(pid, wid.text()))
            lay.addWidget(wid, 1)
            if kind == "image":
                lay.addWidget(pick_button(("image",), lambda path, pid=pid: self._set(pid, path)))
            reset = QPushButton("↺")
            reset.setFixedWidth(26)
            reset.setToolTip(tr("回到轉場本身的值"))
            reset.clicked.connect(lambda _=False, pid=pid: self._set(pid, None))
            lay.addWidget(reset)
            w[("param", pid)], w[("reset", pid)] = wid, reset
            self.form.addRow(tr(p["name"], "transition"), row)

    def _set(self, pid, value):
        if self.clip_id:
            self.paramChosen.emit(self.clip_id, pid, value)

    def _pick_color(self, p):
        wid = self.widgets[("param", p["id"])]
        col = pick_color(self, qcolor(wid.text()), p["name"], anchor=wid)
        if col is not None:
            self._set(p["id"], rgba(col))
