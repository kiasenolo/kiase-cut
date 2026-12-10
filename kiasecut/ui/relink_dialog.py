"""素材找不到: the files a project names that are not there, one row each, to be found again
(relink.py). A file picked by hand brings along the others that can be told from it (beside
it, or moved the same way); 在資料夾中尋找 looks a whole folder through by file name. Nothing
changes until 確定: the window only gathers {old path: new path} (self.found)."""
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics, QPainter
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel,
                               QMessageBox, QProgressDialog, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout,
                               QWidget)

from .. import library, project, relink
from ..i18n import N_, tr

DONT_OPEN = 2                    # exec(): the user would rather not open the project
OK_COLOR, GONE_COLOR, WARN_COLOR, DIM = "#6fbf73", "#ff6b6b", "#e0a040", "#9a9aa0"
KIND_TITLES = {"image": N_("圖片"), "video": N_("影片"), "audio": N_("音訊"), "other": N_("檔案")}
HOW = {"manual": N_("手動指定"), "auto": N_("自動找到"), "search": N_("搜尋找到")}
TIP_USES = 15                    # clips named in a row's tooltip


class PathLabel(QLabel):
    """One line of text cut in the middle to the width it gets: a path's start and file name
    both stay readable, and a long one never widens the window."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setTextFormat(Qt.PlainText)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setPen(self.palette().color(self.foregroundRole()))
        r = self.contentsRect()
        p.drawText(r, Qt.AlignLeft | Qt.AlignVCenter, QFontMetrics(self.font()).elidedText(self.text(), Qt.ElideMiddle, r.width()))

    def say(self, text, color, tip=""):
        self.setStyleSheet(f"color: {color};")
        self.setText(text)
        self.setToolTip(tip or text)


def _clock(us):
    s = us / 1_000_000
    return f"{int(s // 60)}:{s % 60:04.1f}"


def where_used(proj, entry):
    """(the short account of where a missing file is used, the clips by name for a tooltip)."""
    parts = []
    if entry["clips"]:
        parts.append(tr("時間軸 {n} 個片段").format(n=len(entry["clips"])))
    if entry["library"]:
        parts.append(tr("素材庫"))
    if entry["vfx"] and not entry["clips"]:
        parts.append("VFX Node")
    if entry.get("mix"):
        parts.append(tr("混音台的聲音效果"))
    comps = proj.get("compounds") or {}
    lines = [f"{(comps.get(home) or {}).get('name') or tr('複合片段')} · {_clock(c['start_us'])} · {c.get('name') or c['type']}"
             for home, c in sorted(entry["clips"], key=lambda u: (str(u[0]), u[1]["start_us"]))[:TIP_USES]]
    if len(entry["clips"]) > TIP_USES:
        lines.append("…")
    return tr("、").join(parts), "\n".join(lines)


class Row(QFrame):
    def __init__(self, dialog, entry):
        super().__init__()
        self.entry = entry
        self.setFrameShape(QFrame.StyledPanel)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 6)
        self.mark = QLabel()
        self.mark.setFixedWidth(18)
        self.mark.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        lay.addWidget(self.mark)
        mid = QVBoxLayout()
        mid.setSpacing(2)
        top = QHBoxLayout()
        name = QLabel(entry["name"])
        name.setTextFormat(Qt.PlainText)
        f = name.font()
        f.setBold(True)
        name.setFont(f)
        top.addWidget(name)
        used, tip = where_used(dialog.proj, entry)
        self.used = QLabel(f"{tr(KIND_TITLES[entry['kind']])} · {used}")
        self.used.setStyleSheet(f"color: {DIM};")
        self.used.setToolTip(tip)
        top.addSpacing(10)
        top.addWidget(self.used)
        top.addStretch(1)
        mid.addLayout(top)
        self.line = PathLabel()
        mid.addWidget(self.line)
        self.note = PathLabel()
        self.note.hide()
        mid.addWidget(self.note)
        lay.addLayout(mid, 1)
        self.pick = QPushButton()
        self.pick.clicked.connect(lambda: dialog.pick(entry["path"]))
        lay.addWidget(self.pick)
        self.clear = QPushButton("✕")
        self.clear.setFixedWidth(30)
        self.clear.setToolTip(tr("取消這個指定"))
        self.clear.clicked.connect(lambda: dialog.forget(entry["path"]))
        keep = self.clear.sizePolicy()
        keep.setRetainSizeWhenHidden(True)
        self.clear.setSizePolicy(keep)
        lay.addWidget(self.clear)
        self.show_found(None, None, "")

    def show_found(self, new, how, warning):
        old = self.entry["path"]
        self.mark.setText("✔" if new else "✖")
        self.mark.setStyleSheet(f"color: {OK_COLOR if new else GONE_COLOR}; font-weight: bold;")
        if new:
            self.line.say(tr("{how}：{path}").format(how=tr(HOW[how]), path=new), OK_COLOR,
                          tr("原本：{path}").format(path=old) + "\n" + new)
        else:
            self.line.say(tr("原本：{path}").format(path=old), DIM, old)
        self.note.setVisible(bool(warning))
        if warning:
            self.note.say(warning, WARN_COLOR)
        self.pick.setText(tr("重新選擇…") if new else tr("指定檔案…"))
        self.clear.setVisible(bool(new))


class RelinkDialog(QDialog):
    """exec(): Accepted (take self.found, self.infos and self.copy()), Rejected (leave
    them all as they are) or DONT_OPEN (only with opening=True)."""

    def __init__(self, parent, proj, gone, opening=False, can_copy=True, copy=False, probe=library.probe, focus=None):
        super().__init__(parent)
        self.proj, self.opening, self.probe = proj, opening, probe
        self.found, self.infos = {}, {}          # old -> new; new -> probe (files of another name)
        self.how, self.warnings = {}, {}
        self.last_dir = ""
        self.setWindowTitle(tr("素材找不到"))
        lay = QVBoxLayout(self)
        self.summary = QLabel()
        f = self.summary.font()
        f.setBold(True)
        self.summary.setFont(f)
        lay.addWidget(self.summary)
        hint = QLabel(tr("指定其中一個檔案後，能從它推知位置的其他檔案會一起連上。沒找到的可以先跳過，之後從「編輯 → 重新連結素材…」再處理。"))
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color: {DIM};")
        lay.addWidget(hint)
        body = QWidget()
        rows = QVBoxLayout(body)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(4)
        self.rows = {}
        for e in relink.entries(proj, gone):
            row = self.rows[e["path"]] = Row(self, e)
            rows.addWidget(row)
        rows.addStretch(1)
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.area.setWidget(body)
        lay.addWidget(self.area, 1)
        self.said = QLabel()                     # what the last search or pick brought
        self.said.setWordWrap(True)
        lay.addWidget(self.said)
        tools = QHBoxLayout()
        self.search_btn = QPushButton(tr("在資料夾中尋找…"))
        self.search_btn.clicked.connect(self.search_folder)
        tools.addWidget(self.search_btn)
        tools.addStretch(1)
        self.copy_box = QCheckBox(tr("把找到的檔案複製到專案的 Media 資料夾"))
        self.copy_box.setChecked(bool(copy))
        self.copy_box.setVisible(can_copy)
        self.can_copy = can_copy
        tools.addWidget(self.copy_box)
        lay.addLayout(tools)
        bottom = QHBoxLayout()
        if opening:
            back = QPushButton(tr("不開啟專案"))
            back.clicked.connect(lambda: self.done(DONT_OPEN))
            bottom.addWidget(back)
        bottom.addStretch(1)
        self.skip = QPushButton(tr("先跳過") if opening else tr("取消"))
        self.skip.clicked.connect(self.reject)
        bottom.addWidget(self.skip)
        self.ok = QPushButton(tr("確定"))
        self.ok.clicked.connect(self.accept)
        bottom.addWidget(self.ok)
        lay.addLayout(bottom)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)              # (Enter never picks a file or leaves by chance)
        self.ok.setDefault(True)
        self.resize(780, max(360, min(640, 220 + 66 * len(self.rows))))
        self.refresh()
        if focus in self.rows:
            row = self.rows[focus]
            body.adjustSize()
            self.area.ensureWidgetVisible(row)
            row.pick.setFocus()

    def copy(self):
        return self.can_copy and self.copy_box.isChecked()

    def unfound(self):
        return [old for old in self.rows if old not in self.found]

    def refresh(self):
        for old, row in self.rows.items():
            row.show_found(self.found.get(old), self.how.get(old), self.warnings.get(old, ""))
        n, m = len(self.rows), len(self.found)
        self.summary.setText(tr("{n} 個素材檔案找不到，已找到 {m} 個").format(n=n, m=m))
        self.search_btn.setEnabled(m < n)
        self.ok.setEnabled(m > 0)

    def _set(self, old, new, how):
        self.found[old], self.how[old] = new, how
        self.warnings.pop(old, None)

    def forget(self, old):
        new = self.found.pop(old, None)
        self.how.pop(old, None)
        self.warnings.pop(old, None)
        if new not in self.found.values():
            self.infos.pop(new, None)
        self.said.setText("")
        self.refresh()

    def ask_file(self, old):
        """The file the user picks to stand for old, or "" (a test answers here)."""
        name = os.path.basename(library.slash(old))
        start = self.last_dir or os.path.dirname(old)
        while start and not os.path.isdir(start) and os.path.dirname(start) != start:
            start = os.path.dirname(start)
        exts = " ".join("*" + x for x in sorted(relink.accepted(old)))
        fn, _ = QFileDialog.getOpenFileName(self, tr("指定「{name}」的檔案").format(name=name), start if os.path.isdir(start) else "",
                                            tr("可用的檔案（{exts}）").format(exts=exts))
        return fn

    def pick(self, old):
        fn = self.ask_file(old)
        if fn:
            self.take(old, fn)

    def take(self, old, fn):
        """fn stands for old, and brings along the others that can be told from it."""
        new = library.norm(fn)
        if os.path.splitext(new)[1].lower() not in relink.accepted(old):
            QMessageBox.warning(self, tr("類型不符"), tr("這個檔案的類型和原本的素材不同，無法代替它。"))
            return False
        entry = self.rows[old].entry
        warning = ""
        if os.path.basename(new).lower() != os.path.basename(library.slash(old)).lower() and entry["kind"] != "other":
            try:                                 # another file: its own size and length are read
                info = self.probe(new)
            except Exception as exc:
                QMessageBox.warning(self, tr("無法讀取"), f"{new}\n{exc}")
                return False
            self.infos[new] = info
            was, now = entry["duration_us"], info.get("duration_us")
            if was and now and now < was - 100_000:
                warning = tr("新檔案（{now}）比原本的（{was}）短，超出的部分會沒有畫面或聲音。").format(now=_clock(now), was=_clock(was))
        self.last_dir = os.path.dirname(new)
        self._set(old, new, "manual")
        if warning:
            self.warnings[old] = warning
        along = relink.nearby(old, new, self.unfound())
        for other, hit in along.items():
            self._set(other, hit, "auto")
        self.said.setText(tr("另外自動找到 {n} 個素材。").format(n=len(along)) if along else "")
        self.refresh()
        return True

    def ask_folder(self):
        return QFileDialog.getExistingDirectory(self, tr("選擇素材所在的資料夾"), self.last_dir)

    def search_folder(self):
        folder = self.ask_folder()
        if not folder:
            return
        self.last_dir = folder
        prog = QProgressDialog(tr("正在尋找素材…"), tr("停止"), 0, 0, self)
        prog.setWindowTitle(tr("素材找不到"))
        prog.setWindowModality(Qt.WindowModal)
        prog.setMinimumDuration(400)
        walked = [0]

        def tick(d):
            walked[0] += 1
            if walked[0] % 20 == 1:
                prog.setLabelText(tr("正在尋找素材…") + "\n" + library.slash(d)[-70:])
                prog.setValue(0)
                QApplication.processEvents()
            return not prog.wasCanceled()
        try:
            hits = relink.search(folder, self.unfound(), tick)
        finally:
            prog.close()
            prog.deleteLater()
        for old, new in hits.items():
            self._set(old, new, "search")
        left = len(self.unfound())
        self.said.setText(tr("在這個資料夾裡找到 {n} 個素材，還有 {left} 個沒找到。").format(n=len(hits), left=left) if hits
                          else tr("這個資料夾裡沒有找到同名的檔案。"))
        self.refresh()
