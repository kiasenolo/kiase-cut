"""預覽鎖定, as After Effects' CapsLock: while it is on, no new preview picture is computed or shown.

It follows the keyboard's CapsLock light (capslock.py), looked at a few times a second, so a light already on when
the program starts counts, and so does one switched while another program had the keyboard. Where the light cannot
be read, each press of the key switches it; on Android a button on the top bar does too (androidbar.py).
"""
from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QWindow
from PySide6.QtWidgets import QApplication

from .. import capslock

POLL_MS = 100


def read_light():
    """capslock.read, but not known without a screen (tests: whatever the keyboard here shows is none of theirs)."""
    if QGuiApplication.platformName() == "offscreen":
        return None
    return capslock.read()


class PreviewLock(QObject):
    changed = Signal(bool)

    def __init__(self, parent=None, read=read_light):
        super().__init__(parent)
        self.read = read
        self.on = False
        self.light = None               # the light as last read (None: never could be)
        self.timer = QTimer(self, interval=POLL_MS, timeout=self.poll)
        QApplication.instance().installEventFilter(self)

    def start(self):
        """Look at the light now, and go on looking while it can be read."""
        self.poll()
        if self.light is not None:
            self.timer.start()

    def stop(self):
        self.timer.stop()
        QApplication.instance().removeEventFilter(self)

    def poll(self):
        light = self.read()
        if light is None:
            return
        if light != self.light:          # (only a change of it: a button's switch stays till the light changes)
            self.light = light
            self.set(light)

    def set(self, on):
        on = bool(on)
        if on != self.on:
            self.on = on
            self.changed.emit(on)

    def toggle(self):
        self.set(not self.on)

    def eventFilter(self, obj, e):
        # (the window gets a key once; the widgets it is then passed through would count it again)
        if e.type() == QEvent.KeyPress and isinstance(obj, QWindow) and e.key() == Qt.Key_CapsLock \
                and not e.isAutoRepeat() and self.light is None:
            self.toggle()
        return False
