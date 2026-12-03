"""Ctrl / Shift / Alt + the mouse wheel on Android: Qt's wheel events come without the keys held there, so the event is
made again with them (androidkeys.py), where it enters the window - every widget under it then gets them."""
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QWheelEvent, QWindow
from PySide6.QtWidgets import QApplication

from .. import androidkeys
from . import appevents

BITS = ((androidkeys.META_SHIFT_ON, Qt.ShiftModifier), (androidkeys.META_CTRL_ON, Qt.ControlModifier),
        (androidkeys.META_ALT_ON, Qt.AltModifier))


def modifiers(meta):
    """Qt's modifiers for Android's meta state."""
    out = Qt.NoModifier
    for bit, mod in BITS:
        if meta & bit:
            out |= mod
    return out


def _wheel(obj, e):
    if not isinstance(obj, QWindow) or e.modifiers() != Qt.NoModifier:       # (a widget's: it came through its window)
        return False
    held = modifiers(androidkeys.meta_state())
    if held == Qt.NoModifier:
        return False
    again = QWheelEvent(e.position(), e.globalPosition(), e.pixelDelta(), e.angleDelta(), e.buttons(), held, e.phase(),
                        e.inverted())
    QApplication.sendEvent(obj, again)
    return True


def install():
    app = QApplication.instance()
    androidkeys.meta_state()                                    # (the Java side listens from now on)
    appevents.watch(app, [QEvent.Wheel], _wheel, first=True)
