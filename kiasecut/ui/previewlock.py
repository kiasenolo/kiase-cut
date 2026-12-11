"""預覽鎖定, as After Effects' CapsLock: while it is on, no new preview picture is computed or shown.

It follows the keyboard's CapsLock light (capslock.py), looked at a few times a second, so a light already on when
the program starts counts, and so does one switched while another program had the keyboard. Where the light cannot
be read, each press of the key switches it; on Android a button on the top bar does too (androidbar.py).

While words are being typed in a field CapsLock is only for capitals: the preview is not locked (the words show in it
as they are typed), the key's presses count for nothing, and the lock is afterwards as it was before.
"""
from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QWindow
from PySide6.QtWidgets import QAbstractSpinBox, QApplication

from .. import capslock
from . import appevents, escapekey

POLL_MS = 100


def read_light():
    """capslock.read, but not known without a screen (tests: whatever the keyboard here shows is none of theirs)."""
    if QGuiApplication.platformName() == "offscreen":
        return None
    return capslock.read()


def typing_words():
    """Whether words (not a number) are being typed in a field."""
    w = escapekey.typing()
    return w is not None and not isinstance(w, QAbstractSpinBox)


class PreviewLock(QObject):
    changed = Signal(bool)

    def __init__(self, parent=None, read=read_light, typing=typing_words):
        super().__init__(parent)
        self.read, self.typing = read, typing
        self.on = False                 # locked now
        self.wanted = False             # locked but for words being typed
        self.was_typing = False
        self.light = None               # the light as last read (None: never could be)
        self.timer = QTimer(self, interval=POLL_MS, timeout=self.poll)
        appevents.watch(self, (QEvent.KeyPress,), self.eventFilter, first=True)    # (one filter on the program, not two)
        QApplication.instance().focusChanged.connect(self.focus_moved)

    def start(self):
        """Look at the light now, and go on looking while it can be read."""
        self.poll()
        if self.light is not None:
            self.timer.start()

    def stop(self):
        self.timer.stop()
        appevents.unwatch(self)
        QApplication.instance().focusChanged.disconnect(self.focus_moved)

    def poll(self):
        light = self.read()
        if light is None:
            return
        if light != self.light:          # (only a change of it: a button's switch stays till the light changes)
            self.light = light
            if not self.typing():        # (switched for the capitals)
                self.set(light)

    def set(self, on):
        self.wanted = bool(on)
        self._apply()

    def toggle(self):
        self.set(not self.wanted)

    def focus_moved(self, *_):
        """A field was entered or left."""
        typing = bool(self.typing())
        if self.was_typing and not typing and (light := self.read()) is not None:
            self.light = light           # (switched while typing, between two looks)
        self.was_typing = typing
        self._apply()

    def _apply(self):
        on = self.wanted and not self.typing()
        if on != self.on:
            self.on = on
            self.changed.emit(on)

    def eventFilter(self, obj, e):
        # (the window gets a key once; the widgets it is then passed through would count it again)
        if isinstance(obj, QWindow) and e.key() == Qt.Key_CapsLock \
                and not e.isAutoRepeat() and self.light is None and not self.typing():
            self.toggle()
        return False
