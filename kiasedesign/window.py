"""KiaseDesign's window: a shell assembled from KiaseCut's UI kit, laid out like Lunacy.

    ┌──────────────── tool bar (select, frame, rectangle, ellipse, pen, text, boolean ops) ───────────────┐
    │ layers        │                 canvas (KiaseCut's Preview)                     │ inspector          │
    └───────────────┴─────────────────────────────────────────────────────────────────┴────────────────────┘
    node editor: a floating window (dockable back by dragging it onto the window)

Every panel is a KiaseCut dock (ui/docks.py Panels, with a Spec of KiaseDesign's own), so panels can be moved, tabbed,
floated and docked back. The glue between them is kept small and marked; WALLS.md says what had to be written again here
because the kit could not be reused as it is.
"""
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QMainWindow, QPushButton, QWidget

from kiasecut import assets, edit, fx, project
from kiasecut.i18n import N_, tr
from kiasecut.ui import icons, pentool
from kiasecut.ui.docks import Panels, Spec
from kiasecut.ui.dockmodel import H, V, Group, Split
from kiasecut.ui.inspector import Inspector
from kiasecut.ui.layers import LayerPanel
from kiasecut.ui.node_editor import NodeEditor

from . import document
from .canvas import Canvas
from .session import DesignSession

# -- the panels (a Spec of our own: docks.MAIN is KiaseCut's) ---------------------------------------------------------
ORDER = ("tools", "layers", "canvas", "inspector", "nodes")
TITLES = {"tools": N_("工具"), "layers": N_("圖層"), "canvas": N_("畫布"), "inspector": N_("屬性"), "nodes": N_("節點")}
NOTES = {"nodes": N_("選取有節點效果的物件")}
FAMILIES = (("layers",), ("inspector", "nodes"), ("canvas",))


def _arrange(ident):
    """Lunacy's layout: tool bar on top, layers left, the canvas big in the middle, properties right. The node editor is not
    in the tree: DesignWindow floats it after arranging (Spec.arrange cannot say "floating": WALLS.md #9)."""
    middle = Split(V, [Group(["tools"]), Group(["canvas"])], [44, 900])
    root = Split(H, [Group(["layers"]), middle, Group(["inspector"])], [260, 1100, 340])
    return root, ()


DESIGN = Spec(ORDER, TITLES, NOTES, used=("inspector", "nodes"), families=FAMILIES, arrange=_arrange, active="inspector",
              bars=("tools",))

TOOLS = (("select", "select", N_("選取 (V)")), ("frame", "outside", N_("畫板 / 框架 (F)")), ("rect", "shape:rect", N_("矩形 (R)")),
         ("ellipse", "shape:circle", N_("橢圓 (E)")), ("pen", "pen", N_("鋼筆 (P)")), ("text", "text", N_("文字 (T)")))


class ToolBar(QWidget):
    """The top tool bar. KiaseCut's ToolStrip (ui/toolstrip.py) cannot be reused: it takes the MainWindow and reads
    win.pen_btn, win.guides_btn, win.overflow_btn, win.mask_panel, win.do_text, win.settings() (WALLS.md #7). This one
    drives the Preview's own tools (shape_begin / pen_begin) and the window's actions instead."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setObjectName("toolstrip")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 2, 4, 2)
        lay.setSpacing(2)
        self.buttons = {}
        for key, icon, tip in TOOLS:
            b = QPushButton()
            b.setObjectName("tool")
            b.setIcon(icons.icon(icon))
            b.setIconSize(QSize(20, 20))
            b.setFixedSize(34, 34)
            b.setToolTip(tr(tip))
            b.setCheckable(key != "text")
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _=False, k=key: win.use_tool(k))
            lay.addWidget(b)
            self.buttons[key] = b
        lay.addSpacing(12)
        for name, op in pentool.OPS:                        # 路徑運算 (非破壞性): the layers' right-click menu has them too
            b = QPushButton(tr(name))
            b.setToolTip(tr("路徑運算：{name}").format(name=tr(name)))
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _=False, op=op, name=name: win.boolean(op, name))
            lay.addWidget(b)
            self.buttons["bool:" + op] = b
        lay.addStretch(1)
        self.sync("select")

    def sync(self, tool):
        for key, b in self.buttons.items():
            if b.isCheckable():
                b.setChecked(key == tool)

    def set_lying(self, lying):                             # (docks.GroupWidget.fit_bar asks a tool bar to lie or stand)
        self.lying = lying


class DesignWindow(QMainWindow):
    def __init__(self, root=None, kid=None):
        super().__init__()
        self.setWindowTitle("KiaseDesign")
        if root is None:
            root, kid = document.build()
        self.session = s = DesignSession(root, kid)
        self.tool = "select"

        # -- the canvas ------------------------------------------------------------------------------
        self.canvas = Canvas(s)
        pv = self.preview = self.canvas.preview
        pv.shapeDrawn.connect(self.on_shape_drawn)
        pv.shapeToolToggled.connect(lambda on: on or self._tool_ended())
        pv.penToggled.connect(lambda on: on or self._tool_ended())
        pv.penFinished.connect(self.on_pen_finished)
        pv.selectToolRequested.connect(lambda: self.use_tool("select"))      # (V over the canvas: KiaseCut's 快速鍵 preview.select)

        # -- layers (KiaseCut's 製圖 layer list, reused) ----------------------------------------------------
        self.layers = lp = LayerPanel()
        lp.selectionPicked.connect(lambda ids, primary: s.select(ids, primary))
        lp.orderChanged.connect(self.restack)
        lp.flagToggled.connect(lambda tid, flag, on: s.apply(flag, edit.set_track_flag, tid, flag, on))
        lp.flagsToggled.connect(lambda tids, flag, on: s.apply(flag, lambda lvl: [edit.set_track_flag(lvl, t, flag, on) for t in tids]))
        lp.actionRequested.connect(self.layer_action)
        lp.thumb = self.layer_thumb                              # (MainWindow.layer_thumb: a hook the panel leaves to the window)
        lp.shapeRequested.connect(lambda key: self.add_shape("shape." + key if not key.startswith("shape.") else key))

        # -- inspector (KiaseCut's 屬性, reused) ---------------------------------------------------------
        self.inspector = ins = Inspector()
        ins.paramEdited.connect(self.on_param_edited)
        ins.textEdited.connect(lambda ids, fields: s.apply("修改文字", lambda lvl: [edit.set_text(lvl, c, **fields) for c in ids],
                                                            merge=("text", tuple(ids), tuple(sorted(fields)))))
        ins.alignRequested.connect(self.on_align)

        # -- node editor (KiaseCut's, reused; MainWindow connects 62 of its signals - the few a skeleton needs here) ----
        self.nodes = nd = NodeEditor()
        nd.moveRequested.connect(lambda eid, pos: self.node_edit("移動節點", edit.move_graph_nodes, eid, pos))
        nd.connectRequested.connect(lambda eid, a, b, sock, out: self.node_edit("連接節點", edit.connect_graph, eid, a, b, sock, out))
        nd.disconnectRequested.connect(lambda eid, b, sock: self.node_edit("中斷連接", edit.disconnect_graph, eid, b, sock))
        nd.removeRequested.connect(lambda eid, ids: self.node_edit("刪除節點", lambda lvl, cid, e: [
            edit.remove_graph_node(lvl, cid, e, n) for n in ids if n in edit.graph_of(lvl, cid, e)["nodes"]], eid))
        nd.addRequested.connect(lambda eid, node, x, y: self.node_edit("新增節點", edit.add_graph_node, eid, node, x, y))
        nd.paramEdited.connect(lambda eid, key, v: self.node_edit("調整效果", lambda lvl, cid, e: edit.set_param(
            lvl, cid, "fx:" + e, key, v, self.session.frame_us), eid))

        # -- the tool bar and the panels -----------------------------------------------------------------
        self.toolbar = ToolBar(self)
        self.panels = Panels(self, {"tools": self.toolbar, "layers": lp, "canvas": pv, "inspector": ins, "nodes": self.nodes}, DESIGN)
        self.resize(1600, 960)
        self.panels.arrange("design")
        self.panels.float_dock(self.panels["nodes"])            # the node editor floats by default (the user's preference)
        self.panels.set_usable("nodes", False)
        self._place_floats()

        # -- undo / redo / tools keys ---------------------------------------------------------------------
        QShortcut(QKeySequence.Undo, self, self.undo)
        QShortcut(QKeySequence.Redo, self, self.redo)
        QShortcut(QKeySequence("Ctrl+Shift+Z"), self, self.redo)
        for key, ch in (("select", "V"), ("frame", "F"), ("rect", "R"), ("ellipse", "E"), ("pen", "P"), ("text", "T")):
            QShortcut(QKeySequence(ch), self, lambda k=key: self.use_tool(k))

        s.changed.connect(self.refresh)
        s.selectionChanged.connect(self.refresh)
        self.refresh()

    def _place_floats(self):
        """Where the floating node editor sits at first: over the lower part of the canvas."""
        for f, w in self.panels.windows.items():
            g = self.geometry()
            w.setGeometry(g.x() + 300, g.y() + g.height() - 430, 760, 400)
            f.geom = [w.x(), w.y(), w.width(), w.height()]

    # -- the session to the panels (MainWindow.refresh_inspector + _update_layers, cut down) -----------------
    def refresh(self):
        s = self.session
        level = s.level()
        for cid in s.selected_ids:                               # a layer picked inside groups: its groups open in the list
            g = edit.layer_parent(level, cid)                     # (MainWindow.pick_in_group does it for the timeline's)
            while g:
                self.layers.opened.add(g)
                g = edit.layer_parent(level, g)
        self.layers.set_layers(level, s.selected_ids, s.primary)
        clips = s.selected_clips()
        self.inspector.show_clips(clips, s.frame_us, s.root["fps"], times=[s.frame_us - c["start_us"] for c in clips])
        sel = clips[0] if clips else None
        graph = len(clips) == 1 and any(e.get("filter") in fx.GRAPHS for e in sel.get("effects") or [])
        self.panels.set_usable("nodes", bool(graph))
        self.nodes.show_clip(sel if graph else None, t=s.frame_us - sel["start_us"] if graph else 0)

    def layer_thumb(self, c, level):
        """A layer's small picture (MainWindow.layer_thumb, without its cache and its thread): the clip alone, drawn at the
        frozen frame on a checkerboard."""
        from PySide6.QtGui import QPainter, QPixmap
        from kiasecut import gpu
        from kiasecut.ui.layers import THUMB_H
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

    # -- edits -------------------------------------------------------------------------------------------
    def node_edit(self, label, fn, eid, *args):
        """An edit of the node effect eid of the one selected clip (MainWindow.node_clip + on_node_*: the clip the editor shows)."""
        clips = self.session.selected_clips()
        if len(clips) == 1:
            cid = clips[0]["id"]
            self.session.apply(label, lambda lvl: fn(lvl, cid, eid, *args))

    def undo(self):
        self.session.undo()

    def redo(self):
        self.session.redo()

    def on_param_edited(self, ids, group, key, value):
        t = self.session.frame_us
        self.session.apply("調整", lambda lvl: [edit.set_param(lvl, cid, group, key, edit.pivot_value(lvl, cid, group, key, value, t), t)
                                               for cid in ids], merge=("param", tuple(ids), group, key))

    def on_align(self, how):
        moves = self.preview.align_moves(how)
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
            self.statusBar().showMessage(tr("路徑運算：先選兩個以上的形狀或文字（Ctrl+點）"), 5000)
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
            from kiasecut import library
            c = library.place_item(level, assets.item(p, path), None, 0)
            c["asset"] = p
            if rect is not None:
                c["transform"]["x"] = round((rect.center().x() - W / 2) / (W / 2), 5)
                c["transform"]["y"] = round((H / 2 - rect.center().y()) / (H / 2), 5)
            return c
        c = s.apply("加入形狀", fn)
        if c:
            s.select({c["id"]}, c["id"])

    def add_text(self):
        c = self.session.apply("加入文字", lambda lvl: edit.add_text(lvl, 0, "Text", style={"color": [0.1, 0.1, 0.12]}))
        if c:
            self.session.select({c["id"]}, c["id"])

    def add_frame(self):
        """畫板 / 框架: KiaseCut has no frame object inside a picture; the nearest is a group with its own canvas size."""
        self.statusBar().showMessage(tr("畫板：KiaseCut 的模型裡沒有畫板物件（WALLS.md #10）"), 5000)

    # -- tools ---------------------------------------------------------------------------------------------
    def use_tool(self, key):
        pv = self.preview
        pv.shape_end()
        if pv.pen is not None:                                   # (MainWindow.toggle_pen: a path being drawn is kept)
            pv._pen_finish() if pv.pen["edit"] is None else pv.pen_end()
        self.tool = key
        if key in ("rect", "ellipse"):
            pv.shape_begin("shape.rect" if key == "rect" else "shape.circle")
        elif key == "pen":
            pv.pen_begin()
        elif key == "text":
            self.add_text()
            self.tool = "select"
        elif key == "frame":
            self.add_frame()
            self.tool = "select"
        self.toolbar.sync(self.tool)

    def _tool_ended(self):
        if self.preview.shape_tool is None and self.preview.pen is None:
            self.tool = "select"
            self.toolbar.sync("select")

    def on_shape_drawn(self, key, rect):
        self.add_shape(key, rect)

    def on_pen_finished(self, parts):
        """A path drawn with the pen: a 路徑 layer (MainWindow.on_pen_finished does this through new_asset + store_asset)."""
        s = self.session
        lvl = s.level()
        W, H = lvl["width"], lvl["height"]
        p, (cx, cy) = assets.path_params(parts, "#7a7aff")
        path = assets.store(document._media_dir(), p)

        def fn(level):
            from kiasecut import library
            c = library.place_item(level, assets.item(p, path), None, 0)
            c["asset"] = p
            c["transform"]["x"], c["transform"]["y"] = (cx - W / 2) / (W / 2), (H / 2 - cy) / (H / 2)
            return c
        c = s.apply("鋼筆", fn)
        if c:
            s.select({c["id"]}, c["id"])

    def closeEvent(self, e):
        self.shutdown()
        super().closeEvent(e)

    def shutdown(self):
        """Before the window goes: the docks' visibility signals reach Panels while Qt takes them apart (a RuntimeError
        "Signal source has been deleted" otherwise; WALLS.md #9)."""
        self.panels.restoring = True
        for w in self.panels.windows.values():
            w.hide()

    def dock_nodes(self):
        """The node editor back into the window (what dragging its window onto the window does): beside the inspector."""
        g = self.panels.layout.group_of("nodes")
        if g is not None and self.panels.layout.float_of(g) is not None:
            self.panels.dock_back(g)

    def pick(self, name):
        """Select the layer called name (for the screenshots and tests)."""
        c = next((c for c in project.walk_clips(self.session.level()["tracks"]) if c.get("name") == name), None)
        self.session.select({c["id"]} if c else set(), c["id"] if c else None)
        return c
