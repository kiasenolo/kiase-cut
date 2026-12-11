"""The canvas interaction layer (畫布互動層): what an app needs round a Preview (ui/preview.py) to edit on it, without
KiaseCut's window.

The Preview itself already does the interaction - Figma-style picking and entering groups, transform handles, editing
through transformed groups and path booleans (the geometry in kiasecut/canvasgeo.py: Box, lift / unlift, Box.cxf()),
the pen (ui/pentool.py), a shape's own handles (ui/shapehandles.py), snapping, align and space - and says what was done
with signals. What it needed from KiaseCut's MainWindow, and what is here instead:

- `FrameSource`: what draws the pictures the Preview shows (it draws none of its own). It follows the Preview's
  renderWidth and pushes pictures with show_image(). KiaseCut's is its Player (ui/player.py, a worker thread drawing
  MainWindow.snapshot(), with MainWindow.on_frame / on_texture / set_render_width) and stays as it is.
  `StaticFrameSource` draws a view with the core's CPU renderer, synchronously - a static design app's.
- `Tools`: the tool in use (select, a shape, the pen, the hand, zoom, text) for the Preview shown, which tool strip
  or card shows it, and the way back to select when a shape / a path is done. KiaseCut's ToolStrip and MainWindow keep
  their own (unchanged); KiaseDesign's ToolCard follows this one.
- `Navigation`: the hand, the zoom tool, the text tool's click, space / right-button panning and 滾輪縮放 over the
  Preview's own wheel (which follows the user's 按鍵行為), as Lunacy / Figma move round a canvas.
- `SessionCanvas`: a Preview kept in step with an editing session (kiasecut/session.py): the scene and the selection
  from it, picks, drags and typed words back to it as edits.

The Preview's view itself has public calls now (zoom_percent / set_zoom_percent / centre_on / fit_canvas_rect /
canvas_rect / to_canvas, and `surround`, the colour round the canvas, its own).
"""
import io
import pickle

from PySide6.QtCore import QEvent, QObject, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QImage, QPainter

from .. import camera, edit, fonts, fx, gpu, lights, project, render

MARGIN = 0.25            # how much of what lies round the canvas a StaticFrameSource draws (a fraction of it on every side)


class FrameSource(QObject):
    """Draws the pictures one Preview shows: at the width the Preview asks for (renderWidth), again on request().
    A subclass gives picture(width) -> QImage (with its "margin" text: how much round the canvas it holds)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.preview = None
        self.width = 0                                  # device px the canvas is shown at (renderWidth)
        self.timer = QTimer(self, singleShot=True, interval=0)
        self.timer.timeout.connect(self.draw)

    def attach(self, preview):
        self.preview = preview
        preview.renderWidth.connect(self._render_width)
        self.request()

    def request(self):
        """Draw again (once the event loop comes round: many requests, one picture)."""
        self.timer.start()

    def _render_width(self, w):
        if w != self.width:
            self.width = w
            self.request()

    def picture(self, width):
        raise NotImplementedError

    def draw(self):
        if self.preview is None:
            return
        img = self.picture(max(64, min(4096, self.width or self.preview.width())))
        if img is not None:
            self.preview.show_image(img)


def separable(view):
    """Whether the level's tracks can be drawn apart and laid on each other with the same picture: every layer a picture,
    a shape, a text or a group of them, in the normal blend, working on nothing under it (套用至背景, a filter clip),
    reading no other layer (a 軌道 mask or source node, a visualizer) and no camera, no lights."""
    if camera.on(view.get("camera")):
        return False

    def ok(tracks):
        for tr in tracks:
            for c in tr["clips"]:
                group = project.is_group(c)
                if not group and c["type"] not in ("image", "text"):
                    return False
                if c.get("blend", "normal") != "normal" or camera.is_clip(c) or lights.is_clip(c) or c.get("viz"):
                    return False
                if project.backdrop_of(c)[0]:
                    return False
                if _refers(c) or (group and not ok(c["tracks"])):
                    return False
        return True
    return ok(view["tracks"])


def _refers(c):
    """Whether clip c reads another layer: a mask, an effect's source or a node effect's source node taken from a track or
    a clip."""
    stack = [c]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if x is not c and "start_us" in x and x.get("type"):      # (a group's own clips: looked at on their own)
                continue
            if "track_id" in x or "clip_id" in x or x.get("kind") == "track":
                return True
            stack.extend(x.values())
        elif isinstance(x, (list, tuple)):
            stack.extend(x)
    return False


class StaticFrameSource(FrameSource):
    """A view drawn at one time with the core's CPU renderer (render.Renderer), synchronously, `margin` round it drawn
    clear (the Preview's surround shows there, not a video's black). view() gives the project-like dict to draw, t_us()
    the time. under(painter, canvas_rect), when given, paints under the picture (a level's own fill, say) and may set a
    clip (what lies outside not drawn); what it paints must come from the view (the picture is drawn again only when the
    view, the width, the time, the fonts or the filters' files change; forget() for anything else)."""

    def __init__(self, view, t_us=lambda: 0, margin=MARGIN, under=None, moving=None, parent=None):
        super().__init__(parent)
        self.view, self.t_us, self.margin, self.under, self.moving = view, t_us, margin, under, moving
        self.renderer = render.Renderer()
        self._last = None                               # (what the last picture was drawn from, the picture)
        self._parts = {}                                # "below" / "above" -> (what it was drawn from, its picture): split()

    def forget(self):
        """Draw the next picture even if nothing it is drawn from changed (a file it shows changed on disk, say)."""
        self._last = None
        self._parts = {}

    @staticmethod
    def _key(*what):
        out = io.BytesIO()
        pickler = pickle.Pickler(out, pickle.HIGHEST_PROTOCOL)
        pickler.fast = True                             # (no memo: equal dicts that are other objects pickle the same)
        try:
            pickler.dump(what)
        except (ValueError, RecursionError, pickle.PicklingError, TypeError):
            return None
        return out.getvalue()

    def picture(self, width):
        """The picture at width; the last one again when what it is drawn from has not changed - a pick, a panel
        opened, a refresh after an edit that changed nothing drawn (each drew the whole canvas again: 100 ms for a
        thousand layers)."""
        v = self.view()
        t = self.t_us()
        key = self._key(v, width, t, self.margin, fonts.map_key(), fx.generation)
        if key is not None and self._last is not None and self._last[0] == key:
            return self._last[1]
        ids = self.moving() if self.moving is not None else None
        img = self._split(v, width, t, ids) if ids else None
        if img is None:
            img = self._render(v, width, t)
        img = self._finish(img)
        self._last = (key, img) if key is not None else None
        return img

    def _render(self, v, width, t_us):
        h = max(36, round(width * v["height"] / v["width"]))
        was = gpu.enabled
        gpu.enabled = False                             # (the CPU renderer: the frame's GPU path wants a player's context)
        try:
            return self.renderer.render(v, round(t_us * v["fps"] / 1_000_000), width, h, alpha=True, margin=self.margin)
        finally:
            gpu.enabled = was

    def _split(self, v, width, t_us, ids):
        """While clips are being dragged (moving(): their ids): the tracks below the ones that hold them and those above
        are drawn once and kept, and only the tracks in between (the dragged clips') are drawn for each mouse move, the
        three laid on each other. None when the level's layers do not stay apart (separable()): drawn whole then.
        (A thousand layers took 100 ms a move.) What it gives can differ by one level of a colour where see-through
        pictures overlap (rounded once more): the picture after the drag is drawn whole."""
        tracks = v["tracks"]
        if not separable(v):
            return None
        held = [i for i, tr in enumerate(tracks)
                if any(k["id"] in ids for c in tr["clips"] for k in project.walk_clips([{"clips": [c]}]))]
        if not held:
            return None
        lo, hi = held[0], held[-1] + 1
        common = self._key(width, t_us, self.margin, fonts.map_key(), fx.generation, {k: x for k, x in v.items() if k != "tracks"})
        if common is None:
            return None
        out = self._render(dict(v, tracks=tracks[lo:hi]), width, t_us)
        p = QPainter(out)
        p.setCompositionMode(QPainter.CompositionMode_DestinationOver)
        below = self._part("below", dict(v, tracks=tracks[:lo]), width, t_us, common) if lo else None
        if below is not None:
            p.drawImage(0, 0, below)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        above = self._part("above", dict(v, tracks=tracks[hi:]), width, t_us, common) if hi < len(tracks) else None
        if above is not None:
            p.drawImage(0, 0, above)
        p.end()
        return out

    def _part(self, name, v, width, t_us, common):
        key = self._key(v["tracks"], common)
        got = self._parts.get(name)
        if key is not None and got is not None and got[0] == key:
            return got[1]
        img = self._render(v, width, t_us)
        self._parts[name] = (key, img)
        return img

    def _finish(self, img):
        if self.under is not None:
            out = QImage(img.size(), QImage.Format_ARGB32_Premultiplied)
            out.fill(Qt.transparent)
            p = QPainter(out)
            k = self.margin / (1 + 2 * self.margin)
            mx, my = img.width() * k, img.height() * k
            self.under(p, QRectF(mx, my, img.width() - 2 * mx, img.height() - 2 * my))
            p.drawImage(0, 0, img)
            p.end()
            img = out
        img.setText("margin", repr(self.margin))
        return img


class Tools(QObject):
    """The tool in use on the canvas. preview() gives the Preview it works on (an app with tabs: the one in front).
    shapes: {tool: shape preset key} (assets: "shape.rect", ...), the tools that drag out a shape; "pen" draws a path;
    "hand", "zoom" and "text" are Navigation's; "select" is the Preview's own. groups: [[tool, ...]] in the order a
    tool's key pressed again goes round them; works(tool) says whether a tool can be used yet."""
    changed = Signal(str)                    # the tool now in use
    CURSORS = {"hand": Qt.OpenHandCursor, "zoom": Qt.CrossCursor, "text": Qt.IBeamCursor}

    def __init__(self, preview, shapes=None, groups=(), works=lambda tool: True, parent=None):
        super().__init__(parent)
        self.preview = preview
        self.shapes = dict(shapes or {})
        self.groups = [list(g) for g in groups]
        self.works = works
        self.tool = "select"
        self._switching = False

    def watch(self, pv):
        """A Preview whose shape tool / pen ending brings the select tool back (and V over it: select)."""
        pv.shapeToolToggled.connect(lambda on: on or self._ended())
        pv.penToggled.connect(lambda on: on or self._ended())
        pv.selectToolRequested.connect(lambda: self.set("select"))

    def next_in_group(self, tool):
        """The tool after `tool` in its group that works (its key pressed again)."""
        g = next((g for g in self.groups if tool in g), [tool])
        i = g.index(tool)
        return next((t for t in g[i + 1:] + g[:i] if self.works(t)), tool)

    def key(self, tool):
        """A tool's key: that tool; pressed again while it is in use, the next one of its group."""
        return self.set(self.next_in_group(tool) if self.tool == tool else tool)

    def set(self, tool):
        """Use tool (a shape being dragged out ends; a path being drawn is kept, as MainWindow.toggle_pen does)."""
        if not self.works(tool):
            return False
        pv = self.preview()
        self._switching = True
        try:
            pv.shape_end()
            if pv.pen is not None:
                pv._pen_finish() if pv.pen["edit"] is None else pv.pen_end()
            self.tool = tool
            if tool in self.shapes:
                pv.shape_begin(self.shapes[tool])
            elif tool == "pen":
                pv.pen_begin()
        finally:
            self._switching = False
        if tool in self.CURSORS:
            pv.setCursor(self.CURSORS[tool])
        elif tool == "select":
            pv.unsetCursor()
        self.changed.emit(tool)
        return True

    def _ended(self):
        pv = self.preview()
        if not self._switching and pv.shape_tool is None and pv.pen is None and (self.tool in self.shapes or self.tool == "pen"):
            self.tool = "select"
            self.changed.emit("select")


class Navigation(QObject):
    """Lunacy's way round the canvas, over the Preview's own (an event filter on it). The wheel is the Preview's: it
    follows the user's 按鍵行為 set - `wheel_zoom` makes it zoom whatever the set says. Space held (`space`) or the hand
    tool: a left drag pans; `right_pan`: a right drag pans; the zoom tool: a click zooms in (Alt: out); the text tool: a
    click says where (textAt, canvas px)."""
    textAt = Signal(float, float)

    def __init__(self, tools, parent=None):
        super().__init__(parent)
        self.tools = tools
        self.wheel_zoom = False
        self.right_pan = False
        self.space = False
        self._pan_from = None
        self._right_moved = False

    def watch(self, preview):
        preview.installEventFilter(self)

    def panning(self):
        return self.space or self.tools.tool == "hand"

    def eventFilter(self, pv, e):
        t = e.type()
        if t == QEvent.Wheel and self.wheel_zoom:              # (滾輪縮放 on: the wheel zooms, whatever the set says)
            d = e.angleDelta()
            pv.zoom_to(pv.zoom * 1.25 ** ((d.y() or d.x()) / 120), e.position())
            return True
        if t == QEvent.MouseButtonPress:
            b = e.button()
            if (b == Qt.LeftButton and self.panning()) or (b == Qt.RightButton and self.right_pan):
                self._pan_from = e.position()
                self._right_moved = False
                return True
            if b == Qt.LeftButton and self.tools.tool == "zoom":
                pv.zoom_to(pv.zoom * (0.8 if e.modifiers() & Qt.AltModifier else 1.25), e.position())
                return True
            if b == Qt.LeftButton and self.tools.tool == "text":
                self.textAt.emit(*pv.to_canvas(e.position()))
                return True
        if t == QEvent.MouseMove and self._pan_from is not None:
            pv.pan += e.position() - self._pan_from
            self._right_moved = self._right_moved or (e.position() - self._pan_from).manhattanLength() > 2
            self._pan_from = e.position()
            pv.view_changed()
            return True
        if t == QEvent.MouseButtonRelease and self._pan_from is not None:
            self._pan_from = None
            return True
        return False


class SessionCanvas(QObject):
    """A Preview kept in step with an editing session (kiasecut.session.Session): its open level's scene at
    session.frame_us (0 when it has none) with the values being dragged (session.shown_view()), its selection; picks
    select in the session, drags are shown live (session.set_live) and become one edit on release (session.apply), words
    typed on the canvas too. A cut-down MainWindow.on_preview_params / on_preview_moves: no parenting, no batches."""

    def __init__(self, session, preview, source=None, parent=None):
        super().__init__(parent)
        self.session, self.preview, self.source = session, preview, source
        if source is not None:
            source.attach(preview)
        sel = lambda ids, primary=None: session.select(ids, primary) if hasattr(session, "select") else session.selection.set(ids, primary)
        pv = preview
        pv.selectionPicked.connect(lambda ids, primary: sel(ids, primary))
        pv.clipPicked.connect(lambda c: sel({c["id"]} if c else set(), c["id"] if c else None))
        pv.groupPicked.connect(lambda c: sel({c["id"]}, c["id"]) if c else None)
        pv.paramsLive.connect(lambda cid, g, vals: session.set_live((cid, g, vals)))
        pv.movesLive.connect(lambda moves: session.set_live((moves,)))
        pv.paramsCommitted.connect(self.on_params)
        pv.movesCommitted.connect(self.on_moves)
        pv.textEdited.connect(self.on_text)
        pv.grabCancelled.connect(lambda: session.set_live(None))
        for sig in (("changed",) if hasattr(session, "changed") else ("edited", "levelChanged", "projectChanged")):
            getattr(session, sig).connect(self.refresh)      # (an app's session may say it once for all: changed)
        session.selection.changed.connect(self.refresh)
        if hasattr(session, "liveChanged"):
            session.liveChanged.connect(self.schedule)
        self.refresh()

    def t_us(self):
        return getattr(self.session, "frame_us", 0)

    def refresh(self, *_):
        s, sel = self.session, self.session.selection
        self.preview.set_scene(s.shown_view(self.t_us()), self.t_us(), sel.primary, sel.ids)
        self.schedule()

    def schedule(self):
        s, sel = self.session, self.session.selection
        if s.live and self.preview.drag is None:      # (during a drag the preview draws the handles from its own state)
            self.preview.set_scene(s.shown_view(self.t_us()), self.t_us(), sel.primary, sel.ids)
        if self.source is not None:
            self.source.request()

    def on_params(self, cid, group, values):
        t = self.t_us()
        label = "調整大小" if group == "multi" else "旋轉" if "rotation" in values else "縮放" if "scale" in values else "移動位置"

        def set_all(level):
            for g, vals in (values.items() if group == "multi" else [(group, values)]):
                for key, v in vals.items():
                    edit.set_param(level, cid, g, key, edit.pivot_value(level, cid, g, key, v, t), t)
        self._apply(label, set_all)

    def on_text(self, cid, words):
        self._apply("編輯文字", lambda lvl: edit.set_text(lvl, cid, content=words), merge="type:" + cid)

    def _apply(self, label, fn, merge=None):
        try:
            return self.session.apply(label, fn, merge=merge)
        except edit.EditError:                         # (the history has put the project back)
            self.session.set_live(None)
            return None

    def on_moves(self, moves):
        t = self.t_us()

        def set_all(level):
            for cid, vals in moves.items():
                for key, v in vals.items():
                    edit.set_param(level, cid, "transform", key, v, t)
        self._apply("移動位置", set_all)
