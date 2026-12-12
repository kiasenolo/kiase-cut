"""The canvas: KiaseCut's Preview (kiasecut/ui/preview.py) as a static canvas, through the library's canvas interaction
layer (kiasecut/ui/canvas.py, WALLS.md #4, #8).

The pictures come from a StaticFrameSource: the artboard drawn with the core's CPU renderer at the size the canvas shows
it (zoomed in far, only the part the screen shows, at the screen's own px: as sharp as Lunacy at any zoom), synchronously, at `session.frame_us` (KiaseDesign is static: time-varying effects are frozen there), the artboard's
own fill under it and its 剪輯內容 clip (KiaseDesign's keys on the compound). SessionCanvas keeps the Preview in step with
the session (scene, selection, drags, typed words). Lunacy's way round the canvas is the layer's Navigation.
"""
from PySide6.QtGui import QColor

from kiasecut.ui.canvas import Navigation, SessionCanvas, StaticFrameSource
from kiasecut.ui.preview import Preview

ARTBOARD_FILL = "#ffffff"
MARGIN = 0.25            # how much of what lies round the artboard is drawn (a fraction of it on every side)
PIXEL_GRID = 500.0       # 像素格線: shown from this zoom % on (Lunacy's)

Navigator = Navigation   # (the skeleton's name for it)


class Canvas(SessionCanvas):
    """Owns a Preview and keeps it in step with a DesignSession."""

    def __init__(self, session):
        pv = Preview(interactive=True)
        pv.accept_media = True                             # (a static compound's layers: what MainWindow._update_layers sets)
        source = StaticFrameSource(session.shown_view, lambda: session.frame_us, MARGIN, under=lambda p, board: self._under(p, board),
                                   moving=session.live_ids, sharp=True)      # (zoomed in: what the screen shows, at its own px)
        super().__init__(session, pv, source)
        source.setParent(self)

    @property
    def renderer(self):
        return self.source.renderer

    def redraw(self):
        """Draw the artboard now (not once the event loop comes round), even if nothing it is drawn from changed."""
        self.source.forget()
        self.source.draw()

    def _under(self, p, board):
        """(a video's canvas is black round the picture: the margin is drawn clear instead, so the workspace colour shows
        there, and the artboard gets its own white under its layers - KiaseCut's levels have no fill of their own)
        (its fill: design_fill / design_fill_on; 剪輯內容 design_clip: what lies outside the artboard is not drawn)"""
        lvl = self.session.level()
        if lvl.get("design_fill_on", True):
            p.fillRect(board, QColor(lvl.get("design_fill", ARTBOARD_FILL)))
        if lvl.get("design_clip", True):
            p.setClipRect(board)
