"""Screenshots of the window (offscreen). Offscreen there is no desktop: windows of their own (the node editor's, a tool
flyout) are grabbed by themselves and laid over the main window's picture where they are."""
import os

from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QApplication


def settle(n=6):
    for _ in range(n):
        QApplication.processEvents()


def grab(w):
    return w.grab().toImage()


def desktop(win, extra=()):
    """The main window with its floating panel windows (and the widgets `extra`, popups) over it where they are."""
    settle()
    base = grab(win)
    out = QImage(base.size(), QImage.Format_ARGB32_Premultiplied)
    out.fill(QColor("#101014"))
    p = QPainter(out)
    p.drawImage(0, 0, base)
    origin = win.geometry().topLeft()
    for fw in [*win.panels.windows.values(), *extra]:
        if not fw.isVisible():
            continue
        img = grab(fw)
        at = fw.geometry().topLeft() - origin
        p.fillRect(QRect(at + QPoint(6, 8), img.size()), QColor(0, 0, 0, 90))         # (a shadow: it is a window of its own)
        p.drawImage(at, img)
        p.setPen(QPen(QColor("#6a6a75"), 1))
        p.drawRect(QRect(at, img.size()).adjusted(0, 0, -1, -1))
    p.end()
    return out


def save(win, folder):
    """default-layout.png (the rail closed, as it opens), rail-layers.png (圖層 open), shape-selected.png (a shape picked:
    the context tool bar and the 設計 sections), shape-flyout.png (the shapes' flyout open), node-editor-floating.png and
    node-editor-docked.png."""
    os.makedirs(folder, exist_ok=True)
    out = lambda name: os.path.join(folder, name)            # noqa: E731
    win.show()
    for fw in win.panels.windows.values():
        fw.hide()
    settle(10)
    win.fit_all()
    settle()
    grab(win).save(out("default-layout.png"))
    win.toggle_rail("layers")
    win.fit_all()
    settle(6)
    grab(win).save(out("rail-layers.png"))
    win.toggle_rail("layers")
    win.fit_all()
    win.pick("Ellipse")
    settle(6)
    grab(win).save(out("shape-selected.png"))
    win.pick(None)
    settle()
    f = win.tools.open_flyout("shape")
    settle(6)
    desktop(win, [f]).save(out("shape-flyout.png"))
    f.close()
    win.toggle_rail("layers")
    win.fit_all()
    win.pick("Star")
    for fw in win.panels.windows.values():
        fw.show()
    settle(10)
    win.nodes.view.fit()
    desktop(win).save(out("node-editor-floating.png"))
    win.dock_nodes()
    settle(10)
    win.fit_all()
    settle()
    grab(win).save(out("node-editor-docked.png"))
