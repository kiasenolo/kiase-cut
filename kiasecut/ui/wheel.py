"""Wheel events that suit a touchpad as well as a mouse wheel.

A mouse wheel sends a few large steps (120 per notch); a touchpad, or a high-resolution wheel,
sends many small ones, a two-finger scroll moves both ways at once, and a gesture starts and
ends with events that move nothing. So nothing here acts once per event: zooms and scrolls go
as far as the event moved, counted in notches (fractions too), and a touchpad's scroll moves the
view by its own pixels.
"""

import math

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QAbstractItemView, QDockWidget, QMainWindow, QProxyStyle, QStyle

TOUCHPAD_NOTCH_PX = 100   # how far two fingers move for one notch's zoom


def touchpad(e):
    """Whether wheel event e comes from a touchpad (it has a phase and pixel motion)."""
    return e.phase() != Qt.NoScrollPhase and not e.pixelDelta().isNull()


def notches(e):
    """How far wheel event e moved, in mouse-wheel notches (x, y); up / left are positive."""
    if touchpad(e):
        p = e.pixelDelta()
        return p.x() / TOUCHPAD_NOTCH_PX, p.y() / TOUCHPAD_NOTCH_PX
    a = e.angleDelta()
    return a.x() / 120, a.y() / 120


def notch(e):
    """The notches of e along the way it moved most (for zooms: one direction only)."""
    x, y = notches(e)
    return y if abs(y) >= abs(x) else x


def pixels(e, notch_x, notch_y):
    """How far e scrolls the view in pixels (x, y): a touchpad's own motion, or for a wheel
    notch_x / notch_y pixels a notch."""
    if touchpad(e):
        p = e.pixelDelta()
        return float(p.x()), float(p.y())
    x, y = notches(e)
    return x * notch_x, y * notch_y


def pinch(e):
    """The zoom factor of a touchpad's pinch (a native gesture event), else None."""
    if e.type() == QEvent.NativeGesture and e.gestureType() == Qt.NativeGestureType.ZoomNativeGesture:
        return math.exp(e.value())   # (about 1 + value; never below zero)
    return None


def draw_rubber_band(option, painter):
    """A selection box as the preview's and the timeline's: a dashed edge, a faint fill."""
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, False)
    painter.setPen(QPen(QColor("#e6e6e6"), 1, Qt.DashLine))
    painter.setBrush(QColor(255, 255, 255, 35))
    painter.drawRect(option.rect.adjusted(0, 0, -1, -1))
    painter.restore()


# what Style answers whatever the widget (look.Style puts them in its own table)
HINTS = {QStyle.SH_RubberBand_Mask: 0, QStyle.SH_ItemView_ScrollMode: QAbstractItemView.ScrollPerPixel.value}


def no_drop_animation(widget):
    """Whether the hint SH_Widget_Animation_Duration is 0 for widget: the main window's panels (see Style)."""
    return widget is not None and (isinstance(widget, (QDockWidget, QMainWindow))
                                   or widget.metaObject().className() == "QDockWidgetGroupWindow")


class Style(QProxyStyle):
    """Lists and trees scroll by pixels, not whole rows, so a touchpad scrolls them smoothly.
    (And the main window's panels go to their place at once when dropped, not animated: Qt
    finishes an animated drop only when the animation is deleted, later, and by then the
    floating window of tabs it reparents them from may be gone - under Wayland a crash.)
    look.Style does the same itself (one layer of Python per call, not two)."""

    def drawControl(self, element, option, painter, widget=None):
        if element == QStyle.CE_RubberBand:
            draw_rubber_band(option, painter)
            return
        super().drawControl(element, option, painter, widget)

    def styleHint(self, hint, option=None, widget=None, data=None):
        v = HINTS.get(hint)
        if v is not None:
            return v
        if hint == QStyle.SH_Widget_Animation_Duration and no_drop_animation(widget):
            return 0
        return super().styleHint(hint, option, widget, data)


_left = [0.0, None]      # the part of a notch not used yet, and what it was for


def whole_notches(e, key):
    """The whole notches wheel event e adds up to for `key` (a widget, a field): a touchpad's small motions are gathered till they make
    one; the rest waits for the next event (up is positive; it starts again when the wheel turns the other way or goes to another key)."""
    n = notch(e)
    if _left[1] != key or _left[0] * n < 0:
        _left[0], _left[1] = 0.0, key
    _left[0] += n
    whole = int(_left[0])
    _left[0] -= whole
    return whole
