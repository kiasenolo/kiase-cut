"""Press and drag up / down on any number box to change it, everywhere: Qt's own QSpinBox / QDoubleSpinBox in the dialogs too, not
only the panels' SpinBox (inspector.py, which has its own). A step per 2 px - 設定 ▸ 使用習慣 (Shift for tenths, Ctrl for tens of steps), inside the
soft limits as Ctrl + the wheel (ctrlwheel.py); the pointer hides and wraps at the window's top and bottom (wrapdrag.py).

These boxes stay ordinary text fields otherwise: the press goes to the field as it is (the caret, the focus), a drag mostly sideways
selects text, and only a drag that goes up / down first changes the value. One filter on the application (appevents.py)."""
import shiboken6
from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtWidgets import QApplication, QDoubleSpinBox, QLineEdit, QSpinBox

from . import appevents, habits
from .wrapdrag import WrapDrag

START_PX = 3                 # px up / down before it is a drag, not a click or a text selection

_drag = None                 # {spin, at, v, moved, wrap} while the left button is down on a number box's field


def box_of(obj):
    """The number box whose field obj is, when a drag there may change it; else None."""
    if not isinstance(obj, QLineEdit):
        return None
    spin = obj.parentWidget()
    if not isinstance(spin, (QSpinBox, QDoubleSpinBox)) or spin.lineEdit() is not obj:
        return None
    if getattr(spin, "own_drag", False) or not spin.isEnabled() or spin.isReadOnly():
        return None
    if spin.window().graphicsProxyWidget() is not None:          # (inside a node: the scene's own mouse)
        return None
    return spin


def value_for(spin, start, dy, mods):
    """The value a drag dy px up (from `start`) gives."""
    k = 0.1 if mods & Qt.ShiftModifier else 10 if mods & Qt.ControlModifier else 1
    v = start + round(dy / habits.state["drag_px"]) * spin.singleStep() * k
    lo, hi = spin.minimum(), spin.maximum()
    soft = getattr(spin, "soft", None)
    if soft and not mods & Qt.AltModifier:
        lo, hi = max(lo, min(soft[0], start)), min(hi, max(soft[1], start))
    v = min(max(v, lo), hi)
    return int(round(v)) if isinstance(spin, QSpinBox) else v


def _event(obj, e):
    global _drag
    t = e.type()
    if t == QEvent.MouseButtonPress:
        _drag = None
        spin = box_of(obj) if e.button() == Qt.LeftButton else None
        if spin is not None:
            _drag = {"spin": spin, "at": e.position(), "v": spin.value(), "moved": False, "wrap": WrapDrag(obj, axes="y")}
        return False                                             # (the field still gets the press: caret, focus)
    if _drag is None or obj is not _drag["spin"].lineEdit():
        return False
    spin, wrap = _drag["spin"], _drag["wrap"]
    if t == QEvent.MouseMove:
        if not e.buttons() & Qt.LeftButton:
            _drag = None
            return False
        p = wrap.pos(e)
        dy, dx = _drag["at"].y() - p.y(), p.x() - _drag["at"].x()
        if not _drag["moved"]:
            if abs(dy) < START_PX or abs(dy) <= abs(dx):
                return abs(dx) < START_PX                        # (sideways: Qt's text selection; not yet decided: nothing)
            _drag["moved"] = True
            wrap.start()
            obj.deselect()
        v = value_for(spin, _drag["v"], dy, e.modifiers())
        if v != spin.value() or getattr(spin, "mixed", False):
            if getattr(spin, "mixed", False):
                spin.mixed = False
            if v != spin.value():
                from . import motion
                motion.hop_of(spin).kick(1 if v > spin.value() else -1)
            spin.setValue(v)
        return True
    if t == QEvent.MouseButtonRelease and e.button() == Qt.LeftButton:
        drag, _drag = _drag, None
        if drag["moved"]:
            wrap.stop(drag["at"])                                # (the pointer back on the field)
            spin.editingFinished.emit()
            QTimer.singleShot(0, lambda le=obj: le.deselect() if shiboken6.isValid(le) else None)
        return False
    return False


_installed = False


def install():
    global _installed
    if not _installed:
        _installed = True
        appevents.watch(QApplication.instance(), [QEvent.MouseButtonPress, QEvent.MouseMove, QEvent.MouseButtonRelease], _event)
