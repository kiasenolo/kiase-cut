"""舊專案會變的地方: a project saved by an older KiaseCut is gone through when it is opened (kiasecut/olderlook.py), and what may look or
sound different now is listed, each with where it is; a click goes there. The volume the sound had in the preview can be kept. A project
with nothing of it says nothing. The files are looked at on a thread; the list comes when that is known."""
import copy
import threading
import time

import shiboken6
from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QAbstractItemView, QApplication, QCheckBox, QDialog, QLabel, QTreeWidget, QTreeWidgetItem, QVBoxLayout

from .. import olderlook, project
from ..i18n import N_, tr

KEEP = N_("保持以前預覽的音量")
LATER_MS = 300                                       # the list waits while a question is open: it is asked so often whether that is over
AT_ONCE_S = 0.008                                    # a project is gone through so long at a time


class OlderProject(QObject):
    _looked = Signal(object, list, int)              # (the thread to the window's: which look it was, what is so, the files that are not there)

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.look = None                             # which project is looked at (its undo makes other objects of the same one)
        self.rows, self.gone, self.begins = [], 0, {}        # begins: compound id -> where it begins on the level it is seen in (a group's)
        self.volumes = {}                            # {(compound id, clip id): (as it was opened, as it sounded before)}
        self.dialog = None
        self._looked.connect(self._came)

    def opened(self):
        """Another project is open."""
        self.rows, self.gone, self.volumes, self.begins = [], 0, {}, {}
        if self.dialog is not None:
            self.dialog.close()
        was = project.loaded_version(self.win.proj)
        self.look = object()
        if was is not None and was < max(olderlook.UNTIL.values()):
            clips = olderlook.clips_of(self.win.proj)
            self.begins = {kid: at for kid, _c, _size, at in clips}
            self._go(self.look, olderlook.found(self.win.proj, was, clips), [])

    def _go(self, look, clips, rows):
        """A little of the project gone through, and the rest after what the window has to do."""
        if look is not self.look or self.win.proj is None:
            return
        end = time.monotonic() + AT_ONCE_S
        for got in clips:
            rows += got
            if time.monotonic() > end:
                QTimer.singleShot(0, self, lambda: self._go(look, clips, rows))
                return
        if any(r.path for r in rows):
            threading.Thread(target=self._work, args=(look, rows), name="older project", daemon=True).start()
        else:
            self._came(look, rows, 0)

    def _work(self, look, rows):
        rows, gone = olderlook.looked(rows)
        if shiboken6.isValid(self):
            try:
                self._looked.emit(look, rows, gone)
            except RuntimeError:                     # (the window is gone)
                pass

    def _clips(self):
        """{(compound id, clip id): clip} of the project as it is."""
        return {(kid, c["id"]): c for kid, comp in self.win.proj["compounds"].items() for t in project.all_tracks(comp["tracks"], inline=False)
                for c in t["clips"]}

    def _came(self, look, rows, gone):
        if look is not self.look or self.win.proj is None or not rows:
            return
        if QApplication.activeModalWidget() is not None:
            QTimer.singleShot(LATER_MS, self, lambda: self._came(look, rows, gone))
            return
        clips = self._clips()
        self.rows, self.gone = [r for r in rows if (r.kid, r.cid) in clips], gone
        for r in self.rows:
            if r.kind == olderlook.SOUND:
                was = copy.deepcopy(clips[r.kid, r.cid].get("volume"))
                if was is not None and (quiet := olderlook.quieter(was, r.level)) != was:
                    self.volumes[r.kid, r.cid] = was, quiet
        if self.rows:
            self.show()

    # -- the volume -----------------------------------------------------------------------------------
    def kept(self):
        """The clips that have the volume they sounded with before."""
        clips = self._clips()
        return [k for k, (_was, quiet) in self.volumes.items() if k in clips and clips[k].get("volume") == quiet]

    def keep(self, on):
        """Turn the clips down to what they sounded like, or back; one whose volume was changed since stays."""
        clips = self._clips()
        wanted = {k: v[on] for k, v in self.volumes.items() if k in clips and clips[k].get("volume") == v[not on]}
        if wanted:
            with self.win.page_rules.allowed():      # (clips all over the project)
                self.win.apply_root(KEEP, lambda root: olderlook.put_volume(root, wanted))
        self.changed()

    # -- the list -------------------------------------------------------------------------------------
    def changed(self):
        """The project changed: the list shows it."""
        if self.dialog is not None:
            self.dialog.fill()

    def show(self):
        if self.dialog is None:
            self.dialog = OlderDialog(self)
            self.dialog.finished.connect(self._closed)
        self.dialog.fill()
        self.dialog.show()
        self.dialog.raise_()

    def _closed(self):
        self.dialog.deleteLater()
        self.dialog = None


class OlderDialog(QDialog):
    def __init__(self, control):
        super().__init__(control.win)
        self.control = control
        self.setAttribute(Qt.WA_ShowWithoutActivating)          # (it comes by itself, perhaps while something is typed)
        self.setWindowTitle(tr("舊專案會變的地方"))
        self.resize(640, 360)
        lay = QVBoxLayout(self)
        self.list = QTreeWidget()
        self.list.setHeaderLabels([tr("片段"), tr("所在"), tr("時間"), tr("會變的地方")])
        self.list.setRootIsDecorated(False)
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list.itemClicked.connect(lambda it, _col: control.win.uprights.go_to(*it.data(0, Qt.UserRole)))
        lay.addWidget(self.list, 1)
        self.gone = QLabel()
        lay.addWidget(self.gone)
        self.keep = QCheckBox(tr(KEEP))
        self.keep.setToolTip(tr("只影響多聲道的片段。用 MLT 匯出時以前就是大聲的，勾了會比以前小聲"))
        self.keep.clicked.connect(lambda on: control.keep(bool(on)))
        lay.addWidget(self.keep)

    def fill(self):
        control = self.control
        clips = control._clips()
        rows = [(r, clips[r.kid, r.cid]) for r in control.rows if (r.kid, r.cid) in clips]
        at = self.list.currentIndex().row()
        self.list.clear()
        for r, c in rows:
            s = max(0, c["start_us"] + control.begins.get(r.kid, 0)) / 1_000_000
            it = QTreeWidgetItem([project.clip_name(c), control.win.proj["compounds"][r.kid].get("name") or "", f"{int(s // 60)}:{s % 60:05.2f}",
                                  tr(olderlook.WHY[r.kind])])
            it.setData(0, Qt.UserRole, (r.kid, r.cid))
            self.list.addTopLevelItem(it)
        if 0 <= at < len(rows):
            self.list.setCurrentItem(self.list.topLevelItem(at))
        for col in range(3):
            self.list.resizeColumnToContents(col)
        self.gone.setText(tr("{n} 個檔案找不到，沒有檢查").format(n=control.gone))
        self.gone.setVisible(bool(control.gone))
        self.keep.setVisible(bool(control.volumes))
        self.keep.setChecked(bool(control.kept()))
