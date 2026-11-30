"""Whether the keyboard's CapsLock light is on.

Linux: the kernel's LED files (/sys/class/leds/*::capslock/brightness, readable by anyone). Qt has no way to ask on
Wayland, and the LED is what the compositor sets, whichever window has the keyboard.
Windows: the key's toggle state.
Anywhere else (Android, macOS, a machine without the files): not known - the caller counts the key's presses instead.
"""
import glob
import sys

LEDS = "/sys/class/leds/*::capslock/brightness"
VK_CAPITAL = 0x14


def _linux(pattern=LEDS):
    on = None
    for path in glob.glob(pattern):                 # (looked for every time: keyboards are plugged in and out)
        try:
            with open(path, "rb") as fh:
                value = int(fh.read().strip() or 0)
        except (OSError, ValueError):
            continue
        on = bool(on) or value > 0                  # (one light on any keyboard)
    return on


def _windows():
    try:
        import ctypes
        return bool(ctypes.windll.user32.GetKeyState(VK_CAPITAL) & 1)
    except (AttributeError, OSError):
        return None


def read():
    """True / False: the CapsLock light is on / off; None: it cannot be read here."""
    if sys.platform.startswith("linux"):
        return _linux()
    if sys.platform == "win32":
        return _windows()
    return None
