"""Screenshots of the window (offscreen): the default layout, and the node editor floating over it as a desktop shows it
(offscreen there is no desktop, so the floating window is grabbed by itself and laid over the main window's picture)."""
import os

from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QApplication


def settle(n=6):
    for _ in range(n):
        QApplication.processEvents()


def grab(w):
    return w.grab().toImage()


def desktop(win):
    """The main window with its floating panel windows over it where they are."""
    settle()
    base = grab(win)
    out = QImage(base.size(), QImage.Format_ARGB32_Premultiplied)
    out.fill(QColor("#101014"))
    p = QPainter(out)
    p.drawImage(0, 0, base)
    origin = win.geometry().topLeft()
    for fw in win.panels.windows.values():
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
    """default-layout.png (the window as it opens, the node editor's window left out), node-editor-floating.png (a star
    with a node effect picked, the node editor's window over the main window) and node-editor-docked.png (docked back)."""
    os.makedirs(folder, exist_ok=True)
    win.show()
    for fw in win.panels.windows.values():
        fw.hide()
    settle(10)
    win.canvas.redraw()
    settle()
    grab(win).save(os.path.join(folder, "default-layout.png"))
    win.pick("Star")                                     # (a shape with a node effect: the node editor has a graph to show)
    for fw in win.panels.windows.values():
        fw.show()
    settle(10)
    win.nodes.view.fit()
    win.canvas.redraw()
    settle()
    desktop(win).save(os.path.join(folder, "node-editor-floating.png"))
    win.dock_nodes()
    settle(10)
    win.canvas.redraw()
    settle()
    grab(win).save(os.path.join(folder, "node-editor-docked.png"))
