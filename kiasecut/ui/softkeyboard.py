"""The field being typed in stays in sight above Android's on-screen keyboard.

Android: the window is told how to make room for the keyboard (SoftInput.java: Qt's manifest has no windowSoftInputMode);
MODE, or KIASECUT_SOFTINPUT=resize / pan / nothing to try another. Then, on every platform where Qt reports a keyboard
(QInputMethod.keyboardRectangleChanged; the desktop has none, so nothing happens there), when the field with the focus is
under the keyboard's top: the scroll areas it is in are scrolled up (a panel, a list, the node editor's view), then a dialog
it is in is moved up, as far as needed. The keyboard gone, they go back where they were."""
import os
import sys

from PySide6.QtCore import QObject, QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QAbstractScrollArea, QAbstractSpinBox, QApplication, QComboBox, QDialog, QLineEdit

MARGIN = 12                     # px kept between the field and the keyboard
MODES = {"resize": 0x10, "pan": 0x20, "nothing": 0x30}     # WindowManager.LayoutParams.SOFT_INPUT_ADJUST_*
MODE = "resize"

_keeper = None


def set_android_mode(name):
    """Tell Android's window how to make room for the keyboard (Android only); whether it was told."""
    if sys.platform != "android" or name not in MODES:
        return False
    try:
        import ctypes
        from .. import androidbars
        j, app_class, activity = androidbars.java()
        p = ctypes.c_void_p
        cls = app_class("io.github.kiasenolo.kiasecut.SoftInput")
        method = j.static_method(cls, "setMode", "(Landroid/app/Activity;I)V")
        args = j.values(("l", activity), ("i", MODES[name]))
        j.call(androidbars.CALL_STATIC_VOID_A, None, (p, cls), (p, method), (p, ctypes.addressof(args)))
        j.check()
        print("soft input mode:", name, flush=True)
        return True
    except Exception as exc:
        print("soft input mode not set:", exc, flush=True)
        return False


def field_rect(widget):
    """Where the typing happens in widget, in global coordinates: a field's whole box (a combo box's, a number
    box's), else the text cursor's rectangle the widget reports (a text box, a view with a field drawn in it); None when
    it cannot be told."""
    if isinstance(widget, (QLineEdit,)) and isinstance(widget.parentWidget(), (QAbstractSpinBox, QComboBox)):
        widget = widget.parentWidget()
    if isinstance(widget, (QLineEdit, QAbstractSpinBox, QComboBox)):
        r = widget.rect()
    else:
        r = widget.inputMethodQuery(Qt.ImCursorRectangle)
        r = r.toRect() if hasattr(r, "toRect") else QRect()
        if not r.isValid() or r.isEmpty():
            if widget.height() > 200:                   # (a big view that does not say where: nothing to do)
                return None
            r = widget.rect()
    return QRect(widget.mapToGlobal(r.topLeft()), r.size())


class Keeper(QObject):
    """Keeps the focused field above the keyboard: reveal(top) with the keyboard's top (global coordinates: Android's
    window fills the screen, and Qt gives the keyboard's rectangle in it), hide() when it is gone."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.scrolled = {}              # scroll bar -> its value before
        self.moved = {}                 # dialog -> its place before
        self.top = None                 # the keyboard's top in the focused window, None: no keyboard
        self.later = QTimer(self, singleShot=True, interval=150)
        self.later.timeout.connect(self._again)

    def reveal(self, keyboard_top, widget=None):
        """Scroll / move so that widget (the focused one) is above keyboard_top (global coordinates)."""
        self.top = keyboard_top
        widget = widget or QApplication.focusWidget()
        if widget is None or not widget.isVisible():
            return
        win = widget.window()
        bottom = min(keyboard_top, win.mapToGlobal(QPoint(0, win.height())).y())
        field = field_rect(widget)
        if field is None:
            return
        need = field.bottom() + MARGIN - bottom
        w = widget.parentWidget()
        while need > 0 and w is not None and not w.isWindow():
            if isinstance(w, QAbstractScrollArea):
                bar = w.verticalScrollBar()
                step = min(need, bar.maximum() - bar.value())
                if step > 0:
                    self.scrolled.setdefault(bar, bar.value())
                    bar.setValue(bar.value() + step)
                    need -= step
            w = w.parentWidget()
        if need > 0 and isinstance(win, QDialog):       # (a dialog goes up, not above the screen's top)
            self.moved.setdefault(win, win.pos())
            win.move(win.pos() - QPoint(0, min(need, max(0, win.y()))))

    def hide(self):
        """The keyboard is gone: everything back where it was."""
        self.top = None
        for bar, value in self.scrolled.items():
            try:
                bar.setValue(value)
            except RuntimeError:                       # (deleted meanwhile)
                pass
        for win, pos in self.moved.items():
            try:
                win.move(pos)
            except RuntimeError:
                pass
        self.scrolled.clear()
        self.moved.clear()

    def keyboard_changed(self):
        im = QGuiApplication.inputMethod()
        rect = im.keyboardRectangle()
        if not im.isVisible() or rect.isEmpty():
            self.hide()
            return
        widget = QApplication.focusWidget()
        if widget is None:
            return
        self.reveal(round(rect.top()), widget)
        self.later.start()                             # (again once the window has been resized for it)

    def _again(self):
        if self.top is not None:
            self.reveal(self.top)

    def focus_changed(self, _old, new):
        if self.top is not None and new is not None:
            self.reveal(self.top, new)


def install():
    """Watch the keyboard (and, on Android, set the window's mode first)."""
    global _keeper
    if _keeper is not None:
        return _keeper
    set_android_mode(os.environ.get("KIASECUT_SOFTINPUT", MODE))
    app = QApplication.instance()
    _keeper = Keeper(app)
    im = QGuiApplication.inputMethod()
    im.keyboardRectangleChanged.connect(_keeper.keyboard_changed)
    im.visibleChanged.connect(_keeper.keyboard_changed)
    app.focusChanged.connect(_keeper.focus_changed)
    return _keeper
