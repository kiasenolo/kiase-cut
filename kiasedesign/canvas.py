"""The canvas: KiaseCut's Preview (kiasecut/ui/preview.py) used as a static canvas.

Preview draws no picture of its own: it shows a QImage (show_image) or a GPU texture that KiaseCut's Player / its worker
thread renders from MainWindow.snapshot() and pushes to it, and it learns what is on the canvas from set_scene(view, t_us,
selected id, selected ids). With no player here, this glue renders the artboard itself, synchronously, with the core's CPU
renderer (render.Renderer) at the size the canvas shows it, and pushes it - the frame is always `session.frame_us`
(KiaseDesign is static: time-varying effects are frozen there). WALLS.md #4.
"""
from PySide6.QtCore import QObject, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter

from kiasecut import edit, gpu, render
from kiasecut.ui.preview import Preview

ARTBOARD_FILL = "#ffffff"
MARGIN = 0.25            # how much of what lies round the artboard is drawn (a fraction of it on every side)


class Canvas(QObject):
    """Owns a Preview and keeps it in step with a DesignSession."""

    def __init__(self, session):
        super().__init__()
        self.session = session
        self.preview = Preview(interactive=True)
        self.preview.accept_media = True                   # (a static compound's layers: what MainWindow._update_layers sets)
        self.renderer = render.Renderer()
        self._width = 0                                    # device px the canvas shows the artboard at (renderWidth)
        self.timer = QTimer(self, singleShot=True, interval=0)
        self.timer.timeout.connect(self.redraw)
        pv = self.preview
        pv.renderWidth.connect(self._render_width)
        pv.selectionPicked.connect(lambda ids, primary: session.select(ids, primary))
        pv.clipPicked.connect(lambda c: session.select({c["id"]} if c else set(), c["id"] if c else None))
        pv.groupPicked.connect(lambda c: session.select({c["id"]}, c["id"]) if c else None)
        pv.paramsLive.connect(lambda cid, g, vals: session.set_live((cid, g, vals)))
        pv.movesLive.connect(lambda moves: session.set_live((moves,)))
        pv.paramsCommitted.connect(self.on_params)
        pv.movesCommitted.connect(self.on_moves)
        pv.textEdited.connect(lambda cid, words: session.apply("編輯文字", lambda lvl: edit.set_text(lvl, cid, content=words), merge="type:" + cid))
        pv.grabCancelled.connect(lambda: session.set_live(None))
        session.changed.connect(self.refresh)
        session.selectionChanged.connect(self.refresh)
        session.liveChanged.connect(self.schedule)
        self.refresh()

    # -- the session to the preview -----------------------------------------------------------------
    def refresh(self):
        s = self.session
        self.preview.set_scene(s.shown_view(), s.frame_us, s.primary, s.selected_ids)
        self.schedule()

    def schedule(self):
        s = self.session
        if s.live and self.preview.drag is None:             # (during a drag the preview draws the handles from its own state)
            self.preview.set_scene(s.shown_view(), s.frame_us, s.primary, s.selected_ids)
        self.timer.start()

    def _render_width(self, w):
        if w != self._width:
            self._width = w
            self.schedule()

    def redraw(self):
        """Draw the artboard at the canvas's size (with MARGIN round it: the preview shows what lies outside) and show it."""
        v = self.session.shown_view()
        w = max(64, min(4096, self._width or self.preview.width()))
        h = max(36, round(w * v["height"] / v["width"]))
        was = gpu.enabled
        gpu.enabled = False                                 # (the CPU renderer: the frame's GPU path wants the player's context)
        try:
            img = self.renderer.render(v, round(self.session.frame_us * v["fps"] / 1_000_000), w, h, alpha=True, margin=MARGIN)
        finally:
            gpu.enabled = was
        # (a video's canvas is black round the picture: the margin is drawn clear instead, so the workspace colour shows
        #  there, and the artboard gets its own white under its layers - KiaseCut's levels have no fill of their own)
        #  (its fill: design_fill / design_fill_on, KiaseDesign's own keys on the compound; 剪輯內容 design_clip: what lies
        #  outside the artboard is not drawn)
        lvl = self.session.level()
        out = QImage(img.size(), QImage.Format_ARGB32_Premultiplied)
        out.fill(Qt.transparent)
        p = QPainter(out)
        mx, my = img.width() * MARGIN / (1 + 2 * MARGIN), img.height() * MARGIN / (1 + 2 * MARGIN)
        board = QRectF(mx, my, img.width() - 2 * mx, img.height() - 2 * my)
        if lvl.get("design_fill_on", True):
            p.fillRect(board, QColor(lvl.get("design_fill", ARTBOARD_FILL)))
        if lvl.get("design_clip", True):
            p.setClipRect(board)
        p.drawImage(0, 0, img)
        p.end()
        img = out
        img.setText("margin", repr(MARGIN))
        self.preview.show_image(img)

    # -- the preview to the session (MainWindow.on_preview_params / on_preview_moves, cut down) -------
    def on_params(self, cid, group, values):
        t = self.session.frame_us
        label = "調整大小" if group == "multi" else "旋轉" if "rotation" in values else "縮放" if "scale" in values else "移動位置"

        def set_all(level):
            for g, vals in (values.items() if group == "multi" else [(group, values)]):
                for key, v in vals.items():
                    edit.set_param(level, cid, g, key, edit.pivot_value(level, cid, g, key, v, t), t)
        self.session.apply(label, set_all)

    def on_moves(self, moves):
        t = self.session.frame_us

        def set_all(level):
            for cid, vals in moves.items():
                for key, v in vals.items():
                    edit.set_param(level, cid, "transform", key, v, t)
        self.session.apply("移動位置", set_all)


class Navigator(QObject):
    """Lunacy's way round the canvas, over the Preview's own. The wheel is the Preview's: it follows the user's 按鍵行為 set
    (mousebind.pick; prefs.load picks Lunacy / Figma's when they never chose one: the wheel scrolls, Shift sideways, Ctrl
    zooms) - 滾輪縮放 makes it zoom whatever the set says. Space held or the hand tool: a left drag pans; 右鍵平移: a right drag
    pans; the zoom tool: a click zooms in (Alt: out); the text tool: a click puts a text there. An event filter on the
    Preview, which has no hand / zoom / text tool (WALLS.md #8)."""

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.wheel_zoom = False
        self.right_pan = False
        self.space = False
        self._pan_from = None
        self._right_moved = False

    def watch(self, preview):
        preview.installEventFilter(self)

    def _panning_tool(self):
        return self.space or self.win.tool == "hand"

    def eventFilter(self, pv, e):
        from PySide6.QtCore import QEvent, Qt
        t = e.type()
        if t == QEvent.Wheel and self.wheel_zoom:              # (滾輪縮放 on: the wheel zooms, whatever the set says)
            d = e.angleDelta()
            pv.zoom_to(pv.zoom * 1.25 ** ((d.y() or d.x()) / 120), e.position())
            return True
        if t == QEvent.MouseButtonPress:
            b = e.button()
            if (b == Qt.LeftButton and self._panning_tool()) or (b == Qt.RightButton and self.right_pan):
                self._pan_from = e.position()
                self._right_moved = False
                return True
            if b == Qt.LeftButton and self.win.tool == "zoom":
                pv.zoom_to(pv.zoom * (0.8 if e.modifiers() & Qt.AltModifier else 1.25), e.position())
                return True
            if b == Qt.LeftButton and self.win.tool == "text":
                x, y = pv._to_canvas(e.position())
                self.win.add_text((x, y))
                return True
        if t == QEvent.MouseMove and self._pan_from is not None:
            pv.pan += e.position() - self._pan_from
            self._right_moved = self._right_moved or (e.position() - self._pan_from).manhattanLength() > 2
            self._pan_from = e.position()
            pv._view_changed()
            return True
        if t == QEvent.MouseButtonRelease and self._pan_from is not None:
            self._pan_from = None
            return True
        return False
