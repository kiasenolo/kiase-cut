"""The right panel (a card), Lunacy v15's: tabs 設計 / 匯出.

設計 with nothing selected: 平台, 工作區 (the colour round the artboard, its opacity, back to the default). With a layer
selected, in this order: align / distribute (two or more), X Y W H with flip and the aspect lock, rotation and corner radius,
constraints, 元件, 樣式, opacity and blend mode, 填色, 邊框, 效果 (each with its +). A node effect has a button that opens
the node editor's window.

KiaseCut's Inspector (ui/inspector.py) cannot be shaped like this - its rows, their order and its categories are fixed, it
has start / length rows and a keyframe button on every row (WALLS.md #5) - so this is a thin panel of its own. It reuses the
kit's pieces: inspector.SpinBox (the number fields: drag to change), colorpick.pick_color, fx.label, edit.set_param."""
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QMenu, QPushButton,
                               QScrollArea, QStackedWidget, QTabBar, QToolButton, QVBoxLayout, QWidget)

from kiasecut import edit, fx, project, theme
from kiasecut.i18n import N_, tr
from kiasecut.ui.colorpick import pick_color
from kiasecut.ui.inspector import SpinBox
from kiasecut.ui.preview import Box

from .cards import Card

BLENDS = [(m, m.replace("_", " ").title()) for m in edit.BLEND_MODES]
ALIGN = (("left", "⇤"), ("hcenter", "↔"), ("right", "⇥"), ("top", "⤒"), ("vcenter", "↕"), ("bottom", "⤓"))
PLATFORMS = (N_("網頁"), "iOS", "Android")


def hexof(v):
    """A colour as #rrggbb: a built-in asset's are strings, a text's [r, g, b] 0 - 1 (WALLS.md #6)."""
    if isinstance(v, str):
        return v
    try:
        return QColor.fromRgbF(*[float(x) for x in v[:3]]).name()
    except (TypeError, ValueError):
        return "#ffffff"


def header(title, button=None):
    """A section's heading: small, bold, muted, with its + (or chevron) on the right."""
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 10, 0, 2)
    lab = QLabel(title)
    lab.setStyleSheet(theme.sheet("color: @text_muted; font-weight: bold; letter-spacing: 1px;"))
    lay.addWidget(lab)
    lay.addStretch(1)
    if button is not None:
        lay.addWidget(button)
    return w


def small_button(text, tipt="", slot=None, enabled=True):
    b = QToolButton()
    b.setText(text)
    b.setAutoRaise(True)
    b.setToolTip(tipt)
    b.setEnabled(enabled)
    if slot is not None:
        b.clicked.connect(slot)
    return b


class DesignPanel(Card):
    def __init__(self, win, parent=None):
        super().__init__("design", parent)
        self.win = win
        self.clip_ids = []
        self._key = None
        self.fields = {}
        self.aspect_locked = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        self.tabs = QTabBar()
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        for name in (tr("設計"), tr("匯出")):
            self.tabs.addTab(name)
        lay.addWidget(self.tabs)
        self.stack = QStackedWidget()
        lay.addWidget(self.stack, 1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        self.stack.addWidget(self.scroll)
        self.stack.addWidget(self._export_page())
        self.tabs.currentChanged.connect(self.stack.setCurrentIndex)
        self.body = None

    # -- what the form is built for ------------------------------------------------------------------
    def refresh(self):
        s = self.win.session
        clips = s.selected_clips()
        c = clips[0] if clips else None
        key = (tuple(k["id"] for k in clips), c and c["type"], c and (c.get("asset") or {}).get("family"),
               c and tuple(e["id"] for e in c.get("effects") or []), s.kid)
        self.clip_ids = [k["id"] for k in clips]
        if key != self._key:
            self._key = key
            self._build(clips)
        self._fill(clips)

    def _build(self, clips):
        self.fields = {}
        body = QWidget()
        self.form = QVBoxLayout(body)
        self.form.setContentsMargins(2, 0, 6, 0)
        self.form.setSpacing(4)
        if not clips:
            self._build_nothing()
        else:
            if len(clips) > 1:
                self._build_align()
            self._build_layer(clips[0], len(clips))
        self.form.addStretch(1)
        self.scroll.setWidget(body)
        self.body = body

    def grid(self):
        g = QGridLayout()
        g.setHorizontalSpacing(6)
        g.setVerticalSpacing(4)
        self.form.addLayout(g)
        return g

    def number(self, key, label, lo, hi, step=1.0, decimals=0, suffix=""):
        """A labelled number field (inspector.SpinBox): self.fields[key]; edited -> self._set(key, value)."""
        box = QWidget()
        lay = QHBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(3)
        tag = QLabel(label)
        tag.setStyleSheet(theme.sheet("color: @text_muted;"))
        tag.setFixedWidth(14 if len(label) == 1 else 40)
        lay.addWidget(tag)
        sp = SpinBox()
        sp.set_limits(lo, hi)
        sp.setDecimals(decimals)
        sp.setSingleStep(step)
        sp.setSuffix(suffix)
        sp.setButtonSymbols(SpinBox.NoButtons)
        sp.edited.connect(lambda v, k=key: self._set(k, v))
        lay.addWidget(sp, 1)
        self.fields[key] = sp
        return box

    def colour(self, key):
        b = QPushButton()
        b.setFixedHeight(22)
        b.clicked.connect(lambda _=False, k=key: self._pick(k))
        self.fields[key] = b
        return b

    # -- nothing selected ------------------------------------------------------------------------------
    def _build_nothing(self):
        self.form.addWidget(header(tr("平台")))
        plat = QComboBox()
        for p in PLATFORMS:
            plat.addItem(tr(p), p)
        plat.activated.connect(lambda i: self.win.set_platform(plat.itemData(i)))
        self.fields["platform"] = plat
        self.form.addWidget(plat)
        self.form.addWidget(header(tr("工作區"), small_button("↺", tr("回到預設"), lambda: self.win.set_workspace(None, 100))))
        row = QHBoxLayout()
        row.addWidget(self.colour("workspace"), 1)
        row.addWidget(self.number("workspace_opacity", "%", 0, 100), 1)
        self.form.addLayout(row)

    # -- two or more: align / distribute ---------------------------------------------------------------
    def _build_align(self):
        self.form.addWidget(header(tr("對齊與分佈")))
        row = QHBoxLayout()
        row.setSpacing(2)
        for how, g in ALIGN:
            row.addWidget(small_button(g, tr("對齊：{how}").format(how=how), lambda _=False, h=how: self.win.align(h)))
        row.addSpacing(8)
        row.addWidget(small_button("⇹", tr("平均分佈（間距相同）"), lambda: self.win.distribute()))
        row.addStretch(1)
        self.form.addLayout(row)

    # -- a layer ---------------------------------------------------------------------------------------
    def _build_layer(self, c, n):
        a = c.get("asset") or {}
        g = self.grid()
        g.addWidget(self.number("X", "X", -1e5, 1e5), 0, 0)
        g.addWidget(self.number("Y", "Y", -1e5, 1e5), 0, 1)
        g.addWidget(self.number("W", "W", 0, 1e5), 1, 0)
        g.addWidget(self.number("H", "H", 0, 1e5), 1, 1)
        tools = QHBoxLayout()
        for key, glyph, t in (("flip_h", "⇋", tr("水平翻轉")), ("flip_v", "⥮", tr("垂直翻轉"))):
            b = small_button(glyph, t, lambda _=False, k=key: self._flip(k))
            tools.addWidget(b)
        lock = small_button("🔗" if self.aspect_locked else "⛓", tr("鎖定長寬比"))
        lock.setCheckable(True)
        lock.setChecked(self.aspect_locked)
        lock.toggled.connect(lambda on: setattr(self, "aspect_locked", on))
        self.fields["aspect"] = lock
        tools.addWidget(lock)
        tools.addStretch(1)
        self.form.addLayout(tools)
        g = self.grid()
        g.addWidget(self.number("rotation", "∠", -3600, 3600, 1, 1, "°"), 0, 0)
        rad = self.number("radius", "◜", 0, 8192)
        rad.setEnabled("radius" in a)
        g.addWidget(rad, 0, 1)
        self.form.addWidget(header(tr("約束")))
        lab = QLabel(tr("KiaseCut 的模型沒有約束（WALLS.md #10）"))
        lab.setEnabled(False)
        self.form.addWidget(lab)
        self.form.addWidget(header(tr("元件"), small_button("+", tr("建立元件（尚未實作）"), enabled=False)))
        self.form.addWidget(header(tr("樣式"), small_button("+", tr("共用樣式（尚未實作）"), enabled=False)))
        self.form.addWidget(header(tr("圖層")))
        row = QHBoxLayout()
        row.addWidget(self.number("opacity", "", 0, 100, 1, 0, "%"), 1)
        blend = QComboBox()
        for m, name in BLENDS:
            blend.addItem(name, m)
        blend.activated.connect(lambda i: self._set("blend", blend.itemData(i)))
        self.fields["blend"] = blend
        row.addWidget(blend, 1)
        self.form.addLayout(row)
        paint = "asset" if a else "text" if c.get("text") else None
        if paint:
            self.form.addWidget(header(tr("填色"), small_button("+", tr("加入填色（只能有一個：WALLS.md #6）"),
                                                                lambda: self._set("fill", True))))
            row = QHBoxLayout()
            on = QCheckBox()
            on.clicked.connect(lambda v: self._set("fill", bool(v)))
            self.fields["fill"] = on
            row.addWidget(on)
            row.addWidget(self.colour("color"), 1)
            self.form.addLayout(row)
            self.form.addWidget(header(tr("邊框"), small_button("+", tr("加入邊框"), lambda: self._set("stroke_on", True))))
            row = QHBoxLayout()
            on = QCheckBox()
            on.clicked.connect(lambda v: self._set("stroke_on", bool(v)))
            self.fields["stroke_on"] = on
            row.addWidget(on)
            row.addWidget(self.colour("stroke_color"), 1)
            row.addWidget(self.number("stroke", "", 0, 1000, 1, 1), 1)
            self.form.addLayout(row)
        add = small_button("+", tr("加入效果"))
        menu = QMenu(add)
        menu.addAction(tr("節點效果"), lambda: self.win.add_effect(fx.GRAPH))
        menu.addAction(tr("路徑效果"), lambda: self.win.add_effect(fx.PATHFX))
        add.setMenu(menu)
        add.setPopupMode(QToolButton.InstantPopup)
        self.form.addWidget(header(tr("效果"), add))
        for e in c.get("effects") or []:
            row = QHBoxLayout()
            on = QCheckBox()
            on.setChecked(e.get("enabled", True))
            on.clicked.connect(lambda v, eid=e["id"]: self.win.session.apply(
                "效果開關", edit.set_effect_enabled, c["id"], eid, bool(v)))
            row.addWidget(on)
            row.addWidget(QLabel(tr(fx.label(e["filter"]))), 1)
            if e.get("filter") in fx.GRAPHS:
                b = QPushButton(tr("節點編輯器…"))
                b.setToolTip(tr("在節點編輯器視窗打開這個效果"))
                b.clicked.connect(lambda _=False, eid=e["id"]: self.win.open_nodes(eid))
                self.fields["nodes:" + e["id"]] = b
                row.addWidget(b)
            row.addWidget(small_button("−", tr("移除效果"), lambda _=False, eid=e["id"]: self.win.session.apply(
                "移除效果", edit.remove_effect, c["id"], eid)))
            self.form.addLayout(row)

    # -- values ----------------------------------------------------------------------------------------
    def box_of(self, c):
        """The layer's box on the canvas (the preview's, a group's included), or one made for it."""
        pv = self.win.preview
        b = next((b for b in pv.visible_boxes() if b.clip["id"] == c["id"]), None)
        if b is None:
            lvl = self.win.session.level()
            b = Box(c, lvl["width"], lvl["height"], 0)
        return b

    def _fill(self, clips):
        f = self.fields
        if not clips:
            if "workspace" in f:
                col, op = self.win.workspace
                f["workspace"].setStyleSheet(f"background: {col}; border: 1px solid #444;")
                f["workspace"].setText(col)
                f["workspace_opacity"].show_value(op)
                f["platform"].setCurrentIndex(max(0, f["platform"].findData(self.win.platform)))
            return
        c = clips[0]
        b = self.box_of(c)
        tf = c.get("transform") or {}
        vals = {"X": b.cx - b.w / 2, "Y": b.cy - b.h / 2, "W": b.w, "H": b.h, "rotation": tf.get("rotation", 0.0),
                "radius": (c.get("asset") or {}).get("radius", 0), "opacity": 100 * tf.get("opacity", 1.0)}
        for k, v in vals.items():
            if k in f and not f[k].hasFocus() and not isinstance(v, (list, dict)):
                f[k].show_value(round(float(v), 2))
        if "blend" in f:
            f["blend"].setCurrentIndex(max(0, f["blend"].findData(c.get("blend", "normal"))))
        paint = c.get("asset") or c.get("text") or {}
        for k in ("fill", "stroke_on"):
            if k in f:
                f[k].setChecked(bool(paint.get(k, k == "fill")))
        for k in ("color", "stroke_color"):
            if k in f:
                col = hexof(paint.get(k, "#ffffff"))
                f[k].setText(col)
                f[k].setStyleSheet(f"background: {col}; color: {'#000' if QColor(col).lightness() > 128 else '#fff'};")
        if "stroke" in f and not isinstance(paint.get("stroke", 0), (list, dict)):
            f["stroke"].show_value(float(paint.get("stroke", 0)))

    def _paint_group(self, c):
        return "asset" if c.get("asset") else "text"

    def _set(self, key, v):
        """A field changed: the edit (one undo step; a number typed again soon after is the same step)."""
        s = self.win.session
        clips = s.selected_clips()
        if key in ("platform",):
            return
        if key == "workspace_opacity":
            self.win.set_workspace(self.win.workspace[0], v)
            return
        if not clips:
            return
        c = clips[0]
        cid = c["id"]
        b = self.box_of(c)
        a = c.get("asset") or {}
        changes = []                                     # [(group, key, value)]
        if key == "X":
            changes.append(("transform", "x", b.x_at(v + b.w / 2)))
        elif key == "Y":
            changes.append(("transform", "y", b.y_at(v + b.h / 2)))
        elif key in ("W", "H"):
            k = v / max(1e-6, b.w if key == "W" else b.h)
            if a and "w" in a:
                sc = (c.get("transform") or {}).get("scale", 1.0) or 1.0
                changes.append(("asset", key.lower(), v / sc))
                if self.aspect_locked:
                    other = "h" if key == "W" else "w"
                    changes.append(("asset", other, a.get(other, 0) * k))
            else:
                changes.append(("transform", "scale", (c.get("transform") or {}).get("scale", 1.0) * k))
        elif key == "rotation":
            changes.append(("transform", "rotation", v))
        elif key == "radius":
            changes.append(("asset", "radius", v))
        elif key == "opacity":
            changes.append(("transform", "opacity", v / 100))
        elif key == "blend":
            changes.append(("clip", "blend", v))
        elif key in ("fill", "stroke_on", "stroke"):
            changes.append((self._paint_group(c), key, v))
        elif key in ("color", "stroke_color"):
            val = v if a else [round(x, 4) for x in QColor(v).getRgbF()[:3]]
            changes.append((self._paint_group(c), key, val))
        if not changes:
            return
        ids = [k["id"] for k in clips] if key in ("opacity", "blend") else [cid]

        def fn(level):
            for i in ids:
                for g, k, val in changes:
                    edit.set_param(level, i, g, k, val, 0)
        s.apply(tr("調整"), fn, merge=("panel", tuple(ids), key))

    def _flip(self, key):
        c = self.win.session.selected_clips()[0]
        on = not (c.get("transform") or {}).get(key)
        self.win.session.apply(tr("翻轉"), lambda lvl: edit.set_param(lvl, c["id"], "transform", key, on, 0))

    def _pick(self, key):
        s = self.win.session
        if key == "workspace":
            col = pick_color(self, QColor(self.win.workspace[0]), tr("工作區顏色"), alpha=False)
            if col is not None:
                self.win.set_workspace(col.name(), self.win.workspace[1])
            return
        c = s.selected_clips()[0]
        paint = c.get("asset") or c.get("text") or {}
        col = pick_color(self, QColor(hexof(paint.get(key, "#ffffff"))), tr("顏色"), alpha=False)
        if col is not None:
            self._set(key, col.name())

    # -- 匯出 ------------------------------------------------------------------------------------------
    def _export_page(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(header(tr("匯出")))
        row = QHBoxLayout()
        self.export_scale = QComboBox()
        for k in (1, 2, 3):
            self.export_scale.addItem(f"{k}x", k)
        row.addWidget(self.export_scale)
        row.addWidget(QLabel("PNG"))
        lay.addLayout(row)
        go = QPushButton(tr("匯出畫板…"))
        go.clicked.connect(self._export)
        lay.addWidget(go)
        note = QLabel(tr("切圖、多種格式、每個圖層各自匯出：還沒有（KiaseCut 的匯出是影片的）"))
        note.setWordWrap(True)
        note.setEnabled(False)
        lay.addWidget(note)
        lay.addStretch(1)
        return w

    def _export(self):
        path, _ = QFileDialog.getSaveFileName(self, tr("匯出畫板"), "artboard.png", "PNG (*.png)")
        if path:
            self.win.export_png(path, self.export_scale.currentData())

    def sizeHint(self):
        from PySide6.QtCore import QSize
        return QSize(280, 600)


def is_boolean(c):
    return project.is_group(c) and bool((c.get("matte") or {}).get("boolean"))
