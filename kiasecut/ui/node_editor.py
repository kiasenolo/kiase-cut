"""The node editor (節點): the graph of a node effect (nodegraph.py) drawn as Blender's compositor draws it -
boxes with sockets, links between them. It only shows and asks: every change is a signal the main window
makes an edit of (and an undo step), and the graph it gets back is drawn again.

Left drag on a socket makes a link (dropped on a socket of another node: linked; a linked input picked up and
dropped on nothing: unlinked; a free input dragged out and let go on nothing asks for a node to feed it, as Blender's
link drag search does - a constant (數值, 顏色...) starts at the value the input held, and what only the effect's own
parameters can feed gets a 參數輸入 node that makes the value a parameter), on a node moves it, on the empty part selects with a box. Wheel zooms, the
middle button drags the view (middledrag.py), Shift+A (or the right button) adds a node where the pointer
is, X / Delete removes the selected ones, M mutes them (the picture goes through unchanged), Home shows
everything, Ctrl+Space makes the editor full screen and toggles back. The preview is a backdrop behind the graph: Alt + middle-drag moves it, V zooms it out and Alt + V zooms it in. Every parameter of a node has its field in the node as in Blender's compositor (drag a number to
change it, click it to type, click a tick, a menu or a colour); a number or colour parameter also has a socket:
link a picture to it and the field gives way to the link. Selecting a picture / video / compound / track node shows it on the preview to place it, as a
mask is (the main window follows nodeSelected).
"""
import glob
import json
import math
import os

import numpy as np

import shiboken6

from PySide6.QtCore import QLineF, QEvent, QObject, QPointF, QRectF, QSettings, QSize, QSizeF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QCursor, QFont, QKeySequence, QLinearGradient, QMouseEvent, QPainter, QPainterPath, QPainterPathStroker, QPen, QPolygonF, QTransform
from PySide6.QtWidgets import (QStyle, QStyleOptionButton, QApplication, QComboBox, QFrame, QPlainTextEdit, QScrollBar, QGraphicsItem, QGraphicsProxyWidget, QLineEdit, QGraphicsPathItem, QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel,
                               QCheckBox, QColorDialog, QDoubleSpinBox, QMenu, QPushButton, QScrollArea, QSplitter, QTabBar, QVBoxLayout, QWidget, QWidgetAction)

from .. import assets, curves, dynamic, fx, gizmos, liveedit, menugroups, nodegraph as ng, nodemenu, soundmeter, vfxtree
from ..i18n import N_, tr
from . import appevents, icons, inplace, motion, touch, viewglide
from .groupmenu import GroupMenu
from .searchbox import SearchBox
from .toolbarscroll import ToolbarScroll
from .wheel import pinch as wheel_pinch
from .zoomglide import ZoomGlide

ZOOM_MIN, ZOOM_MAX = 0.05, 3.0                       # the node graph's zoom (set_view_state and 全部顯示 reach down to the same)
from .wrapdrag import WrapDrag

WIDTH, HEAD, ROW, PAD = 210.0, 24.0, 22.0, 6.0
SCENE_EXTENT = QRectF(-100000, -100000, 200000, 200000)         # the scene's extent: the view pans freely inside it
GL_VIEW = os.environ.get("KIASECUT_NODE_GL", "1") != "0"      # the graph is drawn on the GPU (a QOpenGLWidget viewport); 設定 turns it off (main_window sets this)
UNBOUNDED = 1e6                                            # (a number with no limit still stays finite)
RAMP_INTERP = (2, 0, 4, 1, 3)                              # (a Color Ramp's 插值 choices as the shader's numbers: linear, ease, constant, cardinal, b-spline)
MIN_WIDTH, EDGE = 140.0, 7.0                              # (narrowest node; the strip of its right edge that widens it)
SOCKET_R = 5.5
GRID = 20.0                                                # (Blender's NODE_GRID_STEP_SIZE: what a dragged node snaps to)
HIT_R = 9.0
FAR = 0.3                                                  # (a node drawn smaller than this (zoom) is only a box: no rows, no text)
SNAP_R = 28.0                                              # (a dragged link this near (screen px) to a socket it can go into jumps onto it)
LINK_W = 5.0                                               # (the width of a placed link)
DRAG_W = 7.0                                               # (and of one being dragged)
LINK_BORDER = 1.5                                          # (the dark edge round a link, each side: it shows on any colour behind it)
THUMB_H = 54.0                                 # the height of a node's thumbnail (縮圖)
PLOT_H = {"curve": 190.0, "gradient": 96.0}          # the height of a curve / gradient parameter in a node (a curve is edited right there: its plot and buttons)
LABEL_W = 0.42                                  # the part of a row the label takes; the field gets the rest
HEADS = {ng.SOUND_SOURCE: "#8f3f5a", ng.SOUND_LEVEL: "#8f3f5a", ng.STRING: "#a8473f", ng.FONT: "#a8473f", ng.INPUT: "#a8473f", ng.OUTPUT: "#a8473f", ng.VIEWER: "#a8473f", ng.SOURCE: "#3f8a5a", ng.PARAMS: "#8a6f3f", ng.GROUP: "#3f7f78",
         "groupin": "#7a5f3f", "groupout": "#7a5f3f"}
MAX_LINES = 12                                  # (as many lines of a string as its box can be dragged to show; the rest are in the edit box)
GRIP = 12.0                                     # (the corner of a words box that drags it taller)
GHOST_ITEM = "\0newitem"                       # the empty input of a Menu Switch: drag a link into it to make an option
GHOST_IN = "\0newsocket"                       # the empty input of a 群組輸出: drag a link into it to make a group output
PORT_IN, PORT_OUT = "\0gin", "\0gout"            # the ids of the 群組輸入 / 群組輸出 boxes drawn inside a group
CATEGORY_COLORS = ("#3f6fa8", "#7a55a8", "#a8843f", "#3f8f9a", "#a8553f", "#5f8f3f", "#8f3f78")
SOCKET_COLORS = {"image": "#c8c85a", "float": "#a0a0a8", "color": "#d6b04a", "other": "#6a9fd0", "string": "#70b870", "font": "#b070b0",
                 "int": "#598c5c", "bool": "#cca6d6", "vector": "#6363c7", "menu": "#e08a4a",
                 "outline": "#3fc7a8", "sound": "#e8607e"}     # (an outline - a shape, a text, an SVG, a vector node: what 相加 and 布林 take)     # (Blender's socket colours for the numbers, switches and vectors)
LINK_COLOR = "#b3b3b3"                           # (a link with no types to colour it)
# the interface's greys (Color(n) is white times n): the canvas under everything, a node's body, its head, a field and its outline
CANVAS = "#080808"
GLIDE_SCALE = 0.5                                # how far the view goes on after a middle-button drag or two fingers (half of the other views')
NODE_BODY = "#1a1a1a"
NODE_HEAD = "#262626"                            # (Color(.15): a reroute's body; a node's head is filled with its own colour)
FIELD_BG = "#0a0a0a"
FIELD_LINE = "#4d4d4d"                           # a field's outline, Color(.3) ...
FIELD_HOT = "#808080"                            # ... and under the mouse, Color(.5)
LABEL = "#ffffff"
INK = "#ffffff"                                  # what a field shows
DASH = "#808080"                                 # an unlinked (ghost) socket
SELECT = "#ffffff"                               # the outline of what is selected


def type_color(t):
    """The colour of a socket that holds a value of parameter type t."""
    return SOCKET_COLORS.get("vector" if t in ("vec2", "vec3") else
                             t if t in ("float", "int", "bool", "color", "menu", "vector", "image", "string", "font", "sound") else "other")


GHOST = "\0ghost"                              # the empty socket of a 參數輸入 node: drag out of it to make a parameter


def node_refs():
    """Refs of the filters made for graphs (filters/nodes/*.glsl)."""
    refs = sorted("builtin:nodes/" + os.path.splitext(os.path.basename(p))[0]
                  for p in glob.glob(os.path.join(fx.PKG, "nodes", "*.glsl")))
    return [r for r in refs if r != ng.PICTURE]                  # (the picture node is what source nodes are drawn with)


NODE_HEADS = {"輸入": "#a8473f", "色彩": "#8a8a3f", "向量": "#5a5aa8", "轉換器": "#3f6fa8", "變換": "#3f8f9a", "濾鏡": "#6c696f", "紋理": "#b3702f"}   # the tool nodes, as Blender colours them


def is_tool(ref):
    return ref.startswith("builtin:nodes/")


def head_colour(node):
    if node["type"] in HEADS:
        return QColor(HEADS[node["type"]])
    cat = fx.get(node["ref"]).category or ""
    if is_tool(node["ref"]):
        return QColor(NODE_HEADS.get(cat, "#3f6fa8"))
    return QColor(CATEGORY_COLORS[sum(map(ord, cat)) % len(CATEGORY_COLORS)])


def number_text(p, v):
    if p.type == "int":
        return str(int(round(float(v))))
    return f"{float(v):.3f}".rstrip("0").rstrip(".") if abs(float(v)) < 1000 else f"{float(v):.1f}"


class _ScreenMove:
    """A node's mouse event as wrapdrag.py reads one (where the pointer is on the screen)."""

    def __init__(self, e):
        self.e = e

    def globalPosition(self):
        return QPointF(self.e.screenPos())


SOUND_NODES = (ng.SOUND_SOURCE, ng.SOUND_LEVEL)
SOUND_FIELDS = {"sndlevel": "level", "sndchannel": "channel"}     # (the rows of a 聲音來源 node)
LEVEL_WIDTH, SPECTRUM_H = 300.0, 130.0                             # (電平 → 數值: wide enough to drag its box in)


def meter_params(*names):
    """The number boxes of a 電平 → 數值 node (soundmeter.py's keys), as parameters its fields can drag."""
    labels = {"attack": N_("啟音（秒）"), "release": N_("釋音（秒）"), "lo_hz": N_("低頻（Hz）"), "hi_hz": N_("高頻（Hz）"),
              "floor_db": N_("0 的音量（dB）"), "top_db": N_("1 的音量（dB）")}
    return [fx.Param(k, "float", soundmeter.DEFAULTS[k], *soundmeter.RANGES[k], labels[k]) for k in names]


MEDIA_LABELS = {"image": N_("圖片"), "video": N_("影片"), "compound": N_("複合片段"), "track": N_("軌道")}


class NodeItem(QGraphicsItem):
    """One node: head, an output row, a row for every picture it takes and a row for every parameter with
    its field in it (a number, a tick, a menu, a colour...) - or just its socket's name when a link feeds it.
    Rows: {"y", "kind": out / image / param / panel / shape / shapecolor, "socket", "label", "p"}."""

    def __init__(self, nid, node, editor):
        super().__init__()
        self.nid, self.node, self.editor = nid, node, editor
        self.has_out = node["type"] != "groupout" and ng.has_output(node)
        self.rows = []
        self.linked = {l["socket"] for l in editor.graph["links"] if l["to"] == nid}
        if node["type"] == ng.FILTER:                       # (a number input is fed through its parameter too)
            d = ng.node_def(node)
            self.linked |= {n for n, p in d.input_param.items() if ng.PARAM + p in self.linked}
        self.drag = None                                    # a field being dragged: {...}
        self._hover = None                                  # where the mouse is over the node (a field under it has the lighter outline)
        self.hops = {}                                      # (row y, cell) -> motion.Hop: a number that hops as it is dragged
        self.w = max(MIN_WIDTH, float(node.get("width", LEVEL_WIDTH if node["type"] == ng.SOUND_LEVEL else WIDTH)))
        self.sizing = None                                  # while widened: (scene x at the press, width then)
        self.grip = None                                    # while a words box is dragged taller: {scene y at the press, its lines then}
        self.setAcceptHoverEvents(True)
        self._layout()
        self.inline = []                                    # [(parameter, CurveField)] the curves edited inside the node
        self._inline_curves()
        self.spectrum = None                                # (電平 → 數值: the spectrum its box is dragged on)
        self._inline_spectrum()
        if node["type"] in ("groupin", "groupout"):          # (drawn from the group, not nodes of the graph)
            self.setFlags(QGraphicsItem.ItemSendsGeometryChanges)
        else:
            self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable | QGraphicsItem.ItemSendsGeometryChanges)
        self.setPos(node.get("x", 0.0), node.get("y", 0.0))
        self.setZValue(1)
        self.title = ng.shown_title(node)

    def say(self, text):
        """A word of the node's own definition (a label, a choice, a panel) as the node shows it."""
        if self.node["type"] == ng.FILTER or ng.is_drawn(self.node):
            return fx.words(ng.node_def(self.node), text)
        return tr(text) if text else text

    def say_output(self, name, label):
        """An output's label as shown: a Menu Switch's outputs named after its options stay as the user wrote them."""
        if ng.is_dynamic(self.node) and name.startswith("sel_"):
            return label
        return self.say(label)

    def say_choice(self, q, choice):
        """A choice of menu q as shown (a Menu Switch's own 選單 lists the user's names)."""
        if ng.is_dynamic(self.node) and q.name == "choice":
            return choice
        if ng.is_menu_constant(self.node) and q.name == "choice" and ng.menu_items(self.editor.graph, self.nid):      # (options borrowed from the first menu it is linked into: said as that node says them)
            graph = self.editor.graph
            link = next((l for l in graph["links"] if l["from"] == self.nid and l["socket"].startswith(ng.PARAM)
                         and (graph["nodes"].get(l["to"]) or {}).get("type") == ng.FILTER), None)
            if link is not None:
                return fx.words(ng.node_def(graph["nodes"][link["to"]]), choice)
        return self.say(choice)

    def lines(self):
        """How many lines tall a words box of the node (a string's, a text's) is drawn (dragged by its corner, as Blender's resizable boxes)."""
        if self.grip:                                      # (being dragged: the node itself changes when it is let go)
            return self.grip["now"]
        try:
            return max(1, min(MAX_LINES, int(self.node.get("lines") or 1)))
        except (TypeError, ValueError):
            return 1

    def relayout(self):
        """The rows again (a box was dragged taller or shorter)."""
        self.prepareGeometryChange()
        self.rows.clear()
        self._layout()
        self.update()
        for view in self.scene().views() if self.scene() else ():
            view.reroute(self.nid)

    def grip_row(self, pos):
        """The words row whose corner grip is under pos (item coordinates), or None."""
        for r in self.rows:
            if r["kind"] in ("string", "text") and self.has_field(r):
                box = self.field_rect(r)
                if QRectF(box.right() - GRIP, box.bottom() - GRIP, GRIP, GRIP).contains(pos):
                    return r
        return None

    def _layout(self):
        node, rows = self.node, self.rows
        y = HEAD + PAD

        def add(kind, label, socket=None, p=None, panel=None, h=ROW, shown=None):
            """shown: what the row reads (label translated, unless said: a name the user gave, or a node's own words
            through self.say). label stays as written: a panel is remembered open by it."""
            nonlocal y
            rows.append({"y": y, "kind": kind, "socket": socket, "label": label, "p": p, "panel": panel, "h": h,
                         "shown": (tr(label) if label else label) if shown is None else shown})
            y += h
            if kind == "param" and p is not None and p.type in ("curve", "gradient") and socket not in self.linked:     # (its picture, under the label - gone while an effect parameter gives it)
                rows.append({"y": y, "kind": "plot", "socket": None, "label": "", "shown": "", "p": p, "panel": None, "h": PLOT_H[p.type]})
                y += PLOT_H[p.type]
        if node["type"] in (ng.PARAMS, ng.INPUT):
            if node["type"] == ng.INPUT:                       # (Blender's Group Input: the picture, then the parameters)
                add("out", N_("圖像"), p="")
            for x in ng.exposed(self.editor.graph):
                add("expose", x["label"], p=x, shown=x["label"])
            add("ghost", N_("（拉出一條線來新增參數）"))
        elif node["type"] == "groupin":
            for i in node["items"]:
                add("out", i["label"], p=i["name"], shown=i["label"])
            add("ghost", N_("（拉出一條線來新增輸入）"))
        elif node["type"] == "groupout":
            for i in node["items"]:
                add("image", i["label"], i["name"], shown=i["label"])
            add("image", N_("（拉一條線進來新增輸出）"), GHOST_IN)
        elif node["type"] == ng.GROUP:
            for name, label in ng.sockets(node):
                add("image", label, name, shown=label)
            for name, label in ng.outputs(node):
                add("out", label, p=name, shown=label)
        elif self.has_out:
            for name, label in self.shown_outputs():
                add("out", label, p=name, shown=self.say_output(name, label))
        if node["type"] == ng.OUTPUT:
            add("image", N_("結果"), "src")
        elif node["type"] == ng.VIEWER:
            add("image", N_("圖像"), "src")
        elif node["type"] == ng.SOUND_SOURCE:                            # (its output above, what it hears here)
            if ng.SOUND_PICK not in self.linked:                         # (an effect parameter's: each clip chooses in the 效果 panel)
                add("sndlevel", N_("時間線"))
            add("sndchannel", N_("來源"), ng.SOUND_PICK)
        elif node["type"] == ng.SOUND_LEVEL:
            add("image", N_("聲音"), ng.SOUND_SOCKET)
            add("spectrum", "", h=SPECTRUM_H)
            for p in meter_params("attack", "release"):
                add("param", p.label, p=p)
            opened = self.editor.panel_opened(self.nid, N_("框的數值"), False)
            add("panel", N_("框的數值"), panel=opened)
            if opened:
                for p in meter_params("lo_hz", "hi_hz", "floor_db", "top_db"):
                    add("param", p.label, p=p)
        elif node["type"] == ng.FILTER or ng.is_drawn(node):         # (a built-in shape, a text, a vector or a sound picture node: its fields)
            d = ng.node_def(node)
            socket = lambda p: ng.PARAM + p.name if ng.has_socket(p) else None
            named = self.editor.node_values(self.nid).named
            shown = lambda name: fx.shown(d, name, named)            # (@show: only the rows the settings use)
            if node["type"] == ng.FILTER:
                pair = next((q for q in d.params if q.name == d.input_param.get("src")), None)
                if shown("src"):
                    named_by_user = ng.is_dynamic(node)
                    first = d.src_label if named_by_user else self.say(d.src_label)
                    add("param", d.src_label, "src", pair, shown=first) if pair is not None else add("image", d.src_label, "src", shown=first)
                for name, label in d.inputs:
                    if shown(name):
                        pair = next((q for q in d.params if q.name == d.input_param.get(name)), None)
                        said = label if ng.is_dynamic(node) else self.say(label)      # (a Menu Switch's options are the user's names)
                        if pair is not None:                       # (a number input: its box on the row, gone while a link feeds it)
                            add("param", label, name, pair, shown=said)
                        else:
                            add("image", label, name, shown=said)
                if ng.is_dynamic(node):                            # (Blender's empty socket: a link let go on it makes an option)
                    add("image", N_("（拉一條線進來新增選項）"), GHOST_ITEM)
            elif ng.is_vecop(node):                                    # (a vector node: the outlines it takes, then the empty one to drag a link into)
                for i, (sock, label) in enumerate(s for s in ng.sockets(node) if not s[0].startswith(ng.PARAM)):
                    add("image", label, sock, shown=tr("矢量 {n}").format(n=i + 1))
                if ng.is_dynamic(node):
                    add("image", N_("（拉一條線進來新增輸入）"), GHOST_ITEM)
            else:                                                      # (pictures to paint its fill and its outline with, then where it sits)
                if ng.is_soundpic(node):                               # (波形 / 頻譜: the sound it draws first)
                    add("image", N_("聲音"), ng.SOUND_SOCKET)
                elif ng.is_text(node):                                   # (a text: its words - or a string node's - and font first)
                    add("text", N_("文字"), ng.TEXT_SOCKET, h=ROW * self.lines() if ng.TEXT_SOCKET not in self.linked else ROW)
                    add("font", N_("字體"), ng.FONT_SOCKET)
                else:
                    for _part, sock, label in ng.ASSET_PAINTS:
                        add("image", label, sock)
                places = ng.node_place_params(node)                    # (頻譜資料: none)
                opened = bool(places) and self.editor.panel_opened(self.nid, N_("位置"), True)
                if places:
                    add("panel", N_("位置"), panel=opened, shown=tr("位置", "node"))
                if opened:
                    for p in places:
                        add("param", p.label, socket(p), p, shown=self.say(p.label))
            paired = set(d.input_param.values())
            for p in (q for q in d.params if q.panel is None and shown(q.name) and q.name not in paired):
                add("param", p.label, socket(p), ng.menu_constant_param(self.editor.graph, self.nid, p), shown=self.say(p.label))
            for name, closed in d.panels:
                opened = self.editor.panel_opened(self.nid, name, not closed)
                add("panel", name, panel=opened, shown=self.say(name))
                if opened:
                    for p in (q for q in d.params if q.panel == name and shown(q.name) and q.name not in paired):
                        add("param", p.label, socket(p), p, shown=self.say(p.label))
        elif node["type"] == ng.STRING:                                  # (Blender's String constant: its output above, the words here)
            add("string", "", h=ROW * self.lines())                      # (its box as many lines tall as it was dragged to)
        elif node["type"] == ng.FONT:                                    # (Blender's Font constant: its output above, the font here)
            add("fontvalue", "")
        elif node["type"] == ng.SOURCE and node.get("kind") == "shape":
            add("shape", N_("形狀"))
            add("shapecolor", N_("顏色"))
        elif node["type"] == ng.SOURCE and node.get("kind") in MEDIA_LABELS:     # (which picture / video / compound / track: in the node)
            add("media", MEDIA_LABELS[node["kind"]])
            if node["kind"] == "compound":                                     # (a static one drawn afresh at the time it is read: the effects inside that read the time move)
                add("live", N_("讀取時間"))
        if self.editor.show_thumbs and node["type"] not in (ng.OUTPUT, ng.VIEWER, ng.PARAMS, ng.GROUP, "groupin", "groupout") + SOUND_NODES:
            for name, _label in self.shown_outputs():
                add("thumb", "", p=name, h=THUMB_H)
        self.h = y + PAD

    def _inline_curves(self):
        """A curve or gradient parameter is edited in place: the keyframe editor's plot and its buttons, the ramp's bar and
        its stop's fields, over the row of its picture."""
        from .curvefield import CurveField
        from .gradientbar import GradientEditor
        for r in self.rows:
            if r["kind"] != "plot" or r["p"] is None:
                continue
            q = r["p"]
            if q.type == "gradient":
                self._inline_gradient(r, q, GradientEditor(compact=True))
                continue
            w = CurveField(compact=True)
            box = self.field_rect(r)
            proxy = QGraphicsProxyWidget(self)
            proxy.setWidget(w)
            proxy.setGeometry(box)
            w.set_value(self.editor.node_values(self.nid).get(q.name))
            w.live.connect(lambda keys, q=q: self.editor.curve_live(self.nid, q, keys))
            w.finished.connect(lambda keys, q=q: self.editor.curve_done(self.nid, q, keys))
            self.inline.append((q, w))

    def _inline_gradient(self, r, q, w):
        box = self.field_rect(r)
        proxy = QGraphicsProxyWidget(self)
        proxy.setWidget(w)
        proxy.setGeometry(box.adjusted(-4, 0, 4, 0))
        w.set_stops(fx.gradient_stops(self.editor.node_values(self.nid).get(q.name)))
        w.bar.sampler = self.ramp_sampler                  # (the bar shows the node's own interpolation)
        w.bar.changed.connect(lambda stops, q=q: self.editor.curve_live(self.nid, q, stops))      # (a drag: the node and the preview follow)
        w.bar.committed.connect(lambda stops, q=q: self.editor.curve_done(self.nid, q, stops))
        self.inline.append((q, w))

    def _inline_spectrum(self):
        r = next((r for r in self.rows if r["kind"] == "spectrum"), None)
        if r is None:
            return
        from .sounddialog import BoxSpectrum
        w = BoxSpectrum()
        w.setMinimumSize(0, 0)
        proxy = QGraphicsProxyWidget(self)
        proxy.setWidget(w)
        proxy.setGeometry(QRectF(10, r["y"] + 2, self.w - 20, r["h"] - 4))
        w.changed.connect(lambda box: self.editor.meter_live(self.nid, box))
        w.done.connect(lambda box: self.editor.meter_done(self.nid, box))
        self.spectrum = proxy
        self.refresh_spectrum()

    def refresh_spectrum(self):
        """The node's box, and the sound it measures at the playhead."""
        if self.spectrum is not None:
            self.editor.fill_spectrum(self.nid, self.spectrum.widget())

    def refresh_inline(self):
        """The curves again from the parameters (an undo, a keyframe, another view of the same node changed them)."""
        self.refresh_spectrum()
        if not self.inline:
            return
        vals = self.editor.node_values(self.nid)
        for q, w in self.inline:
            if q.type == "gradient":
                w.set_stops(fx.gradient_stops(vals.get(q.name)))
                w.bar.update()
            else:
                w.set_value(vals.get(q.name))

    def shown_outputs(self):
        """[(name, label)] of the outputs the node shows (@show on an @output: Blender's sockets that depend on the settings)."""
        outs = ng.outputs(self.node)
        if self.node["type"] != ng.FILTER or not ng.node_def(self.node).input_show:
            return outs
        d = ng.node_def(self.node)
        named = self.editor.node_values(self.nid).named
        return [(name, label) for name, label in outs if fx.shown(d, name, named)]

    def row_of(self, socket):
        r = next((r for r in self.rows if r["socket"] == socket), None)
        if r is None and socket.startswith(ng.PARAM):             # (a number input's box: a link of its parameter ends on the row of the input)
            r = next((r for r in self.rows if r["kind"] == "param" and r["p"] is not None and r["socket"]
                      and not r["socket"].startswith(ng.PARAM) and ng.PARAM + r["p"].name == socket), None)
        return r

    def input_pos(self, socket):
        r = self.row_of(socket)
        return self.mapToScene(QPointF(0, r["y"] + ROW / 2 if r else HEAD))

    def output_pos(self, out=""):
        if self.node["type"] in (ng.PARAMS, ng.INPUT):
            r = next((r for r in self.rows if (r["kind"] in ("expose", "ghost") and (r["p"]["name"] if r["p"] else GHOST) == out)
                      or (r["kind"] == "out" and out == "")), None)
        else:
            r = next((r for r in self.rows if (r["kind"] == "out" and (r["p"] or "") == out) or (r["kind"] == "ghost" and out == GHOST)), None)
        return self.mapToScene(QPointF(self.w, (r["y"] if r else HEAD + PAD) + ROW / 2))

    def outputs(self):
        """[(output name, scene point)]: one for a picture, one for each parameter (and the empty one) of a 參數輸入."""
        if self.node["type"] in (ng.PARAMS, ng.INPUT):
            return [(name, self.output_pos(name)) for name in
                    (("" if r["kind"] == "out" else r["p"]["name"] if r["p"] else GHOST) for r in self.rows if r["kind"] in ("expose", "ghost", "out"))]
        return [((r["p"] or "") if r["kind"] == "out" else GHOST, self.output_pos((r["p"] or "") if r["kind"] == "out" else GHOST))
                for r in self.rows if r["kind"] in ("out", "ghost")]

    def out_colour(self, out=""):
        """The colour of the output `out`: Blender's socket types - a picture, a string, a font, or what a parameter holds."""
        t = self.node["type"]
        if t in ng.WORDS:
            return SOCKET_COLORS["string" if t == ng.STRING else "font"]
        if t in SOUND_NODES:
            return SOCKET_COLORS["sound" if t == ng.SOUND_SOURCE else "float"]
        if t in (ng.PARAMS, ng.INPUT):
            r = next((r for r in self.rows if r["kind"] == "expose" and r["p"] and r["p"]["name"] == out), None)
            if r is not None:
                return type_color(r["p"]["type"])
        if t == ng.FILTER:
            return type_color(fx.for_node(self.node).socket_type("out", out))
        if ng.is_asset(self.node) or ng.is_text(self.node) or ng.is_vecop(self.node) or (t == ng.SOURCE and self.node.get("kind") == "image"):
            return SOCKET_COLORS["outline"]
        return SOCKET_COLORS["image"]

    def in_colour(self, sock):
        """The colour of input `sock`."""
        if self.node["type"] in SOUND_NODES or (sock == ng.SOUND_SOCKET and ng.is_soundpic(self.node)):
            return SOCKET_COLORS["sound"]
        if ng.is_vecop(self.node) and (sock == GHOST_ITEM or sock in ng.vecop_sockets(self.node)):
            return SOCKET_COLORS["outline"]
        r = self.row_of(sock)
        if not r:
            return SOCKET_COLORS["image"]
        if self.node["type"] == ng.FILTER and (("in", sock) in fx.for_node(self.node).socket_types):
            return type_color(fx.for_node(self.node).socket_type("in", sock))
        kind = r["kind"]
        if kind == "text":
            return SOCKET_COLORS["string"]
        if kind == "font":
            return SOCKET_COLORS["font"]
        if kind == "param" and r["p"] is not None:
            return type_color(r["p"].type)
        return SOCKET_COLORS["image"]

    def sockets(self):
        """[(socket name, scene point)] of the sockets a link can end at."""
        return [(r["socket"], self.input_pos(r["socket"])) for r in self.rows
                if r["socket"] and r["kind"] in ("image", "param", "text", "font", "sndchannel")]

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged and self.scene() is not None:
            for view in self.scene().views():
                view.reroute(self.nid)
        return super().itemChange(change, value)

    def boundingRect(self):
        return QRectF(-SOCKET_R - 1, -1, self.w + SOCKET_R * 2 + 2, self.h + 2)

    # -- fields ---------------------------------------------------------------------------------------
    def field_rect(self, r, cell=0, cells=1):
        if r["kind"] == "plot":
            return QRectF(10, r["y"] + 2, self.w - 20, r["h"] - 4)
        if r["kind"] in ("string", "fontvalue"):                   # (the whole row: it has no label)
            return QRectF(10, r["y"] + 3, self.w - 20, r["h"] - 6)
        x0 = self.w * LABEL_W
        w = (self.w - 10 - x0) / cells
        return QRectF(x0 + cell * w + (2 if cell else 0), r["y"] + 3, w - (2 if cells > 1 and cell < cells - 1 else 0),
                      (r["h"] if r["kind"] == "text" else ROW) - 6)

    def has_field(self, r):
        if r["kind"] == "param":
            return not (r["socket"] and r["socket"] in self.linked) and r["p"].type not in ("curve", "gradient")
        if r["kind"] in ("text", "font", "sndchannel"):
            return r["socket"] not in self.linked                 # (a string / font node's value replaces the box)
        return r["kind"] in ("shape", "shapecolor", "plot", "string", "fontvalue", "media", "live", "sndlevel")

    def field_at(self, pos):
        """(row, cell) of the field under pos (item coordinates), or the panel header row, else None."""
        for r in self.rows:
            if not (r["y"] <= pos.y() < r["y"] + r["h"]):
                continue
            if r["kind"] == "panel":
                return r, 0
            if not self.has_field(r):
                return None
            n = 3 if r["kind"] == "param" and r["p"].type == "vec3" else 2 if r["kind"] == "param" and r["p"].type == "vec2" else 1
            for i in range(n):
                if self.field_rect(r, i, n).contains(pos):
                    return r, i
        return None

    def paint(self, p, option, widget=None):
        lod = option.levelOfDetailFromTransform(p.worldTransform())
        if lod < FAR:                                       # (zoomed far out: a box in the node's colour, its rows are too small to read)
            col = head_colour(self.node)
            p.fillRect(QRectF(0, 0, self.w, self.h), QColor(NODE_BODY))
            p.fillRect(QRectF(0, 0, self.w, min(self.h, HEAD * 2 if lod < FAR / 2 else HEAD)), col.darker(160) if self.node.get("mute") else col)
            if self.isSelected():
                p.setPen(QPen(QColor(SELECT), 2 / max(lod, 0.05)))
                p.setBrush(Qt.NoBrush)
                p.drawRect(QRectF(0, 0, self.w, self.h))
            return
        text = QColor(LABEL)
        field_bg = QColor(FIELD_BG)
        p.setRenderHint(QPainter.Antialiasing)
        body = QPainterPath()
        body.addRect(QRectF(0, 0, self.w, self.h))
        p.fillPath(body, QColor(NODE_BODY))
        head = QPainterPath()
        head.addRect(QRectF(0, 0, self.w, HEAD))
        muted = bool(self.node.get("mute"))
        col = head_colour(self.node)
        p.fillPath(head.intersected(body), col.darker(160) if muted else col)       # (the head is filled with the node's colour)
        p.setPen(QPen(QColor(SELECT) if self.isSelected() else QColor("#000000"), 2 if self.isSelected() else 1))
        p.drawPath(body)
        f = QFont(p.font())
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("white") if not muted else QColor(255, 255, 255, 110))
        p.drawText(QRectF(8, 0, self.w - 16, HEAD), Qt.AlignVCenter | Qt.AlignLeft,
                   self.title + (tr("（停用）") if muted else ""))
        users = self.editor.vfx_users.get(self.node.get("vfx"), 0) if self.node["type"] == ng.GROUP else 0
        if users > 1:                                       # (how many nodes share the VFX Node: Blender's user count)
            f.setBold(False)
            p.setFont(f)
            badge = QRectF(self.w - 26, 3, 20, HEAD - 6)
            p.setPen(QPen(QColor(255, 255, 255, 160), 1))
            p.setBrush(QColor(0, 0, 0, 70))
            p.drawRoundedRect(badge, 4, 4)
            p.setPen(QColor("white"))
            p.drawText(badge, Qt.AlignCenter, str(users))
            f.setBold(True)
            p.setFont(f)
        viewed = ng.viewed(self.editor.graph)
        if viewed and viewed[0] == self.nid:                # the node a 預覽 node shows (Ctrl + Shift + click)
            p.setPen(QColor("#ffe27a"))
            tag = tr("◉ 預覽") + (tr("：{name}").format(name=self.say_output(viewed[1], dict(ng.outputs(self.node)).get(viewed[1], "")))
                                  if len(ng.outputs(self.node)) > 1 else "")
            p.drawText(QRectF(8, 0, self.w - 16, HEAD), Qt.AlignVCenter | Qt.AlignRight, tag)
        f.setBold(False)
        p.setFont(f)
        vals = self.editor.node_values(self.nid)
        for r in self.rows:
            y, kind = r["y"], r["kind"]
            row = QRectF(10, y, self.w - 20, ROW)
            p.setPen(text)
            if kind == "spectrum":                              # (its own widget)
                continue
            if kind == "out":
                label = r["shown"]
                if self.node["type"] == ng.SOUND_LEVEL:           # (the number at the playhead)
                    label += tr("　{v:.2f}").format(v=self.editor.meter_number(self.nid))
                p.drawText(row, Qt.AlignVCenter | Qt.AlignRight, label)
                self._socket(p, QPointF(self.w, y + ROW / 2), self.out_colour(r["p"] or ""), self.out_shape(r["p"] or ""))
                continue
            if kind in ("expose", "ghost"):
                ghost = kind == "ghost"
                p.setPen(QColor(text.red(), text.green(), text.blue(), 120 if ghost else 255))
                p.drawText(row, Qt.AlignVCenter | Qt.AlignRight, r["shown"])
                at = QPointF(self.w, y + ROW / 2)
                if ghost:
                    p.setPen(QPen(QColor(DASH), 1, Qt.DashLine))
                    p.setBrush(Qt.NoBrush)
                    p.drawEllipse(at, SOCKET_R, SOCKET_R)
                else:
                    self._socket(p, at, type_color(r["p"]["type"]), "single")
                continue
            if kind == "panel":
                p.setPen(QColor(LABEL))
                p.drawText(row, Qt.AlignVCenter | Qt.AlignLeft, ("▾ " if r["panel"] else "▸ ") + r["shown"])
                continue
            if kind == "thumb":
                self._thumb(p, QRectF(10, y + 2, self.w - 20, r["h"] - 4), self.editor.thumb_image(self.nid, r["p"]))
                continue
            ghost = r["socket"] == GHOST_ITEM
            dim = ghost or (kind == "param" and not vals.enabled(r["p"]))
            p.setPen(QColor(text.red(), text.green(), text.blue(), 110 if dim else 255))
            linked = r["socket"] and r["socket"] in self.linked
            p.drawText(QRectF(10, y, self.w * LABEL_W - 6, ROW) if self.has_field(r) else row, Qt.AlignVCenter | Qt.AlignLeft,
                       fm_elide(p, r["shown"], self.w * LABEL_W - 8 if self.has_field(r) else self.w - 20))
            if ghost:
                p.setPen(QPen(QColor(DASH), 1, Qt.DashLine))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QPointF(0, y + ROW / 2), SOCKET_R, SOCKET_R)
            elif r["socket"]:
                self._socket(p, QPointF(0, y + ROW / 2), self.in_colour(r["socket"]), self.in_shape(r["socket"]))
            if not self.has_field(r):
                continue
            self._field(p, r, vals, field_bg, text, dim)

    def _field(self, p, r, vals, bg, text, dim):
        text = QColor(INK)                                   # (what a field shows)
        kind = r["kind"]
        if kind == "shape":
            box = self.field_rect(r)
            self._box(p, box, bg)
            p.setPen(text)
            p.drawText(box.adjusted(6, 0, -14, 0), Qt.AlignVCenter | Qt.AlignLeft,
                       tr(dict(ng.SHAPES).get(vals.shape, vals.shape)))
            p.drawText(box.adjusted(0, 0, -4, 0), Qt.AlignVCenter | Qt.AlignRight, "▾")
            return
        if kind == "live":
            box = QRectF(self.w - 10 - ROW + 4, r["y"] + 4, ROW - 8, ROW - 8)
            hot = self._hover is not None and box.contains(self._hover)
            opt = QStyleOptionButton()
            opt.rect = box.toAlignedRect()
            on = bool((self.editor.sources.get(self.nid) or {}).get("static_live"))
            opt.state = QStyle.State_Enabled | (QStyle.State_On if on else QStyle.State_Off) | (QStyle.State_MouseOver if hot else QStyle.State_None)
            motion.paint_indicator(p, opt, None, False)
            return
        if kind in SOUND_FIELDS:
            box = self.field_rect(r)
            self._box(p, box, bg)
            name = self.editor.sound_name(self.nid, SOUND_FIELDS[kind])
            p.setPen(text if name else QColor(text.red(), text.green(), text.blue(), 130))
            p.drawText(box.adjusted(6, 0, -14, 0), Qt.AlignVCenter | Qt.AlignLeft,
                       p.fontMetrics().elidedText(name or tr("選擇…"), Qt.ElideRight, int(box.width() - 20)))
            p.setPen(text)
            p.drawText(box.adjusted(0, 0, -4, 0), Qt.AlignVCenter | Qt.AlignRight, "▾")
            return
        if kind == "media":
            box = self.field_rect(r)
            self._box(p, box, bg)
            name = self.editor.media_name(self.node["kind"], self.editor.sources.get(self.nid) or {})
            p.setPen(text if name else QColor(text.red(), text.green(), text.blue(), 130))
            p.drawText(box.adjusted(6, 0, -14, 0), Qt.AlignVCenter | Qt.AlignLeft,
                       p.fontMetrics().elidedText(name or tr("選擇…"), Qt.ElideRight, int(box.width() - 20)))
            p.setPen(text)
            p.drawText(box.adjusted(0, 0, -4, 0), Qt.AlignVCenter | Qt.AlignRight, "▾")
            return
        if kind == "shapecolor":
            box = self.field_rect(r)
            self._box(p, box, QColor.fromRgbF(*(list(vals.color) + [1.0] * 4)[:3]))
            return
        if kind in ("text", "font", "string", "fontvalue"):   # (the words, one line of them; the font's name)
            box = self.field_rect(r)
            self._box(p, box, bg)
            if kind in ("string", "text"):                           # (the corner that drags it taller)
                p.setPen(QPen(QColor(255, 255, 255, 170), 1.2))
                for k in (4, 8):
                    p.drawLine(QPointF(box.right() - k - 1, box.bottom() - 2), QPointF(box.right() - 2, box.bottom() - k - 1))
            p.setPen(text)
            src = self.editor.sources.get(self.nid) or {}
            if kind in ("string", "text") and r["h"] > ROW:         # (all the lines, one under the other)
                lines = str(self.node.get("value", "") if kind == "string" else src.get("content", ng.TEXT_CONTENT)).split("\n")[:MAX_LINES]
                for i, line in enumerate(lines):
                    p.drawText(QRectF(box.left() + 6, r["y"] + 3 + i * ROW, box.width() - 12, ROW - 6), Qt.AlignVCenter | Qt.AlignLeft,
                               p.fontMetrics().elidedText(line, Qt.ElideRight, int(box.width() - 12)))
                return
            shown = (src.get("content", ng.TEXT_CONTENT) or "").replace("\n", " ⏎ ") if kind == "text" else \
                self.editor.font_name(src.get("font_path")) if kind == "font" else self.editor.font_name(self.node.get("value")) if kind == "fontvalue" else \
                str(self.node.get("value", "")).replace("\n", " ⏎ ")
            p.drawText(box.adjusted(6, 0, -6, 0), Qt.AlignVCenter | Qt.AlignLeft,
                       p.fontMetrics().elidedText(shown, Qt.ElideRight, int(box.width() - 12)))
            return
        q = r["p"]
        v = vals.get(q.name)
        if kind == "plot":                                  # (a curve or a gradient is its own widget)
            return
        if q.type in ("float", "int"):
            box = self.field_rect(r)
            self._box(p, box, bg)
            p.setPen(text if not dim else QColor(text.red(), text.green(), text.blue(), 110))
            self._number_text(p, box, self.hopped(box, r), number_text(q, v))
        elif q.type in ("vec2", "vec3"):
            n = 3 if q.type == "vec3" else 2
            for i in range(n):
                box = self.field_rect(r, i, n)
                self._box(p, box, bg)
                p.setPen(text)
                self._number_text(p, box, self.hopped(box, r, i), number_text(q, (list(v) + [0.0] * 3)[i]))
        elif q.type == "bool":
            box = QRectF(self.w - 10 - ROW + 4, r["y"] + 4, ROW - 8, ROW - 8)
            hot = self._hover is not None and box.contains(self._hover)
            opt = QStyleOptionButton()                       # (the app's own check box: the same painter, so it looks like the others)
            opt.rect = box.toAlignedRect()
            opt.state = QStyle.State_Enabled | (QStyle.State_On if v else QStyle.State_Off) | (QStyle.State_MouseOver if hot else QStyle.State_None)
            motion.paint_indicator(p, opt, None, False)
        elif q.type == "menu":
            box = self.field_rect(r)
            self._box(p, box, bg)
            p.setPen(text)
            p.drawText(box.adjusted(6, 0, -14, 0), Qt.AlignVCenter | Qt.AlignLeft, self.say_choice(q, q.items[fx.menu_index(q, v)]) if q.items else "")
            p.drawText(box.adjusted(0, 0, -4, 0), Qt.AlignVCenter | Qt.AlignRight, "▾")
        elif q.type == "color":
            box = self.field_rect(r)
            c = (list(v) + [1.0] * 4)[:4]
            self._box(p, box, QColor.fromRgbF(max(0, min(1, c[0])), max(0, min(1, c[1])), max(0, min(1, c[2])), 1.0))

    @staticmethod
    def _thumb(p, box, img):
        p.setPen(QPen(QColor(FIELD_LINE), 1))
        p.setBrush(QColor(FIELD_BG))
        p.drawRect(box)
        if img is None:
            return
        k = min((box.width() - 2) / img.width(), (box.height() - 2) / img.height())
        w, h = img.width() * k, img.height() * k
        at = QRectF(box.center().x() - w / 2, box.center().y() - h / 2, w, h)
        n = 6
        for i in range(int(w // n) + 1):                    # (the checkerboard that shows transparency)
            for j in range(int(h // n) + 1):
                p.fillRect(QRectF(at.left() + i * n, at.top() + j * n, n, n).intersected(at),
                           QColor("#9a9a9a") if (i + j) % 2 else QColor("#6a6a6a"))
        p.drawImage(at, img)

    def ramp_sampler(self, stops, x):
        """The colour at x of stops as the node's interpolation makes it; None while it is the plain linear one."""
        opts = self.ramp_options(self.editor.node_values(self.nid))
        return None if opts == (2, 0, 0) else fx.gradient_color(stops, x, *opts)

    def ramp_options(self, vals):
        """(interp, mode, hue) the node's own choices make its gradient picture go by (a Color Ramp's), as the shader's numbers."""
        d = vals.d
        if d is None or not all(any(q.name == n and q.type == "menu" for q in d.params) for n in ("interp", "mode", "hue")):
            return (2, 0, 0)
        idx = lambda n: next((max(0, q.items.index(vals.named[n])) if vals.named.get(n) in q.items else 0) for q in d.params if q.name == n)
        return (RAMP_INTERP[idx("interp")] if idx("interp") < len(RAMP_INTERP) else 2, idx("mode"), idx("hue"))

    def _box(self, p, box, colour):
        """A field's box: flat, 1 px outline that is lighter under the mouse."""
        hot = self._hover is not None and box.contains(self._hover)
        p.setPen(QPen(QColor(FIELD_HOT if hot else FIELD_LINE), 1))
        p.setBrush(colour)
        p.drawRect(box.adjusted(0.5, 0.5, -0.5, -0.5))

    def out_shape(self, out=""):
        """"single" (a circle: one value) or "field" (a diamond: a value for every pixel) - ng.output_shape."""
        return ng.output_shape(self.editor.graph, self.nid, out)

    def in_shape(self, sock):
        """"single", "field" or "either" (a diamond with a dot: one value or a picture) - ng.input_shape."""
        return ng.input_shape(self.editor.graph, self.nid, sock)

    @staticmethod
    def _socket(p, at, colour, shape="single"):
        """Blender's socket shapes: a circle holds one value, a diamond a value for every pixel (a field), a diamond with a
        dot either."""
        p.setPen(QPen(QColor(0, 0, 0, 160), 1))
        p.setBrush(QColor(colour))
        if shape == "single":
            p.drawEllipse(at, SOCKET_R, SOCKET_R)
            return
        r = SOCKET_R * 1.3
        p.drawPolygon(QPolygonF([at + QPointF(0, -r), at + QPointF(r, 0), at + QPointF(0, r), at + QPointF(-r, 0)]))
        if shape == "either":
            p.setBrush(QColor(0, 0, 0, 200))
            p.drawEllipse(at, SOCKET_R * 0.32, SOCKET_R * 0.32)

    # -- mouse: a field takes the press (the rest of the node moves it) ------------------------------------
    def edge_at(self, pos):
        return self.has_edge() and pos.x() >= self.w - EDGE * touch.scale()

    def has_edge(self):
        return bool(self.flags() & QGraphicsItem.ItemIsMovable)

    def hoverMoveEvent(self, e):
        self.setCursor(Qt.SizeHorCursor if self.edge_at(e.pos()) else Qt.SizeVerCursor if self.grip_row(e.pos()) else Qt.ArrowCursor)
        was, self._hover = self.field_at(self._hover) if self._hover is not None else None, e.pos()
        if self.field_at(e.pos()) != was:                    # (repaint only when the field under the mouse changed)
            self.update()
        super().hoverMoveEvent(e)

    def hoverLeaveEvent(self, e):
        had, self._hover = self._hover, None
        if had is not None and self.field_at(had) is not None:
            self.update()
        super().hoverLeaveEvent(e)

    def mousePressEvent(self, e):
        row = self.grip_row(e.pos()) if e.button() == Qt.LeftButton else None
        if row is not None:                                # (the corner of a words box: drag it taller or shorter, a line at a time)
            if not self.isSelected():
                self.scene().clearSelection()
                self.setSelected(True)
            self.grip = {"y0": e.scenePos().y(), "lines": self.lines(), "now": self.lines()}
            e.accept()
            return
        if e.button() == Qt.LeftButton and self.edge_at(e.pos()):
            if not self.isSelected():
                self.scene().clearSelection()
                self.setSelected(True)
            self.sizing = (e.scenePos().x(), self.w)
            e.accept()
            return
        hit = self.field_at(e.pos()) if e.button() == Qt.LeftButton else None
        if hit is None:
            super().mousePressEvent(e)
            return
        if not self.isSelected():
            self.scene().clearSelection()
            self.setSelected(True)
        r, cell = hit
        self.drag = {"row": r, "cell": cell, "x0": e.pos().x(), "y0": e.pos().y(), "axis": None, "moved": False,
                     "v0": self.editor.field_number(self.nid, r, cell), "wrap": None}
        views = self.scene().views()
        if views:                                          # (endless, wrapdrag.py: the pointer jumps across the window's edge and the drag goes on)
            vp = views[0].viewport()
            wrap = WrapDrag(vp)
            wrap.start()
            self.drag["wrap"] = wrap
            self.drag["at"] = QPointF(vp.mapFromGlobal(e.screenPos()))
            self.drag["k"] = views[0].transform().m11() or 1.0
        e.accept()

    def mouseMoveEvent(self, e):
        if self.grip:
            n = max(1, min(MAX_LINES, round(self.grip["lines"] + (e.scenePos().y() - self.grip["y0"]) / ROW)))
            if n != self.lines():
                self.grip["now"] = n
                self.relayout()
            return
        if self.sizing:
            at, w0 = self.sizing
            self.prepareGeometryChange()
            w = w0 + e.scenePos().x() - at
            for view in self.scene().views():            # (the right edge lands on the grid, as a dragged node does)
                if view.snapping(e.modifiers()):
                    w = round((self.pos().x() + w) / GRID) * GRID - self.pos().x()
            self.w = max(MIN_WIDTH, round(w))
            self.update()
            for view in self.scene().views():
                view.reroute(self.nid)
            return
        d = self.drag
        if d is None:
            super().mouseMoveEvent(e)
            return
        r = d["row"]
        q = r["p"] if r["kind"] == "param" else None
        if q is None or q.type not in ("float", "int", "vec2", "vec3") or d["v0"] is None:
            return
        wrap = d["wrap"]
        if wrap is not None:                               # (where the drag is counting every jump, as scene px)
            now = wrap.pos(_ScreenMove(e))
            dx, dy = (now.x() - d["at"].x()) / d["k"], (d["at"].y() - now.y()) / d["k"]
        else:
            dx, dy = e.pos().x() - d["x0"], d["y0"] - e.pos().y()
        if d["axis"] is None:                              # (the way it first moves: up / down as the number boxes of the panels, or sideways)
            if max(abs(dx), abs(dy)) < 3:
                return
            d["axis"] = "y" if abs(dy) >= abs(dx) else "x"
            if wrap is not None:
                wrap.axes = d["axis"]
        d["moved"] = True
        from .effects_panel import step_for
        k = 0.1 if e.modifiers() & Qt.ShiftModifier else 10 if e.modifiers() & Qt.ControlModifier else 1
        if d["axis"] == "y":                               # a step per 2 px, up is more
            value = d["v0"] + round(dy / 2) * step_for(q) * k
        else:
            value = d["v0"] + dx * step_for(q) / 2 * k
        before = self.editor.field_number(self.nid, r, d["cell"])
        self.editor.set_number(self.nid, r, d["cell"], value, final=False)
        after = self.editor.field_number(self.nid, r, d["cell"])
        if before is not None and after is not None and after != before:
            self.hop(r, d["cell"]).kick(1 if after > before else -1)

    def _number_text(self, p, box, at, text):
        """text centred in at, which may be box lifted or lowered by a hop: it does not show outside box."""
        p.save()
        p.setClipRect(box)
        p.drawText(at, Qt.AlignCenter, text)
        p.restore()

    def hop(self, r, cell):
        key = (r["y"], cell)
        if key not in self.hops:
            self.hops[key] = motion.Hop(apply=lambda off: shiboken6.isValid(self) and self.update())       # (a node that was rebuilt away while its number was still hopping)
        return self.hops[key]

    def hopped(self, box, r, cell=0):
        """box moved by the hop of the number in it (up is positive)."""
        h = self.hops.get((r["y"], cell))
        return box.translated(0, -h.off) if h is not None and h.off else box

    def mouseReleaseEvent(self, e):
        grip, self.grip = self.grip, None
        if grip:
            if grip["now"] != grip["lines"]:
                self.editor.linesEdited.emit(self.editor.eid, self.nid, grip["now"])
            return
        size, self.sizing = self.sizing, None
        if size:
            if self.w != size[1]:
                self.editor.widthEdited.emit(self.editor.eid, self.nid, self.w)
            return
        d, self.drag = self.drag, None
        if d is None:
            super().mouseReleaseEvent(e)
            return
        if d["wrap"] is not None:
            d["wrap"].stop(d["at"])                        # (the pointer back on the field, as in Blender)
        if d["moved"]:
            self.editor.commit_scrub()
            return
        self.editor.field_clicked(self, d["row"], d["cell"], e.screenPos())

    def title_rect(self):
        return QRectF(4, 0, self.w - 8, HEAD)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton and e.pos().y() < HEAD and self.node["type"] not in ("groupin", "groupout"):
            self.editor.rename_node(self.nid)                # the head: a new name (a group too); anywhere else: as before
            return
        if self.node["type"] == ng.GROUP:                    # (look inside)
            self.editor.enter(self.nid)
            return
        if self.field_at(e.pos()) is None:
            super().mouseDoubleClickEvent(e)


class RerouteItem(QGraphicsItem):
    """A bend in a link: a small knob taking a picture in and passing it on."""
    W, H = 30.0, 24.0

    def __init__(self, nid, node, editor):
        super().__init__()
        self.nid, self.node, self.editor = nid, node, editor
        self.has_out, self.rows, self.linked, self.drag = True, [], set(), None
        self.title = ""
        self.colour = SOCKET_COLORS["image"]               # (of what feeds it: set by the view as it draws the links)
        self.sock_shape = "field"                          # (and its shape; not "shape": that is QGraphicsItem.shape(), which Qt calls)
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable | QGraphicsItem.ItemSendsGeometryChanges)
        self.setPos(node.get("x", 0.0), node.get("y", 0.0))
        self.setZValue(1)

    def boundingRect(self):
        return QRectF(-SOCKET_R - 1, -1, self.W + SOCKET_R * 2 + 2, self.H + 2)

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged and self.scene() is not None:
            for view in self.scene().views():
                view.reroute(self.nid)
        return super().itemChange(change, value)

    def row_of(self, socket):
        return {} if socket == "src" else None

    def out_colour(self, out=""):
        return self.colour

    def in_colour(self, sock="src"):
        return self.colour

    def out_shape(self, out=""):
        return self.sock_shape

    def in_shape(self, sock="src"):
        return self.sock_shape

    def input_pos(self, socket="src"):
        return self.mapToScene(QPointF(0, self.H / 2))

    def output_pos(self, out=""):
        return self.mapToScene(QPointF(self.W, self.H / 2))

    def outputs(self):
        return [("", self.output_pos())]

    def sockets(self):
        return [("src", self.input_pos())]

    def paint(self, p, option, widget=None):
        p.setRenderHint(QPainter.Antialiasing)
        body = QPainterPath()
        body.addRoundedRect(QRectF(0, 0, self.W, self.H), self.H / 2, self.H / 2)
        p.fillPath(body, QColor(NODE_HEAD))
        p.setPen(QPen(QColor(SELECT) if self.isSelected() else QColor("#000000"), 2 if self.isSelected() else 1))
        p.drawPath(body)
        NodeItem._socket(p, QPointF(0, self.H / 2), self.colour, self.sock_shape)
        NodeItem._socket(p, QPointF(self.W, self.H / 2), self.colour, self.sock_shape)


class FrameItem(QGraphicsItem):
    """A frame (框架 / 註解): a coloured box behind the nodes with a label and a note; dragging it takes the nodes
    inside along, the corner grip sizes it, double click edits it."""
    GRIP, BAR = 16.0, 24.0

    def __init__(self, nid, node, editor):
        super().__init__()
        self.nid, self.node, self.editor = nid, node, editor
        self.has_out, self.rows, self.linked, self.drag = False, [], set(), None
        self.w, self.h = float(node.get("w", 320.0)), float(node.get("h", 200.0))
        self.title = node.get("label", "")
        self.carry = None                                   # while dragged: the items inside it and where it was
        self.size = None                                    # while sized: (scene point, w, h) at the press
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable | QGraphicsItem.ItemSendsGeometryChanges)
        self.setPos(node.get("x", 0.0), node.get("y", 0.0))
        self.setZValue(-1)

    def boundingRect(self):
        return QRectF(-1, -1, self.w + 2, self.h + 2)

    def row_of(self, socket):
        return None

    def outputs(self):
        return []

    def sockets(self):
        return []

    def grip_at(self, pos):
        return pos.x() > self.w - self.GRIP and pos.y() > self.h - self.GRIP

    def inside(self):
        """The other items whose middle is in the box."""
        me = self.sceneBoundingRect()
        return [it for it in self.scene().items() if it is not self and isinstance(it, (NodeItem, RerouteItem))
                and me.contains(it.sceneBoundingRect().center())]

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.grip_at(e.pos()):
            self.size = (e.scenePos(), self.w, self.h)
            e.accept()
            return
        if e.button() == Qt.LeftButton:
            self.carry = (self.pos(), [it for it in self.inside() if not it.isSelected()])
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self.size:
            at, w0, h0 = self.size
            d = e.scenePos() - at
            w, h = w0 + d.x(), h0 + d.y()
            for view in self.scene().views():            # (the far corner lands on the grid)
                if view.snapping(e.modifiers()):
                    w = round((self.pos().x() + w) / GRID) * GRID - self.pos().x()
                    h = round((self.pos().y() + h) / GRID) * GRID - self.pos().y()
            self.prepareGeometryChange()
            self.w, self.h = max(60.0, w), max(40.0, h)
            self.update()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        size, self.size = self.size, None
        if size:
            self.editor.frameEdited.emit(self.editor.eid, self.nid, {"w": self.w, "h": self.h})
            return
        super().mouseReleaseEvent(e)
        self.carry = None

    def title_rect(self):
        return QRectF(4, 0, self.w - 8, self.BAR)

    def mouseDoubleClickEvent(self, e):
        if e.pos().y() < self.BAR:
            self.editor.rename_node(self.nid)
        else:
            self.editor.frame_menu(self, e.screenPos())

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged and self.scene() is not None:
            if self.carry:
                at, items = self.carry
                d = self.pos() - at
                self.carry = (self.pos(), items)
                for it in items:
                    it.setPos(it.pos() + d)
            for view in self.scene().views():
                view.reroute(self.nid)
        return super().itemChange(change, value)

    def paint(self, p, option, widget=None):
        p.setRenderHint(QPainter.Antialiasing)
        col = QColor(ng.FRAME_COLORS.get(self.node.get("color"), ng.FRAME_COLORS["gray"]))
        box = QRectF(0, 0, self.w, self.h)
        fill = QColor(col)
        fill.setAlpha(70)
        p.setBrush(fill)
        p.setPen(QPen(QColor(SELECT) if self.isSelected() else col.lighter(130), 2 if self.isSelected() else 1))
        p.drawRect(box)
        p.setPen(QColor("white"))
        f = QFont(p.font())
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(8, 0, self.w - 16, self.BAR), Qt.AlignVCenter | Qt.AlignLeft, self.title)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(255, 255, 255, 200))
        p.drawText(QRectF(8, self.BAR, self.w - 16, self.h - self.BAR - 8), Qt.AlignTop | Qt.AlignLeft | Qt.TextWordWrap,
                   self.node.get("text", ""))
        tri = QPainterPath()
        tri.moveTo(self.w - 2, self.h - self.GRIP + 4)
        tri.lineTo(self.w - 2, self.h - 2)
        tri.lineTo(self.w - self.GRIP + 4, self.h - 2)
        p.fillPath(tri, col.lighter(160))


def fm_elide(p, text, width):
    return p.fontMetrics().elidedText(text, Qt.ElideRight, int(width))


def draw_border(p, path, width):
    """The edge of a link: the path drawn wider and dark under the link (always unbroken: a dashed link shows dashes on it)."""
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(0, 0, 0, 210), width + 2 * LINK_BORDER, Qt.SolidLine, Qt.RoundCap))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)


class Link(QGraphicsPathItem):
    """A link, in the colours of the sockets it joins (Blender's coloured links): from the output's colour to the input's,
    a gradient when they differ."""

    def __init__(self, width=LINK_W):
        super().__init__()
        self.setZValue(0)
        self.width, self.cols, self.lit, self.dash = width, None, False, False
        self.ends = (QPointF(), QPointF())
        self.normal()

    def style(self, a, b):
        """The colours (hex) at its output end and at its input end."""
        self.cols = (a, b)
        self.normal()

    def dashed(self, on):
        """Whether it is drawn dashed (a picture going into a socket that holds one value)."""
        if on != self.dash:
            self.dash = on
            if not self.lit:
                self.normal()

    def normal(self):
        """Its own look (not lit as the link a node is over)."""
        self.lit = False
        style = Qt.DashLine if self.dash else Qt.SolidLine
        if self.cols is None:
            pen = QPen(QColor(LINK_COLOR), self.width)
        else:
            a, b = self.ends
            g = QLinearGradient(a, b)
            g.setColorAt(0, QColor(self.cols[0]))
            g.setColorAt(1, QColor(self.cols[1]))
            pen = QPen(QBrush(g), self.width)
        pen.setStyle(style)
        self.setPen(pen)

    def light(self, width):
        self.lit = True
        self.setPen(QPen(QColor("#ffffff"), width))

    def boundingRect(self):
        return super().boundingRect().adjusted(-LINK_BORDER, -LINK_BORDER, LINK_BORDER, LINK_BORDER)

    def paint(self, p, option, widget=None):
        draw_border(p, self.path(), self.pen().widthF())
        super().paint(p, option, widget)

    def route(self, a, b):
        path = QPainterPath(a)
        dx = max(40.0, abs(b.x() - a.x()) * 0.5)
        path.cubicTo(a + QPointF(dx, 0), b - QPointF(dx, 0), b)
        self.setPath(path)
        self.ends = (a, b)
        if self.cols is not None and not self.lit:
            self.normal()


class DragButton(QPushButton):
    """A button that is held down and dragged (for those who cannot do a middle-button drag or a key + wheel): while it is down,
    every move of the pointer calls moved(dx, dy) in px."""

    def __init__(self, text, moved, tip=""):
        super().__init__(text)
        self.moved = moved
        self.last = None
        self.setToolTip(tip)
        self.setCursor(Qt.SizeAllCursor)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.last = e.globalPosition()
            self.setDown(True)

    def mouseMoveEvent(self, e):
        if self.last is not None:
            now = e.globalPosition()
            d = now - self.last
            self.last = now
            if d.x() or d.y():
                self.moved(d.x(), d.y())

    def mouseReleaseEvent(self, e):
        if self.last is not None:
            self.last = None
            self.setDown(False)


class GraphView(QGraphicsView):
    backdropToggled = Signal()                   # the preview picture behind the nodes was shown or hidden
    backdropWidth = Signal(int)                  # px the preview picture is wide on screen (0: not seen)
    gizmoLive = Signal(str, str, dict)           # clip id, group, {key: value}: a handle of the preview picture is dragged
    gizmoCommitted = Signal(str, str, dict)      # the same when it is let go

    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        self.setScene(QGraphicsScene(self))
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.NoAnchor)       # (zoom_by keeps the point under the pointer itself)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self.setBackgroundBrush(QColor(CANVAS))
        self.setFocusPolicy(Qt.StrongFocus)
        self.gl = self._gl_viewport() if GL_VIEW else False
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)       # (the bars take no room: the view's own stay hidden and keep the ranges,
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)         # the ones drawn over its edges follow them)
        self.overlay = {}
        for orient, own in ((Qt.Horizontal, self.horizontalScrollBar()), (Qt.Vertical, self.verticalScrollBar())):
            self.overlay[orient] = self._overlay_bar(orient, own)
        self.items_by_id = {}
        self.link_items = []                     # [(Link, from node, to node, socket, output name)]
        self.links_of = {}                       # node id -> its link_items (index_links)
        self.pseudo_links = []                   # [(from, to, socket, output)] the links to and from a group's own sockets, inside it
        self.lifted = []                         # the placed link a dragged one picked up, hidden meanwhile
        self.cancelled = False                   # Esc ended a drag: the button's release is not one
        self.snapped = None                      # the socket a dragged link has jumped onto: (kind, node id, socket, point)
        self.snap_ring = None
        self.rubber = None                       # a link being dragged: (Link, source node, old (dst, socket) or None, output name)
        self.reverse = None                      # a link dragged from an input towards an output: (Link, node, socket)
        self.cut = None                          # a Ctrl + right button cut: (the line, its points)
        self.over = None                         # the link a dragged node is over (it will go through the node)
        self.press_at = {}
        self.panning = None                      # the point of a middle-button drag moving the view
        self.backdrop = None                      # preview image shown behind the nodes
        self.backdrop_visible = False
        self.backdrop_w = 0
        self.backdrop_zoom = 1.0
        self.backdrop_offset = QPointF()
        self.backdrop_panning = None
        self.gizmo_source = None                  # callable -> (clip id, effect, box) whose handles (gizmos.py) the backdrop shows, or None
        self.gizmo_drag = None
        self.glide = viewglide.ViewGlide(self, self._glide_pan, scale=GLIDE_SCALE)    # (it goes on a little after the button is let go)
        self.snap = True                         # 吸附: dragged nodes land on the grid (Ctrl while dragging: the other way)
        self.grabbed = None                      # the id of the node the left button went down on
        self.swallow = False                     # the release after the click that put carried nodes down
        self.carrying = None                     # nodes just made, stuck to the pointer till a click: {ids, off, remove}
        self.wrap = WrapDrag(self.viewport(), lambda: self.viewport().rect())    # (G and dragged nodes: endless, the pointer wraps at the view's edges as in a middle-button drag)
        self.plain_pos = None                    # where a dragged node's pointer is, wraps counted
        touch.enable(self.viewport(), glide_scale=GLIDE_SCALE)
        self.viewport().setMouseTracking(True)         # (carried nodes follow the pointer with no button down)
        self.setAcceptDrops(True)

    # -- media dragged in (the library's pictures / videos / compounds, or files): source nodes
    @staticmethod
    def _takes(md):
        from .timeline import MEDIA_MIME
        return md.hasFormat(MEDIA_MIME) or md.hasUrls()

    def dragEnterEvent(self, e):
        if self.editor.eid and self._takes(e.mimeData()):
            e.setDropAction(Qt.CopyAction)
            e.accept()
        else:
            super().dragEnterEvent(e)

    def dragMoveEvent(self, e):
        if self.editor.eid and self._takes(e.mimeData()):
            e.setDropAction(Qt.CopyAction)
            e.accept()
        else:
            super().dragMoveEvent(e)

    def dropEvent(self, e):
        from .timeline import MEDIA_MIME
        md = e.mimeData()
        if not (self.editor.eid and self._takes(md)):
            return super().dropEvent(e)
        at = self.mapToScene(e.position().toPoint())
        if md.hasFormat(MEDIA_MIME):
            ids = [i for i in bytes(md.data(MEDIA_MIME)).decode("utf-8").split(",") if i]
            paths = []
        else:
            ids, paths = [], [u.toLocalFile() for u in md.urls() if u.isLocalFile()]
        e.setDropAction(Qt.CopyAction)
        e.accept()
        if ids or paths:
            self.editor.mediaDropped.emit(self.editor.eid, ids, paths, at.x(), at.y())

    # -- finding sockets -----------------------------------------------------------------------------
    def socket_at(self, pos):
        """("out", node id, output name) / ("in", node id, socket) near scene point pos, else None."""
        for nid, it in self.items_by_id.items():
            for out, at in it.outputs():
                if (at - pos).manhattanLength() <= HIT_R * 1.5 * touch.scale():
                    return "out", nid, out
            for sock, at in it.sockets():
                if (at - pos).manhattanLength() <= HIT_R * 1.5 * touch.scale():
                    return "in", nid, sock
        return None

    # -- mouse ---------------------------------------------------------------------------------------
    def carry(self, ids, remove, grab=False):
        """Blender's grab: nodes just made (added, pasted, duplicated) follow the pointer till a click puts them down (Esc or the
        right button: pasted / added ones are taken back, duplicates stay where they were made). grab (the G key): the nodes
        already there are moved by how far the pointer goes, not hung on it; Esc puts them back."""
        ids = [i for i in ids if i in self.items_by_id]
        if not ids:
            return
        for i, it in self.items_by_id.items():
            it.setSelected(i in ids)
        first = self.items_by_id[ids[0]]
        off = QPointF(first.boundingRect().width() / 2 - SOCKET_R, HEAD / 2)
        if grab:
            off = self.mapToScene(self.mapFromGlobal(QCursor.pos())) - first.pos()
        self.carrying = {"ids": ids, "remove": remove, "grab": grab, "start": {i: self.items_by_id[i].pos() for i in ids},
                         "off": off}
        self.press_at = {i: (p.x(), p.y()) for i, p in self.carrying["start"].items()}
        if grab and not self.wrap.on:
            self.wrap.start()
        self.setFocus()
        self._carry_to(self.mapToScene(self.mapFromGlobal(QCursor.pos())), False)

    def _carry_to(self, pos, ctrl):
        c = self.carrying
        first = self.items_by_id.get(c["ids"][0])
        if first is None:
            return
        want = pos - c["off"]
        if self.snap != ctrl:
            want = QPointF(round(want.x() / GRID) * GRID, round(want.y() / GRID) * GRID)
        d = want - first.pos()
        for i in c["ids"]:
            it = self.items_by_id.get(i)
            if it is not None:
                it.setPos(it.pos() + d)
        self._hover_link()

    def _put_down(self, cancel):
        c, self.carrying = self.carrying, None
        if self.wrap.on:
            self.wrap.stop(c.get("pos"))                     # (the pointer where the grab ended up)
        for ln, *_ in self.link_items:
            ln.normal()
        if cancel and c["remove"]:
            self.press_at = {}
            self.over = None
            self.editor.removeRequested.emit(self.editor.eid, c["ids"])
            return
        over, self.over = self.over, None
        lone = self._lone_node() if over and not cancel else None
        moved = {i: (self.items_by_id[i].pos().x(), self.items_by_id[i].pos().y()) for i in c["ids"] if i in self.items_by_id
                 and self.press_at.get(i) not in (None, (self.items_by_id[i].pos().x(), self.items_by_id[i].pos().y()))}
        self.press_at = {}
        if cancel:
            for i, p in c["start"].items():
                if i in self.items_by_id:
                    self.items_by_id[i].setPos(p)
        elif over and lone and list(moved) == [lone[0]]:
            _ln, a, b, sock, out = over
            x, y = moved[lone[0]]
            self.editor.insertRequested.emit(self.editor.eid, lone[0], x, y, a, b, sock, out)
        elif moved:
            self.editor.moveRequested.emit(self.editor.eid, moved)
        self.editor.selection_changed()

    def _glide_pan(self, dx, dy):
        """The view goes on after a middle-button drag by the pixels the pointer would have moved it."""
        self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - dx)
        self.verticalScrollBar().setValue(self.verticalScrollBar().value() - dy)

    def mousePressEvent(self, e):
        if self.carrying:                                  # (the click that puts the nodes down; the release after it is not a drag)
            self._put_down(e.button() != Qt.LeftButton)
            self.swallow = True
            e.accept()
            return
        pos = self.mapToScene(e.position().toPoint())
        box = self.editor.edit_proxy                    # (a number being typed: pressing anywhere else keeps it and closes the box)
        if box is not None and not box.sceneBoundingRect().contains(pos) and self.editor.edit_finish is not None:
            self.editor.edit_finish(True)
            self.setFocus()
        self.glide.stop()
        if e.button() == Qt.MiddleButton and e.modifiers() & Qt.AltModifier:
            self.backdrop_panning = e.position()
            self.setCursor(Qt.ClosedHandCursor)
            e.accept()
            return
        if e.button() == Qt.MiddleButton:                # (the wheel pressed and dragged moves the view)
            self.panning = e.position()
            self.setCursor(Qt.ClosedHandCursor)
            return
        if e.button() == Qt.LeftButton and e.modifiers() & Qt.ControlModifier and e.modifiers() & Qt.ShiftModifier:
            # Ctrl + Shift + click: the preview shows this node; again: its next output, and after the last, the effect's
            for nid, it in self.items_by_id.items():
                if it.sceneBoundingRect().contains(pos) and not isinstance(it, FrameItem):
                    self.editor.view_node(nid)
                    return
        if e.button() == Qt.LeftButton and self._gizmo_press(e):
            e.accept()
            return
        if e.button() == Qt.LeftButton:
            hit = self.socket_at(pos)
            if hit:
                kind, nid, sock = hit
                old, out = None, sock if kind == "out" else ""
                if kind == "in":
                    link = self.editor.link_at(nid, sock)
                    if link is not None:                # a linked input is picked up: the link comes with the pointer
                        old, nid, out, kind = (nid, sock), link["from"], link.get("out") or "", "out"
                if kind == "out":
                    ln = Link(DRAG_W)
                    self.scene().addItem(ln)
                    self.rubber = (ln, nid, old, out)
                    if old:                              # (picked up: the link itself is what is dragged, not a second one beside it)
                        self.lifted = [l for l, _a, b, sk, _o in self.link_items if (b, sk) == old]
                        for l in self.lifted:
                            l.setVisible(False)
                    self._route_temp(pos)
                    return
                if kind == "in" and nid != PORT_OUT:           # a free input dragged the other way: it is let go on an output
                    ln = Link(DRAG_W)
                    self.scene().addItem(ln)
                    self.reverse = (ln, nid, sock)
                    ln.style(*[self.items_by_id[nid].in_colour(sock)] * 2)
                    ln.route(pos, self.items_by_id[nid].input_pos(sock))
                    return
            self.press_at = {i: (it.pos().x(), it.pos().y()) for i, it in self.items_by_id.items()}
            self.grabbed = next((i for i, it in self.items_by_id.items() if it.sceneBoundingRect().contains(pos)), None)
        elif e.button() == Qt.RightButton:
            if e.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier):
                # Ctrl + right button: drag across links to cut them; Shift + right button: to put a bend (繞線) in the links (those from one output share one)
                line = QGraphicsPathItem()
                reroute = bool(e.modifiers() & Qt.ShiftModifier) and not e.modifiers() & Qt.ControlModifier
                line.setPen(QPen(QColor("#5fbf6a" if reroute else "#e0605a"), 2, Qt.DashLine))
                line.setZValue(20)
                self.scene().addItem(line)
                self.cut = (line, [pos], reroute)
                return
            row = self.option_at(pos)
            if row is not None:
                self.editor.option_menu(row[0], row[1], e.globalPosition().toPoint())
                return
            hit = self.socket_at(pos)
            if hit and hit[0] == "out" and hit[2] not in ("", GHOST) and self.editor.node_of(hit[1])["type"] in (ng.PARAMS, ng.INPUT):
                self.editor.parameter_menu(hit[1], hit[2], e.globalPosition().toPoint())
                return
            on = next((it for it in self.scene().items(pos) if isinstance(it, NodeItem) and it.nid in self.items_by_id
                       and it.node["type"] not in ("groupin", "groupout")), None)
            if on is not None:                           # (a node: its own menu; the empty canvas: the nodes to add)
                self.editor.node_menu(on.nid, e.globalPosition().toPoint())
                return
            self.editor.add_menu(pos, e.globalPosition().toPoint())
            return
        super().mousePressEvent(e)

    def option_at(self, pos):
        """(node id, option socket) when pos is over an option row of a node with options (Menu Switch), else None."""
        for nid, it in self.items_by_id.items():
            if isinstance(it, NodeItem) and ng.is_dynamic(it.node) and it.sceneBoundingRect().contains(pos):
                y = it.mapFromScene(pos).y()
                r = next((r for r in it.rows if r["y"] <= y < r["y"] + r["h"] and r["kind"] == "image"
                          and r["socket"] and r["socket"] != GHOST_ITEM), None)
                if r is not None:
                    return nid, r["socket"]
        return None

    def colour_up(self, nid, out="", depth=0):
        """The colour of what comes out of node nid at `out`: a reroute's is that of what feeds it."""
        it = self.items_by_id[nid]
        if not isinstance(it, RerouteItem):
            return it.out_colour(out)
        up = next(((a, o) for _l, a, b, _s, o in self.link_items if b == nid), None)
        return self.colour_up(up[0], up[1], depth + 1) if up and depth < 64 else SOCKET_COLORS["image"]

    def shape_up(self, nid, out="", depth=0):
        """The shape of what comes out of node nid at `out` ("single" or "field"): a reroute's is that of what feeds it."""
        it = self.items_by_id[nid]
        if not isinstance(it, RerouteItem):
            return it.out_shape(out)
        up = next(((a, o) for _l, a, b, _s, o in self.link_items if b == nid), None)
        return self.shape_up(up[0], up[1], depth + 1) if up and depth < 64 else "field"

    def colour_links(self):
        """Colour the reroutes and the links by their sockets' types, and dash the links where a value for every pixel goes
        into a socket that holds one (it is read once, at the middle of the picture: Blender's implicit conversion)."""
        for nid, it in self.items_by_id.items():
            if isinstance(it, RerouteItem):
                it.colour = self.colour_up(nid)
                it.sock_shape = self.shape_up(nid)
                it.update()
        for ln, a, b, sock, out in self.link_items:
            ln.style(self.colour_up(a, out), self.items_by_id[b].in_colour(sock))
            ln.dashed(self.shape_up(a, out) == "field" and self.items_by_id[b].in_shape(sock) == "single")

    def index_links(self):
        """Which links touch each node (reroute draws only those of the node that moved: a graph of hundreds of nodes
        dragged together stays O(links), not O(nodes x links))."""
        self.links_of = {}
        for l in self.link_items:
            self.links_of.setdefault(l[1], []).append(l)
            if l[2] != l[1]:
                self.links_of.setdefault(l[2], []).append(l)

    def reroute(self, nid=None):
        """Draw the links again (a node moved: nid; None: every one)."""
        links = self.link_items if nid is None or nid not in self.links_of else self.links_of[nid]
        if nid is not None and nid not in self.links_of:
            return
        for ln, a, b, sock, out in links:
            ln.route(self.items_by_id[a].output_pos(out), self.items_by_id[b].input_pos(sock))

    def _route_temp(self, pos):
        ln, src, _old, out = self.rubber
        hit = self.snap_to(pos, "in", src)
        c = self.colour_up(src, out)
        ln.style(c, self.items_by_id[hit[1]].in_colour(hit[2]) if hit else c)
        ln.route(self.items_by_id[src].output_pos(out), hit[3] if hit else pos)

    def snap_to(self, pos, kind, own):
        """The socket a link being dragged (from node `own`) goes onto when let go at scene point pos: the nearest input
        ("in") or output ("out") of another node within SNAP_R screen px - ("in" / "out", node id, socket, its point) - and
        the ring that shows it; None when none is near."""
        k = self.transform().m11() or 1.0
        best = None
        for nid, it in self.items_by_id.items():
            if nid == own:
                continue
            for sock, at in (it.sockets() if kind == "in" else it.outputs()):
                d = math.hypot(at.x() - pos.x(), at.y() - pos.y())
                if d * k <= SNAP_R and (best is None or d < best[0]):
                    best = (d, (kind, nid, sock, at))
        self.snapped = best[1] if best else None
        ring = getattr(self, "snap_ring", None)
        if best is None:
            if ring is not None:
                self.scene().removeItem(ring)
                self.snap_ring = None
        else:
            if ring is None:
                ring = self.snap_ring = self.scene().addEllipse(QRectF(), QPen(QColor(SELECT), 2))
                ring.setZValue(5)
            r = SOCKET_R + 3
            ring.setRect(QRectF(best[1][3].x() - r, best[1][3].y() - r, 2 * r, 2 * r))
        return self.snapped

    def cancel_drag(self):
        """Esc while a link is dragged (from an output, from an input, or a cut across links): it is let go of, nothing changes, and the
        release that ends the drag does nothing. Whether there was a drag."""
        if not (self.rubber or self.reverse or self.cut):
            return False
        if self.rubber:
            self.scene().removeItem(self.rubber[0])
            self.rubber = None
        if self.reverse:
            self.scene().removeItem(self.reverse[0])
            self.reverse = None
        if self.cut:
            self.scene().removeItem(self.cut[0])
            self.cut = None
        for l in self.lifted:                            # (a link picked up stays where it was)
            l.setVisible(True)
        self.lifted = []
        self.end_snap()
        self.cancelled = True
        return True

    def end_snap(self):
        """The socket the link was snapped to as it is let go (None: not snapped); the ring goes."""
        hit, self.snapped = self.snapped, None
        ring = getattr(self, "snap_ring", None)
        if ring is not None:
            self.scene().removeItem(ring)
            self.snap_ring = None
        return hit

    def mouseMoveEvent(self, e):
        if self.gizmo_drag is not None:
            self._gizmo_move(e)
            e.accept()
            return
        if self.carrying:
            at = self.wrap.pos(e) if self.wrap.on else e.position()
            self.carrying["pos"] = at
            self._carry_to(self.mapToScene(at.toPoint()), bool(e.modifiers() & Qt.ControlModifier))
            return
        if self.backdrop_panning is not None:
            self.backdrop_offset += e.position() - self.backdrop_panning
            self.backdrop_panning = e.position()
            self.viewport().update()
            return
        if self.panning is not None:
            d = e.position() - self.panning
            self.panning = e.position()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - round(d.x()))
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - round(d.y()))
            self.glide.sample(e.position().x(), e.position().y())
            return
        pos = self.mapToScene(e.position().toPoint())
        if self.rubber:
            self._route_temp(pos)
            return
        if self.reverse:
            ln, nid, sock = self.reverse
            hit = self.snap_to(pos, "out", nid)
            c = self.items_by_id[nid].in_colour(sock)
            ln.style(self.colour_up(hit[1], hit[2]) if hit else c, c)
            ln.route(hit[3] if hit else pos, self.items_by_id[nid].input_pos(sock))
            return
        if self.cut:
            self.cut[1].append(pos)
            path = QPainterPath(self.cut[1][0])
            for q in self.cut[1][1:]:
                path.lineTo(q)
            self.cut[0].setPath(path)
            return
        if e.buttons() & Qt.LeftButton and self.grabbed is not None:
            e = self._wrapped(e)
        super().mouseMoveEvent(e)
        if e.buttons() & Qt.LeftButton:
            self._snap_grabbed(bool(e.modifiers() & Qt.ControlModifier))
            self._hover_link()

    def _wrapped(self, e):
        """A move while a node is dragged by its body: endless (wrapdrag.py) - the pointer jumps across the view's edge and the node
        goes on, so the event the scene gets is at where the drag is, not where the pointer is."""
        if not self.wrap.on:
            g = self.scene().mouseGrabberItem()
            if g is None or not g.flags() & QGraphicsItem.ItemIsMovable or any(
                    getattr(g, a, None) for a in ("drag", "sizing", "grip", "size")):
                return e                                   # (a field, a width or a frame being resized has its own drag)
            self.wrap.start()
        self.plain_pos = self.wrap.pos(e)
        return QMouseEvent(e.type(), self.plain_pos, e.globalPosition(), e.button(), e.buttons(), e.modifiers())

    def snapping(self, mods):
        """Whether a move or resize with these modifiers lands on the grid (the snap button, Ctrl does the opposite)."""
        return self.snap != bool(mods & Qt.ControlModifier)

    def _snap_grabbed(self, ctrl):
        """Blender's grid snapping: the node being dragged lands on the grid, the rest of the selection moving with it (the
        snap button decides, Ctrl held does the opposite)."""
        if self.grabbed is None or self.snap == ctrl:
            return
        nid = self.grabbed
        it = self.items_by_id.get(nid)                    # (the id, not the item: a rebuilt scene deletes the items under a held reference)
        if it is None or not it.isSelected() or self.press_at.get(nid) in (None, (it.pos().x(), it.pos().y())):     # (not dragged: a click on a field)
            return
        want = QPointF(round(it.pos().x() / GRID) * GRID, round(it.pos().y() / GRID) * GRID)
        d = want - it.pos()
        if d.isNull():
            return
        chosen = [x for x in self.items_by_id.values() if x.isSelected()]
        carried = {id(o) for x in chosen for o in (getattr(x, "carry", None) or (None, ()))[1]}     # (a frame takes its nodes along)
        for x in chosen:
            if id(x) not in carried:
                x.setPos(x.pos() + d)

    def drawBackground(self, painter, rect):
        """The grid the nodes snap to: fine lines every GRID, stronger every five, fading out as the view zooms away."""
        super().drawBackground(painter, rect)
        self._draw_grid(painter, rect)
        size = self.backdrop_size()                      # (the picture over the grid, opaque, the nodes over it)
        if size is not None:
            z = max(self.transform().m11(), 1e-6)
            center = self.mapToScene(self.viewport().rect().center()) + self.backdrop_offset / z
            painter.drawImage(QRectF(center.x() - size.width() / 2 / z, center.y() - size.height() / 2 / z,
                                     size.width() / z, size.height() / z), self.backdrop)

    def drawForeground(self, painter, rect):
        """The handles of the selected node (編輯控制點) over the preview picture behind the nodes."""
        super().drawForeground(painter, rect)
        g = self._gizmo_frame()
        if g is None:
            return
        from .preview import paint_gizmo
        _cid, e, box, _nid = g
        to_view = self._canvas_to_view(box)
        painter.save()
        painter.resetTransform()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setTransform(to_view)
        paint_gizmo(painter, e, box, 1.0 / to_view.m11())
        painter.restore()

    def _canvas_to_view(self, box):
        """Canvas px -> viewport px for the preview picture behind the nodes."""
        size = self.backdrop_size()
        c = self.viewport().rect().center() + self.backdrop_offset.toPoint()
        s = size.width() / box.W
        return QTransform().translate(c.x() - size.width() / 2, c.y() - size.height() / 2).scale(s, s)

    def _gizmo_frame(self):
        """(clip id, effect with the values being dragged, box, node id or None) of the handles, or None: they are there only
        while the picture is."""
        if self.gizmo_source is None or self.backdrop_size() is None:
            return None
        src = self.gizmo_source()
        if src is None:
            return None
        cid, e, box, nid = src
        if self.gizmo_drag is not None and self.gizmo_drag["cid"] == cid:
            e = dict(e, params=dict(e["params"], **self.gizmo_drag["vals"]))
        return cid, e, box, nid

    def _gizmo_hit(self, pos):
        """(clip id, effect, box, node id, handle with its viewport point as "view") under viewport point pos, the last drawn first."""
        from .preview import PICK_PX
        g = self._gizmo_frame()
        if g is None:
            return None
        cid, e, box, nid = g
        to_view, xf = self._canvas_to_view(box), box.xf()
        for h in reversed(gizmos.handles(e, box.t, box.bw, box.bh)):
            pt = to_view.map(xf.map(QPointF(*h["local"])))
            if math.hypot(pt.x() - pos.x(), pt.y() - pos.y()) <= PICK_PX * touch.scale():
                return cid, e, box, nid, dict(h, view=pt)
        return None

    def _gizmo_press(self, ev):
        hit = self._gizmo_hit(ev.position())
        if hit is None:
            return False
        cid, e, box, nid, h = hit
        self.gizmo_drag = {"cid": cid, "eid": e["id"], "nid": nid, "box": box, "handle": h, "grab": h["view"] - ev.position(),
                           "turn": {}, "vals": {}, "moved": False}
        return True

    def _gizmo_move(self, ev):
        from .preview import snap_angle
        d = self.gizmo_drag
        box = d["box"]
        canvas = self._canvas_to_view(box).inverted()[0].map(ev.position() + d["grab"])
        pt = box.xf().inverted()[0].map(canvas)
        free = bool(ev.modifiers() & Qt.ShiftModifier)
        d["vals"] = gizmos.dragged(d["handle"], (pt.x(), pt.y()), box.bw, box.bh, d["turn"],
                                   snap=not ev.modifiers() & Qt.AltModifier, turn_snap=lambda v: snap_angle(v, free))
        d["moved"] = True
        self.gizmoLive.emit(d["cid"], "fx:" + d["eid"], self._gizmo_keys(d))
        self.viewport().update()

    @staticmethod
    def _gizmo_keys(d):
        return {f"{d['nid']}.{k}": v for k, v in d["vals"].items()} if d["nid"] else dict(d["vals"])

    def _gizmo_end(self):
        d, self.gizmo_drag = self.gizmo_drag, None
        if d["moved"]:
            self.gizmoCommitted.emit(d["cid"], "fx:" + d["eid"], self._gizmo_keys(d))
        self.viewport().update()

    def _draw_grid(self, painter, rect):
        z = self.transform().m11()
        if z * GRID < 6:
            return
        fine = min(1.0, (z * GRID - 6) / 10)
        x0, y0 = math.floor(rect.left() / GRID) * GRID, math.floor(rect.top() / GRID) * GRID
        smooth = bool(painter.renderHints() & QPainter.Antialiasing)
        painter.setRenderHint(QPainter.Antialiasing, False)    # (straight hairlines: smoothing them cost more than all the nodes)
        for n, (step, alpha) in enumerate(((GRID, 9 * fine), (GRID * 5, 16))):
            painter.setPen(QPen(QColor(255, 255, 255, int(alpha)), 0))
            lines = []                       # (in one call: the whole view is drawn again for every spectrum a node shows)
            x = math.floor(rect.left() / step) * step
            while x <= rect.right():
                lines.append(QLineF(x, rect.top(), x, rect.bottom()))
                x += step
            y = math.floor(rect.top() / step) * step
            while y <= rect.bottom():
                lines.append(QLineF(rect.left(), y, rect.right(), y))
                y += step
            painter.drawLines(lines)
        painter.setRenderHint(QPainter.Antialiasing, smooth)

    def _lone_node(self):
        """The one node being dragged if it has no links yet and could go in the middle of one: (id, item)."""
        sel = [(i, it) for i, it in self.items_by_id.items() if it.isSelected()]
        if len(sel) != 1:
            return None
        nid, it = sel[0]
        if any(nid in (l["from"], l["to"]) for l in self.editor.graph["links"]) or not it.has_out:
            return None
        if not [s for s, _ in ng.sockets(it.node) if not s.startswith(ng.PARAM)] or it.node["type"] == ng.PARAMS:
            return None
        if self.press_at.get(nid) in (None, (it.pos().x(), it.pos().y())):
            return None
        return nid, it

    def _hover_link(self):
        """Light the link under the node being dragged (dropped there, the link goes through the node)."""
        lone = self._lone_node()
        over = None
        if lone:
            box = lone[1].sceneBoundingRect().adjusted(8, 8, -8, -8)
            for ln, a, b, sock, out in self.link_items:
                if ln.path().intersects(box) and a not in (PORT_IN, PORT_OUT) and b not in (PORT_IN, PORT_OUT):
                    over = (ln, a, b, sock, out)
                    break
        if over != self.over:
            for ln, *_ in self.link_items:
                ln.normal()
            if over:
                over[0].light(DRAG_W)
            self.over = over

    def mouseReleaseEvent(self, e):
        if self.gizmo_drag is not None and e.button() == Qt.LeftButton:
            self._gizmo_end()
            e.accept()
            return
        if self.swallow:
            self.swallow = False
            e.accept()
            return
        if self.backdrop_panning is not None and e.button() == Qt.MiddleButton:
            self.backdrop_panning = None
            self.unsetCursor()
            e.accept()
            return
        if self.panning is not None and e.button() == Qt.MiddleButton:
            self.panning = None
            self.unsetCursor()
            self.glide.release()
            return
        if self.cancelled:
            self.cancelled = False
            return
        pos = self.mapToScene(e.position().toPoint())
        if self.reverse:
            ln, nid, sock = self.reverse
            self.reverse = None
            self.scene().removeItem(ln)
            snapped = self.end_snap()
            hit = snapped[:3] if snapped else self.socket_at(pos)
            if hit and hit[0] == "out" and hit[1] != nid:     # (as if dragged from that output to this input)
                self.editor.drop_link(hit[1], hit[2], None, ("in", nid, sock), pos, e.globalPosition().toPoint())
            elif hit is None:                                 # let go in the empty (Blender's link drag search): a node to feed it
                self.editor.feed_menu(nid, sock, pos, e.globalPosition().toPoint())
            return
        if self.rubber:
            ln, src, old, out = self.rubber
            self.rubber = None
            self.scene().removeItem(ln)
            for l in self.lifted:                        # (shown again: let go on the same socket it stays; else the graph is redrawn)
                l.setVisible(True)
            self.lifted = []
            snapped = self.end_snap()
            self.editor.drop_link(src, out, old, snapped[:3] if snapped else self.socket_at(pos), pos, e.globalPosition().toPoint())
            return
        if self.cut:
            line, pts, reroute = self.cut
            self.cut = None
            self.scene().removeItem(line)
            path = QPainterPath(pts[0])
            for q in pts[1:]:
                path.lineTo(q)
            stroke = QPainterPathStroker()
            stroke.setWidth(3)
            hit = stroke.createStroke(path)
            if reroute:
                spots = []
                for ln, a, b, sock, out in self.link_items:
                    if not ln.path().intersects(hit):
                        continue
                    steps = max(80, int(ln.path().length() / 2))          # (a point every 2 px: a long link is not stepped over by the stroke)
                    near = [ln.path().pointAtPercent(i / steps) for i in range(steps + 1)]
                    near = [q for q in near if hit.contains(q)]
                    if near:
                        x = sum(q.x() for q in near) / len(near) - RerouteItem.W / 2
                        y = sum(q.y() for q in near) / len(near) - RerouteItem.H / 2
                        spots.append((x, y, a, b, sock, out))
                if spots:
                    self.editor.rerouteRequested.emit(self.editor.eid, spots)
                return
            cut = [(b, sock) for ln, a, b, sock, out in self.link_items if ln.path().intersects(hit) and a != PORT_IN and b != PORT_OUT]
            for ln, a, b, sock, out in self.link_items:         # (the links to and from the group's own sockets)
                if ln.path().intersects(hit) and a == PORT_IN:
                    self.editor.unplug(b, sock, None)
                elif ln.path().intersects(hit) and b == PORT_OUT:
                    self.editor.unplug("", "", sock)
            if cut:
                self.editor.disconnectManyRequested.emit(self.editor.eid, cut)
            return
        self.grabbed = None
        over, self.over = self.over, None
        lone = self._lone_node() if over else None
        if self.wrap.on:                                   # (the node's drag ends where it got to; the pointer comes back there)
            back, self.plain_pos = self.plain_pos, None
            if back is not None:
                e = QMouseEvent(e.type(), back, e.globalPosition(), e.button(), e.buttons(), e.modifiers())
            self.wrap.stop(back)
        super().mouseReleaseEvent(e)
        moved = {i: (it.pos().x(), it.pos().y()) for i, it in self.items_by_id.items()
                 if self.press_at.get(i) not in (None, (it.pos().x(), it.pos().y()))}
        self.press_at = {}
        for ln, *_ in self.link_items:
            ln.normal()
        if over and lone and list(moved) == [lone[0]]:
            _ln, a, b, sock, out = over
            x, y = moved[lone[0]]
            self.editor.insertRequested.emit(self.editor.eid, lone[0], x, y, a, b, sock, out)
        elif moved:
            self.editor.moveRequested.emit(self.editor.eid, moved)
        self.editor.selection_changed()

    def zoom_by(self, k, at=None):
        """Zoom by k (limited), keeping the scene point under `at` (a viewport point) where it is."""
        now = self.transform().m11()
        s = now * k
        # (the view can be outside the limits - a saved one, or 全部顯示 of a wide graph - and must still zoom back in:
        #  a step is allowed when it ends inside them or moves towards them)
        if ZOOM_MIN <= s <= ZOOM_MAX or (s < ZOOM_MIN and k > 1.0) or (s > ZOOM_MAX and k < 1.0):
            if at is None:
                at = self.viewport().mapFromGlobal(QCursor.pos())
            before = self.mapToScene(at)
            self.scale(k, k)
            d = self.mapToScene(at) - before
            self.translate(d.x(), d.y())

    def set_backdrop(self, image):
        """Set the preview image drawn behind nodes without changing the graph view (a frame that holds what lies
        round the canvas too - its text "margin" - is cut to the canvas, as the other previews that do not edit)."""
        try:
            margin = max(0.0, float(image.text("margin") or 0.0)) if image is not None else 0.0
        except ValueError:
            margin = 0.0
        if margin and image is not None and not image.isNull():
            mx, my = (round(image.width() * margin / (1 + 2 * margin)), round(image.height() * margin / (1 + 2 * margin)))
            image = image.copy(mx, my, image.width() - 2 * mx, image.height() - 2 * my)
        self.backdrop = image
        self.viewport().update()
        self._report_backdrop()

    def set_backdrop_visible(self, on):
        self.backdrop_visible = bool(on)
        self.viewport().update()
        self._report_backdrop()
        self.backdropToggled.emit()

    def zoom_backdrop(self, k):
        """Scale only the preview backdrop, keeping the node graph's zoom unchanged."""
        self.backdrop_zoom = min(8.0, max(0.125, self.backdrop_zoom * k))
        self.viewport().update()
        self._report_backdrop()

    def pan_backdrop(self, dx, dy):
        """Move only the preview backdrop (what Alt + middle-drag does) by (dx, dy) px."""
        self.backdrop_offset += QPointF(dx, dy)
        self.viewport().update()

    def backdrop_size(self):
        """(w, h) px the preview picture is drawn at on the viewport (it fits the view, then its own zoom), or None."""
        img = self.backdrop
        if not self.backdrop_visible or img is None or img.isNull():
            return None
        view = self.viewport().rect()
        fit = min(view.width() / img.width(), view.height() / img.height()) * self.backdrop_zoom
        return QSizeF(img.width() * fit, img.height() * fit)

    def _report_backdrop(self):
        """The width the preview picture has on screen, for the player to draw its frames that size (0: it is not seen)."""
        size = self.backdrop_size() if self.isVisible() else None
        w = round(size.width() * self.devicePixelRatioF()) if size is not None else 0
        if w != self.backdrop_w:
            self.backdrop_w = w
            self.backdropWidth.emit(w)

    def _gl_viewport(self):
        """Draw the graph with OpenGL (Qt composes it on the GPU, so many nodes and zooming cost the CPU less); False
        when this computer cannot (the ordinary viewport stays)."""
        try:
            from PySide6.QtOpenGLWidgets import QOpenGLWidget
            from .. import sharedgl
            if not sharedgl.widgets_supported():
                return False
            w = QOpenGLWidget()
            w.setFormat(sharedgl.widget_format())            # (4 samples: smooth edges, as the antialiasing of the software viewport)
            w.setUpdateBehavior(QOpenGLWidget.NoPartialUpdate)
            self.setViewport(w)
            self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
            return True
        except Exception:
            return False

    def _overlay_bar(self, orient, own):
        bar = QScrollBar(orient, self)
        bar.hide()

        def from_own(*_):
            bar.setRange(own.minimum(), own.maximum())
            bar.setPageStep(own.pageStep())
            bar.setSingleStep(own.singleStep())
            bar.setValue(own.value())
            bar.setVisible(False)                           # (the canvas is huge: a bar would say nothing)
            self._place_bars()
        own.rangeChanged.connect(from_own)
        own.valueChanged.connect(lambda v: bar.setValue(v))
        bar.valueChanged.connect(lambda v: own.setValue(v))
        return bar

    def _place_bars(self):
        h, v = self.overlay[Qt.Horizontal], self.overlay[Qt.Vertical]
        w, ht, t = self.width(), self.height(), h.sizeHint().height()
        h.setGeometry(0, ht - t, w - (t if v.isVisible() else 0), t)
        v.setGeometry(w - t, 0, t, ht - (t if h.isVisible() else 0))
        h.raise_()
        v.raise_()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._place_bars()
        self._report_backdrop()

    def showEvent(self, e):
        super().showEvent(e)
        self._report_backdrop()

    def hideEvent(self, e):
        super().hideEvent(e)
        self._report_backdrop()

    def keeps_middle(self, e):
        """Alt + the middle button moves the preview picture: middledrag.py leaves that press to this view."""
        return bool(e.modifiers() & Qt.AltModifier)

    def wheelEvent(self, e):
        """The wheel zooms (towards the pointer), as Blender's 2D views; Shift+wheel scrolls sideways, as on the timeline and in
        the curve editor, and Ctrl+wheel up / down; a touchpad's two fingers scroll both ways (Ctrl zooms them)."""
        from . import wheel
        ctrl, shift = bool(e.modifiers() & Qt.ControlModifier), bool(e.modifiers() & Qt.ShiftModifier)
        if e.modifiers() == Qt.ControlModifier and self.editor.ctrl_wheel(self, e):
            return                                         # (Ctrl + the wheel over a field changes its value, as in the panels)
        if e.modifiers() & Qt.AltModifier and isinstance(self.itemAt(e.position().toPoint()), QGraphicsProxyWidget):
            return super().wheelEvent(e)                   # (Alt over a curve in a node: the curve's own zoom)
        if wheel.touchpad(e) and not ctrl:
            dx, dy = wheel.pixels(e, 60, 60)
        elif ctrl or shift:
            n = wheel.notch(e) * 60                        # (Shift: the picture moves with the wheel's top going left)
            dx, dy = (n, 0.0) if shift else (0.0, n)
        else:
            if wheel.touchpad(e):
                self.zoom_by(1.15 ** wheel.notch(e), e.position().toPoint())
                return
            if not hasattr(self, "_zoom_glide"):
                self._zoom_glide = ZoomGlide(self, lambda k, at: self.zoom_by(1.15 ** k, at), "node_zoom")
            self._zoom_glide.add(wheel.notch(e), e.position().toPoint())
            return
        self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - round(dx))
        self.verticalScrollBar().setValue(self.verticalScrollBar().value() - round(dy))

    def viewportEvent(self, e):
        k = wheel_pinch(e)
        if k is not None:
            self.zoom_by(k)
            return True
        return super().viewportEvent(e)

    def focusNextPrevChild(self, forward):
        return False                                       # (Tab goes into a group, not to the next widget)

    def event(self, e):
        # the keys this editor uses are its own while it has the focus: the window's clip shortcuts (Ctrl+X cut,
        # Delete, M, Home...) would take them first otherwise
        if e.type() == QEvent.ShortcutOverride and self.claims(e.key(), e.modifiers()):
            e.accept()
            return True
        return super().event(e)

    @staticmethod
    def claims(key, mods):
        mods &= ~Qt.KeypadModifier
        if key in (Qt.Key_Delete, Qt.Key_Backspace, Qt.Key_Home, Qt.Key_M, Qt.Key_X):
            return mods in (Qt.NoModifier, Qt.ControlModifier) if key == Qt.Key_X else mods == Qt.NoModifier
        if key in (Qt.Key_J, Qt.Key_C):
            return mods == Qt.ControlModifier
        if key == Qt.Key_Escape:
            return mods == Qt.NoModifier
        if key == Qt.Key_V:
            return mods in (Qt.NoModifier, Qt.AltModifier, Qt.ControlModifier)
        if key == Qt.Key_G:
            return mods in (Qt.NoModifier, Qt.ControlModifier, Qt.ControlModifier | Qt.AltModifier)
        if key == Qt.Key_F2:
            return mods == Qt.NoModifier
        if key in (Qt.Key_Tab, Qt.Key_N):
            return mods == Qt.NoModifier
        if key in (Qt.Key_A, Qt.Key_D):
            return mods == Qt.ShiftModifier or (key == Qt.Key_A and mods == Qt.NoModifier) \
                or (key == Qt.Key_D and mods == Qt.ControlModifier)
        return False

    def keyPressEvent(self, e):
        key, mods = e.key(), e.modifiers()
        if isinstance(self.scene().focusItem(), QGraphicsProxyWidget):
            return super().keyPressEvent(e)                # (a curve in a node has the focus: its keys, Delete removes a key)
        if self.carrying:
            if key in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter):
                self._put_down(key == Qt.Key_Escape)
            return
        if key == Qt.Key_Escape:                           # (it cancels a dragged link, else the selection goes, else out of the group looked into; the window's Esc - 返回上一層 - is not for here)
            if not self.cancel_drag():
                if self.scene().selectedItems():
                    self.scene().clearSelection()
                    self.editor.selection_changed()
                else:
                    self.editor.leave()
            return
        if key == Qt.Key_A and mods == Qt.NoModifier:
            for it in self.items_by_id.values():
                it.setSelected(True)
            self.editor.selection_changed()
        elif key == Qt.Key_D and mods == Qt.ControlModifier:           # (as the timeline's: nothing selected)
            self.scene().clearSelection()
            self.editor.selection_changed()
        elif key == Qt.Key_X and mods & Qt.ControlModifier:
            self.editor.dissolve_selected()
        elif key in (Qt.Key_X, Qt.Key_Delete):
            self.editor.remove_selected()
        elif key == Qt.Key_M:
            self.editor.mute_selected()
        elif key == Qt.Key_D and mods & Qt.ShiftModifier:
            self.editor.duplicate_selected()
        elif key == Qt.Key_C and mods == Qt.ControlModifier:
            self.editor.copy_selected()
        elif key == Qt.Key_V and mods == Qt.ControlModifier:
            self.editor.paste_here()
        elif key == Qt.Key_G and mods == Qt.NoModifier:
            self.editor.grab_selected()
        elif key == Qt.Key_G and mods == Qt.ControlModifier:
            self.editor.group_selected()
        elif key == Qt.Key_G and mods == Qt.ControlModifier | Qt.AltModifier:
            self.editor.ungroup_selected()
        elif key == Qt.Key_F2 and mods == Qt.NoModifier:
            self.editor.rename_selected()
        elif key == Qt.Key_Tab and mods == Qt.NoModifier:
            self.editor.tab()
        elif key == Qt.Key_N and mods == Qt.NoModifier:
            self.editor.set_panel(not self.editor.panel_btn.isChecked())
        elif key == Qt.Key_J and mods == Qt.ControlModifier:
            self.editor.frame_selected()
        elif key == Qt.Key_Home:
            self.fit()
        elif key == Qt.Key_V and mods == Qt.NoModifier:
            self.zoom_backdrop(1 / 1.2)
        elif key == Qt.Key_V and mods == Qt.AltModifier:
            self.zoom_backdrop(1.2)
        elif key == Qt.Key_A and mods & Qt.ShiftModifier:
            pos = self.mapFromGlobal(self.cursor().pos())
            self.editor.add_menu(self.mapToScene(pos), self.cursor().pos())
        else:
            super().keyPressEvent(e)

    def fit(self):
        r = self.scene().itemsBoundingRect()
        if not r.isEmpty():
            self.fitInView(r.adjusted(-40, -40, 40, 40), Qt.KeepAspectRatio)
            if self.transform().m11() > 1.2:
                self.resetTransform()
                self.centerOn(r.center())


def drop_proxy(proxy):
    """Take a field's proxy out of its scene a turn after it was let go (the scene may have been rebuilt, and the proxy with it)."""
    if shiboken6.isValid(proxy) and proxy.scene() is not None:
        proxy.scene().removeItem(proxy)


CLIPBOARD = {"pack": None}                      # nodes copied (Ctrl+C), for any node effect to paste


class _RenameKeys(QObject):
    """Esc on a name box puts the name back; leaving the box keeps what was typed."""
    def __init__(self, edit, end):
        super().__init__(edit)
        self.end = end

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.KeyPress and ev.key() == Qt.Key_Escape:
            self.end(False)
            return True
        if ev.type() == QEvent.FocusOut:
            self.end(True)
        return False


class WordsEdit(QPlainTextEdit):
    """The box words are typed in inside a node: Enter keeps them, Shift+Enter starts a new line, Esc puts them back."""
    confirmed = Signal()
    cancelled = Signal()
    lost = Signal()

    def __init__(self):
        super().__init__()
        self.setFrameShape(QFrame.NoFrame)
        self.document().setDocumentMargin(3)
        self.setStyleSheet("QPlainTextEdit { padding: 0; }")
        self.setTabChangesFocus(True)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and not e.modifiers() & Qt.ShiftModifier:
            self.confirmed.emit()
        elif e.key() == Qt.Key_Escape:
            self.cancelled.emit()
        else:
            super().keyPressEvent(e)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.lost.emit()


class ParamPanel(QWidget):
    """The 參數 panel (N), as Blender's group interface: the effect's own parameters in a list - name, type (a number: 浮點 /
    整數), range and default - to edit, move up / down and delete. Dragging a link out of a 參數輸入 socket still adds one."""
    edited = Signal(str, dict)                              # parameter name, what changed (label / type / lo / hi / default)
    moved = Signal(str, int)                                # parameter name, -1 up / 1 down
    removed = Signal(str)                                   # parameter name
    added = Signal(str)                                     # type of a parameter to make by hand (新增參數)
    TYPES = (("float", N_("浮點")), ("int", N_("整數")))
    KINDS = {"bool": N_("開關"), "color": N_("顏色"), "menu": N_("選單"), "curve": N_("曲線"), "gradient": N_("漸層"), "vec2": N_("二維向量"),
             "vec3": N_("三維向量"), "string": N_("字串"), "font": N_("字體"), "sound": N_("聲音來源")}
    fonts = ()                                              # the installed fonts, [{"name", "path"}] (the node editor's)
    sounds = ()                                             # what a 聲音來源 can hear (the node editor's)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(180)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        title = QLabel(tr("效果參數（N 開關）"))
        title.setStyleSheet("font-weight: bold; padding: 2px 4px;")
        lay.addWidget(title)
        add = QPushButton(tr("＋ 新增參數"))
        add.setToolTip(tr("自己新增一個參數並選它的種類；再從「參數輸入」節點拉線到同種類的插槽"))
        menu = QMenu(add)
        for t, (text, *_rest) in ng.MANUAL_TYPES.items():
            menu.addAction(tr(text), lambda t=t: self.added.emit(t))
        add.setMenu(menu)
        lay.addWidget(add)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        lay.addWidget(self.scroll, 1)
        self.sig = None
        self.fill([])

    def fill(self, xs):
        """Show parameters xs (graph["exposed"]); nothing is rebuilt while they are the same."""
        sig = json.dumps([xs, len(self.fonts), self.sounds if any(x["type"] == "sound" for x in xs) else None], sort_keys=True)
        if sig == self.sig:
            return
        self.sig = sig
        body = QWidget()
        col = QVBoxLayout(body)
        col.setContentsMargins(4, 4, 4, 4)
        for i, x in enumerate(xs):
            col.addWidget(self.row(x, i, len(xs)))
        col.addStretch()
        old = self.scroll.takeWidget()                      # (not deleted at once: a number's Enter or a field losing the focus rebuilds the
        if old is not None:                                 #  panel from inside that widget's own event, and Qt used it after that: a crash)
            old.hide()
            old.deleteLater()
        self.scroll.setWidget(body)

    def row(self, x, i, n):
        name = x["name"]
        box = QFrame()
        box.setFrameShape(QFrame.StyledPanel)
        v = QVBoxLayout(box)
        v.setContentsMargins(4, 4, 4, 4)
        top = QHBoxLayout()
        label = QLineEdit(x["label"])
        label.setToolTip(tr("參數的名字（顯示在效果面板和節點上）"))
        label.editingFinished.connect(lambda: label.text().strip() != x["label"] and self.edited.emit(name, {"label": label.text()}))
        top.addWidget(label, 1)
        for text, tip, delta in (("▲", N_("上移"), -1), ("▼", N_("下移"), 1)):
            b = QPushButton(text)
            b.setFixedWidth(26)
            b.setToolTip(tr(tip))
            b.setEnabled(0 <= i + delta < n)
            b.clicked.connect(lambda _c=False, d=delta: self.moved.emit(name, d))
            top.addWidget(b)
        gone = QPushButton("✕")
        gone.setFixedWidth(26)
        gone.setToolTip(tr("刪除這個參數（接上它的連線也會斷）"))
        gone.clicked.connect(lambda: self.removed.emit(name))
        top.addWidget(gone)
        v.addLayout(top)
        if x["type"] in ng.MANUAL_TYPES:                           # (the type is the user's to define)
            kind = QComboBox()
            for t, (text, *_rest) in ng.MANUAL_TYPES.items():
                kind.addItem(tr(text), t)
            kind.setCurrentIndex(list(ng.MANUAL_TYPES).index(x["type"]))
            kind.activated.connect(lambda _i: self.edited.emit(name, {"type": kind.currentData()}))
            v.addWidget(kind)
        if x["type"] in ("float", "int"):
            row = QHBoxLayout()                                 # (a label above each number: they share the width)
            for key, text in (("lo", N_("最小")), ("hi", N_("最大")), ("default", N_("預設"))):
                col = QVBoxLayout()
                col.setSpacing(0)
                col.addWidget(QLabel(tr(text)))
                col.addWidget(self.number(x, key, name))
                row.addLayout(col, 1)
            v.addLayout(row)
        elif x["type"] == "color":
            b = QPushButton(tr("預設顏色"))
            col = x["default"]
            b.setStyleSheet("background: rgb(%d,%d,%d);" % tuple(round(max(0.0, min(1.0, c)) * 255) for c in col[:3]))
            b.clicked.connect(lambda: self.pick_color(name, x["default"]))
            v.addWidget(b)
        elif x["type"] in ("vec2", "vec3"):
            row = QHBoxLayout()
            for i in range(2 if x["type"] == "vec2" else 3):
                sp = QDoubleSpinBox()
                sp.setRange(-1e9, 1e9)
                sp.setDecimals(3)
                sp.setButtonSymbols(QDoubleSpinBox.NoButtons)
                sp.setMinimumWidth(30)
                sp.setValue(float(x["default"][i]))
                sp.editingFinished.connect(lambda i=i, sp=sp: sp.value() != float(x["default"][i]) and
                                           self.edited.emit(name, {"default": [sp.value() if j == i else c for j, c in enumerate(x["default"])]}))
                row.addWidget(sp, 1)
            v.addLayout(row)
        elif x["type"] == "bool":
            on = QCheckBox(tr("預設：開"))
            on.setChecked(bool(x["default"]))
            on.toggled.connect(lambda c: self.edited.emit(name, {"default": bool(c)}))
            v.addWidget(on)
        elif x["type"] == "string":                             # (Enter keeps them, Shift+Enter a new line, as in a node)
            v.addWidget(QLabel(tr("預設文字")))
            words = WordsEdit()
            words.setPlainText(str(x["default"]))
            words.setFixedHeight(58)

            sent = [x["default"]]

            def keep(words=words, sent=sent):                   # (Enter and then leaving: asked once)
                if words.toPlainText() != sent[0]:
                    sent[0] = words.toPlainText()
                    self.edited.emit(name, {"default": sent[0]})
            words.confirmed.connect(keep)
            words.lost.connect(keep)
            words.cancelled.connect(lambda words=words: words.setPlainText(str(x["default"])))
            v.addWidget(words)
        elif x["type"] == "sound":
            from .effects_panel import show_sound
            v.addWidget(QLabel(tr("預設來源")))
            sound = QComboBox()
            sound.setMinimumWidth(30)
            sound.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            show_sound(sound, self.sounds, str(x["default"]))
            sound.activated.connect(lambda i, sound=sound: self.edited.emit(name, {"default": sound.itemData(i)}))
            v.addWidget(sound)
        elif x["type"] == "font":
            v.addWidget(QLabel(tr("預設字體")))
            font = QComboBox()
            for f in self.fonts:
                font.addItem(f["name"], f["path"])
            at = font.findData(x["default"])
            if at < 0:                                      # (a file not in the list)
                font.insertItem(0, os.path.splitext(os.path.basename(x["default"] or ""))[0] or tr("（預設字體）"), x["default"])
                at = 0
            font.setCurrentIndex(at)
            font.setMinimumWidth(30)
            font.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            font.activated.connect(lambda i, font=font: self.edited.emit(name, {"default": font.itemData(i)}))
            v.addWidget(font)
        else:
            v.addWidget(QLabel(tr("種類：") + tr(self.KINDS.get(x["type"], x["type"]))))
        return box

    def pick_color(self, name, current):
        c = QColorDialog.getColor(QColor.fromRgbF(*[max(0.0, min(1.0, v)) for v in current[:4]]), self, tr("預設顏色"),
                                  QColorDialog.ShowAlphaChannel)
        if c.isValid():
            self.edited.emit(name, {"default": [c.redF(), c.greenF(), c.blueF(), c.alphaF()]})

    def number(self, x, key, name):
        sp = QDoubleSpinBox()
        sp.setRange(-1e9, 1e9)
        sp.setDecimals(0 if x["type"] == "int" else 3)
        sp.setButtonSymbols(QDoubleSpinBox.NoButtons)
        sp.setValue(float(x[key]))
        sp.setMinimumWidth(30)
        sp.editingFinished.connect(lambda: sp.value() != float(x[key]) and self.edited.emit(name, {key: sp.value()}))
        return sp


def tab_key(clip, e):
    """What a node editor tab is called: a VFX Node ("vfx:<id>": the same graph whichever clip shows it), else the clip's own
    node effect ("fx:<clip id>:<effect id>")."""
    return "vfx:" + e["vfx"] if e.get("vfx") else f"fx:{clip['id']}:{e['id']}"


def tab_label(clip, e, vfx_names):
    if e.get("vfx"):
        return vfx_names.get(e["vfx"]) or "VFX Node"
    es = [x for x in clip.get("effects") or [] if x.get("filter") == fx.GRAPH]
    n = next((i for i, x in enumerate(es) if x["id"] == e["id"]), 0) + 1
    return tr("{clip}：節點效果 {n}").format(clip=clip.get("name") or tr("片段"), n=n)


class NodeEditor(QWidget):
    fullscreenRequested = Signal()                       # toggle this node editor's dock to fullscreen
    addRequested = Signal(str, dict, float, float)          # effect id, node ({"type", "ref" / "kind"}), x, y
    removeRequested = Signal(str, list)                     # effect id, node ids
    relinkRequested = Signal(str, str, str, str, str, str, str)   # effect id, from node, to node, socket, the output, and the (node, socket) it was picked up from: moved, not copied
    connectRequested = Signal(str, str, str, str, str)      # effect id, from node, to node, socket, the output (a parameter's name; "": picture)
    exposeRequested = Signal(str, str, str, str)            # effect id, 參數輸入 node, to node, socket: make a parameter of it
    disconnectManyRequested = Signal(str, list)             # effect id, [(to node, socket)]: links cut with Ctrl + right drag
    insertRequested = Signal(str, str, float, float, str, str, str, str)   # effect id, node, x, y, then the link it was dropped on
    addLinkedRequested = Signal(str, dict, float, float, str, str)         # effect id, node, x, y, node and output to link into it
    addFeedingRequested = Signal(str, dict, float, float, str, str)        # effect id, node, x, y, node and input its output goes into
    rerouteRequested = Signal(str, list)                    # effect id, [(x, y, from, to, socket, output)]: bends to put in links
    mediaDropped = Signal(str, list, list, float, float)    # effect id, library item ids, file paths, x, y: dragged in as source nodes
    thumbsToggled = Signal(bool)                            # the 縮圖 button: the preview sends every node's picture
    groupRequested = Signal(str, list)                      # effect id, node ids: box them up (Ctrl+G)
    ungroupRequested = Signal(str, str)                     # effect id, group id: take it apart
    nodeRenamed = Signal(str, str, str)                     # effect id, node id, its new name ("": its own name again)
    groupRenamed = Signal(str, str, str)                    # effect id, group id, the new name
    groupPortRequested = Signal(str, str, str, str, object, str, str, str)   # effect id, group, member, socket, member output (None: an input), socket name ("": new), old member, old socket
    groupUnplugRequested = Signal(str, str, str, str, object)  # effect id, group, member, socket, group output name (None: an input)
    viewerRequested = Signal(str, str, str)                 # effect id, node, output ("" node: the effect's output again)
    pasteRequested = Signal(str, dict, float, float)        # effect id, nodegraph.pack, x, y: nodes pasted
    widthEdited = Signal(str, str, float)                   # effect id, node id, its new width
    linesEdited = Signal(str, str, int)                     # effect id, node id, how many lines tall its words box is
    frameEdited = Signal(str, str, dict)                    # effect id, frame id, what changed (label / text / color / w / h)
    duplicateRequested = Signal(str, list)                  # effect id, node ids
    dissolveRequested = Signal(str, list)                   # effect id, node ids: delete but keep the picture going through
    addExposedRequested = Signal(str, str)                  # effect id, type: a parameter made by hand
    removeExposedRequested = Signal(str, str)               # effect id, parameter name
    exposedEdited = Signal(str, str, dict)                  # effect id, parameter name, what changed (label / type / lo / hi / default)
    exposedMoved = Signal(str, str, int)                    # effect id, parameter name, -1 up / 1 down
    disconnectRequested = Signal(str, str, str)             # effect id, to node, socket
    itemRequested = Signal(str, str, str, str, str, str, str)   # effect id, node, action (add / rename / remove / up / down), option socket, name, node to link into the new option, its output
    moveRequested = Signal(str, dict)                       # effect id, {node id: (x, y)}
    muteRequested = Signal(str, list, bool)                 # effect id, node ids, on
    nodeSelected = Signal(str, str)                         # effect id, the one node selected ("" none)
    effectChosen = Signal(str)                              # effect id: another node effect of the clip
    saveRequested = Signal(str)                             # effect id: keep it as a 效果預設 (a custom effect)
    tabRequested = Signal(str)                              # tab key: show that graph (the main window selects a clip that has it)
    tabAddRequested = Signal()                              # the + beside the tabs
    tabRenameRequested = Signal(str)                        # tab key of a VFX Node: rename it
    renameVfxRequested = Signal(str)                        # VFX Node id: rename the data-block a group node points at (for every user)
    singleUserRequested = Signal(str, str)                  # effect id, group node id: 設為獨立 - the group node gets a copy of its VFX Node
    unshareRequested = Signal(str)                          # effect id: this clip's use of a VFX Node becomes a copy of its own
    paramEdited = Signal(str, str, object)                  # effect id, "<node>.<parameter>", value
    paramLive = Signal(str, str, str, object)               # effect id, group ("fx:<id>" / "fxsrc:<id>:<node>"), key, value: still being changed
    liveCancelled = Signal()                                # a colour being picked was given up
    placeEdited = Signal(str, str, str, object)             # effect id, node id, where it sits (cx / cy / w / h / rotation), value
    soundChosen = Signal(str, str, str, str)                # effect id, 聲音來源 node, level (timeline / compound) id, channel id
    meterEdited = Signal(str, str, dict)                    # effect id, 電平 → 數值 node, {some of soundmeter.DEFAULTS' keys: value}
    mediaChosen = Signal(str, str, str)                     # effect id, picture / video / compound / track node, file or id ("": browse)
    liveToggled = Signal(str, str, bool)                    # effect id, compound node, 讀取時間 on or off
    shapeEdited = Signal(str, str, object, object)          # effect id, shape node, shape id or None, colour or None
    stringEdited = Signal(str, str, str)                    # effect id, string node, its new words
    fontEdited = Signal(str, str, str)                      # effect id, font node, its new font file
    textEdited = Signal(str, str, object, object)           # effect id, text node, its words or None, its font file or None

    def __init__(self, parent=None):
        super().__init__(parent)
        self.eid = None
        self.graph = {"nodes": {}, "links": []}
        self.effects = []                                   # [(effect id, name)]
        self.vfx_names = {}                                 # VFX Node id -> its name
        self.vfx_users = {}                                 # VFX Node id -> how many group nodes use it (vfxtree.users)
        self.vfx_trees = {}                                 # the project's VFX Nodes (what copying a group node takes along)
        self.user_filters = []
        self._sig = None
        self._showers_of, self._showers = None, []          # (the nodes with @show rows: shown_sig)
        self._selected = ""
        self.params, self.sources, self.t = {}, {}, 0         # what the fields show: the effect's, at clip time t
        self.heard_t = None                                  # while playing: the clip time whose sound is heard (hear_at)
        self._scrub = None                                   # the field being scrubbed: (node, row, cell, value)
        self.synced = False                                  # the clips shown carry the values being changed (the main window's: livesync.py)
        self.edit_finish = None                              # ends the number box being typed in: finish(keep)
        self.edit_proxy = None                                # the text box of a number being typed
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        bar = QHBoxLayout()
        self.combo = QComboBox()
        self.combo.activated.connect(lambda i: self.effectChosen.emit(self.combo.itemData(i)))
        bar.addWidget(self.combo)
        side = QPushButton(tr("參數面板 (N)"))
        side.setCheckable(True)
        side.setToolTip(tr("右邊的參數面板：這個效果的參數（名字、種類、最小、最大、預設）可以改、排序、刪除；滑鼠在節點編輯器上按 N 也行"))
        side.toggled.connect(self.set_panel)
        self.panel_btn = side
        bar.addWidget(side)
        add = QPushButton(tr("新增節點 (Shift+A)"))
        add.clicked.connect(lambda: self.add_menu(self.view.mapToScene(self.view.viewport().rect().center()),
                                                  add.mapToGlobal(add.rect().bottomLeft())))
        bar.addWidget(add)
        fit = QPushButton(tr("全部顯示 (Home)"))
        fit.clicked.connect(lambda: self.view.fit())
        bar.addWidget(fit)
        self.fullscreen_btn = QPushButton(tr("全螢幕 (Ctrl+Space)"))
        self.fullscreen_btn.setToolTip(tr("全螢幕顯示節點編輯器；再按一次或按 Ctrl+Space 返回原本版面"))
        self.fullscreen_btn.clicked.connect(self.fullscreenRequested.emit)
        bar.addWidget(self.fullscreen_btn)
        backdrop = QPushButton(tr("背景預覽"))
        backdrop.setCheckable(True)
        backdrop.setChecked(False)
        backdrop.setToolTip(tr("顯示或隱藏節點編輯器背景中的預覽影像"))
        backdrop.toggled.connect(lambda on: self.view.set_backdrop_visible(on))
        self.backdrop_btn = backdrop
        bar.addWidget(backdrop)
        pan = DragButton(tr("位移預覽"), lambda dx, dy: self.view.pan_backdrop(dx, dy),
                         tr("按住這個按鈕再拖曳：移動背景預覽（等於 Alt + 中鍵拖曳）"))
        zoom = DragButton(tr("縮放預覽"), lambda dx, dy: self.view.zoom_backdrop(1.01 ** (-dy)),
                          tr("按住這個按鈕再上下拖曳：往上放大、往下縮小背景預覽（縮小 V、放大 Alt + V）"))
        self.backdrop_pan_btn, self.backdrop_zoom_btn = pan, zoom
        for b in (pan, zoom):
            b.setEnabled(False)
            bar.addWidget(b)
        backdrop.toggled.connect(pan.setEnabled)
        backdrop.toggled.connect(zoom.setEnabled)
        delete = QPushButton(tr("刪除節點 (X)"))
        delete.setToolTip(tr("刪除選取的節點（Ctrl + X：刪除但保留連線）"))
        delete.clicked.connect(self.remove_selected)
        self.delete_btn = delete
        bar.addWidget(delete)
        fullscreen = QAction(self)
        fullscreen.setShortcut(QKeySequence("Ctrl+Space"))
        fullscreen.setShortcutContext(Qt.WidgetWithChildrenShortcut)
        fullscreen.triggered.connect(self.fullscreenRequested.emit)
        self.addAction(fullscreen)
        own = QPushButton(tr("取消共用"))
        own.setToolTip(tr("這個效果現在是共用的 VFX Node（改它會改到所有用它的片段）；按這裡讓這個片段改用自己的一份副本"))
        own.clicked.connect(lambda: self.eid and self.unshareRequested.emit(self.eid))
        own.hide()
        self.unshare_btn = own
        bar.addWidget(own)
        save = QPushButton(tr("存成自定效果"))
        save.setToolTip(tr("把這個節點效果（節點、設定、圖片）存進 Library 的「效果預設」，之後可以套用到別的片段"))
        save.clicked.connect(lambda: self.eid and self.saveRequested.emit(self.eid))
        bar.addWidget(save)
        self.clip = None
        self.media = {"image": [], "video": [], "compound": [], "track": []}     # [(path / id, name)] a source node can show
        self.level = ""                                     # the group being looked into ("": the effect's own level)
        self.sounds = []                                    # [(level id, name, [(channel id, label)])] a 聲音來源 node can hear
        self.sound_problems = {}                            # soundmeter.node_key -> why it cannot be measured
        self.sound_start = 0                                # where the clip begins on its own level's timeline
        self._meter_draft = {}                              # node id -> a box or a time being dragged
        self.pseudo = {}                                    # the 群組輸入 / 群組輸出 boxes shown inside a group
        self.here = QLabel("")
        bar.addWidget(self.here)
        leave = QPushButton(tr("離開群組 (Tab)"))
        leave.clicked.connect(lambda: self.leave())
        leave.hide()
        self.leave_btn = leave
        bar.addWidget(leave)
        group = QPushButton(tr("群組 (Ctrl+G)"))
        group.setToolTip(tr("把選取的節點包成一個群組節點；雙擊群組（或選取後按 Tab）進去看，Ctrl+Alt+G 拆開"))
        group.clicked.connect(self.group_selected)
        bar.addWidget(group)
        self.show_thumbs = False
        self.thumbs = {}                                    # {node id: {output: QImage}} of the last frame drawn
        thumb = QPushButton(tr("縮圖"))
        thumb.setCheckable(True)
        thumb.setToolTip(tr("每個節點下面顯示它輸出的圖（預覽目前這一格的結果）"))
        thumb.toggled.connect(self.set_show_thumbs)
        bar.addWidget(thumb)
        snap = QPushButton(tr("吸附"))
        snap.setCheckable(True)
        snap.setChecked(True)
        snap.setToolTip(tr("拖動節點時對齊網格（按住 Ctrl 暫時反過來）"))
        snap.toggled.connect(lambda on: setattr(self.view, "snap", on))
        bar.addWidget(snap)
        tidy = QPushButton(tr("整理 ▾"))
        tidy.setToolTip(tr("對齊、均分、自動排列選取的節點"))
        tidy.clicked.connect(lambda: self.tidy_menu(tidy.mapToGlobal(tidy.rect().bottomLeft())))
        bar.addWidget(tidy)
        bar.addStretch()
        self.tabs = []                                      # the graphs with a tab (keys, see tab_key), in order
        self.tab_key = None                                 # the key of the graph shown
        self.tab_names = {}                                 # key -> its label, of every graph that exists (set_tab_names)
        self.tab_views = {}                                 # key -> how it was looked at when another tab took over (_tab_view)
        self._tabs_sig = None
        self._tabs_updating = False
        self.tab_bar = QTabBar()
        self.tab_bar.setObjectName("timelines")             # (looks as the timeline's)
        self.tab_bar.setExpanding(False)
        self.tab_bar.setDrawBase(False)
        self.tab_bar.setTabsClosable(False)                 # our own X buttons (refresh_tabs)
        self.tab_bar.currentChanged.connect(self._tab_clicked)
        self.tab_bar.tabBarDoubleClicked.connect(lambda i: self._tab_rename(i))
        self.tab_bar.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tab_bar.customContextMenuRequested.connect(self._tab_menu)
        self.tab_add = QPushButton()
        self.tab_add.setObjectName("tool")
        self.tab_add.setIcon(icons.icon("plus"))
        self.tab_add.setToolTip(tr("新增分頁"))
        self.tab_add.clicked.connect(self.tabAddRequested)
        tabs_row = QHBoxLayout()
        tabs_row.setContentsMargins(0, 0, 0, 0)
        tabs_row.addWidget(self.tab_bar)
        tabs_row.addWidget(self.tab_add)
        tabs_row.addStretch(1)
        lay.addLayout(tabs_row)
        lay.addWidget(ToolbarScroll(bar))                  # (narrower than its buttons: scrolled sideways, not a wider window)
        self.note = QLabel(tr("選取有節點效果的片段（效果面板 → 新增效果 → 節點效果）"))
        self.note.setAlignment(Qt.AlignCenter)
        self.view = GraphView(self)
        lay.addWidget(self.note)
        self.split = QSplitter(Qt.Horizontal)                # (the line between the graph and the 參數 panel is dragged to size it)
        self.split.setChildrenCollapsible(False)
        self.split.addWidget(self.view)
        self.panel = ParamPanel()
        self.panel.edited.connect(lambda name, f: self.eid and self.exposedEdited.emit(self.eid, name, f))
        self.panel.moved.connect(lambda name, d: self.eid and self.exposedMoved.emit(self.eid, name, d))
        self.panel.removed.connect(lambda name: self.eid and self.removeExposedRequested.emit(self.eid, name))
        self.panel.added.connect(lambda kind: self.eid and self.addExposedRequested.emit(self.eid, kind))
        self.panel.hide()
        self.split.addWidget(self.panel)
        self.split.setStretchFactor(0, 1)
        self.split.setStretchFactor(1, 0)
        self.split.setSizes([900, 300])
        lay.addWidget(self.split, 1)
        self.panel_btn.setChecked(self._side_open())         # (as it was left)
        self.view.hide()
        self.setFocusProxy(self.view)
        appevents.watch(self, (QEvent.ShortcutOverride, QEvent.KeyPress), self._panel_key)

    def _panel_key(self, obj, e):
        """N toggles the 參數 panel while the mouse is over the node editor (whatever has the focus, unless a field is being typed in)."""
        if (e.key() != Qt.Key_N or e.modifiers() & ~Qt.KeypadModifier or self.eid is None or not self.isVisible()
                or not self.underMouse() or not isinstance(obj, QWidget) or obj.window() is not self.window()):
            return False
        w = QApplication.focusWidget()
        if isinstance(w, (QLineEdit, QPlainTextEdit, QDoubleSpinBox)) or (isinstance(w, QComboBox) and w.isEditable()):
            return False
        if e.type() == QEvent.KeyPress:
            self.set_panel(not self.panel_btn.isChecked())
        e.accept()
        return True

    @staticmethod
    def _side_open():
        try:
            return str(QSettings("KiaseCut", "KiaseCut").value("node_param_panel", True)).lower() not in ("false", "0")
        except Exception:
            return True

    def panel_opened(self, nid, name, default):
        """Whether the panel `name` of node nid is open: as the user left it (kept in the node, so it is saved with the project)."""
        return bool(((self.graph["nodes"].get(nid) or {}).get("open") or {}).get(name, default))

    def set_panel_opened(self, nid, name, on):
        node = self.graph["nodes"].get(nid)            # (written into the project's node itself: saved with it, not an undo step)
        if node is not None:
            node.setdefault("open", {})[name] = bool(on)

    def set_panel(self, on):
        """Show or hide the 參數 panel (N)."""
        self.panel_btn.blockSignals(True)
        self.panel_btn.setChecked(on)
        self.panel_btn.blockSignals(False)
        self.panel.setVisible(bool(on) and self.eid is not None)
        try:
            QSettings("KiaseCut", "KiaseCut").setValue("node_param_panel", "true" if on else "false")
        except Exception:
            pass
        if on:
            self.fill_panel()

    def fill_panel(self):
        self.panel.fonts, self.panel.sounds = self.fonts, self.sounds
        self.panel.fill(ng.exposed(self.graph) if self.eid else [])

    def set_fullscreen_mode(self, on):
        """Update the full-screen toggle to show the action it will take."""
        self.fullscreen_btn.setText(tr("返回原本版面 (Ctrl+Space)") if on else tr("全螢幕 (Ctrl+Space)"))

    # -- what it shows ---------------------------------------------------------------------------------
    def set_user_filters(self, filters):
        self.user_filters = list(filters)

    def set_media(self, images, videos, compounds, tracks=()):
        """What the picture / video / compound / track nodes can show (as the effects panel's source menus have)."""
        media = {"image": list(images), "video": list(videos), "compound": list(compounds), "track": list(tracks)}
        if media != self.media:
            self.media = media
            self.view.viewport().update()

    def media_name(self, kind, src):
        """The name of what source src (a node's) shows, "" when nothing is chosen."""
        key = {"image": "image", "video": "video", "compound": "compound_id", "track": "track_id"}[kind]
        value = src.get(key)
        if not value:
            return ""
        return next((label for v, label in self.media.get(kind, []) if v == value), os.path.basename(str(value)) if kind in ("image", "video") else str(value))

    # -- the sound nodes ---------------------------------------------------------------------------------
    def set_sounds(self, sounds):
        sounds = [(k, n, list(ch)) for k, n, ch in sounds]
        if sounds != self.sounds:
            self.sounds = sounds
            if self.eid and self.panel.isVisible():
                self.fill_panel()
            self.view.viewport().update()

    def sound_name(self, nid, field):
        """What a 聲音來源 node shows in its 時間線 / 來源 row, "" when nothing is chosen."""
        src = self.sources.get(nid) or {}
        if not src.get(field):
            return ""
        level = next((x for x in self.sounds if x[0] == src.get("level")), None)
        if level is None:
            return tr("（已經不在）")
        if field == "level":
            return level[1]
        return next((label for k, label in level[2] if k == src.get("channel")), tr("（已經不在）"))

    def sound_menu(self, nid, field, global_pos):
        src = self.sources.get(nid) or {}
        menu = QMenu(self)
        choose = lambda level, channel: self.soundChosen.emit(self.eid, nid, level, channel)

        def channels(target, kid, items):
            for cid, label in items:
                target.addAction(label, lambda _=False, kid=kid, cid=cid: choose(kid, cid))
        mine = next((x for x in self.sounds if x[0] == src.get("level")), None)
        if field == "level":
            for kid, name, items in self.sounds:                   # (the channel stays when the new one has it)
                kept = src.get("channel") if any(c == src.get("channel") for c, _ in items) else "master"
                menu.addAction(name, lambda _=False, kid=kid, kept=kept: choose(kid, kept))
        elif mine is not None:
            channels(menu, mine[0], mine[2])
        else:
            for kid, name, items in self.sounds:
                channels(menu.addMenu(name), kid, items)
        if menu.isEmpty():
            menu.addAction(tr("（沒有可選的）")).setEnabled(False)
        self.popup(menu, global_pos)

    def meter_values(self, nid):
        node = self.graph["nodes"].get(nid) or {}
        return {**soundmeter.DEFAULTS, **(node.get("meter") or {}), **self._meter_draft.get(nid, {})}

    def meter_live(self, nid, values):
        """A box or a time of a 電平 → 數值 node is being dragged: the node shows it (the number follows once it is let go)."""
        self._meter_draft.setdefault(nid, {}).update(values)
        self.view.viewport().update()

    def meter_done(self, nid, values):
        """A box or a time is let go: the edit is asked for once the mouse event is over. It lays the nodes out again,
        which deletes the spectrum (and the node) the event is still being handled by - a crash."""
        self._meter_draft.setdefault(nid, {}).update(values)       # (shown until then)
        eid = self.eid

        def ask(values=dict(values)):
            self._meter_draft.pop(nid, None)
            node = (self.graph["nodes"].get(nid) if self.eid == eid else None) or {}
            have = {**soundmeter.DEFAULTS, **(node.get("meter") or {})}
            if eid and node and any(abs(have[k] - v) > 1e-9 for k, v in values.items()):
                self.meterEdited.emit(eid, nid, values)
            item = self.view.items_by_id.get(nid)
            if item is not None:
                item.refresh_spectrum()
        QTimer.singleShot(0, self, ask)

    def _meter_spec(self, nid):
        return soundmeter.node_spec(self.graph, self.sources, nid, self.params)

    def sound_time(self):
        """The time, on the clip's level, the 電平 → 數值 nodes show: the playhead's, and while playing the heard one's,
        which moves between two pictures too."""
        return self.sound_start + (self.t if self.heard_t is None else self.heard_t)

    def listening(self):
        """Whether a node shows a sound (a 電平 → 數值 node is in the graph looked at)."""
        return any(getattr(it, "spectrum", None) is not None for it in self.view.items_by_id.values())

    def hear_at(self, t):
        """While playing: the 電平 → 數值 nodes show the sound at clip time t; None: at the fields' time again."""
        if t is None and self.heard_t is None:
            return
        self.heard_t = t
        for item in self.view.items_by_id.values():
            if getattr(item, "spectrum", None) is None:
                continue
            item.refresh_spectrum()
            said = f"{self.meter_number(item.nid):.2f}"           # (the number by its output: painted with the node)
            if said != getattr(item, "said_number", None):
                item.said_number = said
                item.update()

    def meter_number(self, nid):
        return soundmeter.heard((self.eid, nid), self._meter_spec(nid), self.sound_time())

    def fill_spectrum(self, nid, widget):
        widget.set_values(self.meter_values(nid))
        spec = self._meter_spec(nid)
        sound = None if spec is None else soundmeter.node_sound(spec)
        if sound is not None:
            at = int(self.sound_time() * soundmeter.RATE / ng.US) - soundmeter.N // 2
            piece = np.zeros(soundmeter.N, np.float32)
            lo, hi = max(at, 0), min(at + soundmeter.N, len(sound))
            if hi > lo:
                piece[lo - at:hi - at] = sound[lo:hi]
            widget.say("" if len(sound) else tr("這裡沒有聲音"))
            widget.feed(piece)
            return
        if spec is None:
            src = ng.sound_source(ng.flatten(self.graph), nid)
            why = tr("接一個「聲音來源」") if src is None else \
                "" if ng.sound_choice(self.graph, self.sources, self.params, src)[1] else \
                tr("在「效果」面板選聲音來源") if (src, ng.SOUND_PICK) in ng.binds(self.graph) else tr("在「聲音來源」節點選來源")
        else:
            why = self.sound_problems.get(soundmeter.node_key(spec)) or tr("分析聲音中…")
        widget.say(why)
        widget.clear_sound()

    def view_state(self):
        """How the editor is looked at, to save with the project: the effect, the group looked into, the zoom and
        the centre of the graph, and the 參數 panel."""
        out = {"panel": self.panel_btn.isChecked()}
        if self.panel.isVisible():
            out["panel_w"] = self.panel.width()
        if self.eid is not None:
            v = self.view
            c = v.mapToScene(v.viewport().rect().center())
            out.update(effect=self.eid, level=self.level, zoom=round(v.transform().m11(), 4),
                       cx=round(c.x(), 1), cy=round(c.y(), 1))
        if len(self.tabs) > 1 or self.tab_views:
            views = dict(self.tab_views)
            if self.tab_key is not None and self.eid is not None:
                views[self.tab_key] = self._tab_view()
            out.update(tabs=list(self.tabs), tab_views={k: d for k, d in views.items() if k in self.tabs})
        return out

    def set_view_state(self, d):
        """Put the editor back as view_state() left it (what is gone is left out)."""
        if not isinstance(d, dict):
            return
        self.set_panel(bool(d.get("panel", True)))
        w = d.get("panel_w")
        if isinstance(w, (int, float)) and self.panel.isVisible():
            total = max(self.split.width(), 1000)
            self.split.setSizes([max(100, total - int(w)), int(w)])
        tabs = d.get("tabs")
        if isinstance(tabs, list):
            self.tabs = [k for k in tabs if isinstance(k, str) and k in self.tab_names]
            self.tab_views = {k: v for k, v in (d.get("tab_views") or {}).items() if k in self.tabs and isinstance(v, dict)} \
                if isinstance(d.get("tab_views"), dict) else {}
            self._tabs_sig = None
            self.refresh_tabs()
        if self.eid is None or d.get("effect") not in {eid for eid, _ in self.effects}:
            return
        if d["effect"] != self.eid:
            self.show_clip(self.clip, d["effect"], self.t)
        level = d.get("level") or ""
        if level != self.level and (self.graph["nodes"].get(level) or {}).get("type") == ng.GROUP:
            self.level = level
            self.rebuild(False)
        try:
            zoom, cx, cy = float(d["zoom"]), float(d["cx"]), float(d["cy"])
        except (KeyError, TypeError, ValueError):
            return
        v = self.view
        v.resetTransform()
        v.scale(min(8.0, max(ZOOM_MIN, zoom)), min(8.0, max(ZOOM_MIN, zoom)))
        v.centerOn(cx, cy)

    def show_clip(self, clip, want=None, t=0):
        """Show a node effect of clip (None: nothing): want, else the one shown before, else the first; its
        fields at clip time t."""
        was = (self.clip or {}).get("id"), self.eid
        self.clip = clip
        es = [e for e in (clip or {}).get("effects") or [] if e.get("filter") == fx.GRAPH]
        names = [(e["id"], tr("VFX：{name}").format(name=self.vfx_names.get(e["vfx"], "")) if e.get("vfx") else tr("節點效果 {n}").format(n=i + 1))
                 for i, e in enumerate(es)]
        if names != self.effects:
            self.effects = names
            self.combo.blockSignals(True)
            self.combo.clear()
            for eid, name in names:
                self.combo.addItem(name, eid)
            self.combo.blockSignals(False)
        e = next((x for x in es if x["id"] == (want or self.eid)), es[0] if es else None)
        if e is None:
            self.eid, self._sig = None, None
            self.note.show()
            self.unshare_btn.hide()
            self.panel.hide()
            self.view.hide()
            self.view.scene().clear()
            self.view.items_by_id, self.view.link_items, self.view.links_of = {}, [], {}
            return
        self.combo.blockSignals(True)
        self.combo.setCurrentIndex(max(0, self.combo.findData(e["id"])))
        self.combo.blockSignals(False)
        self.unshare_btn.setVisible(bool(e.get("vfx")))
        self.note.hide()
        self.view.show()
        self.panel.setVisible(self.panel_btn.isChecked())
        key = tab_key(clip, e)
        arriving = key != self.tab_key                      # (another tab's graph: its own view and selection come back)
        if arriving:
            self._leave_tab()
            self.tab_key = key
            self.view.scene().clearSelection()
        self.tab_names[key] = tab_label(clip, e, self.vfx_names)
        if key not in self.tabs:
            self.tabs.append(key)
        self.refresh_tabs()
        first = self.eid != e["id"]
        if first:
            self.level = ""
        self.eid = e["id"]
        self.t = t
        # The editor's own copies: a field dragged or typed in is written here so it shows at once, and reaches the project
        # through the signals - written into the project's own, the undo history's "before" would already hold the new value.
        # (While a field is held, the same effect shown again keeps what the drag has put there.)
        if self._scrub is None or self.synced or was != (clip.get("id"), e["id"]):
            self.params = dict(e["params"])
            self.sources = {k: dict(v) for k, v in (e.get("sources") or {}).items()}
        gsig = json.dumps(e["graph"])
        sig = gsig + self.shown_sig(e, gsig)
        if sig != self._sig:
            self._sig = sig
            self.graph = e["graph"]
            self.rebuild(first)
            if self.panel.isVisible():
                self.fill_panel()
        else:
            for it in self.view.items_by_id.values():
                if getattr(it, "inline", None) or getattr(it, "spectrum", None) is not None:
                    it.refresh_inline()
            self.view.viewport().update()                   # (the values only)
        if arriving and key in self.tab_views:
            self._put_view(self.tab_views[key])

    # -- the tabs: one per graph opened for editing (a VFX Node, or a clip's own node effect), as the timeline's -----
    def _tab_view(self):
        """How the graph shown is looked at: the group looked into, zoom, centre and the selected nodes."""
        v = self.view
        c = v.mapToScene(v.viewport().rect().center())
        return {"level": self.level, "zoom": round(v.transform().m11(), 4), "cx": round(c.x(), 1), "cy": round(c.y(), 1),
                "sel": sorted(self.selected())}

    def _leave_tab(self):
        if self.tab_key is not None and self.eid is not None:
            self.tab_views[self.tab_key] = self._tab_view()

    def _put_view(self, d):
        """Look at the graph as _tab_view() left it (what is gone is left out)."""
        level = d.get("level") or ""
        if level != self.level and (self.graph["nodes"].get(level) or {}).get("type") == ng.GROUP or (level == "" and self.level):
            self.level = level
            self.rebuild(False)
        try:
            zoom, cx, cy = float(d["zoom"]), float(d["cx"]), float(d["cy"])
        except (KeyError, TypeError, ValueError):
            return
        v = self.view
        v.resetTransform()
        v.scale(min(8.0, max(ZOOM_MIN, zoom)), min(8.0, max(ZOOM_MIN, zoom)))
        v.centerOn(cx, cy)
        sel = set(d.get("sel") or ())
        for i, it in v.items_by_id.items():
            it.setSelected(i in sel)
        self.selection_changed()

    def set_tab_names(self, names):
        """The graphs that exist, {tab key: label} (the main window knows the project): a tab of one that is gone is dropped."""
        self.tab_names = dict(names)
        self.restore_tab()

    def reset_tabs(self):
        """Another project: no tabs."""
        self.tabs, self.tab_key, self.tab_names, self.tab_views = [], None, {}, {}
        self.refresh_tabs()

    def refresh_tabs(self):
        """One tab per graph opened - each with an X (closing hides the tab, the graph stays); the graph shown always has one."""
        self.tabs = [k for k in self.tabs if k in self.tab_names]
        sig = (tuple((k, self.tab_names[k]) for k in self.tabs), self.tab_key)
        if sig == self._tabs_sig:
            return
        self._tabs_sig = sig
        self._tabs_updating = True
        while self.tab_bar.count():
            self.tab_bar.removeTab(0)
        many = len(self.tabs) > 1
        for k in self.tabs:
            i = self.tab_bar.addTab(self.tab_names[k])
            self.tab_bar.setTabData(i, k)
            close = QPushButton()
            close.setObjectName("tool")
            close.setIcon(icons.icon("close"))
            close.setIconSize(QSize(12, 12))
            close.setFixedSize(18, 18)
            close.setToolTip(tr("關閉這個分頁（節點圖保留）"))
            close.clicked.connect(lambda _=False, k=k: self.close_tab(k))
            self.tab_bar.setTabButton(i, QTabBar.RightSide, close)
            close.setVisible(many)                          # (setTabButton shows it)
            if k == self.tab_key:
                self.tab_bar.setCurrentIndex(i)
        self._tabs_updating = False

    def restore_tab(self):
        """The graph shown has a tab (a tab was closed, but no other graph could be shown instead)."""
        if self.tab_key in self.tab_names and self.tab_key not in self.tabs:
            self.tabs.append(self.tab_key)
        self.refresh_tabs()

    def close_tab(self, key):
        """Hide a tab; when it was the one shown, the one after it (else before) takes over."""
        if len(self.tabs) < 2 or key not in self.tabs:
            return
        i = self.tabs.index(key)
        self.tabs.remove(key)
        self.tab_views.pop(key, None)
        after = self.tabs[min(i, len(self.tabs) - 1)]
        self._tabs_sig = None
        self.refresh_tabs()
        if key == self.tab_key:
            self.tabRequested.emit(after)

    def _tab_clicked(self, i):
        if not self._tabs_updating and i >= 0 and self.tab_bar.tabData(i) != self.tab_key:
            self.tabRequested.emit(self.tab_bar.tabData(i))

    def _tab_rename(self, i):
        key = self.tab_bar.tabData(i) if i >= 0 else None
        if key and key.startswith("vfx:"):
            self.tabRenameRequested.emit(key)

    def tab_anchor(self, key):
        """(widget, rect) of a tab, where its rename box opens (inplace.ask_name)."""
        i = next((k for k in range(self.tab_bar.count()) if self.tab_bar.tabData(k) == key), -1)
        return (self.tab_bar, self.tab_bar.tabRect(i)) if i >= 0 else self.tab_bar

    def _tab_menu(self, pos):
        i = self.tab_bar.tabAt(pos)
        if i < 0:
            return
        key = self.tab_bar.tabData(i)
        menu = QMenu(self)
        if key.startswith("vfx:"):
            menu.addAction(tr("重新命名…"), lambda: self.tabRenameRequested.emit(key))
        menu.addAction(tr("關閉分頁"), lambda: self.close_tab(key)).setEnabled(len(self.tabs) > 1)
        menu.exec(self.tab_bar.mapToGlobal(pos))

    def curve_live(self, nid, q, keys):
        """A key of a curve in a node is being dragged: the node's picture and the preview follow at once."""
        key = ng.param_key(nid, q.name)
        if not curves.is_animated(self.params.get(key)):
            self.params[key] = keys
        self.view.viewport().update()
        self.paramLive.emit(self.eid, "fx:" + self.eid, key, keys)

    def curve_done(self, nid, q, keys):
        self.paramEdited.emit(self.eid, ng.param_key(nid, q.name), keys)

    def shown_sig(self, e, gsig):
        """Which rows of the nodes (@show) the settings hide: when it changes, the boxes are laid out again. Only the
        nodes whose filter has an @show are looked at (found once per graph: gsig is the graph as text), not every node on
        every tick of the playhead."""
        if self._showers_of != (e["id"], gsig):
            self._showers_of = (e["id"], gsig)
            self._showers = []
            for nid, node in e["graph"]["nodes"].items():
                if node.get("type") == ng.FILTER or ng.is_soundpic(node):
                    d = ng.node_def(node)
                    if d.input_show or any(p.show for p in d.params):
                        self._showers.append((nid, d))
        out = []
        for nid, d in self._showers:
            named = fx.named(d, {p.name: curves.value(e["params"].get(ng.param_key(nid, p.name), p.default), self.t) for p in d.params})
            out.append((nid, [n for n in [x for x, _ in d.inputs] + [o for o, _ in d.outputs] + ["src"] + [p.name for p in d.params] if not fx.shown(d, n, named)]))
        return json.dumps(out)

    def rebuild(self, fit=False):
        self.finish_rename(False)
        v = self.view
        keep = {i for i, it in v.items_by_id.items() if it.isSelected()}
        sc = v.scene()
        sc.clear()
        self.edit_proxy = None
        v.items_by_id, v.link_items, v.links_of = {}, [], {}
        v.over = v.grabbed = None                          # (they pointed at items the clear just deleted)
        hold = v.carrying
        nodes = self.graph["nodes"]
        if self.level and (nodes.get(self.level) or {}).get("type") != ng.GROUP:
            self.level = ""
        here = {nid: node for nid, node in nodes.items() if (node.get("group") or "") == self.level}
        links = [(l["from"], l["to"], l["socket"], l.get("out") or "") for l in self.graph["links"]
                 if l["from"] in here and l["to"] in here]
        self.pseudo = {}
        if self.level:                                      # inside a group: its own sockets at the sides
            g = nodes[self.level]
            xs = [n.get("x", 0.0) for n in here.values()] or [0.0]
            ys = [n.get("y", 0.0) for n in here.values()] or [0.0]
            self.pseudo = {PORT_IN: {"type": "groupin", "x": min(xs) - 300, "y": min(ys),
                                     "items": [{"name": i["name"], "label": i["label"]} for i in g.get("inputs") or []]},
                           PORT_OUT: {"type": "groupout", "x": max(xs) + 340, "y": min(ys),
                                      "items": [{"name": o["name"], "label": o["label"]} for o in g.get("outputs") or []]}}
            links += [(PORT_IN, m, sk, i["name"]) for i in g.get("inputs") or [] for m, sk in i.get("to") or [] if m in here]
            links += [(o["from"], PORT_OUT, o["name"], o.get("out") or "") for o in g.get("outputs") or [] if o["from"] in here]
        v.pseudo_links = [l for l in links if PORT_IN in l[:1] or PORT_OUT in l[1:2]]
        for nid, node in list(here.items()) + list(self.pseudo.items()):
            it = {ng.REROUTE: RerouteItem, ng.FRAME: FrameItem}.get(node["type"], NodeItem)(nid, node, self)
            sc.addItem(it)
            v.items_by_id[nid] = it
            it.setSelected(nid in keep)
        for a_id, b_id, socket, out in links:
            a, b = v.items_by_id.get(a_id), v.items_by_id.get(b_id)
            if a is None or b is None or b.row_of(socket) is None or out not in [o for o, _ in a.outputs()]:
                continue
            ln = Link()
            ln.route(a.output_pos(out), b.input_pos(socket))
            sc.addItem(ln)
            v.link_items.append((ln, a_id, b_id, socket, out))
        v.index_links()
        v.colour_links()
        self.here.setText((tr("位置：根 › ") + (nodes[self.level].get("label") or tr("群組"))) if self.level else "")
        self.leave_btn.setVisible(bool(self.level))
        r = sc.itemsBoundingRect()
        sc.setSceneRect(SCENE_EXTENT.united(r.adjusted(-1500, -1500, 1500, 1500)))      # (a huge fixed canvas, so the view can be dragged far out as in Blender)
        if fit:
            v.fit()
        if hold:                                            # (nodes held by the pointer stay held)
            v.carry([i for i in hold["ids"]], hold["remove"], hold.get("grab", False))
            if v.carrying:
                v.carrying["start"] = {i: p for i, p in hold["start"].items() if i in v.items_by_id}
                if hold.get("grab"):                        # (a grab goes on from where the pointer is, wraps included)
                    v.carrying["off"], v.carrying["pos"] = hold["off"], hold.get("pos")

    # -- the fields of the nodes -------------------------------------------------------------------------
    class Values:
        """What a node's fields show now."""

        def __init__(self, vals, d, shape, color):
            self.vals, self.d, self.shape, self.color = vals, d, shape, color
            self.named = fx.named(d, vals) if d is not None else {}

        def get(self, name):
            return self.vals.get(name)

        def enabled(self, p):
            return fx.enabled(p, self.named)

    def node_values(self, nid):
        node = self.graph["nodes"].get(nid) or {}
        src = self.sources.get(nid) or {}
        if node.get("type") == ng.SOUND_LEVEL:
            return self.Values(self.meter_values(nid), None, "", [1.0, 1.0, 1.0, 1.0])
        if node.get("type") != ng.FILTER and not ng.is_drawn(node):
            return self.Values({}, None, src.get("shape", "rectangle"), src.get("color") or [1.0, 1.0, 1.0, 1.0])
        d = ng.node_def(node)
        vals = {p.name: curves.value(self.params.get(ng.param_key(nid, p.name), p.default), self.t) for p in d.params}
        if not ng.is_vecop(node) and ng.is_drawn(node):         # (where it sits: the source's own fields)
            vals.update({p.name: curves.value(src.get(p.name, p.default), self.t) for p in ng.node_place_params(node)})
        return self.Values(vals, d, "", [1.0, 1.0, 1.0, 1.0])

    def field_number(self, nid, row, cell):
        """The number a field holds (None: it holds none)."""
        if row["kind"] != "param":
            return None
        q, v = row["p"], self.node_values(nid).get(row["p"].name)
        if q.type in ("float", "int"):
            return float(v)
        if q.type in ("vec2", "vec3"):
            return float((list(v) + [0.0] * 3)[cell])
        return None

    def limits(self, nid, q, soft):
        """(lo, hi) a number may take (None: no limit): dragging keeps to the soft range of the field, typing reaches
        the hard one (as the number boxes of the panels: Blender's soft and hard limits)."""
        if soft:
            return q.lo, q.hi
        if getattr(q, "place", False):
            return {"w": (0.01, None), "h": (0.01, None), "fit": (0.0, None)}.get(q.name, (None, None))
        if ng.is_asset(self.graph["nodes"].get(nid) or {}) and q.name in assets.FIELD_INFO:
            return assets.hard_range(q.name)
        return None, None

    def set_number(self, nid, row, cell, value, final=True):
        """A number field scrubbed or typed: clamped, asked for, and shown at once. final False: while it is still being
        scrubbed - only the preview follows (paramLive); the edit (an undo step) comes with the last value (commit_scrub)."""
        q = row["p"]
        lo, hi = self.limits(nid, q, soft=not final)
        value = min(max(value, lo if lo is not None else -UNBOUNDED), hi if hi is not None else UNBOUNDED)
        key = ng.param_key(nid, q.name)
        if (self.graph["nodes"].get(nid) or {}).get("type") == ng.SOUND_LEVEL:     # (kept in the node, not the effect's params)
            lo, hi = soundmeter.RANGES[q.name]
            value = round(min(max(value, lo), hi), 4)
            self.meter_live(nid, {q.name: value})
            item = self.view.items_by_id.get(nid)
            if item is not None:
                item.refresh_spectrum()
            if final:
                self._scrub = None
                self.meter_done(nid, {q.name: value})
            else:
                self._scrub = (nid, row, cell, value)
            return
        if q.type == "int":
            new = int(round(value))
        elif q.type == "float":
            new = round(value, 4)
        else:
            cur = list(self.node_values(nid).get(q.name))
            cur[cell] = round(value, 4)
            new = cur
        place = getattr(q, "place", False)
        if place:
            src = self.sources.get(nid)
            if src is not None:
                src[q.name] = liveedit.with_value(src.get(q.name), self.t, new)
        else:
            self.params[key] = liveedit.with_value(self.params.get(key), self.t, new)
        self.view.viewport().update()
        if not final:
            self._scrub = (nid, row, cell, new[cell] if isinstance(new, list) else new)   # (a vector's one cell, not the whole list)
            self.paramLive.emit(self.eid, f"fxsrc:{self.eid}:{nid}" if place else "fx:" + self.eid, q.name if place else key, new)
            return
        self._scrub = None
        if place:
            self.placeEdited.emit(self.eid, nid, q.name, new)
        else:
            self.paramEdited.emit(self.eid, key, new)

    def commit_scrub(self):
        """The mouse is let go after scrubbing a field: the value it ended on is the edit."""
        if self._scrub is not None:
            nid, row, cell, value = self._scrub
            self.set_number(nid, row, cell, value)

    def ctrl_wheel(self, view, e):
        """Ctrl + the wheel over a field of a node: a number goes up / down 0.01 a notch (a whole number one), a tick is set by up and
        cleared by down, a menu goes to the previous / next choice. True when the event was for a field."""
        from . import wheel
        item = view.itemAt(e.position().toPoint())
        while item is not None and not isinstance(item, NodeItem):
            item = item.parentItem()
        if item is None or not self.eid:
            return False
        hit = item.field_at(item.mapFromScene(view.mapToScene(e.position().toPoint())))
        if hit is None or hit[0]["kind"] != "param":
            return False
        row, cell = hit
        q, nid = row["p"], item.nid
        key = ng.param_key(nid, q.name)
        v = self.node_values(nid).get(q.name)
        steps = wheel.whole_notches(e, (nid, q.name, cell))
        if q.type not in ("bool", "menu", "float", "int", "vec2", "vec3"):
            return False
        if not steps:
            return True
        if q.type == "bool":
            if bool(v) != (steps > 0):
                self.paramEdited.emit(self.eid, key, steps > 0)
        elif q.type == "menu" and q.items:
            now = fx.menu_index(q, v)
            new = min(max(now - steps, 0), len(q.items) - 1)
            if new != now:
                self.paramEdited.emit(self.eid, key, q.items[new])
        elif q.type in ("float", "int", "vec2", "vec3"):
            cur = self.field_number(nid, row, cell)
            if cur is not None:
                self.set_number(nid, row, cell, cur + steps * (1 if q.type == "int" else 0.01))
        return True

    def field_clicked(self, item, row, cell, global_pos):
        """A field pressed and let go without dragging: a tick turns over, a menu / colour / text box opens."""
        nid, kind = item.nid, row["kind"]
        gp = global_pos.toPoint() if hasattr(global_pos, "toPoint") else global_pos
        if kind == "panel":
            self.set_panel_opened(nid, row["label"], not row["panel"])
            QTimer.singleShot(0, self.rebuild)
            return
        if kind == "shape":
            menu = QMenu(self)
            for sid, name in ng.SHAPES:
                menu.addAction(tr(name), lambda sid=sid: self.shapeEdited.emit(self.eid, nid, sid, None))
            self.popup(menu, gp)
            return
        if kind == "live":
            self.liveToggled.emit(self.eid, nid, not bool((self.sources.get(nid) or {}).get("static_live")))
            return
        if kind in SOUND_FIELDS:
            self.sound_menu(nid, SOUND_FIELDS[kind], gp)
            return
        if kind == "media":
            node_kind = self.graph["nodes"][nid]["kind"]
            menu = QMenu(self)
            svg = bool(self.graph["nodes"][nid].get("svg"))              # (an SVG picture: only SVG files are offered)
            for value, label in self.media.get(node_kind, []):
                if not svg or str(value).lower().endswith(".svg"):
                    menu.addAction(label, lambda value=value: self.mediaChosen.emit(self.eid, nid, value))
            if node_kind in ("image", "video"):
                menu.addSeparator()
                menu.addAction(tr("瀏覽 SVG 檔…") if svg else tr("瀏覽圖片檔…") if node_kind == "image" else tr("瀏覽影片檔…"), lambda: self.mediaChosen.emit(self.eid, nid, ""))
            if menu.isEmpty():
                menu.addAction(tr("（沒有可選的）")).setEnabled(False)
            self.popup(menu, gp)
            return
        if kind == "shapecolor":
            self._pick(nid, self.node_values(nid).color, lambda c: self.shapeEdited.emit(self.eid, nid, None, c), item, row)
            return
        if kind == "text":
            old = (self.sources.get(nid) or {}).get("content", ng.TEXT_CONTENT)
            self._type_words(item, row, old, lambda got: self.textEdited.emit(self.eid, nid, got, None))
            return
        if kind == "font":
            self._choose_font(item, row, (self.sources.get(nid) or {}).get("font_path"), lambda path: self.textEdited.emit(self.eid, nid, None, path))
            return
        if kind == "fontvalue":
            self._choose_font(item, row, self.graph["nodes"][nid].get("value"), lambda path: self.fontEdited.emit(self.eid, nid, path))
            return
        if kind == "string":
            old = str(self.graph["nodes"][nid].get("value", ""))
            self._type_words(item, row, old, lambda got: self.stringEdited.emit(self.eid, nid, got))
            return
        q = row["p"]
        key = ng.param_key(nid, q.name)
        v = self.node_values(nid).get(q.name)
        if q.type == "bool":
            self.paramEdited.emit(self.eid, key, not bool(v))
        elif q.type == "menu":
            groups = menugroups.of(q.items)
            if groups:                                          # (a Math node's 運算, a Mix node's 混合模式: groups side by side)
                said = {c: item.say_choice(q, c) for c in q.items}
                back = {shown: c for c, shown in said.items()}      # (the menu gives back what it showed)
                self.group_menu = GroupMenu(self, [(tr(title), [said[c] for c in group]) for title, group in groups],
                                            said[q.items[fx.menu_index(q, v)]] if q.items else None,
                                            lambda name: self.paramEdited.emit(self.eid, key, back[name]))
                self.group_menu.show_at(gp)
                return
            menu = QMenu(self)
            for name in q.items:
                menu.addAction(item.say_choice(q, name), lambda name=name: self.paramEdited.emit(self.eid, key, name))
            self.popup(menu, gp)
        elif q.type == "color":
            self._pick(nid, v, lambda c: self.paramEdited.emit(self.eid, key, c), item, row,
                       live=lambda c: self.paramLive.emit(self.eid, "fx:" + self.eid, key, c))
        elif q.type in ("float", "int", "vec2", "vec3"):
            self._type_number(item, row, cell)

    def _pick(self, nid, colour, done, item, row, live=None):
        from .colorpick import pick_color, qcolor, rgba
        c = list(colour) + [1.0] * 4
        start = qcolor("#%02x%02x%02x" % tuple(int(round(max(0, min(1, x)) * 255)) for x in c[:3]))
        start.setAlphaF(max(0.0, min(1.0, c[3])))
        col = pick_color(self, start, tr("顏色"), live=(lambda c: live(rgba(c))) if live else None,
                         cancel=self.liveCancelled.emit if live else None)
        if col is not None:
            done(rgba(col))

    def _type_number(self, item, row, cell):
        """A text box over the number's field: Enter keeps what was typed, Esc or leaving it does not."""
        q = row["p"]
        n = 3 if q.type == "vec3" else 2 if q.type == "vec2" else 1
        box = item.field_rect(row, cell, n)
        le = QLineEdit(number_text(q, self.field_number(item.nid, row, cell)))
        proxy = self.view.scene().addWidget(le)
        proxy.setZValue(10)
        proxy.setPos(item.mapToScene(box.topLeft()))
        proxy.resize(box.width(), box.height())
        le.selectAll()
        le.setFocus()
        self.edit_proxy = proxy

        def finish(keep):
            if self.edit_proxy is not proxy:
                return
            self.edit_proxy = None
            text = le.text()
            QTimer.singleShot(0, lambda: drop_proxy(proxy))
            if keep:
                try:
                    value = float(text)
                except ValueError:
                    return
                nid = item.nid
                QTimer.singleShot(0, lambda: self.set_number(nid, row, cell, value))      # (a turn later: the edit rebuilds the nodes, and this box with them, while its key is still being handled)
        le.returnPressed.connect(lambda: finish(True))
        le.editingFinished.connect(lambda: finish(False))
        self.edit_finish = finish

    # -- asking for edits ------------------------------------------------------------------------------
    def selected(self):
        return [i for i, it in self.view.items_by_id.items() if it.isSelected()]

    def selection_changed(self):
        sel = self.selected()
        one = sel[0] if len(sel) == 1 else ""
        if one != self._selected:
            self._selected = one
            self.nodeSelected.emit(self.eid or "", one)

    def carry(self, ids, remove=True):
        """Nodes made now (ids) are stuck to the pointer till a click."""
        self.view.carry(list(ids), remove)
        self.selection_changed()

    def grab_selected(self):
        """G: the selected nodes follow the pointer till a click or Enter (Esc puts them back)."""
        ids = [i for i in self.selected() if i not in (PORT_IN, PORT_OUT)]
        if ids and self.eid:
            self.view.carry(ids, False, True)

    def select(self, nid):
        for i, it in self.view.items_by_id.items():
            it.setSelected(i == nid)
        self.selection_changed()

    def remove_selected(self):
        ids = [i for i in self.selected() if self.graph["nodes"][i]["type"] != ng.OUTPUT]
        if ids and self.eid:
            self.removeRequested.emit(self.eid, ids)

    def mute_selected(self):
        ids = [i for i in self.selected() if self.graph["nodes"][i]["type"] == ng.FILTER]
        if ids and self.eid:
            self.muteRequested.emit(self.eid, ids, not all(self.graph["nodes"][i].get("mute") for i in ids))

    def option_menu(self, nid, sock, pos):
        """Right click on an option of a Menu Switch: rename, delete, move."""
        node = self.graph["nodes"][nid]
        items = ng.vecop_items(node) if ng.is_vecop(node) else [i for i in node.get("items") or []]
        at = next((k for k, i in enumerate(items) if i["sock"] == sock), None)
        if at is None or not self.eid:
            return
        menu = QMenu(self)
        if not ng.is_vecop(node) and dynamic.renamable(fx.get(node["ref"]).dynamic):
            menu.addAction(tr("重新命名選項…"), lambda: self._rename_option(nid, sock, items[at]["name"]))
        up = menu.addAction(tr("往上移"), lambda: self.itemRequested.emit(self.eid, nid, "up", sock, "", "", ""))
        up.setEnabled(at > 0)
        down = menu.addAction(tr("往下移"), lambda: self.itemRequested.emit(self.eid, nid, "down", sock, "", "", ""))
        down.setEnabled(at < len(items) - 1)
        menu.addSeparator()
        rm = menu.addAction(tr("刪除選項"), lambda: self.itemRequested.emit(self.eid, nid, "remove", sock, "", "", ""))
        rm.setEnabled(len(items) > 2)
        self.popup(menu, pos)

    def _rename_option(self, nid, sock, old):
        got = self.ask_text(tr("選項名稱"), old)
        if got is not None and got.strip() and got != old:
            self.itemRequested.emit(self.eid, nid, "rename", sock, got, "", "")

    def popup(self, menu, pos):
        menu.exec(pos)

    fonts = ()                                                # the installed fonts, [{"name", "path"}] (the main window's list)

    def font_name(self, path):
        """The name a font file goes by in the list (its file name when it is not in it)."""
        hit = next((f["name"] for f in self.fonts if f["path"] == path), None)
        return hit or (os.path.splitext(os.path.basename(path or ""))[0] or tr("（預設字體）"))

    def _inline(self, item, row, widget):
        """Put `widget` over the field of `row` of item, in the node editor itself: returns the proxy and a finish(keep) that
        takes it away again (a press anywhere else keeps what is typed, as for a number)."""
        box = item.field_rect(row)
        widget.setFixedSize(round(box.width()), round(box.height()))        # (as big as the field it covers)
        proxy = self.view.scene().addWidget(widget)
        proxy.setZValue(10)
        proxy.setPos(item.mapToScene(box.topLeft()))
        self.edit_proxy = proxy

        def finish(keep, then=None):
            if self.edit_proxy is not proxy:
                return
            self.edit_proxy = None
            QTimer.singleShot(0, lambda: drop_proxy(proxy))
            if keep and then is not None:
                then()
        self.edit_finish = finish
        return proxy, finish

    def _type_words(self, item, row, old, done):
        """The words of a string or a text typed in right in the node: Enter keeps them (Shift+Enter makes a new line), Esc
        or leaving does not, a press elsewhere in the editor does."""
        from PySide6.QtWidgets import QPlainTextEdit
        ed = WordsEdit()
        ed.setPlainText(old)
        proxy, finish = self._inline(item, row, ed)

        def keep(on):
            got = ed.toPlainText()
            finish(on, lambda: done(got) if got != old else None)
        ed.confirmed.connect(lambda: keep(True))
        ed.cancelled.connect(lambda: keep(False))
        ed.lost.connect(lambda: keep(False))
        self.edit_finish = keep
        ed.selectAll()
        ed.setFocus()

    def _choose_font(self, item, row, path, done):
        """A font, picked from a list opened under the node's field: a search box on top, the installed fonts below (as tall as the
        node editor leaves room for), and a font file to browse; done(path) hears the choice."""
        from PySide6.QtCore import QRect
        from PySide6.QtWidgets import QFileDialog
        from . import bigcombo
        browse = tr("瀏覽字型檔…")
        combo = QComboBox(self)                                 # (only holds the names for the list; it is never shown)
        combo.hide()
        combo.addItems([f["name"] for f in self.fonts] + [browse])
        combo.setCurrentIndex(next((i for i, f in enumerate(self.fonts) if f["path"] == path), 0))
        field = item.field_rect(row)
        scene_box = item.mapRectToScene(field).toRect()
        top_left = self.view.viewport().mapToGlobal(self.view.mapFromScene(scene_box.topLeft()))
        bottom_right = self.view.viewport().mapToGlobal(self.view.mapFromScene(scene_box.bottomRight()))
        anchor = QRect(top_left, bottom_right)
        view = self.view.viewport()
        bounds = QRect(view.mapToGlobal(view.rect().topLeft()), view.mapToGlobal(view.rect().bottomRight()))

        def chosen(name):
            if name == browse:
                got, _ = QFileDialog.getOpenFileName(self, tr("選擇字型檔"), "", tr("字型 (*.ttf *.otf *.ttc *.otc)"))
                if got:
                    done(got.replace("\\", "/"))
            else:
                hit = next((f["path"] for f in self.fonts if f["name"] == name), None)
                if hit is not None:
                    done(hit)
        combo.textActivated.connect(chosen)
        self.font_popup = bigcombo.Popup(combo, anchor, bounds)

    def ask_text(self, title, text, multi=False):
        from PySide6.QtWidgets import QInputDialog
        if multi:
            got, ok = QInputDialog.getMultiLineText(self, title, title, text)
        else:
            got, ok = QInputDialog.getText(self, title, title, text=text)
        return got if ok else None

    def frame_menu(self, item, pos):
        """Double click on a frame: its label, its note, its colour."""
        menu = QMenu(self)
        node = item.node

        def ask(key, title, multi):
            got = self.ask_text(title, node.get(key, ""), multi)
            if got is not None and got != node.get(key):
                self.frameEdited.emit(self.eid, item.nid, {key: got})
        menu.addAction(tr("改標籤…"), lambda: ask("label", tr("標籤"), False))
        menu.addAction(tr("改文字…"), lambda: ask("text", tr("文字"), True))
        colors = menu.addMenu(tr("顏色"))
        names = {"gray": N_("灰"), "red": N_("紅"), "orange": N_("橘"), "green": N_("綠"), "blue": N_("藍"), "purple": N_("紫")}
        for key in ng.FRAME_COLORS:
            colors.addAction(tr(names[key]), lambda _=False, k=key: self.frameEdited.emit(self.eid, item.nid, {"color": k}))
        self.popup(menu, pos.toPoint() if hasattr(pos, "toPoint") else pos)

    # -- groups ---------------------------------------------------------------------------------------
    def node_of(self, nid):
        return self.graph["nodes"].get(nid) or self.pseudo[nid]

    def link_at(self, nid, socket):
        """The link into socket of nid, as {"from", "out"} (None: there is none) - one from the group's own input too."""
        for l in self.graph["links"]:
            if l["to"] == nid and l["socket"] == socket and l["from"] in self.view.items_by_id:
                return l
        for a, b, sk, out in self.view.pseudo_links:
            if b == nid and sk == socket and a == PORT_IN:
                return {"from": a, "out": out}
        return None

    def drop_link(self, src, out, old, hit, pos, gpos):
        """A link dragged from output out of src let go at hit (None: in the empty); old: (node, socket) it was
        picked up from."""
        gid = self.level
        into = hit if hit and hit[0] == "in" and hit[1] != src else None
        if src == PORT_IN:                                  # from a group input: onto a member's socket
            name = "" if out == GHOST else out
            if into and into[1] != PORT_OUT:
                self.groupPortRequested.emit(self.eid, gid, into[1], into[2], None, name, *(old or ("", "")))
            elif hit is None and old:
                self.unplug(old[0], old[1], None)
            return
        if into and into[2] == GHOST_ITEM:                  # onto the empty socket of a Menu Switch: a new option with the link in it
            if src != into[1] and not (self.node_of(src)["type"] in (ng.PARAMS,) or ng.gives_params(self.node_of(src), out)):
                self.itemRequested.emit(self.eid, into[1], "add", "", "", src, out)
            return
        if into and into[1] == PORT_OUT:                    # onto a group output
            name = "" if into[2] == GHOST_IN else into[2]
            self.groupPortRequested.emit(self.eid, gid, src, "", out, name, "", "")
            return
        if old and old[0] == PORT_OUT:                      # a group output picked up and let go elsewhere
            if hit is None:
                self.unplug("", "", old[1])
            return
        if into and ng.gives_params(self.node_of(src), out):       # (onto a number input of a node: its parameter takes it)
            it = self.view.items_by_id.get(into[1])
            r = it.row_of(into[2]) if it is not None else None
            if r is not None and r["kind"] == "param" and r["p"] is not None and not r["socket"].startswith(ng.PARAM):
                into = (into[0], into[1], ng.PARAM + r["p"].name)
        if into:
            if out == GHOST:
                self.exposeRequested.emit(self.eid, src, into[1], into[2])
            elif old and old != (into[1], into[2]) and old[0] != PORT_OUT:   # (a picked up link moves: its old place is freed in the same step)
                self.relinkRequested.emit(self.eid, src, into[1], into[2], out, old[0], old[1])
            elif old != (into[1], into[2]):
                self.connectRequested.emit(self.eid, src, into[1], into[2], out)
        elif hit is None and old:
            self.disconnectRequested.emit(self.eid, old[0], old[1])
        elif hit is None and not ng.gives_params(self.node_of(src), out) and self.node_of(src)["type"] not in (ng.PARAMS, "groupin") + tuple(ng.WORDS):   # a link let go in the empty: add a node there to take it
            if self.view.colour_up(src, out) == SOCKET_COLORS["sound"]:
                self.sound_link_menu(pos, gpos, (src, out))
            else:
                self.add_menu(pos, gpos, (src, out))

    def sound_link_menu(self, scene_pos, global_pos, link=None, feed=None):
        """What takes a sound (link: let go in the empty) or gives one (feed: dragged out of a sound input)."""
        menu = QMenu(self)
        takers = [(N_("聲音來源"), {"type": ng.SOUND_SOURCE})] if feed else [(N_("電平 → 數值"), {"type": ng.SOUND_LEVEL})] + [
            (ng.SOUND_PICTURE_NAMES[k], {"type": ng.SOURCE, "kind": k}) for k in ng.SOUND_PICTURES]
        for name, what in takers + [(N_("繞線點"), {"type": ng.REROUTE})]:
            def ask(_=False, what=what):
                node = {**what, **({"group": self.level} if self.level else {})}
                if feed:
                    self.addFeedingRequested.emit(self.eid, node, scene_pos.x(), scene_pos.y(), feed[0], feed[1])
                else:
                    self.addLinkedRequested.emit(self.eid, node, scene_pos.x(), scene_pos.y(), link[0], link[1])
            menu.addAction(tr(name), ask)
        self.popup(menu, global_pos)

    def unplug(self, member, socket, output):
        if self.level and self.eid:
            self.groupUnplugRequested.emit(self.eid, self.level, member, socket, output)

    def enter(self, gid):
        if (self.graph["nodes"].get(gid) or {}).get("type") == ng.GROUP:
            self.level = gid
            self.rebuild(True)

    def leave(self):
        if self.level:
            parent = self.graph["nodes"][self.level].get("group") or ""
            self.level = parent
            self.rebuild(True)

    def group_selected(self):
        ids = [i for i in self.selected() if self.graph["nodes"][i]["type"] not in (ng.OUTPUT, ng.FRAME)]
        if ids and self.eid:
            self.groupRequested.emit(self.eid, ids)

    def ungroup_selected(self):
        for i in self.selected():
            if self.graph["nodes"][i]["type"] == ng.GROUP:
                self.ungroupRequested.emit(self.eid, i)

    def tab(self):
        """Tab: into the selected group, else out of the one looked into."""
        one = [i for i in self.selected() if self.graph["nodes"][i]["type"] == ng.GROUP]
        if len(one) == 1:
            self.enter(one[0])
        else:
            self.leave()

    def rename_group(self, gid):
        node = self.graph["nodes"].get(gid)
        got = self.ask_text(tr("群組名稱"), node.get("label", "")) if node else None
        if got and got != node.get("label"):
            self.groupRenamed.emit(self.eid, gid, got)

    # -- naming nodes ---------------------------------------------------------------------------------
    def rename_selected(self):
        """F2: the selected node's name (the one when exactly one is selected)."""
        sel = self.selected()
        if len(sel) == 1:
            self.rename_node(sel[0])

    def rename_node(self, nid):
        """A line edit over the head of node nid: Enter keeps the name, Esc (or leaving it) puts it back."""
        item = self.view.items_by_id.get(nid)
        node = self.graph["nodes"].get(nid)
        if item is None or node is None or not self.eid or node["type"] == ng.REROUTE:
            return
        self.finish_rename(False)
        view = self.view
        box = view.mapFromScene(item.mapToScene(item.title_rect())).boundingRect()
        edit = QLineEdit(item.title, view.viewport())
        edit.setGeometry(box.adjusted(0, 0, 0, 4))
        edit.setFont(QFont(edit.font().family(), max(6, int(edit.font().pointSizeF() * min(1.6, max(0.8, view.transform().m11()))))))
        edit.setObjectName("nodeRename")
        done = []

        def end(keep):
            if done:
                return
            done.append(1)
            if self.rename_box is not None and self.rename_box[0] is edit:
                self.rename_box = None
            text = edit.text().strip()
            edit.hide()
            edit.setParent(None)
            edit.deleteLater()
            view.setFocus()
            if keep and text != item.title:
                self.nodeRenamed.emit(self.eid, nid, text)
        self.rename_box = (edit, end)
        edit.returnPressed.connect(lambda: end(True))
        edit.installEventFilter(_RenameKeys(edit, end))
        edit.show()
        edit.setFocus()
        edit.selectAll()

    rename_box = None

    def finish_rename(self, keep):
        """Close the name box being typed in (keep: its text is the name)."""
        box, self.rename_box = self.rename_box, None
        if box is not None and shiboken6.isValid(box[0]):
            box[1](keep)

    # -- the menu of a node ---------------------------------------------------------------------------
    def node_menu_actions(self, ids):
        """[(text, callback)] the menu of nodes ids offers (None: a line between). A later feature (設為獨立 ...)
        adds its entry here."""
        nodes = self.graph["nodes"]
        kinds = {nodes[i]["type"] for i in ids}
        one = ids[0] if len(ids) == 1 else None
        acts = []
        if one is not None:
            acts.append((tr("重新命名…") + "\tF2", lambda: self.rename_node(one)))
        if kinds == {ng.GROUP} and one is not None:
            acts.append((tr("進入群組") + "\tTab", lambda: self.enter(one)))
        if one is not None and nodes[one].get("type") == ng.GROUP and nodes[one].get("vfx") in self.vfx_trees:
            acts.append((tr("重新命名 VFX Node…"), lambda: self.renameVfxRequested.emit(nodes[one]["vfx"])))
        shared = [i for i in ids if nodes[i].get("type") == ng.GROUP and nodes[i].get("vfx") and self.vfx_users.get(nodes[i]["vfx"], 0) > 1]
        if shared:                                          # (Blender's Make Single User: this node gets a copy of the VFX Node)
            acts.append((tr("設為獨立（不再共用）"), lambda: [self.singleUserRequested.emit(self.eid, i) for i in shared]))
        acts.append((tr("移動") + "\tG", self.grab_selected))
        if kinds - {ng.OUTPUT, ng.GROUP}:
            acts.append((tr("建立副本") + "\tShift+D", self.duplicate_selected))
            acts.append((tr("複製") + "\tCtrl+C", self.copy_selected))
        filters = [i for i in ids if nodes[i]["type"] == ng.FILTER]
        if filters:
            off = all(nodes[i].get("mute") for i in filters)
            acts.append(((tr("取消停用") if off else tr("停用")) + "\tM", self.mute_selected))
        acts.append(None)
        if kinds - {ng.OUTPUT, ng.FRAME}:
            acts.append((tr("建立群組") + "\tCtrl+G", self.group_selected))
        if ng.GROUP in kinds:
            acts.append((tr("解散群組") + "\tCtrl+Alt+G", self.ungroup_selected))
        if kinds - {ng.FRAME}:
            acts.append((tr("加入框架") + "\tCtrl+J", self.frame_selected))
        acts.append(None)
        if kinds - {ng.OUTPUT}:
            acts.append((tr("刪除") + "\tX", self.remove_selected))
            acts.append((tr("刪除並保留連線") + "\tCtrl+X", self.dissolve_selected))
        return acts

    def node_menu(self, nid, global_pos):
        """Right click on node nid: the menu for it, or for the selection when it is part of it."""
        if not self.eid or nid not in self.graph["nodes"]:
            return
        if nid not in self.selected():
            self.select(nid)
        ids = [i for i in self.selected() if i in self.graph["nodes"]]
        menu = QMenu(self)
        for a in self.node_menu_actions(ids):
            if a is None:
                if menu.actions() and not menu.actions()[-1].isSeparator():
                    menu.addSeparator()
            else:
                menu.addAction(a[0], a[1])
        if menu.actions() and menu.actions()[-1].isSeparator():
            menu.removeAction(menu.actions()[-1])
        self.popup(menu, global_pos)

    def set_show_thumbs(self, on):
        self.show_thumbs = bool(on)
        self.thumbsToggled.emit(self.show_thumbs)
        self.rebuild()

    def set_thumbs(self, data):
        """{effect id: {node id: {output: (w, h, RGBA bytes)}}} from the preview: what the thumbnails show."""
        from PySide6.QtGui import QImage
        mine = data.get(self.eid) or {}
        self.thumbs = {nid: {o: QImage(b, w, h, w * 4, QImage.Format_RGBA8888_Premultiplied).copy()
                             for o, (w, h, b) in outs.items()} for nid, outs in mine.items()}
        if self.show_thumbs:
            self.view.viewport().update()

    def thumb_image(self, nid, out):
        return (self.thumbs.get(nid) or {}).get(out)

    def view_node(self, nid):
        """Ctrl + Shift + click on node nid: step the preview along nid's outputs (then off)."""
        node = self.graph["nodes"][nid]
        if node["type"] in (ng.PARAMS, ng.OUTPUT, ng.VIEWER, ng.SOUND_SOURCE) or not self.eid:
            return
        names = [o for o, _ in ng.outputs(node)]
        now = ng.viewed(self.graph)
        if now and now[0] == nid:
            k = names.index(now[1]) + 1 if now[1] in names else 0
        else:
            k = 0
        if k >= len(names):
            self.viewerRequested.emit(self.eid, "", "")
        else:
            self.viewerRequested.emit(self.eid, nid, names[k])

    def copy_selected(self):
        ids = self.selected()
        pack = vfxtree.pack({"vfx_nodes": self.vfx_trees}, {"graph": self.graph, "params": self.params, "sources": self.sources}, ids)
        if pack["nodes"]:
            CLIPBOARD["pack"] = pack

    def paste_here(self, at=None):
        pack = CLIPBOARD["pack"]
        if not (pack and self.eid):
            return
        if at is None:
            at = self.view.mapToScene(self.view.mapFromGlobal(self.view.cursor().pos()))
            if not self.view.viewport().rect().contains(self.view.mapFromGlobal(self.view.cursor().pos())):
                at = self.view.mapToScene(self.view.viewport().rect().center())
        self.pasteRequested.emit(self.eid, pack, at.x(), at.y())

    def _moves(self, new):
        """Ask for the positions new {node id: (x, y)} (those that changed)."""
        new = {i: p for i, p in new.items() if (round(p[0], 3), round(p[1], 3)) != (round(self.graph["nodes"][i].get("x", 0.0), 3), round(self.graph["nodes"][i].get("y", 0.0), 3))}
        if new and self.eid:
            self.moveRequested.emit(self.eid, new)

    def align(self, how):
        """how: left / right / top / bottom / hcenter / vcenter / hspread / vspread of the selected nodes."""
        its = {i: self.view.items_by_id[i] for i in self.selected() if self.graph["nodes"][i]["type"] != ng.FRAME}
        if len(its) < 2:
            return
        box = {i: it.sceneBoundingRect() for i, it in its.items()}
        new = {}
        left, right = min(r.left() for r in box.values()), max(r.right() for r in box.values())
        top, bottom = min(r.top() for r in box.values()), max(r.bottom() for r in box.values())
        for i, r in box.items():
            p = its[i].pos()
            dx = dy = 0.0
            if how == "left":
                dx = left - r.left()
            elif how == "right":
                dx = right - r.right()
            elif how == "top":
                dy = top - r.top()
            elif how == "bottom":
                dy = bottom - r.bottom()
            elif how == "hcenter":
                dx = (left + right) / 2 - r.center().x()
            elif how == "vcenter":
                dy = (top + bottom) / 2 - r.center().y()
            new[i] = (p.x() + dx, p.y() + dy)
        if how in ("hspread", "vspread"):
            h = how == "hspread"
            order = sorted(box, key=lambda i: box[i].left() if h else box[i].top())
            total = sum(box[i].width() if h else box[i].height() for i in order)
            gap = ((right - left) if h else (bottom - top)) - total
            gap /= len(order) - 1
            at = left if h else top
            for i in order:
                r, p = box[i], its[i].pos()
                new[i] = (p.x() + (at - r.left()), p.y()) if h else (p.x(), p.y() + (at - r.top()))
                at += (r.width() if h else r.height()) + gap
        self._moves(new)

    def arrange(self):
        """Every node in a column by how far it is from the start, left to right, tidy rows in each."""
        cols = {}
        for i, d in ng.depths(self.graph).items():
            if self.graph["nodes"][i]["type"] != ng.FRAME and i in self.view.items_by_id:
                cols.setdefault(d, []).append(i)
        new, x = {}, 0.0
        for d in sorted(cols):
            y, width = 0.0, 0.0
            for i in sorted(cols[d], key=lambda i: (self.graph["nodes"][i].get("y", 0.0), i)):
                r = self.view.items_by_id[i].sceneBoundingRect()
                new[i] = (x + (self.view.items_by_id[i].pos().x() - r.left()), y + (self.view.items_by_id[i].pos().y() - r.top()))
                y += r.height() + 30
                width = max(width, r.width())
            x += width + 80
        self._moves(new)

    def tidy_menu(self, pos):
        menu = QMenu(self)
        for key, text in (("left", N_("靠左對齊")), ("right", N_("靠右對齊")), ("top", N_("靠上對齊")), ("bottom", N_("靠下對齊")),
                          ("hcenter", N_("水平置中")), ("vcenter", N_("垂直置中")), ("hspread", N_("水平均分")), ("vspread", N_("垂直均分"))):
            menu.addAction(tr(text), lambda _=False, k=key: self.align(k))
        menu.addSeparator()
        menu.addAction(tr("自動排列（全部）"), self.arrange)
        self.popup(menu, pos)

    def frame_selected(self):
        """Ctrl+J: a frame around the selected nodes."""
        items = [self.view.items_by_id[i] for i in self.selected() if self.graph["nodes"][i]["type"] != ng.FRAME]
        if not items or not self.eid:
            return
        r = items[0].sceneBoundingRect()
        for it in items[1:]:
            r = r.united(it.sceneBoundingRect())
        r = r.adjusted(-24, -FrameItem.BAR - 16, 24, 24)
        self.addRequested.emit(self.eid, {"type": ng.FRAME, "w": r.width(), "h": r.height(), **({"group": self.level} if self.level else {})}, r.x(), r.y())

    def duplicate_selected(self):
        ids = [i for i in self.selected() if self.graph["nodes"][i]["type"] != ng.OUTPUT]
        if ids and self.eid:
            self.duplicateRequested.emit(self.eid, ids)

    def dissolve_selected(self):
        ids = [i for i in self.selected() if self.graph["nodes"][i]["type"] != ng.OUTPUT]
        if ids and self.eid:
            self.dissolveRequested.emit(self.eid, ids)

    def parameter_menu(self, nid, name, global_pos):
        menu = QMenu(self)
        menu.addAction(tr("刪除這個參數"), lambda: self.removeExposedRequested.emit(self.eid, name))
        self.popup(menu, global_pos)

    def feed_menu(self, nid, sock, scene_pos, global_pos):
        """A link dragged out of input `sock` of node nid was let go in the empty: the nodes that can feed it, as Blender's link
        drag search - a constant starts at the value the input held. What only the effect's own parameters feed (a shape's
        or a text's values) offers just 參數輸入, which makes that value a parameter."""
        node = self.graph["nodes"].get(nid)
        if not self.eid or node is None or nid in (PORT_IN, PORT_OUT) or sock in (GHOST, GHOST_ITEM, GHOST_IN):
            return
        if ng.socket_kind(self.graph, nid, sock) == "sound":
            self.sound_link_menu(scene_pos, global_pos, feed=(nid, sock))
            return
        if ng.takes_picture(self.graph, nid, sock) and sock not in ng.WORDS.values():
            self.add_menu(scene_pos, global_pos, feed=(nid, sock))
            return
        if sock in ng.WORDS.values():
            kind = next(t for t, s_ in ng.WORDS.items() if s_ == sock)
            options = [(N_("字串") if kind == ng.STRING else N_("字體"), {"type": kind}), (N_("參數輸入（效果自己的參數）"), {"type": ng.PARAMS})]
        elif ng.param_of(self.graph, nid, sock) is not None or node["type"] == ng.SOUND_SOURCE:
            options = [(N_("參數輸入（效果自己的參數）"), {"type": ng.PARAMS})]
        else:
            return
        menu = QMenu(self)
        for name, n in options:
            menu.addAction(tr(name), lambda _=False, n=n: self.addFeedingRequested.emit(
                self.eid, dict(n, **({"group": self.level} if self.level else {})), scene_pos.x(), scene_pos.y(), nid, sock))
        self.popup(menu, global_pos)

    def add_menu(self, scene_pos, global_pos, link=None, feed=None):
        """The menu of nodes to add at scene_pos; link (node id, output): a link let go in the empty - the new
        node takes it; feed (node id, input): a link dragged out of that input - the new node's output goes into it."""
        if not self.eid:
            return

        def ask(node):
            if self.level:
                node = dict(node, group=self.level)
            if feed:
                self.addFeedingRequested.emit(self.eid, node, scene_pos.x(), scene_pos.y(), feed[0], feed[1])
            elif link:
                self.addLinkedRequested.emit(self.eid, node, scene_pos.x(), scene_pos.y(), link[0], link[1])
            else:
                self.addRequested.emit(self.eid, node, scene_pos.x(), scene_pos.y())
        menu = QMenu(self)
        box = SearchBox(menu, lambda node: ask(dict(node)), tr("搜尋節點…"))
        entries, groups = box, box.groups                 # (entries.add(path, name, node): what the search looks through)
        constant = ng.CONSTANTS.get(ng.socket_kind(self.graph, feed[0], feed[1])) if feed else None
        if constant:                                      # (a feeding link: the one constant that fits the input, with the value it holds)
            menu.addAction(tr("常數（保留目前的值）"), lambda: ask({"type": ng.FILTER, "ref": constant}))
            menu.addSeparator()
        known = set(fx.builtin_refs(nodes=True)) | set(node_refs())

        def fill(target, items, path, top=False, zh=""):
            """The items of nodemenu (Blender's Add menu, in its order) into the menu `target`. path: where it is, as
            shown; zh: as written, so the search finds the Chinese too."""
            for it in items:
                if it == nodemenu.SEP:
                    act = target.addSeparator()
                    if top:
                        groups.append(act)
                elif it == nodemenu.SHAPES:
                    sub = target.addMenu(tr("形狀"))
                    for a in assets.ASSETS:               # the built-in shapes, with all their parameters
                        if a.cat == "shape":
                            n = {"type": ng.SOURCE, "kind": "shape", "asset": {"key": a.key}}
                            sub.addAction(tr(a.name), lambda _=False, n=n: ask(n))
                            entries.add(path + " ▸ " + tr("形狀"), tr(a.name), n, also=(zh + " ▸ 形狀", a.name))
                elif it == nodemenu.PARTICLES:
                    sub = target.addMenu(tr("粒子"))
                    for a in assets.ASSETS:               # a 粒子系統 node that starts with the setting (all its parameters are the node's)
                        if a.cat == "particle":
                            n = {"type": ng.FILTER, "ref": "builtin:particle_system", "set": assets.particle_values(a.key.split(".", 1)[1])}
                            sub.addAction(tr(a.name), lambda _=False, n=n: ask(n))
                            entries.add(path + " ▸ " + tr("粒子"), tr(a.name), n, also=(zh + " ▸ 粒子", a.name))
                elif isinstance(it, str):
                    ref = nodemenu.ref_of(it)
                    if ref not in known:
                        continue
                    n = {"type": ng.FILTER, "ref": ref}
                    d = fx.get(ref)
                    written = ng.short_name(d.name)
                    name = ng.short_name(fx.words(d, d.name))
                    target.addAction(name, lambda _=False, n=n: ask(n))
                    entries.add(path, name, n, also=(zh, written))
                    key = ref[len("builtin:"):]
                    if key in nodemenu.PRESETS:                 # (the search also lists each choice of its menu, as Blender's: 數學 ▸ 向下取整)
                        param, english = nodemenu.PRESETS[key]
                        q = next(q for q in fx.get(ref).params if q.name == param)
                        for choice, eng in zip(q.items, english.split("|")):
                            said = fx.words(d, choice)
                            entries.add(path, f"{name} ▸ {said}", {**n, "set": {param: choice}}, f"{choice} {said.lower()} {eng}")
                elif it[0] == "node":
                    if feed and it[2].get("type") in (ng.VIEWER, ng.PARAMS, ng.STRING, ng.FONT, ng.SOUND_SOURCE):
                        continue                              # (these feed nothing a picture input takes)
                    if link and (it[2].get("type") in SOUND_NODES or ng.is_soundpic(it[2])):
                        continue                              # (a picture's link goes into neither)
                    target.addAction(tr(it[1]), lambda _=False, n=it[2]: ask(dict(n)))
                    entries.add(path, tr(it[1]), it[2], also=(zh, it[1]))
                else:
                    sub = target.addMenu(tr(it[1]))
                    if top:
                        groups.append(sub.menuAction())
                    fill(sub, it[2], (path + " ▸ " if path else "") + tr(it[1]), zh=(zh + " ▸ " if zh else "") + it[1])
                    if sub.isEmpty():                           # (nothing in it takes the link dropped)
                        sub.menuAction().setVisible(False)
        fill(menu, nodemenu.ROOT, "", True)
        placed = nodemenu.placed()
        effects = menu.addMenu(tr("KiaseCut 效果"))           # what Blender has no place for: the other effects of the 效果 list, as nodes
        groups.append(effects.menuAction())
        cats = {}
        for ref in sorted(known):
            if ref not in placed and ref != ng.PICTURE:
                d = fx.get(ref)
                cats.setdefault(d.category or N_("其他"), []).append((ng.short_name(d.name), ref))
        for cat in sorted(cats):
            sub = effects.addMenu(tr(cat, "filter"))
            for name, ref in cats[cat]:
                node = {"type": ng.FILTER, "ref": ref}
                said = ng.short_name(fx.words(fx.get(ref), fx.get(ref).name))
                sub.addAction(said, lambda _=False, n=node: ask(n))
                entries.add(tr("KiaseCut 效果") + " ▸ " + tr(cat, "filter"), said, node, also=("KiaseCut 效果 ▸ " + cat, name))
        groups_of = [(m["name"], vid) for vid, m in self.vfx_trees.items() if vfxtree.is_tree(m)]
        if groups_of:                                     # (the project's VFX Nodes of the group kind: one more user of one)
            vmenu = menu.addMenu(tr("VFX Node"))
            groups.append(vmenu.menuAction())
            for name, vid in sorted(groups_of):
                node = {"type": ng.GROUP, "vfx": vid}
                vmenu.addAction(name, lambda _=False, n=node: ask(n))
                entries.add(tr("VFX Node"), name, node, also=("VFX Node", name))
        if self.user_filters:
            mine = menu.addMenu(tr("我的濾鏡（Library）"))
            groups.append(mine.menuAction())
            for name, path in self.user_filters:
                node = {"type": ng.FILTER, "ref": path}
                mine.addAction(name, lambda _=False, n=node: ask(n))
                entries.add(tr("我的濾鏡"), name, node, also=("我的濾鏡", name))
        menu.addSeparator()
        fill(menu, nodemenu.AFTER, "", True)
        menu.search, menu.results = box.search, box.results       # (for the tests)
        menu.setActiveAction(box.box)
        QTimer.singleShot(0, box.search.setFocus)
        self.popup(menu, global_pos)
