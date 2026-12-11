"""匯出節點圖's dialog: the file, SVG or PNG, the selected nodes or the whole graph, a PNG's scale (and the
pixels it makes) and compression, and what is drawn (node_export.py's options)."""
import os
import re

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget)

from ..i18n import N_, tr
from . import node_export as nx

CHECKS = (("grid", N_("背景格線")), ("thumbs", N_("節點縮圖")), ("errors", N_("錯誤的紅框和原因")),
          ("frames", N_("框架")), ("outline", N_("選取外框")), ("text_paths", N_("文字轉成路徑")), ("simplify", N_("簡化顯示")))
SCALES = (1, 2, 4)
MAX_SCALE = 32.0
COMPRESS = (("none", N_("不壓縮（最快）")), ("fast", N_("快速")), ("normal", N_("標準")), ("small", N_("最小（較慢）")))


def parse_scale(text):
    """'2×', '1.5', '3x' -> the number; None when it is not one (or not above 0)."""
    m = re.fullmatch(r"\s*([0-9]*\.?[0-9]+)\s*[×xX]?\s*", text or "")
    if not m:
        return None
    k = float(m.group(1))
    return k if 0 < k <= MAX_SCALE else None


class NodeExportDialog(QDialog):
    def __init__(self, parent, editor, default_path, settings=None):
        """settings: what was used last time (node_export.DEFAULTS' keys; "selection" is not kept: it starts on
        the selected nodes when there are any)."""
        super().__init__(parent)
        self.editor = editor
        self.title = tr("匯出節點圖")
        self.setWindowTitle(self.title)
        st = dict(nx.DEFAULTS, **{k: v for k, v in (settings or {}).items() if k in nx.DEFAULTS})
        lay = QVBoxLayout(self)
        form = QFormLayout()
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        self.path = QLineEdit(os.path.splitext(default_path)[0] + "." + st["format"])
        browse = QPushButton(tr("瀏覽…"))
        browse.clicked.connect(self._browse)
        self.path.textChanged.connect(self._update)
        rl.addWidget(self.path, 1)
        rl.addWidget(browse)
        form.addRow(tr("檔案"), row)
        self.fmt = QComboBox()
        self.fmt.addItem("SVG", "svg")
        self.fmt.addItem("PNG", "png")
        self.fmt.setCurrentIndex(max(0, self.fmt.findData(st["format"])))
        self.fmt.currentIndexChanged.connect(self._format_changed)
        form.addRow(tr("格式"), self.fmt)
        self.range = QComboBox()
        self.range.addItem(tr("選取的節點"), True)
        self.range.addItem(tr("整張圖"), False)
        some = nx.has_selection(editor)
        self.range.model().item(0).setEnabled(some)
        self.range.setCurrentIndex(0 if some else 1)
        self.range.currentIndexChanged.connect(self._update)
        form.addRow(tr("範圍"), self.range)
        self.scale = QComboBox()
        self.scale.setEditable(True)
        for k in SCALES:
            self.scale.addItem(f"{k}×", k)
        k = float(st["scale"])
        self.scale.setCurrentText(f"{k:g}×")
        self.scale.currentTextChanged.connect(self._update)
        self.size_label = QLabel()
        srow = QWidget()
        sl = QHBoxLayout(srow)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.addWidget(self.scale)
        sl.addWidget(self.size_label, 1)
        form.addRow(tr("倍率", "nodeexport"), srow)
        self.compress = QComboBox()
        for key, text in COMPRESS:
            self.compress.addItem(tr(text), key)
        self.compress.setCurrentIndex(max(0, self.compress.findData(st["compress"])))
        form.addRow(tr("壓縮", "nodeexport"), self.compress)
        lay.addLayout(form)
        self.checks = {}
        for key, text in CHECKS:
            box = QCheckBox(tr(text))
            box.setChecked(bool(st[key]))
            box.toggled.connect(self._update)
            self.checks[key] = box
            lay.addWidget(box)
        self.bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bb.button(QDialogButtonBox.Ok).setText(tr("匯出"))
        self.bb.accepted.connect(self.accept)
        self.bb.rejected.connect(self.reject)
        lay.addWidget(self.bb)
        self._update()

    def _format_changed(self, _i):
        self.path.setText(os.path.splitext(self.path.text())[0] + "." + self.fmt.currentData())
        self._update()

    def _update(self, *_):
        png = self.fmt.currentData() == "png"
        self.scale.setEnabled(png)
        self.compress.setEnabled(png)
        self.checks["text_paths"].setEnabled(not png)
        k = parse_scale(self.scale.currentText()) if png else 1.0
        size = nx.size_of(self.editor, dict(self.options(), scale=k or 1.0))
        ok = k is not None and size is not None
        if size is None:
            self.size_label.setText("")
        elif png and max(size) > nx.MAX_SIDE:
            ok = False
            self.size_label.setText(tr("{w} × {h} 像素，太大了（每邊最多 {n} 像素）").format(w=size[0], h=size[1], n=nx.MAX_SIDE))
        else:
            self.size_label.setText(tr("{w} × {h} 像素").format(w=size[0], h=size[1]))
        self.bb.button(QDialogButtonBox.Ok).setEnabled(ok and bool(self.path.text().strip()))

    def _browse(self):
        ext = self.fmt.currentData()
        path, _ = QFileDialog.getSaveFileName(self, self.title, self.path.text(), f"{self.fmt.currentText()} (*.{ext})")
        if path:
            if not os.path.splitext(path)[1]:
                path += "." + ext
            self.path.setText(path)

    def options(self):
        """node_export's options (with "path")."""
        out = {key: box.isChecked() for key, box in self.checks.items()}
        out.update(format=self.fmt.currentData(), selection=bool(self.range.currentData()),
                   scale=parse_scale(self.scale.currentText()) or 1.0,
                   compress=self.compress.currentData(), path=self.path.text().strip())
        return out

    def remembered(self):
        """What to keep for next time."""
        return {k: v for k, v in self.options().items() if k not in ("path", "selection")}
