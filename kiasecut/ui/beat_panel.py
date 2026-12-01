"""節拍: BPM alignment of a sound clip.

With it on, the clip's beats (a grid from its BPM and the first beat's time in the sound),
split into 1, 1/2, 1/3, 1/4 or 1/6 (or thinned to every 2nd / 4th beat: BPM ÷2 / ÷4, as 180
-> 90, without changing the BPM typed in), become snap targets on the timeline: moving and
trimming clips, keyframes and the playhead land on them.
Switching it off keeps the numbers; 重置 (after asking) deletes them and switches it off.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QCheckBox, QFormLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .. import edit
from ..i18n import N_, tr
from . import ask
from .inspector import ComboBox, SpinBox, section
from .timeline import BEAT_COLORS, US

DIV_NAMES = {0.25: N_("BPM ÷4（每 4 拍）"), 0.5: N_("BPM ÷2（每 2 拍）"), 1: "1", 2: "1/2", 3: "1/3", 4: "1/4", 6: "1/6"}


class BeatPanel(QWidget):
    beatEdited = Signal(str, dict)                  # clip id, {on / bpm / offset_us / div: value}
    resetRequested = Signal(str)                    # clip id: delete its BPM settings
    advancedRequested = Signal(str)                 # clip id: open the 進階對齊編輯器

    def __init__(self, parent=None):
        super().__init__(parent)
        self.clip_id = None
        lay = QVBoxLayout(self)
        lay.addWidget(section(tr("BPM 對齊")))
        self.body = QWidget()
        form = QFormLayout(self.body)
        form.setContentsMargins(0, 0, 0, 0)
        self.on = QCheckBox(tr("啟用 BPM 對齊"))
        self.on.toggled.connect(lambda v: self._emit(on=v))
        form.addRow(self.on)
        self.bpm = SpinBox()
        self.bpm.setRange(1.0, 999.0)
        self.bpm.setDecimals(2)
        self.bpm.setSingleStep(0.1)
        self.bpm.edited.connect(lambda v: self._emit(bpm=v))
        form.addRow("BPM", self.bpm)
        self.div = ComboBox()
        for d, name in DIV_NAMES.items():
            self.div.addItem(tr(name), d)
            self.div.setItemData(self.div.count() - 1, QColor(BEAT_COLORS.get(d, BEAT_COLORS[1])), Qt.ForegroundRole)
        self.div.setToolTip(tr("每拍再分成幾格，或隔幾拍一格（BPM ÷2：180 → 90，填的 BPM 不變）；格線都會吸附"))
        self.div.currentIndexChanged.connect(lambda i: self._emit(div=self.div.itemData(i)))
        form.addRow(tr("細分", "beat"), self.div)
        legend = QLabel("　".join(f'<span style="color:{BEAT_COLORS[d]}">{tr("拍", "beat") if d == 1 else tr(name)}</span>'
                                 for d, name in DIV_NAMES.items() if d in BEAT_COLORS))
        self.meter = ComboBox()
        for n in edit.METERS:
            self.meter.addItem(tr("不分小節") if n == 0 else f"{n}/{8 if n in (6, 9, 12) else 4}", n)
        self.meter.setToolTip(tr("一小節幾拍：每小節第一拍的刻度比較長，方便看出小節的開始"))
        self.meter.currentIndexChanged.connect(lambda i: self._emit(meter=self.meter.itemData(i)))
        form.addRow(tr("拍號"), self.meter)
        legend.setToolTip(tr("片段上方刻度的顏色：格線落在拍子的哪個位置"))
        form.addRow("", legend)
        self.offset = SpinBox()
        self.offset.setRange(-3600.0, 3600.0)
        self.offset.setDecimals(3)
        self.offset.setSingleStep(0.001)
        self.offset.setSuffix(tr(" 秒"))
        self.offset.setToolTip(tr("第一拍在這段聲音裡的時間（從素材開頭算，修剪片段時拍子不會跑掉）"))
        self.offset.edited.connect(lambda v: self._emit(offset_us=v * US))
        form.addRow(tr("起頭偏移"), self.offset)
        self.period = QLabel()
        self.period.setStyleSheet("color: #8a8a90")
        form.addRow(tr("每拍", "beat"), self.period)
        self.reset = QPushButton(tr("重置", "beat"))
        self.reset.setToolTip(tr("刪除這個片段的 BPM 設定並關閉 BPM 對齊"))
        self.reset.clicked.connect(self._reset)
        self.advanced = QPushButton(tr("進階設定…"))
        self.advanced.setToolTip(tr("進階對齊編輯器（Alt+Shift+B）：看波形、調節拍線"))
        self.advanced.clicked.connect(lambda: self.clip_id and self.advancedRequested.emit(self.clip_id))
        row = QHBoxLayout()
        row.addWidget(self.reset)
        row.addWidget(self.advanced)
        form.addRow(row)
        lay.addWidget(self.body)
        lay.addStretch(1)
        self.body.hide()

    def show_clips(self, clips, _t_us=None, _fps=None):
        c = clips[0] if len(clips) == 1 and edit.has_sound(clips[0]) else None
        self.clip_id = c["id"] if c else None
        self.body.setVisible(c is not None)
        if c is None:
            return
        beat = dict(edit.BEAT_DEFAULT, **(c.get("beat") or {}))
        self.on.blockSignals(True)
        self.on.setChecked(bool(beat["on"]))
        self.on.blockSignals(False)
        for spin, v in ((self.bpm, beat["bpm"]), (self.offset, beat["offset_us"] / US)):
            if not spin.editing and abs(spin.value() - v) > 1e-9:       # (never under the user's typing)
                spin.show_value(v)
        for box, v in ((self.div, beat["div"]), (self.meter, beat["meter"])):
            i = box.findData(v)
            if i != box.currentIndex():
                box.blockSignals(True)
                box.setCurrentIndex(max(0, i))
                box.blockSignals(False)
        for w in (self.bpm, self.offset, self.div, self.meter):
            w.setEnabled(bool(beat["on"]))
        step = 60 / beat["bpm"]
        each = tr("（每格 {s} 秒）").format(s=f"{step / beat['div']:.3f}") if beat["div"] != 1 else ""
        self.period.setText(tr("{s} 秒").format(s=f"{step:.3f}") + each)
        self.reset.setEnabled("beat" in c)

    def _emit(self, **fields):
        if self.clip_id:
            self.beatEdited.emit(self.clip_id, fields)

    def _reset(self):
        if self.clip_id and ask.question(
                self, "reset_bpm", tr("重置 BPM 對齊"), tr("刪除這個片段的 BPM 和起頭偏移，並關閉 BPM 對齊？")):
            self.resetRequested.emit(self.clip_id)
