"""Cards: rounded panels that float over the canvas with a gap round them (Lunacy v15's look). The canvas fills the window
behind them.

KiaseCut's dock system (ui/docks.py) has no such thing - a panel is beside the picture, never over it - so the cards are
plain child widgets of the stage (window.Stage), placed by hand in its resizeEvent (WALLS.md #1).
"""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from kiasecut import theme

RADIUS = 10
GAP = 8


class Card(QWidget):
    """A rounded panel drawn in the theme's colours (they follow a theme change: painted, not in a style sheet)."""

    def __init__(self, name, parent=None):
        super().__init__(parent)
        self.setObjectName("card_" + name)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setAutoFillBackground(False)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), RADIUS, RADIUS)
        p.fillPath(path, theme.q("panel"))
        p.setPen(QPen(theme.q("border"), 1))
        p.drawPath(path)


class Grip(QWidget):
    """A strip along a card's right edge: dragging it changes the card's width (moved(dx))."""
    moved = Signal(int)

    def __init__(self, parent):
        super().__init__(parent)
        self.setCursor(Qt.SizeHorCursor)
        self.setFixedWidth(6)
        self._x = None

    def mousePressEvent(self, e):
        self._x = e.globalPosition().x()

    def mouseMoveEvent(self, e):
        if self._x is not None:
            x = e.globalPosition().x()
            self.moved.emit(round(x - self._x))
            self._x = x

    def mouseReleaseEvent(self, e):
        self._x = None


_glyphs = {}


def glyph_icon(text, size=20):
    """An icon drawn from a character: the tools KiaseCut's icon set has none for (zoom, eyedropper, hand, slice, image, pencil...)."""
    key = (text, size, theme.hex("text"))
    if key not in _glyphs:
        ic = QIcon()
        for mode, role in ((QIcon.Normal, "text"), (QIcon.Disabled, "text_faint")):
            pm = QPixmap(size * 2, size * 2)
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            f = QFont()
            f.setPixelSize(round(size * 1.5))
            p.setFont(f)
            p.setPen(QColor(theme.hex(role)))
            p.drawText(pm.rect(), Qt.AlignCenter, text)
            p.end()
            pm.setDevicePixelRatio(2)
            ic.addPixmap(pm, mode)
        _glyphs[key] = ic
    return _glyphs[key]
