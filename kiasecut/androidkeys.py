"""The keys held at the last turn of the mouse wheel, as Android saw them (Android only; elsewhere, or when it cannot be
found out, none).

Qt's wheel events come without them there, so the Java side (packaging/android/java, WheelKeys.java) notes the meta state
of every scroll event on its way to Qt, in the static field `meta`, read here (ui/wheelkeys.py puts it into Qt's event).
"""
import ctypes
import sys

from . import androidbars

GET_STATIC_INT_FIELD = 150          # a slot of the JNI function table (jni.h)
# android.view.KeyEvent's meta state bits
META_SHIFT_ON, META_ALT_ON, META_CTRL_ON = 0x1, 0x2, 0x1000

_probe = None            # None: not tried yet, False: cannot, else a function returning the meta state


def _build():
    j, app_class, activity = androidbars.java()
    p = ctypes.c_void_p
    cls = app_class("io.github.kiasenolo.kiasecut.WheelKeys")
    install = j.static_method(cls, "install", "(Landroid/app/Activity;)V")
    args = j.values(("l", activity))
    j.call(androidbars.CALL_STATIC_VOID_A, None, (p, cls), (p, install), (p, ctypes.addressof(args)))
    j.check()
    field = j.call(androidbars.GET_STATIC_FIELD, p, (p, cls), (ctypes.c_char_p, b"meta"), (ctypes.c_char_p, b"I"))
    j.check()
    return lambda: j.call(GET_STATIC_INT_FIELD, ctypes.c_int, (p, cls), (p, field))


def meta_state():
    """Android's meta state at the last scroll. The first call starts the Java side listening."""
    global _probe
    if sys.platform != "android" or _probe is False:
        return 0
    try:
        if _probe is None:
            _probe = _build()
        return _probe()
    except Exception as exc:
        print("wheel keys unknown:", exc, flush=True)
        _probe = False
        return 0
