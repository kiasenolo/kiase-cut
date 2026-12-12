"""KiaseDesign's window: a shell assembled from KiaseCut's UI kit, laid out as Lunacy v15 is.

    ┌ menu │ ⌂ │ document tabs  + ───────────────────────────── ▷  ⋯  100% ▾  ◑ ┐
    │╭──╮╭─────────╮╭─╮          ╭ context tool bar ╮               ╭──────────╮│
    ││☰ ││ 圖層    ││▸│                                              │ 設計 匯出 ││
    ││❖ ││ (open   ││▢│          畫板 1 1280×840                     │          ││
    ││◐ ││  or not)││T│          ┌──────────────┐                    │          ││
    │╰──╯╰─────────╯╰─╯          │   artboard   │                    ╰──────────╯│
    └──────────────────────────── canvas: the whole window ─────────────────────────┘
    node editor: a window of its own (dockable back into the window)

The canvas (KiaseCut's Preview) fills the window; the icon rail, the side panel, the tool bar, the context tool bar and the
right panel are cards over it (cards.py). The window's panels are still KiaseCut's docks (ui/docks.py: the stage is one
panel, the node editor another, floating), so the node editor floats and docks back as KiaseCut's panels do; the cards over
the canvas are not docks - the dock system cannot put a panel over another (WALLS.md #1).

Each document tab has its own session (document, undo history, selection) and its own canvas; the panels show the tab in front.
"""
import collections
import os
import pickle

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QPainter, QPixmap
from PySide6.QtWidgets import (QAbstractSpinBox, QApplication, QLabel, QLineEdit, QMainWindow, QPlainTextEdit, QStackedWidget,
                               QTextEdit, QWidget)

from kiasecut import assets, edit, fonts, fx, gpu, library, project, shortcuts, theme
from kiasecut.i18n import N_, tr
from kiasecut.ui import look, pentool
from kiasecut.ui.docks import Panels, Spec
from kiasecut.ui.dockmodel import Group, Split
from kiasecut.ui.layers import THUMB_H
from kiasecut.ui.node_editor import NodeEditor

from . import document, prefs
from kiasecut.ui.canvas import Navigation, Tools

from .canvas import PIXEL_GRID, Canvas
from .cards import GAP
from .context import ContextBar
from .props import DesignPanel
from .rail import IconRail, SidePanel
from .session import DesignSession
from .toolcard import GROUPS, SHAPE_KEYS, TOOLS, ToolCard
from .topbar import TopBar

THUMBS_KEPT = 5000         # layer thumbnails kept (a few KB each)

# -- the window's docks: the stage (canvas + cards) and the node editor -----------------------------------------------
DESIGN = Spec(("canvas", "nodes"), {"canvas": N_("畫布"), "nodes": N_("節點")}, {"nodes": N_("選取有節點效果的物件")},
              arrange=lambda ident: (Group(["canvas"]), ()))
RAIL_W, SIDE_W, RIGHT_W = 64, 260, 300

LIGHT = {"window": "#e9e9ec", "panel": "#ffffff", "panel_alt": "#f3f3f5", "bar": "#f0f0f2", "chrome": "#f7f7f8",
         "raised": "#ffffff", "line": "#d0d0d4", "border": "#d9d9de", "frame": "#b9b9c0", "groove": "#c8c8ce",
         "handle": "#8a8a92", "text": "#1d1d22", "text_muted": "#5f5f68", "text_faint": "#8b8b93", "ne_canvas": "#f2f2f4",
         "ne_body": "#ffffff", "ne_head": "#e6e6ea", "ne_field": "#f6f6f8", "ne_link": "#55555c", "pv_surround": "#e4e4e8",
         "pv_edge": "#b0b0b8", "tl_ruler": "#f0f0f2", "tl_header": "#ececef", "tl_header_sel": "#d6d6de"}


class ArtboardLabel(QLabel):
    """The artboard's name and size above it: a click selects the artboard (Lunacy's way)."""
    clicked = Signal()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()


class Document:
    """One tab: a session and its canvas."""

    def __init__(self, root, kid, title):
        self.session = DesignSession(root, kid)
        self.canvas = Canvas(self.session)
        self.title = title


class Stage(QWidget):
    """The canvases (one per document, in a stack filling it) and the cards over them, placed by hand (relayout)."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.canvases = QStackedWidget(self)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.canvases.setGeometry(self.rect())
        self.win.relayout()


class DesignWindow(QMainWindow):
    def __init__(self, root=None, kid=None):
        super().__init__()
        self.setWindowTitle("KiaseDesign")
        self.docs = []
        self._thumbs = collections.OrderedDict()           # the layers' small pictures (layer_thumb), the least recently used going first
        self.current = -1
        # the tool in use and the way round the canvas: the library's canvas interaction layer (WALLS.md #8)
        self.canvas_tools = Tools(lambda: self.preview, SHAPE_KEYS, [[t[0] for t in tools] for _g, tools in GROUPS],
                                  works=lambda tool: TOOLS[tool][4], parent=self)
        self.rail_page = None                              # the side panel shown (None: closed, as it opens)
        self.side_w = SIDE_W
        self.platform = "網頁"
        self.workspace = (theme.hex("pv_surround"), 100.0)
        self.nav = Navigation(self.canvas_tools, self)
        self.nav.textAt.connect(lambda x, y: self.add_text((x, y)))

        # -- the stage and its cards -------------------------------------------------------------------
        self.stage = Stage(self)
        st = self.stage
        self.rail = IconRail(st)
        self.rail.toggled.connect(self.toggle_rail)
        self.side = SidePanel(st)
        self.side.hide()
        self.side.widthDragged.connect(self._side_dragged)
        self.side.heightDragged.connect(self._side_height_dragged)
        self.side_h = None                                 # (None: as tall as what it shows, up to the window)
        self.layers_page = self.side.layers
        self.layers = lp = self.layers_page.panel
        self.tools = ToolCard(st)
        self.tools.toolChosen.connect(self.set_tool)
        self.canvas_tools.changed.connect(self.tools.sync)      # (the card shows the tool in use)
        self.context = ContextBar(self, st)
        self.context.hide()
        self.design = DesignPanel(self, st)
        self.design.heightChanged.connect(self.relayout)
        self._wire_effects(self.design.effects)
        self.label = ArtboardLabel(st)                     # 畫板 1 1280×840, above the artboard's top left corner: a click picks it
        self.label.setObjectName("artboard_label")
        self.label.clicked.connect(lambda: self.session.select_artboard())
        self.toast_label = QLabel(st)
        self.toast_label.setStyleSheet(theme.sheet("background: @raised; border: 1px solid @border; border-radius: 6px; padding: 4px 10px;"))
        self.toast_label.hide()
        self.toast_timer = QTimer(self, singleShot=True, interval=4000)
        self.toast_timer.timeout.connect(self.toast_label.hide)

        # -- layers (KiaseCut's LayerPanel inside the 圖層 page) ---------------------------------------
        lp.thumb = self.layer_thumb
        lp.selectionPicked.connect(lambda ids, primary: self.session.select(ids, primary))
        lp.orderChanged.connect(self.restack)
        lp.flagToggled.connect(lambda tid, flag, on: self.session.apply(flag, edit.set_track_flag, tid, flag, on))
        lp.flagsToggled.connect(lambda tids, flag, on: self.session.apply(
            flag, lambda lvl: [edit.set_track_flag(lvl, t, flag, on) for t in tids]))
        lp.actionRequested.connect(self.layer_action)
        self.layers_page.pageChosen.connect(lambda kid: self.session.set_page(kid))
        self.layers_page.pageAdded.connect(lambda: self.session.add_page())

        # -- node editor (KiaseCut's; its own window, dockable back) ------------------------------------
        self.nodes = nd = NodeEditor()
        nd.moveRequested.connect(lambda eid, pos: self.node_edit("移動節點", edit.move_graph_nodes, eid, pos))
        nd.connectRequested.connect(lambda eid, a, b, sock, out: self.node_edit("連接節點", edit.connect_graph, eid, a, b, sock, out))
        nd.disconnectRequested.connect(lambda eid, b, sock: self.node_edit("中斷連接", edit.disconnect_graph, eid, b, sock))
        nd.removeRequested.connect(lambda eid, ids: self.node_edit("刪除節點", lambda lvl, cid, e: [
            edit.remove_graph_node(lvl, cid, e, n) for n in ids if n in edit.graph_of(lvl, cid, e)["nodes"]], eid))
        nd.addRequested.connect(lambda eid, node, x, y: self.node_edit("新增節點", edit.add_graph_node, eid, node, x, y))
        nd.paramEdited.connect(lambda eid, key, v: self.node_edit("調整效果", lambda lvl, cid, e: edit.set_param(
            lvl, cid, "fx:" + e, key, v, self.session.frame_us), eid))

        # -- the top bar, the documents, the docks ------------------------------------------------------
        self.topbar = None
        prefs.load()                                       # (the user's 使用習慣 / 快速鍵 / 按鍵行為, before any key is bound)
        if root is None:
            root, kid = document.build()
        self._add_doc(Document(root, kid, tr("範例設計")))
        self.topbar = TopBar(self)
        self.setMenuWidget(self.topbar)
        self.topbar.tabs.addTab(self.docs[0].title)
        self.topbar.tabChosen.connect(self.switch)
        self.topbar.tabClosed.connect(self.close_document)
        self.topbar.newRequested.connect(self.new_document)
        self.resize(1600, 960)
        self.panels = Panels(self, {"canvas": self.stage, "nodes": nd}, DESIGN)
        self.panels.arrange("design")
        self.panels.float_dock(self.panels["nodes"])            # the node editor floats by default (the user's preference)
        self.panels.set_usable("nodes", False)
        self.panels.changed.connect(self._canvas_title)
        self._canvas_title()
        self._place_floats()

        # -- keys: KiaseDesign's commands in KiaseCut's registry (prefs.py: Lunacy's keys, the user's 快速鍵 set on top) ------
        for key in ("layers", "components", "styles"):
            self.command("design.panel." + key, lambda k=key: self.toggle_rail(k))
        for tool, (_g, _n, k, _i, works) in TOOLS.items():
            if k and works:
                self.command("design.tool." + tool, lambda t=tool: self.key_tool(t))
        self.command("design.next_tab", lambda: self.cycle_tab(1))
        self.command("design.prev_tab", lambda: self.cycle_tab(-1))
        QApplication.instance().installEventFilter(self)          # (Space held: the hand)
        self.switch(0)

    def command(self, cid, slot):
        """A window action for command cid (its keys: shortcuts.keys(cid), kept in step with the user's set)."""
        a = QAction(self)
        a.setShortcutContext(Qt.WindowShortcut)
        a.triggered.connect(lambda _checked=False, f=slot: f())
        shortcuts.bind(cid, a)
        self.addAction(a)
        return a

    def open_settings(self):
        """偏好設定: KiaseCut's 使用習慣, 快速鍵 and 按鍵行為 pages (prefs.py)."""
        prefs.run_dialog(self)

    # -- documents -----------------------------------------------------------------------------------
    def _add_doc(self, doc):
        self.docs.append(doc)
        s = doc.session
        s.changed.connect(lambda d=doc: d is self.doc and self.refresh())
        s.selectionChanged.connect(lambda d=doc: d is self.doc and self.refresh())
        pv = doc.canvas.preview
        self.stage.canvases.addWidget(pv)
        self.nav.watch(pv)
        pv.shapeDrawn.connect(lambda key, rect: self.add_shape(key, rect))
        self.canvas_tools.watch(pv)                      # (a shape / a path done, V over the canvas: back to 選取)
        pv.surround = self._surround()
        pv.pixel_grid = PIXEL_GRID if self.pixel_grid_on() else 0.0
        pv.penFinished.connect(self.on_pen_finished)
        pv.regionChanged.connect(lambda _r, d=doc: d is self.doc and self.place_label())          # (the view moved or zoomed)

    @property
    def doc(self):
        return self.docs[self.current] if 0 <= self.current < len(self.docs) else None

    @property
    def session(self):
        return self.doc.session

    @property
    def canvas(self):
        return self.doc.canvas

    @property
    def preview(self):
        return self.doc.canvas.preview

    def new_document(self):
        """+ : a new, empty document in a tab of its own, in front."""
        self._add_doc(Document(*document.empty(), tr("未命名 {n}").format(n=len(self.docs) + 1)))
        i = self.topbar.tabs.addTab(self.docs[-1].title)
        self.topbar.tabs.setCurrentIndex(i)
        return self.docs[-1]

    def close_document(self, i):
        if not 0 <= i < len(self.docs):
            return
        if len(self.docs) == 1:
            self.new_document()
        doc = self.docs.pop(i)
        self.current = -1
        self.topbar.tabs.removeTab(i)
        self.stage.canvases.removeWidget(doc.canvas.preview)
        doc.canvas.preview.deleteLater()
        self.switch(self.topbar.tabs.currentIndex())

    def switch(self, i):
        """Tab i in front: its canvas, and the panels show its session (each keeps its own selection and history)."""
        if not 0 <= i < len(self.docs):
            return
        if self.doc is not None and i != self.current:
            self.set_tool("select")
        self.current = i
        if self.topbar is not None and self.topbar.tabs.currentIndex() != i:
            self.topbar.tabs.setCurrentIndex(i)
        self.stage.canvases.setCurrentWidget(self.preview)
        self.layers.opened = set()
        self.refresh()
        QTimer.singleShot(0, self.fit_all) if not getattr(self.doc, "fitted", False) else None
        self.doc.fitted = True

    def cycle_tab(self, step):
        self.switch((self.current + step) % len(self.docs))

    # -- the docks -----------------------------------------------------------------------------------
    def _canvas_title(self):
        """The stage's group shows no title bar (Lunacy's canvas has none); docks.GroupWidget always has one (WALLS.md #1)."""
        for g, gw in self.panels.groupw.items():
            if g.panels == ["canvas"]:
                gw.title.hide()

    def _place_floats(self):
        for f, w in self.panels.windows.items():
            g = self.geometry()
            w.setGeometry(g.x() + 360, g.y() + g.height() - 440, 800, 400)
            f.geom = [w.x(), w.y(), w.width(), w.height()]

    def dock_nodes(self):
        """The node editor back into the window (what dragging its window onto the window does)."""
        g = self.panels.layout.group_of("nodes")
        if g is not None and self.panels.layout.float_of(g) is not None:
            self.panels.dock_back(g)
            root = self.panels.layout.root
            if isinstance(root, Split) and len(root.children) == 2:       # (docks.dock_back puts it at the edge, narrow:
                root.sizes = [0.6, 0.4]                                 #  its tool bar wants room)
                self.panels.rebuild()
            self._canvas_title()

    def open_nodes(self, eid=None):
        """The node editor on effect eid of the selected layer, its window shown."""
        clips = self.session.selected_clips()
        if clips:
            self.nodes.show_clip(clips[0], want=eid)
        self.panels.show("nodes")
        for w in self.panels.windows.values():
            w.show()
            w.raise_()

    def closeEvent(self, e):
        self.shutdown()
        super().closeEvent(e)

    def shutdown(self):
        """Before the window goes: the docks' visibility signals must not reach Panels while Qt takes them apart (WALLS.md #13)."""
        QApplication.instance().removeEventFilter(self)
        self.panels.restoring = True
        for w in self.panels.windows.values():
            w.hide()

    # -- placing the cards ---------------------------------------------------------------------------
    def relayout(self):
        st = self.stage
        W, H = st.width(), st.height()
        x = GAP
        rail_h = min(self.rail.sizeHint().height(), H - 2 * GAP)
        self.rail.setGeometry(x, GAP, RAIL_W, rail_h)            # (only as tall as its icons)
        x += RAIL_W + GAP
        if self.rail_page is not None:
            want = self.side_h if self.side_h is not None else self.side.content_height()
            self.side.setGeometry(x, GAP, self.side_w, max(rail_h, min(want, H - 2 * GAP)))
            x += self.side_w + GAP
        th = self.tools.sizeHint().height()
        self.tools.setGeometry(x, GAP, self.tools.sizeHint().width(), min(th, H - 2 * GAP))
        left = x + self.tools.sizeHint().width() + GAP
        rw = min(self.design.wanted_width(RIGHT_W), W // 3)
        self.design.setGeometry(W - GAP - rw, GAP, rw, min(self.design.content_height(), H - 2 * GAP))
        right = W - 2 * GAP - rw
        cw = self.context.sizeHint().width()
        self.context.setGeometry(round(left + (right - left - cw) / 2), GAP, cw, 40)
        self.toast_label.adjustSize()
        self.toast_label.move(round(left + (right - left - self.toast_label.width()) / 2), H - GAP - self.toast_label.height())
        for w in (self.rail, self.side, self.tools, self.context, self.design, self.toast_label):
            w.raise_()
        self.place_label()

    def visible_rect(self):
        """The part of the canvas no card covers (where the artboard is fitted: the Preview's own fit is the whole widget)."""
        left = self.tools.geometry().right() + GAP
        right = self.design.geometry().left() - GAP
        return QRectF(left, GAP + 48, max(50, right - left), max(50, self.stage.height() - 2 * GAP - 48))

    def place_label(self):
        """The artboard's name and size above its top left corner; the zoom % in the top bar."""
        if self.doc is None:
            return
        pv = self.preview
        lvl = self.session.level()
        self.label.setText(f"{lvl.get('name', '')}  {lvl['width']}×{lvl['height']}")
        self.label.setStyleSheet(theme.sheet("color: @text_muted;"))
        self.label.adjustSize()
        p = pv.canvas_to_widget(0, 0)
        self.label.move(round(p.x()), round(p.y()) - self.label.height() - 4)
        self.label.raise_()
        for w in (self.rail, self.side, self.tools, self.context, self.design):
            w.raise_()
        if self.topbar is not None:
            self.topbar.zoom.setText(f"{self.zoom_percent_now():.0f}%")

    def toast(self, text):
        self.toast_label.setText(text)
        self.toast_label.show()
        self.relayout()
        self.toast_timer.start()

    # -- the icon rail -------------------------------------------------------------------------------
    def toggle_rail(self, page):
        """Alt+1 / 2 / 3, or its icon: that panel open beside the rail, or closed when it is the one open."""
        self.rail_page = None if self.rail_page == page else page
        self.rail.sync(self.rail_page)
        self.side.setVisible(self.rail_page is not None)
        if self.rail_page is not None:
            self.side.show_page(self.rail_page)
        self.relayout()

    def _side_dragged(self, dx):
        self.side_w = max(200, min(600, self.side_w + dx))
        self.relayout()

    def _side_height_dragged(self, dy):
        """The side panel's bottom edge dragged: no shorter than the rail, no taller than the window."""
        h = (self.side_h if self.side_h is not None else self.side.height()) + dy
        self.side_h = max(self.rail.height(), min(self.stage.height() - 2 * GAP, h))
        self.relayout()

    # -- the session to the panels -------------------------------------------------------------------
    def refresh(self):
        s = self.session
        level = s.level()
        for cid in s.selected_ids:                               # a layer picked inside groups: its groups open in the list
            g = edit.layer_parent(level, cid)
            while g:
                self.layers.opened.add(g)
                g = edit.layer_parent(level, g)
        self.layers_page.set_pages(s.pages(), s.kid)
        self.layers_page.set_layers(level, s.selected_ids, s.primary)
        clips = s.selected_clips()
        self.design.refresh()
        self.context.sync(clips)
        sel = clips[0] if clips else None
        graph = len(clips) == 1 and any(e.get("filter") in fx.GRAPHS for e in sel.get("effects") or [])
        if getattr(self, "panels", None) is not None:
            self.panels.set_usable("nodes", bool(graph))
        self.nodes.show_clip(sel if graph else None, t=s.frame_us - sel["start_us"] if graph else 0)
        self.relayout()

    def layer_thumb(self, c, level):
        """A layer's small picture (MainWindow.layer_thumb, without its thread), kept until the layer, the artboard's size
        or the fonts change (as MainWindow's: a thousand layers drew a thousand of them at every refresh)."""
        try:
            key = pickle.dumps((c, level["width"], level["height"], self.session.root["fps"], fonts.map_key()),
                               pickle.HIGHEST_PROTOCOL)
        except (pickle.PicklingError, TypeError, ValueError, RecursionError):
            key = None
        if key is not None and key in self._thumbs:
            self._thumbs.move_to_end(key)
            return self._thumbs[key]
        pix = self._draw_thumb(c, level)
        if key is not None and pix is not None:
            self._thumbs[key] = pix
            while len(self._thumbs) > THUMBS_KEPT:
                self._thumbs.popitem(last=False)
        return pix

    def _draw_thumb(self, c, level):
        bw, bh = round(THUMB_H * 16 / 9), THUMB_H
        k = min(bw / level["width"], bh / level["height"])
        w, h = max(2, round(level["width"] * k)), max(2, round(level["height"] * k))
        view = {"width": level["width"], "height": level["height"], "fps": self.session.root["fps"], "duration_us": 1,
                "tracks": [{"id": "_", "kind": "video", "clips": [c]}], "compounds": self.session.root.get("compounds", {})}
        was = gpu.enabled
        gpu.enabled = False
        try:
            img = self.canvas.renderer.render(view, 0, w, h, alpha=True)
        except Exception:
            return None
        finally:
            gpu.enabled = was
        pix = QPixmap(w, h)
        pix.fill(Qt.white)
        p = QPainter(pix)
        for y in range(0, h, 5):
            for x in range(0, w, 5):
                if (x // 5 + y // 5) % 2:
                    p.fillRect(x, y, 5, 5, Qt.lightGray)
        p.drawImage(0, 0, img)
        p.end()
        return pix

    # -- view ----------------------------------------------------------------------------------------
    def zoom_percent_now(self):
        return self.preview.zoom_percent()

    def fit_rect(self, l, r, t, b, margin=0.92):
        """Canvas rectangle (left, right, top, bottom) fitted in the part of the canvas no card covers."""
        self.preview.fit_canvas_rect(l, r, t, b, self.visible_rect(), margin)

    def fit_all(self):
        self.fit_rect(0, self.preview.W, 0, self.preview.H)

    def fit_selection(self):
        r = self.preview.selection_rect()
        if r:
            self.fit_rect(*r)

    def fit_side(self, side):
        pv = self.preview
        vis = self.visible_rect()
        s = vis.width() * 0.95 / pv.W if side == "w" else vis.height() * 0.95 / pv.H
        pv.set_zoom_percent(s * 100, vis)

    def zoom_percent(self, p):
        self.preview.set_zoom_percent(p, self.visible_rect())

    def zoom_by(self, k):
        self.preview.zoom_to(self.preview.zoom * k, self.visible_rect().center())

    def pixel_grid_on(self):
        return getattr(self, "_pixel_grid", True)

    def set_pixel_grid(self, on):
        """像素格線: a line along every artboard px from PIXEL_GRID % on, on every tab's canvas."""
        self._pixel_grid = bool(on)
        for d in self.docs:
            d.canvas.preview.pixel_grid = PIXEL_GRID if on else 0.0
            d.canvas.preview.update()

    def set_view(self, what, on):
        pv = self.preview
        if what == "rulers":
            pv.show_rulers = on
        else:
            pv.show_grid = on
        pv.view_changed()

    def set_light(self, on):
        """淺色 / 深色: a theme of the whole program (theme.use is global: every window, KiaseCut's too; WALLS.md #9)."""
        theme.use(LIGHT if on else {}, "kiasedesign:light" if on else theme.BUILTIN)
        look.restyle(QApplication.instance())
        self.tools.sync(self.tool)
        if not self.workspace_custom():
            self.workspace = (theme.hex("pv_surround"), 100.0)
        for d in self.docs:                                  # (a chosen colour less than opaque is mixed with the new window colour)
            d.canvas.preview.surround = self._surround()
        self.refresh()

    def workspace_custom(self):
        return getattr(self, "_workspace_set", False)

    def set_workspace(self, colour, opacity):
        """工作區: the colour round the artboard - each canvas's own (Preview.surround); the theme's when it was never
        chosen (it then follows a theme change)."""
        self._workspace_set = colour is not None
        colour = colour or theme.hex("pv_surround")
        self.workspace = (colour, float(opacity))
        for d in self.docs:
            d.canvas.preview.surround = self._surround()
            d.canvas.preview.update()
        self.design.refresh()

    def _surround(self):
        """The colour the canvases show round the artboard (None: the theme's)."""
        from PySide6.QtGui import QColor
        colour, opacity = self.workspace
        if not self.workspace_custom() and opacity >= 100:
            return None
        c, under = QColor(colour), theme.q("window")
        k = max(0.0, min(1.0, opacity / 100))
        return QColor.fromRgbF(*(a * k + b * (1 - k) for a, b in zip(c.getRgbF()[:3], under.getRgbF()[:3]))).name()

    def set_platform(self, p):
        self.platform = p

    # -- tools ---------------------------------------------------------------------------------------
    @property
    def tool(self):
        return self.canvas_tools.tool

    def key_tool(self, tool):
        """A tool's key: that tool; pressed again while it is in use, the next one of its group."""
        self.set_tool(self.canvas_tools.next_in_group(tool) if self.tool == tool else tool)

    def set_tool(self, tool):
        if not TOOLS[tool][4]:
            self.toast(tr("{name}：尚未實作").format(name=tr(TOOLS[tool][1])))
            return
        self.canvas_tools.set(tool)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.tool != "select":
            self.set_tool("select")
            return
        super().keyPressEvent(e)

    def eventFilter(self, obj, e):
        """Space held (not while typing): the hand, as Lunacy's."""
        t = e.type()
        if t in (QEvent.KeyPress, QEvent.KeyRelease) and e.key() == Qt.Key_Space and not e.isAutoRepeat() and self.isActiveWindow():
            f = QApplication.focusWidget()
            if not isinstance(f, (QLineEdit, QAbstractSpinBox, QPlainTextEdit, QTextEdit)):
                self.nav.space = t == QEvent.KeyPress
                self.preview.setCursor(Qt.OpenHandCursor) if self.nav.space else self.preview.unsetCursor()
        return False

    # -- edits ---------------------------------------------------------------------------------------
    def undo(self):
        self.session.undo()

    def redo(self):
        self.session.redo()

    def node_edit(self, label, fn, eid, *args):
        """An edit of node effect eid of the one selected layer (MainWindow.node_clip + on_node_*)."""
        clips = self.session.selected_clips()
        if len(clips) == 1:
            cid = clips[0]["id"]
            self.session.apply(label, lambda lvl: fn(lvl, cid, eid, *args))

    def align(self, how):
        moves = self.preview.align_moves(how)
        if moves:
            self.canvas.on_moves(moves)

    def distribute(self):
        moves = self.preview.space_moves()
        if moves:
            self.canvas.on_moves(moves)

    def restack(self, orders):
        def fn(lvl):
            for parent, ids in orders.items():
                edit.set_layer_order(lvl, ids, parent or None)
        self.session.apply("圖層順序", fn)

    def layer_action(self, action):
        s = self.session
        ids = [c["id"] for c in s.selected_clips()]
        if action.startswith("bool:"):
            op = action[5:]
            self.boolean(op, next(n for n, o in pentool.OPS if o == op))
        elif action == "text":
            self.add_text()
        elif action == "group" and ids:
            g = s.apply_root("群組", lambda root, lvl: edit.make_group(root, lvl, ids))
            if g:
                s.select({g["id"]}, g["id"])
        elif action == "delete" and ids:
            s.apply("刪除", edit.delete_many, ids)
        elif action in ("up", "down") and ids:
            level = s.level()
            orders = {}
            step = -1 if action == "up" else 1
            for cid in ids:
                parent = edit.layer_parent(level, cid) or ""
                holder = edit.find(level, parent)[1] if parent else level
                orders.setdefault(parent, [c["id"] for c in edit.layers(holder)])
            for order in orders.values():
                for cid in [k for k in (order if step < 0 else reversed(order)) if k in ids]:
                    i = order.index(cid)
                    j = i + step
                    if 0 <= j < len(order) and order[j] not in ids:
                        order[i], order[j] = order[j], order[i]
            self.restack(orders)

    def boolean(self, op, name):
        """MainWindow.path_boolean, copied: a selected boolean group changes its operation, two or more shapes become one."""
        s = self.session
        clips = s.selected_clips()
        done = [c for c in clips if project.is_group(c) and (c.get("matte") or {}).get("boolean")]
        if done and len(done) == len(clips):
            s.apply("路徑運算", lambda lvl: [edit.set_group_boolean(lvl, g["id"], op) for g in done])
            return
        ids = [c["id"] for c in clips if project.boolean_operand(c)]
        if len(ids) < 2:
            self.toast(tr("路徑運算：先選兩個以上的形狀或文字（Ctrl+點）"))
            return

        def fn(root, lvl):
            g = edit.make_group(root, lvl, ids)
            edit.set_group_boolean(lvl, g["id"], op)
            g["name"] = tr("路徑運算：{name}").format(name=tr(name))
            return g
        g = s.apply_root("路徑運算", fn)
        if g:
            s.select({g["id"]}, g["id"])

    def add_shape(self, key, rect=None):
        """A shape layer (MainWindow.on_shape_drawn / place_asset glue: an asset's SVG stored, placed, given its parameters)."""
        s = self.session
        lvl = s.level()
        W, H = lvl["width"], lvl["height"]
        p = assets.make(assets.get(key), "#7a7aff", "#000000", W, H)
        if rect is not None:
            p.update(w=max(1, round(rect.width())), h=max(1, round(rect.height())))
        path = assets.store(document._media_dir(), p)

        def fn(level):
            c = library.place_item(level, assets.item(p, path), None, 0)
            c["asset"] = p
            if rect is not None:
                c["transform"]["x"] = round((rect.center().x() - W / 2) / (W / 2), 5)
                c["transform"]["y"] = round((H / 2 - rect.center().y()) / (H / 2), 5)
            return c
        c = s.apply("加入形狀", fn)
        if c:
            s.select({c["id"]}, c["id"])

    def add_text(self, at=None):
        """A text layer (at: canvas px where the text tool was clicked), then back to 選取."""
        s = self.session
        lvl = s.level()
        W, H = lvl["width"], lvl["height"]

        def fn(level):
            c = edit.add_text(level, 0, "Text", style={"color": [0.1, 0.1, 0.12]})
            if at is not None:
                c["transform"]["x"] = round((at[0] - W / 2) / (W / 2), 5)
                c["transform"]["y"] = round((H / 2 - at[1]) / (H / 2), 5)
            return c
        c = s.apply("加入文字", fn)
        if c:
            s.select({c["id"]}, c["id"])
        if self.tool == "text":
            self.set_tool("select")

    def add_effect(self, ref):
        clips = self.session.selected_clips()
        if clips:
            self.session.apply("加入效果", edit.add_effect, clips[0]["id"], ref)

    def edit_path(self):
        if not self.preview.pen_edit():
            self.toast(tr("編輯路徑：這個形狀還不能直接改點（要先轉成路徑）"))

    def on_pen_finished(self, parts):
        """A path drawn with the pen: a 路徑 layer (MainWindow.add_path_clips, copied)."""
        s = self.session
        lvl = s.level()
        W, H = lvl["width"], lvl["height"]
        p, (cx, cy) = assets.path_params(parts, "#7a7aff")
        path = assets.store(document._media_dir(), p)

        def fn(level):
            c = library.place_item(level, assets.item(p, path), None, 0)
            c["asset"] = p
            c["transform"]["x"], c["transform"]["y"] = (cx - W / 2) / (W / 2), (H / 2 - cy) / (H / 2)
            return c
        c = s.apply("鋼筆", fn)
        if c:
            s.select({c["id"]}, c["id"])

    def export_png(self, path, k=1):
        v = self.session.view()
        was = gpu.enabled
        gpu.enabled = False
        try:
            from kiasecut import render
            render.Renderer().render(v, 0, v["width"] * k, v["height"] * k, alpha=True).save(path)
        finally:
            gpu.enabled = was

    # -- effects: KiaseCut's 效果 panel in the 效果 card (MainWindow's ef.* connections, cut down) ----------------------
    def _wire_effects(self, ef):
        s = lambda: self.session                                   # noqa: E731  (the tab in front)

        def each(label, ids, fn):
            def run(lvl):
                for cid in ids:
                    try:
                        fn(lvl, cid)
                    except edit.EditError:
                        pass                                  # (a clip of the selection without that effect)
            s().apply(label, run)
        ef.addRequested.connect(lambda ids, ref: each("新增效果", ids, lambda lvl, cid: edit.put_effect(lvl, cid, ref)))
        ef.removeRequested.connect(lambda ids, eid: each("移除效果", ids, lambda lvl, cid: edit.remove_effect(lvl, cid, eid)))
        ef.enabledChosen.connect(lambda ids, eid, on: each("啟用效果" if on else "停用效果", ids,
                                                           lambda lvl, cid: edit.set_effect_enabled(lvl, cid, eid, on)))
        ef.moveRequested.connect(lambda ids, eid, d: each("調整效果順序", ids, lambda lvl, cid: edit.move_effect(lvl, cid, eid, d)))
        ef.overscanChosen.connect(lambda ids, eid, v: each("延伸範圍", ids, lambda lvl, cid: edit.set_effect_overscan(lvl, cid, eid, v)))
        ef.maskKindChosen.connect(lambda ids, eid, kind: each("效果範圍", ids, lambda lvl, cid: edit.set_effect_mask(lvl, cid, eid, kind, 0)))
        ef.maskInvertChosen.connect(lambda ids, eid, on: each("反轉效果範圍", ids,
                                                              lambda lvl, cid: edit.set_effect_mask_invert(lvl, cid, eid, on, 0)))
        ef.sourceKindChosen.connect(lambda ids, eid, name, kind: each("效果來源", ids,
                                                                      lambda lvl, cid: edit.set_effect_source(lvl, cid, eid, name, kind)))
        ef.shapeChosen.connect(lambda ids, eid, nid, shape, col: each("形狀", ids,
                                                                      lambda lvl, cid: edit.set_effect_shape(lvl, cid, eid, nid, shape, col)))
        ef.paramEdited.connect(lambda ids, group, key, value: each("調整效果", ids,
                                                                   lambda lvl, cid: edit.set_param(lvl, cid, group, key, value, 0)))
        ef.keyToggled.connect(lambda *_a: self.toast(tr("KiaseDesign 是靜態的：沒有關鍵幀")))
        ef.liveEdited.connect(lambda ids, group, key, value: ids and s().set_live((ids[0], group, {key: value})))
        ef.liveCancelled.connect(lambda: s().set_live(None))
        ef.backdropChosen.connect(self.on_backdrop)
        ef.nodesRequested.connect(self.open_nodes)

    def on_backdrop(self, ids, on, hide):
        """套用至背景 / 隱藏本體 (MainWindow.on_backdrop_chosen): edit.set_backdrop on the picture layers of ids."""
        s = self.session
        ids = [cid for cid in ids if (s.clip(cid) or {}).get("type") != "filter"]
        label = tr("套用至背景") if on else tr("取消套用至背景") if on is not None else tr("隱藏本體")
        s.apply(label, lambda lvl: [edit.set_backdrop(lvl, cid, on, hide) for cid in ids])

    # -- 匯出 / colour variables ---------------------------------------------------------------------------
    def export_targets(self):
        """[(name, view, crop rect in canvas px or None, clip or None)]: each selected layer alone, or the artboard."""
        s = self.session
        lvl = s.level()
        base = {"width": lvl["width"], "height": lvl["height"], "fps": s.root["fps"], "duration_us": 1,
                "compounds": s.root.get("compounds", {})}
        clips = s.selected_clips()
        if not clips:
            return [(lvl.get("name") or "artboard", s.view(), None, None)]
        out = []
        for c in clips:
            b = self.design.box_of(c)
            pts = b.corners() if hasattr(b, "corners") else []
            if pts:
                xs, ys = [p.x() for p in pts], [p.y() for p in pts]
                crop = QRectF(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))
            else:
                crop = QRectF(b.cx - b.w / 2, b.cy - b.h / 2, b.w, b.h)
            out.append((c.get("name") or c["id"], dict(base, tracks=[{"id": "_", "kind": "video", "clips": [c]}]), crop, c))
        return out

    def export_files(self, folder, rows):
        """Every target in every row's scale / suffix / format into folder; the paths written. SVG: built-in shapes only
        (assets.svg); a text, a group or the artboard has none (WALLS.md #17)."""
        from kiasecut import render
        written = []
        for name, view, crop, c in self.export_targets():
            for r in rows:
                fmt = r["format"].lower()
                path = os.path.join(folder, f"{name}{r['suffix']}.{fmt}")
                if fmt == "svg":
                    a = (c or {}).get("asset")
                    if not a:
                        continue
                    with open(path, "w", encoding="utf-8") as fh:
                        fh.write(assets.svg(assets.at(a, 0)))
                    written.append(path)
                    continue
                k = float(r["scale"])
                was = gpu.enabled
                gpu.enabled = False
                try:
                    img = render.Renderer().render(view, 0, round(view["width"] * k), round(view["height"] * k), alpha=fmt != "jpg")
                finally:
                    gpu.enabled = was
                if c is None and fmt != "jpg":                     # (the artboard: on its own fill)
                    from PySide6.QtGui import QColor, QImage
                    lvl = self.session.level()
                    under = QImage(img.size(), QImage.Format_ARGB32_Premultiplied)
                    under.fill(QColor(lvl.get("design_fill", "#ffffff")) if lvl.get("design_fill_on", True) else Qt.transparent)
                    p = QPainter(under)
                    p.drawImage(0, 0, img)
                    p.end()
                    img = under
                if crop is not None:
                    img = img.copy(round(crop.x() * k), round(crop.y() * k), max(1, round(crop.width() * k)),
                                   max(1, round(crop.height() * k)))
                if img.save(path):
                    written.append(path)
        return written

    def export_selected(self, rows):
        from PySide6.QtWidgets import QFileDialog
        folder = QFileDialog.getExistingDirectory(self, tr("匯出到"))
        if folder:
            done = self.export_files(folder, rows)
            self.toast(tr("已匯出 {n} 個檔案").format(n=len(done)))

    def add_colour_variable(self, col):
        """建立顏色變數: a colour of the 全局參數架 (KiaseCut's global parameters, the nearest thing to Lunacy's variables). Its
        name must be an expression name (letters, digits, _): color1, color2 ... (WALLS.md #16)."""
        rgba = [round(x, 4) for x in col.getRgbF()]
        from kiasecut import rack
        n = 1
        while rack.by_name(self.session.root, f"color{n}") is not None:
            n += 1
        name = f"color{n}"
        made = self.session.apply_root(tr("建立顏色變數"), lambda root, _lvl: edit.add_rack_param(root, name, rgba, "color"))
        self.toast(tr("已建立顏色變數 {name}（全局參數架）").format(name=name) if made else tr("無法建立顏色變數"))
        return made

    def pick(self, name):
        """Select the layer called name (for the screenshots and tests)."""
        c = next((c for c in project.walk_clips(self.session.level()["tracks"]) if c.get("name") == name), None)
        self.session.select({c["id"]} if c else set(), c["id"] if c else None)
        return c


