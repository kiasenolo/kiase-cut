"""The home tab (the top bar's ⌂): 新增 / 開啟 and the recent files, each with its preview.png (Lunacy's home page). It
covers the stage while it is in front; the documents stay open behind it."""
import os

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QListWidget, QListWidgetItem, QMenu, QPushButton, QVBoxLayout, QWidget

from kiasecut import theme
from kiasecut.i18n import tr

from . import kdesign, prefs

THUMB = QSize(200, 140)
ROLE_PATH = Qt.UserRole


class Home(QWidget):
    newRequested = Signal()
    openRequested = Signal()            # 開啟…: a file dialog
    fileChosen = Signal(str)            # a recent file

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("home")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(48, 36, 48, 36)
        lay.setSpacing(20)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.new_btn = QPushButton(tr("新增"))
        self.open_btn = QPushButton(tr("開啟…"))
        for b, sig in ((self.new_btn, self.newRequested), (self.open_btn, self.openRequested)):
            b.setMinimumSize(96, 32)
            b.clicked.connect(sig)
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.files = ls = QListWidget()
        ls.setObjectName("home_files")
        ls.setViewMode(QListWidget.IconMode)
        ls.setResizeMode(QListWidget.Adjust)
        ls.setMovement(QListWidget.Static)
        ls.setIconSize(THUMB)
        ls.setGridSize(QSize(THUMB.width() + 24, THUMB.height() + 44))
        ls.setWordWrap(False)
        ls.setTextElideMode(Qt.ElideMiddle)
        ls.setFrameShape(QListWidget.NoFrame)
        ls.setContextMenuPolicy(Qt.CustomContextMenu)
        ls.itemActivated.connect(self._chosen)
        ls.itemClicked.connect(self._chosen)
        ls.customContextMenuRequested.connect(self._menu)
        lay.addWidget(ls, 1)
        self.restyle()

    def restyle(self):
        self.setStyleSheet(theme.sheet(
            "#home_files { background: transparent; border: none; }"
            "#home_files::item { border: 1px solid transparent; border-radius: 0; padding: 4px; }"
            "#home_files::item:hover, #home_files::item:selected { border: 1px solid @frame; background: @panel_alt; color: @text; }"
            "#home QPushButton { border-radius: 0; }"))

    def paintEvent(self, e):
        QPainter(self).fillRect(self.rect(), theme.q("window"))

    def refresh(self):
        """The recent files as they are now (prefs.recent): the ones still there, each with its preview."""
        self.files.clear()
        for path in prefs.recent():
            if not os.path.isfile(path):
                continue
            it = QListWidgetItem(kdesign.name_of(path))
            it.setData(ROLE_PATH, path)
            it.setToolTip(path)
            it.setIcon(QIcon(self._thumb(path)))
            self.files.addItem(it)

    @staticmethod
    def _thumb(path):
        pix = QPixmap(THUMB)
        pix.fill(Qt.transparent)
        data = kdesign.read_preview(path)
        img = QPixmap()
        if data and img.loadFromData(data):
            img = img.scaled(THUMB, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            p = QPainter(pix)
            p.drawPixmap((THUMB.width() - img.width()) // 2, (THUMB.height() - img.height()) // 2, img)
            p.end()
        return pix

    def paths(self):
        return [self.files.item(i).data(ROLE_PATH) for i in range(self.files.count())]

    def _chosen(self, it):
        self.fileChosen.emit(it.data(ROLE_PATH))

    def _menu(self, pos):
        it = self.files.itemAt(pos)
        if it is None:
            return
        m = QMenu(self)
        m.addAction(tr("從清單移除"), lambda: self.forget(it.data(ROLE_PATH)))
        m.exec(self.files.viewport().mapToGlobal(pos))

    def forget(self, path):
        prefs.forget_recent(path)
        self.refresh()
