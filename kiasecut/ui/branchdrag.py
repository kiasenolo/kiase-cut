"""Drags on lists and trees, everywhere.

The arrows of a tree (▸ / ▾): press one and drag up / down, and every row the pointer passes is opened or closed as the one pressed
was - pressed on a closed arrow, all those passed open; on an open one, they all close. A press and release on one arrow is the
plain click (it opens / closes that one). One filter on the application (appevents.py), for every QTreeView / QTreeWidget.

follow(view, fn): a list or tree that shows something for the row picked (the wiki's contents, the project manager's folders) shows
it as the left button is dragged over its rows too, as 設定's page list does (Qt moves the current row with the drag; fn is called
for it then, as for a click)."""
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtWidgets import QApplication, QTreeView, QWidget

from . import appevents

_drag = None                 # {view, open} while the left button is down on an arrow


def tree_of(obj):
    """The tree whose rows obj (a viewport) shows; else None."""
    view = obj.parentWidget() if isinstance(obj, QWidget) else None     # (a press goes to the QWindow first too)
    if isinstance(view, QTreeView) and view.viewport() is obj and view.itemsExpandable() and view.isEnabled():
        return view
    return None


def row_at(view, y):
    """The index (in the tree's column) of the row at viewport height y, or an invalid one."""
    idx = view.indexAt(QPoint(1, int(y)))
    if not idx.isValid():
        return idx
    return idx.siblingAtColumn(max(view.treePosition(), 0))


def has_arrow(view, idx):
    if not idx.isValid() or not view.model().hasChildren(idx):
        return False
    return view.rootIsDecorated() or idx.parent().isValid()


def arrow_at(view, pos):
    """The index whose arrow is at pos (viewport coordinates), or None."""
    idx = row_at(view, pos.y())
    if not has_arrow(view, idx):
        return None
    r = view.visualRect(idx)                         # (the text's part: the arrow is the indentation's width left of it)
    if view.isRightToLeft():
        return idx if r.right() < pos.x() <= r.right() + view.indentation() else None
    return idx if r.left() - view.indentation() <= pos.x() < r.left() else None


def _event(obj, e):
    global _drag
    t = e.type()
    if t in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick):
        _drag = None
        if e.button() != Qt.LeftButton or e.modifiers() & (Qt.ShiftModifier | Qt.ControlModifier):
            return False
        view = tree_of(obj)
        idx = arrow_at(view, e.position().toPoint()) if view is not None else None
        if idx is None:
            return False
        _drag = {"view": view, "open": not view.isExpanded(idx)}
        view.setExpanded(idx, _drag["open"])
        return True                                              # (the tree's own press would open / close it again)
    if _drag is None:
        return False
    view = _drag["view"]
    try:
        mine = obj is view.viewport()
    except RuntimeError:                                         # (the tree is gone)
        _drag = None
        return False
    if t == QEvent.MouseMove and mine:
        if not e.buttons() & Qt.LeftButton:
            _drag = None
            return False
        idx = row_at(view, e.position().y())
        if has_arrow(view, idx) and view.isExpanded(idx) != _drag["open"]:
            view.setExpanded(idx, _drag["open"])
        return True
    if t == QEvent.MouseButtonRelease and e.button() == Qt.LeftButton:
        _drag = None
        return mine
    return False


def follow(view, fn):
    """fn(item, first) for each row the left button is dragged onto (and still for a click: the caller's itemClicked stays); first:
    the press's own row, not one dragged on to after it (the wiki keeps only that one in its 上一頁)."""
    held = [False]

    def changed(item, _before=None):
        if item is not None and QApplication.mouseButtons() & Qt.LeftButton:
            fn(item, not held[0])
            held[0] = True

    def released(obj, e):
        if e.button() == Qt.LeftButton:                          # (wherever the drag ended)
            held[0] = False
        return False
    view.currentItemChanged.connect(changed)
    appevents.watch(view, [QEvent.MouseButtonRelease], released)


_installed = False


def install():
    global _installed
    if not _installed:
        _installed = True
        appevents.watch(QApplication.instance(), [QEvent.MouseButtonPress, QEvent.MouseButtonDblClick, QEvent.MouseMove,
                                                  QEvent.MouseButtonRelease], _event)
