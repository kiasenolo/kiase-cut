"""The 轉場 browser's built-in page: KiaseCut's own transitions (transitions.BUILTINS), each with a picture of itself part
way through. One is dragged onto a junction of the timeline (TRANSITION_MIME carries "builtin:<key>"); a double-click asks
for it on the junction that is picked (chosen)."""
from PySide6.QtCore import QMimeData, QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QAbstractItemView, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from .. import edit, render, transitions
from ..i18n import tr
from .timeline import TRANSITION_MIME

THUMB = (96, 54)
SHOWN_AT = 0.35                    # how far through the transition its picture is
ROLE_REF = Qt.UserRole


def thumbnail(key, size=THUMB):
    """The picture of built-in transition key: two plain colours part way through it."""
    view = transitions.sample(transitions.builtin(key, edit.new_clip_id))
    return render.Renderer().render(view, round(view["fps"] * SHOWN_AT), *size)


class TransitionList(QListWidget):
    def __init__(self):
        super().__init__()
        self.setViewMode(QListWidget.IconMode)
        self.setIconSize(QSize(*THUMB))
        self.setGridSize(QSize(THUMB[0] + 18, THUMB[1] + 34))
        self.setResizeMode(QListWidget.Adjust)
        self.setMovement(QListWidget.Static)
        self.setWordWrap(True)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragOnly)
        self.setSelectionMode(QAbstractItemView.SingleSelection)

    def mimeTypes(self):
        return [TRANSITION_MIME]

    def mimeData(self, items):
        md = QMimeData()
        refs = [i.data(ROLE_REF) for i in items if i.data(ROLE_REF)]
        if refs:
            md.setData(TRANSITION_MIME, refs[0].encode("utf-8"))
        return md


class TransitionLibrary(QWidget):
    chosen = Signal(str)               # a transition reference ("builtin:<key>"): double-clicked

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        self.list = TransitionList()
        for key, (name, _make) in transitions.BUILTINS.items():
            it = QListWidgetItem(tr(name, "transition"))
            it.setData(ROLE_REF, transitions.BUILTIN + key)
            try:
                it.setIcon(QIcon(QPixmap.fromImage(thumbnail(key))))
            except Exception:                   # (a picture that cannot be drawn: the name alone)
                pass
            self.list.addItem(it)
        self.list.itemDoubleClicked.connect(lambda it: self.chosen.emit(it.data(ROLE_REF)))
        lay.addWidget(self.list)
