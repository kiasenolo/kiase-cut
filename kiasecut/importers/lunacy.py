"""Lunacy designs (.free) as 靜態元件: every top-level frame of a page becomes a static component whose layers are
KiaseCut's own - 內建素材 shapes and paths, text - so a picture drawn in Lunacy stays sharp at any size and costs no big file.

A .free file is a zip: document.json (pages, colour variables), pages/<id>.json (the layers) and a preview. A layer is
{"_t": kind, "transform": [x, y] or [a, b, x, c, d, y] (the 2 x 3 matrix to its parent: x' = a x + b y + x), "size": [w, h],
"fills": [{"color" | "colorId" | "gradient"}], "borders": [...], "layers": [...]}, the first in a list the lowest.
Colours are hex of 1 (grey, one digit), 2 (grey), 3 (rgb, a digit each), 4 (rgba), 6 or 8 digits. A layer's one fill or border
can also be written short: "fill" (a colour) / "fillId" (a colour variable), "border" with "thickness" and "linePos".

How each kind arrives:
  FRAME (top level)  the component (its fill as a 純色 layer under the rest - also with backgroundInExport off, as Lunacy's
                     exported pictures have it)
  RECT               a 矩形 (rotated and flipped by the clip); one whose corners were moved (edited) a 路徑
  TRIANGLE, PATH,    a 路徑: the points are fractions of the layer's size, [x, y], [x, y, mode, corner radius] or with the
  LINE, POLYGON      Bézier handles too (also fractions, where they are, not offsets): [..., out x, out y] (the handle towards the
                     next point; the one from the last is at the point) or [..., out x, out y, in x, in y]. A corner radius rounds
                     a corner between straight sides. "open" (a LINE's): a line, not filled.
  SHAPE              one 路徑 of all the outlines inside it, filled even-odd (as Lunacy draws them: a smaller outline inside a
                     letter is its hole; touching pieces join)
  TEXT               a text in a fixed 文字框 the layer's size, the font found by its PostScript name (one not installed is kept
                     by name: KiaseCut lists it as missing)
  GROUP, INSTANCE    their layers, moved as they are (an INSTANCE shows its COMPONENT's, with the texts' overrides)
What cannot be a layer of KiaseCut's (a mask, a gradient, a border not plain, a nested frame...) is drawn as one SVG picture
(the group it is in, written to the project's Media/Lunacy folder); what even the SVG cannot draw stops the frame
(Unsupported), and the 剪映 import then keeps the exported picture.

swap_pictures() puts a component in the place of each picture of a project that was exported from a frame: same name as the
frame (an "@2x" style suffix left out) and the same shape.
"""
import hashlib
import json
import math
import os
import re
import struct
import zipfile

from .. import assets, edit, fonts, project, textlayout
from ..i18n import N_, tr

US = 1_000_000
EXT = ".free"
SVG_FOLDER = "Lunacy"                    # (in the project's Media folder)
ALIGNS = {0: "left", 1: "right", 2: "center", 3: "justify"}
VALIGNS = {0: "top", 1: "middle", 2: "bottom"}
BORDER_POS = {0: "center", 1: "inside", 2: "outside"}
DEFAULT_FONT_PX = 14.0
ASPECT_TOL = 0.02                         # a picture and a frame are the same shape within 2 %
SUFFIX = re.compile(r"@[0-9.]+x$", re.I)


class Unsupported(Exception):
    """A layer neither KiaseCut's layers nor an SVG can show."""


# -- reading --------------------------------------------------------------------------------------------------------
def read(path):
    """{"path", "vars": {colour id: hex}, "components": {component id: layer}, "frames": [frame layer, ...]} of a .free file."""
    with zipfile.ZipFile(path) as z:
        doc = json.loads(z.read("document.json"))
        pages = [json.loads(z.read(f"pages/{pid}.json")) for pid in doc.get("pages", [])
                 if f"pages/{pid}.json" in z.namelist()]
    comps = {}

    def collect(layers):
        for l in layers:
            if l.get("_t") == "COMPONENT" and l.get("componentId"):
                comps.setdefault(l["componentId"], l)
            collect(l.get("layers") or [])
    for pg in pages:
        collect(pg.get("layers") or [])
    frames = [l for pg in pages for l in pg.get("layers") or [] if l.get("_t") in ("FRAME", "COMPONENT")]
    return {"path": path.replace("\\", "/"), "vars": {v["id"]: v.get("value", "0") for v in doc.get("colorVariables", [])},
            "components": comps, "frames": frames}


def frame_name(f):
    return f.get("name") or "Frame"


def rgba(text):
    """[r, g, b, a] (0 - 1) of a Lunacy colour."""
    s = str(text or "0").strip().lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]+", s):
        return [0.0, 0.0, 0.0, 1.0]
    if len(s) == 1:
        s = s * 6
    elif len(s) == 2:
        s = s * 3
    elif len(s) in (3, 4):
        s = "".join(ch * 2 for ch in s)
    if len(s) == 6:
        s += "ff"
    if len(s) != 8:
        return [0.0, 0.0, 0.0, 1.0]
    return [int(s[i:i + 2], 16) / 255 for i in (0, 2, 4, 6)]


# -- matrices: [a, b, x, c, d, y] ----------------------------------------------------------------------------------
IDENTITY = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0)


def matrix(l):
    t = l.get("transform")
    if isinstance(t, list) and len(t) == 6:
        return tuple(float(v) for v in t)
    if isinstance(t, list) and len(t) == 2:
        return (1.0, 0.0, float(t[0]), 0.0, 1.0, float(t[1]))
    p = l.get("pos")
    if isinstance(p, list) and len(p) == 2:
        return (1.0, 0.0, float(p[0]), 0.0, 1.0, float(p[1]))
    return IDENTITY


def mul(m, n):
    a, b, x, c, d, y = m
    a2, b2, x2, c2, d2, y2 = n
    return (a * a2 + b * c2, a * b2 + b * d2, a * x2 + b * y2 + x, c * a2 + d * c2, c * b2 + d * d2, c * x2 + d * y2 + y)


def apply(m, x, y):
    return m[0] * x + m[1] * y + m[2], m[3] * x + m[4] * y + m[5]


def decompose(m):
    """(rotation ° clockwise, scale x, scale y - less than 0: flipped) of a matrix."""
    a, _b, _x, c, d, _y = m
    sx = math.hypot(a, c) or 1e-9
    rot = math.degrees(math.atan2(c, a))
    sy = (a * d - m[1] * c) / sx
    return rot, sx, sy


# -- layers' fills and outlines ---------------------------------------------------------------------------------------
PATH_KINDS = ("RECT", "PATH", "TRIANGLE", "LINE", "POLYGON")


def fills_of(l):
    """A layer's fills: its "fills", or the one written short ("fill" / "fillId")."""
    if l.get("fills"):
        return l["fills"]
    if l.get("fillId") or isinstance(l.get("fill"), str):
        return [{"color": l.get("fill", "0"), "colorId": l.get("fillId")}]
    return []


def borders_of(l):
    """A layer's borders: its "borders", or the one written short ("border", "thickness", "linePos")."""
    if l.get("borders"):
        return l["borders"]
    if l.get("borderId") or isinstance(l.get("border"), str):
        return [{"color": l.get("border", "0"), "colorId": l.get("borderId"), "thickness": l.get("thickness", 1),
                 "pos": l.get("linePos", 0)}]
    return []


def subpaths(l):
    """The outline of a RECT / PATH / TRIANGLE / LINE / POLYGON layer in its own px: [{"nodes": [[x, y, in dx, in dy, out dx,
    out dy], ...], "closed": bool}] (the handles as offsets from their node, as KiaseCut's paths have them); Unsupported for
    another kind or one without points."""
    kind = l.get("_t")
    w, h = (float(v) for v in (l.get("size") or (0, 0)))
    if kind == "RECT" and not (l.get("edited") and l.get("points")):
        return [{"nodes": [[0.0, 0.0, 0, 0, 0, 0], [w, 0.0, 0, 0, 0, 0], [w, h, 0, 0, 0, 0], [0.0, h, 0, 0, 0, 0]], "closed": True}]
    if kind not in PATH_KINDS:
        raise Unsupported(kind)
    pts = l.get("points") or ([[0.5, 0], [1, 1], [0, 1]] if kind == "TRIANGLE" else None)
    if not pts or any(not isinstance(p, list) or len(p) not in (2, 4, 6, 8) for p in pts):
        raise Unsupported(kind)
    nodes, radii = [], []
    for p in pts:
        x, y = float(p[0]) * w, float(p[1]) * h
        ox, oy = (float(p[4]) * w - x, float(p[5]) * h - y) if len(p) >= 6 else (0.0, 0.0)
        ix, iy = (float(p[6]) * w - x, float(p[7]) * h - y) if len(p) >= 8 else (0.0, 0.0)
        nodes.append([x, y, ix, iy, ox, oy])
        radii.append(float(p[3]) if len(p) >= 4 else 0.0)
    closed = not l.get("open")
    if closed and len(nodes) > 2 and abs(nodes[0][0] - nodes[-1][0]) < 1e-6 and abs(nodes[0][1] - nodes[-1][1]) < 1e-6:
        last = nodes.pop()                                # (the last point on the first: one node, the way in is the last's)
        radii.pop()
        if not any(nodes[0][2:4]):
            nodes[0][2:4] = last[2:4]
    if any(radii):
        nodes = _rounded(nodes, radii, closed)
    return [{"nodes": nodes, "closed": closed}]


def _rounded(nodes, radii, closed):
    """nodes with each corner of radius r > 0 between straight sides (no handles) rounded: two nodes on its sides, joined by
    the circle's arc (a cubic)."""
    out, n = [], len(nodes)
    for i, node in enumerate(nodes):
        r = radii[i]
        has_sides = closed or 0 < i < n - 1
        if r <= 0 or not has_sides or any(node[2:6]):
            out.append(node)
            continue
        prev, nxt = nodes[i - 1], nodes[(i + 1) % n]
        if any(prev[4:6]) or any(nxt[2:4]):
            out.append(node)
            continue
        ux, uy = prev[0] - node[0], prev[1] - node[1]
        vx, vy = nxt[0] - node[0], nxt[1] - node[1]
        lu, lv = math.hypot(ux, uy), math.hypot(vx, vy)
        if lu < 1e-9 or lv < 1e-9:
            out.append(node)
            continue
        ux, uy, vx, vy = ux / lu, uy / lu, vx / lv, vy / lv
        theta = math.acos(max(-1.0, min(1.0, ux * vx + uy * vy)))       # the angle inside the corner
        if theta < 1e-6 or theta > math.pi - 1e-6:
            out.append(node)
            continue
        t = min(r / math.tan(theta / 2), lu / 2, lv / 2)                  # how far along each side the arc starts
        rad = t * math.tan(theta / 2)
        k = 4 / 3 * math.tan((math.pi - theta) / 4) * rad                # the arc's handles
        a = [node[0] + ux * t, node[1] + uy * t, 0.0, 0.0, -ux * k, -uy * k]
        b = [node[0] + vx * t, node[1] + vy * t, -vx * k, -vy * k, 0.0, 0.0]
        out += [a, b]
    return out


# -- fonts ------------------------------------------------------------------------------------------------------------
def _ps_names(path):
    """The PostScript names (name ID 6) of the faces of a font file, {name: face index}."""
    out = {}
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        return out
    offsets = [0]
    if data[:4] == b"ttcf":
        n = struct.unpack_from(">I", data, 8)[0]
        offsets = list(struct.unpack_from(f">{n}I", data, 12))
    for face, off in enumerate(offsets):
        try:
            num = struct.unpack_from(">H", data, off + 4)[0]
            for i in range(num):
                tag, _sum, toff, _len = struct.unpack_from(">4sIII", data, off + 12 + 16 * i)
                if tag != b"name":
                    continue
                _fmt, count, strings = struct.unpack_from(">HHH", data, toff)
                for r in range(count):
                    pid, eid, _lang, nid, length, soff = struct.unpack_from(">HHHHHH", data, toff + 6 + 12 * r)
                    if nid != 6:
                        continue
                    raw = data[toff + strings + soff:toff + strings + soff + length]
                    name = raw.decode("utf-16-be", "ignore") if pid in (0, 3) or (pid == 2 and eid == 1) else \
                        raw.decode("latin-1", "ignore")
                    if name:
                        out.setdefault(name, face)
        except struct.error:
            continue
    return out


_FONTS = None


def font_path(name):
    """The installed font file (fonts.join form) whose PostScript name is name; else "<name>.ttf", which KiaseCut lists as a
    missing font (and finds again once a file of that name is installed)."""
    global _FONTS
    if not name:
        return project.DEFAULT_FONT
    if _FONTS is None:
        _FONTS = {}
        for p in fonts.font_files():
            for ps, face in _ps_names(p).items():
                _FONTS.setdefault(ps.lower(), fonts.join(p, face))
    return _FONTS.get(name.lower()) or f"{name}.ttf"


def line_height(path):
    """A font's ascent + descent in ems (KiaseCut's line pitch before its 行距); 1 for a font that is not here."""
    if not fonts.exists(path):
        return 1.0
    try:
        asc, desc = textlayout.font(path, 100).getmetrics()
    except (OSError, ValueError):
        return 1.0
    return (asc + desc) / 100


# -- building a frame --------------------------------------------------------------------------------------------------
class Builder:
    """The layers of one frame as KiaseCut clips, on a cw x ch canvas (frame px times k)."""

    def __init__(self, doc, frame, k, media_dir=None):
        self.doc, self.frame, self.k = doc, frame, k
        fw, fh = frame.get("size") or (1920, 1080)
        self.cw, self.ch = max(1, round(fw * k)), max(1, round(fh * k))
        self.media_dir = media_dir
        self.clips, self.warnings = [], []

    # colours and paints
    def colour(self, f):
        if f.get("colorId") and f["colorId"] in self.doc["vars"]:
            c = rgba(self.doc["vars"][f["colorId"]])
        else:
            c = rgba(f.get("color", "0"))
        if f.get("opacity") is not None:
            c[3] *= float(f["opacity"])
        return c

    def fill(self, l):
        """The colour of a layer's (topmost shown) plain fill, None when it has none; Unsupported for a gradient or picture."""
        shown = [f for f in fills_of(l) if f.get("enabled", True) is not False and f.get("visible", True) is not False]
        if any("gradient" in f or "image" in f or f.get("type") not in (None, 0) for f in shown):
            raise Unsupported("fill")
        return self.colour(shown[-1]) if shown else None

    def border(self, l):
        shown = [b for b in borders_of(l) if b.get("enabled", True) is not False]
        if not shown:
            return None
        b = shown[-1]
        if len(shown) > 1 or "gradient" in b or b.get("dash") or b.get("type") not in (None, 0):
            raise Unsupported("border")
        return {"stroke_on": True, "stroke_color": self.colour(b), "stroke": float(b.get("thickness", 1)) * self.k,
                "stroke_align": BORDER_POS.get(b.get("pos", 0), "center")}

    # clips
    def place(self, c, cx, cy, rot=0.0, flip_h=False, flip_v=False, opacity=1.0):
        """c at the canvas px (cx, cy) (its centre), as the clip's position."""
        tf = {"x": (cx - self.cw / 2) / (self.cw / 2), "y": -(cy - self.ch / 2) / (self.ch / 2), "scale": 1.0,
              "rotation": round(rot, 4) if abs(rot) > 1e-4 else 0.0, "opacity": opacity}
        if flip_h:
            tf["flip_h"] = True
        if flip_v:
            tf["flip_v"] = True
        c.update(id=edit.new_clip_id(), start_us=0, duration_us=US, source_start_us=0, transform=tf)
        self.clips.append(c)
        return c

    def asset_clip(self, p, name):
        return {"type": "image", "name": name, "asset": assets.normalize(p), "media": {"path": ""}}

    def background(self):
        f = self.frame                  # (its fill even with backgroundInExport off: Lunacy's own exports have it)
        try:
            col = self.fill(f)
        except Unsupported:
            self.warnings.append(tr("「{name}」的背景不是純色，沒有匯入").format(name=frame_name(f)))
            return
        if col and col[3] > 0:
            p = assets.make(assets.get("solid.custom"), assets.hex_of(col), None, self.cw, self.ch)
            self.place(self.asset_clip(p, tr("背景")), self.cw / 2, self.ch / 2)

    def outlines(self, l, m):
        """The outlines of a path-like layer under matrix m (frame px -> canvas): [{"nodes": [[x, y, in dx, in dy, out dx, out dy],
        ...], "closed": bool}] in canvas px (as assets.path_params takes them)."""
        kind = l.get("_t")
        if kind in ("SHAPE", "GROUP"):
            out = []
            for ch in l.get("layers") or []:
                if ch.get("visible") is False or ch.get("hidden"):
                    continue
                out += self.outlines(ch, mul(m, matrix(ch)))
            return out
        lin = lambda dx, dy: (m[0] * dx + m[1] * dy, m[3] * dx + m[4] * dy)
        return [{"nodes": [[*apply(m, n[0], n[1]), *lin(n[2], n[3]), *lin(n[4], n[5])] for n in sub["nodes"]], "closed": sub["closed"]}
                for sub in subpaths(l)]

    def path_layer(self, l, m, fill, border, name):
        subs = [sub for sub in self.outlines(l, m) if len(sub["nodes"]) > (2 if sub["closed"] else 1)]
        if not subs:
            return
        p, (cx, cy) = assets.path_params(subs)
        closed = subs[0]["closed"]
        p.update(fill=fill is not None and closed, color=fill or [1.0, 1.0, 1.0, 1.0], stroke_on=False, stroke_align="center")
        if border:
            p.update(border)
        self.place(self.asset_clip(p, name), cx, cy)

    def layer(self, l, parent):
        """Clips of layer l, whose parent's matrix (frame px -> canvas px) is parent."""
        if l.get("visible") is False or l.get("hidden"):
            return
        kind = l.get("_t")
        m = mul(parent, matrix(l))
        name = l.get("name") or tr({"RECT": "矩形", "PATH": "路徑", "TRIANGLE": "三角形", "SHAPE": "形狀", "LINE": N_("直線"),
                                     "POLYGON": "多邊形", "TEXT": "文字"}.get(kind, "圖層"))
        opacity = float(l.get("opacity", 1.0))
        if kind in ("GROUP", "INSTANCE", "FRAME", "COMPONENT"):
            kids = l.get("layers") or []
            if kind == "INSTANCE":
                comp = self.doc["components"].get(l.get("componentId"))
                if comp is None:
                    raise Unsupported("instance")
                kids = self.overridden(comp.get("layers") or [], l.get("overrides") or [])
            if opacity < 1 or any(ch.get("mask") for ch in kids) or (kind in ("FRAME", "COMPONENT") and l.get("clipContent")):
                return self.svg_layer(l, parent, name)
            if kind in ("FRAME", "COMPONENT") and (fills_of(l) or borders_of(l)):
                self.box(dict(l, _t="RECT"), m, name)
            for ch in kids:
                self.layer(ch, m)
            return
        if l.get("mask") or l.get("shadows") and kind != "TEXT" or l.get("blur") or l.get("blendMode"):
            return self.svg_layer(l, parent, name)
        if kind == "TEXT":
            return self.text(l, m, name, opacity)
        try:
            fill, border = self.fill(l), self.border(l)
        except Unsupported:
            return self.svg_layer(l, parent, name)
        if fill is None and border is None:
            return
        if kind == "RECT" and not (l.get("edited") and l.get("points")):
            radii = {float(p[3]) for p in l.get("points") or [] if isinstance(p, list) and len(p) >= 4}
            if len(radii) > 1:                              # (corners of different radii: a path)
                l = dict(l, edited=True)
            else:
                return self.box(dict(l, radius=l.get("radius") or (radii.pop() if radii else 0)), m, name, fill, border, opacity)
        if kind in PATH_KINDS + ("SHAPE",):
            try:
                return self.path_layer(l, m, fill, border, name)
            except Unsupported:
                return self.svg_layer(l, parent, name)
        raise Unsupported(kind)

    def box(self, l, m, name, fill=None, border=None, opacity=1.0):
        if fill is None and border is None:
            fill, border = self.fill(l), self.border(l)
            if fill is None and border is None:
                return
        w, h = l.get("size") or (0, 0)
        rot, sx, sy = decompose(m)
        p = {"key": "shape.rect", "family": "rect", "w": abs(w * sx), "h": abs(h * sy), "fill": fill is not None,
             "color": fill or [1.0, 1.0, 1.0, 1.0], "radius": float(l.get("radius") or 0) * self.k}
        if border:
            p.update(border)
        cx, cy = apply(m, w / 2, h / 2)
        self.place(self.asset_clip(p, name), cx, cy, rot, flip_v=sy < 0, opacity=opacity)

    def overridden(self, layers, overrides):
        """A component's layers with an instance's text overrides (by the target layer's id)."""
        by = {o["target"][-1]: o for o in overrides if o.get("target")}

        def fix(ls):
            out = []
            for l in ls:
                o = by.get(l.get("id"))
                if o:
                    l = dict(l)
                    if "text" in o:
                        l["text"] = o["text"]
                    if o.get("inlines"):
                        l["inlines"] = o["inlines"]
                if l.get("layers"):
                    l = dict(l, layers=fix(l["layers"]))
                out.append(l)
            return out
        return fix(layers)

    # text
    def text(self, l, m, name, opacity):
        st = dict(l.get("textStyle") or {})
        inl = l.get("inlines") or []
        if inl:
            st.update({k: v for k, v in inl[0].items() if k != "range"})
        font = st.get("font") or l.get("font")
        px = float(st.get("size") or l.get("fontSize") or DEFAULT_FONT_PX)
        col = self.colour(st if ("color" in st or "colorId" in st) else {"color": l.get("fill", "0"), "colorId": l.get("fillId")})
        rot, sx, sy = decompose(m)
        em = px * abs(sx)                                  # canvas px
        unit = textlayout.PX_PER_FONT_UNIT * self.ch / 1080
        w, h = l.get("size") or (0, 0)
        to1080 = 1080 / self.ch
        spec = {"content": l.get("text", ""), "font_path": font_path(font), "size": em / unit, "color": col[:3],
                "fill": True, "stroke_on": False, "letter_spacing": float(st.get("kerning", l.get("kerning", 0)) or 0) / px,
                "line_spacing": (float(st["lineHeight"]) / px - line_height(font_path(font))) if st.get("lineHeight") else 0.0,
                "italic_deg": 0,
                "align": ALIGNS.get(st.get("align", l.get("align", 0)), "left"),
                "valign": VALIGNS.get(st.get("valign", l.get("valign", 0)), "top"),
                "box_w": round(w * abs(sx) * to1080, 2), "box_h": round(h * abs(sy) * to1080, 2)}
        if len(inl) > 1:
            spec["styles"] = [{"range": s.get("range"), "size": float(s.get("size", px)) * abs(sx) / unit,
                               "color": self.colour(s)[:3] if ("color" in s or "colorId" in s) else col[:3],
                               "font_path": font_path(s.get("font") or font)} for s in inl]
        sh = next((s for s in l.get("shadows") or [] if float(s.get("opacity", 1)) > 0 and s.get("enabled", True)), None)
        if sh:
            c = self.colour(sh)
            c[3] *= float(sh.get("opacity", 1))
            spec.update(shadow_on=True, shadow_color=c, shadow_x=float(sh.get("x", 0)) * abs(sx) * to1080,
                        shadow_y=float(sh.get("y", 0)) * abs(sx) * to1080, shadow_blur=float(sh.get("radius", 0)) * abs(sx) * to1080)
        cx, cy = apply(m, w / 2, h / 2)
        c = {"type": "text", "name": spec["content"][:20] or name, "text": spec}
        self.place(c, cx, cy, rot, flip_v=sy < 0, opacity=opacity * col[3])

    # SVG
    def svg_layer(self, l, parent, name):
        """Layer l (with all inside it) as one SVG picture over the whole canvas."""
        if not self.media_dir:
            raise Unsupported("svg")
        body = SvgWriter(self).layer(l, parent)
        if not body:
            return
        text = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.cw}" height="{self.ch}" '
                f'viewBox="0 0 {self.cw} {self.ch}">{body}</svg>')
        d = os.path.join(self.media_dir, SVG_FOLDER)
        os.makedirs(d, exist_ok=True)
        stem = re.sub(r'[\\/:*?"<>|]+', "_", f"{frame_name(self.frame)}-{name}")[:60]
        path = os.path.join(d, f"{stem}-{hashlib.sha1(text.encode('utf-8')).hexdigest()[:8]}.svg").replace("\\", "/")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        c = {"type": "image", "name": name, "media": {"path": path, "width": self.cw, "height": self.ch}}
        self.place(c, self.cw / 2, self.ch / 2)

    def build(self):
        self.background()
        top = (self.k, 0.0, 0.0, 0.0, self.k, 0.0)        # (frame px -> canvas px; the frame's own place left out)
        for l in self.frame.get("layers") or []:
            self.layer(l, top)
        return self.clips


class SvgWriter:
    """Layers as SVG elements in canvas px (for what KiaseCut's own layers cannot be)."""

    def __init__(self, b):
        self.b = b
        self.n = 0

    def _id(self):
        self.n += 1
        return f"l{self.n}"

    def paint(self, l, defs):
        shown = [f for f in fills_of(l) if f.get("enabled", True) is not False]
        if not shown or l.get("open"):
            return 'fill="none"'
        f = shown[-1]
        if "gradient" in f:
            g = f["gradient"]
            gid = self._id()
            w, h = l.get("size") or (1, 1)
            stops = "".join(f'<stop offset="{float(s.get("pos", 0))}" stop-color="{_hex(self.b.colour(s))}" '
                            f'stop-opacity="{self.b.colour(s)[3]:.4f}"/>' for s in g.get("stops", []))
            fx, fy = g.get("from", [0.5, 0]); tx, ty = g.get("to", [0.5, 1])
            if g.get("type", 0) == 1:
                r = math.hypot((tx - fx) * w, (ty - fy) * h)
                defs.append(f'<radialGradient id="{gid}" gradientUnits="userSpaceOnUse" cx="{fx * w}" cy="{fy * h}" r="{r}">'
                            f'{stops}</radialGradient>')
            elif g.get("type", 0) == 0:
                defs.append(f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{fx * w}" y1="{fy * h}" '
                            f'x2="{tx * w}" y2="{ty * h}">{stops}</linearGradient>')
            else:
                raise Unsupported("gradient")
            return f'fill="url(#{gid})"'
        if "image" in f:
            raise Unsupported("image fill")
        c = self.b.colour(f)
        return f'fill="{_hex(c)}" fill-opacity="{c[3]:.4f}"'

    def stroke(self, l):
        b = next((x for x in reversed(borders_of(l)) if x.get("enabled", True) is not False), None)
        if not b:
            return ""
        c = self.b.colour(b)
        return f' stroke="{_hex(c)}" stroke-opacity="{c[3]:.4f}" stroke-width="{float(b.get("thickness", 1))}"'

    def d(self, l):
        """The SVG path of a path-like layer in its own px."""
        kind = l.get("_t")
        if kind == "SHAPE":
            return _joined(self, l)
        return " ".join(_svg_d(sub) for sub in subpaths(l))

    def element(self, l, defs):
        if l.get("visible") is False or l.get("hidden"):
            return ""
        kind = l.get("_t")
        m = matrix(l)
        tf = f'transform="matrix({m[0]} {m[3]} {m[1]} {m[4]} {m[2]} {m[5]})"'
        op = f' opacity="{float(l["opacity"])}"' if "opacity" in l else ""
        if kind in ("GROUP", "FRAME", "COMPONENT", "INSTANCE"):
            kids = l.get("layers") or []
            if kind == "INSTANCE":
                comp = self.b.doc["components"].get(l.get("componentId"))
                if comp is None:
                    raise Unsupported("instance")
                kids = self.b.overridden(comp.get("layers") or [], l.get("overrides") or [])
            inner, clip = [], None
            if kind in ("FRAME", "COMPONENT") and fills_of(l):
                w, h = l.get("size") or (0, 0)
                inner.append(f'<path d="M0 0H{w}V{h}H0Z" {self.paint(l, defs)}/>')
            for ch in kids:
                if ch.get("mask"):                   # (masks what comes after it in the group)
                    cid = self._id()
                    cm = matrix(ch)
                    defs.append(f'<clipPath id="{cid}"><path clip-rule="evenodd" d="{_moved_d(self.d(ch), cm)}"/></clipPath>')
                    clip = cid
                    continue
                if ch.get("breakMask"):
                    clip = None
                e = self.element(ch, defs)
                inner.append(f'<g clip-path="url(#{clip})">{e}</g>' if clip and e else e)
            if kind in ("FRAME", "COMPONENT") and l.get("clipContent"):
                w, h = l.get("size") or (0, 0)
                cid = self._id()
                defs.append(f'<clipPath id="{cid}"><path d="M0 0H{w}V{h}H0Z"/></clipPath>')
                return f'<g {tf}{op} clip-path="url(#{cid})">{"".join(inner)}</g>'
            return f'<g {tf}{op}>{"".join(inner)}</g>'
        if kind == "TEXT":
            return self.text(l, tf, op)
        if kind == "SHAPE":
            return f'<path {tf}{op} fill-rule="evenodd" d="{_joined(self, l)}" {self.paint(l, defs)}{self.stroke(l)}/>'
        return f'<path {tf}{op} d="{self.d(l)}" {self.paint(l, defs)}{self.stroke(l)}/>'

    def text(self, l, tf, op):
        st = dict(l.get("textStyle") or {})
        for s in (l.get("inlines") or [])[:1]:
            st.update({k: v for k, v in s.items() if k != "range"})
        px = float(st.get("size") or l.get("fontSize") or DEFAULT_FONT_PX)
        c = self.b.colour(st if ("color" in st or "colorId" in st) else {"color": l.get("fill", "0")})
        w, _h = l.get("size") or (0, 0)
        anchor, x = {"right": ("end", w), "center": ("middle", w / 2)}.get(ALIGNS.get(st.get("align", 0)), ("start", 0))
        lh = float(st.get("lineHeight") or px * 1.2)
        lines = "".join(f'<tspan x="{x}" dy="{lh if i else px}">{_esc(t)}</tspan>'
                        for i, t in enumerate(str(l.get("text", "")).split("\n")))
        return (f'<text {tf}{op} font-family="{_esc(st.get("font") or l.get("font") or "sans-serif")}" font-size="{px}" '
                f'fill="{_hex(c)}" fill-opacity="{c[3]:.4f}" text-anchor="{anchor}">{lines}</text>')

    def layer(self, l, parent):
        defs = []
        e = self.element(l, defs)
        m = parent
        return (f'<defs>{"".join(defs)}</defs>' if defs else "") + \
            f'<g transform="matrix({m[0]} {m[3]} {m[1]} {m[4]} {m[2]} {m[5]})">{e}</g>'


def _joined(w, l):
    """One path d of all the outlines in a SHAPE (in its px)."""
    return " ".join(_moved_d(w.d(ch), matrix(ch)) for ch in l.get("layers") or [] if ch.get("visible") is not False)


def _moved_d(d, m):
    """A path d of M / L / C / H / V / Z (absolute) moved by matrix m."""
    out, x, y = [], 0.0, 0.0
    for cmd, args in re.findall(r"([MLCHVZ])([^MLCHVZ]*)", d):
        nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?(?:e-?\d+)?", args)]
        if cmd in "MLC":
            pairs = []
            for i in range(0, len(nums) - 1, 2):
                x, y = nums[i], nums[i + 1]
                pairs.append("%.3f %.3f" % apply(m, x, y))
            if cmd == "C":
                out.append("C" + " ".join(pairs))
            else:
                out += [f"{cmd if i == 0 else 'L'}{q}" for i, q in enumerate(pairs)]
        elif cmd == "H":
            x = nums[0]
            out.append("L%.3f %.3f" % apply(m, x, y))
        elif cmd == "V":
            y = nums[0]
            out.append("L%.3f %.3f" % apply(m, x, y))
        else:
            out.append("Z")
    return "".join(out)


def _svg_d(sub):
    """SVG path d of one outline of subpaths()."""
    nodes = sub["nodes"]
    out = ["M%.3f %.3f" % (nodes[0][0], nodes[0][1])]
    pairs = list(zip(nodes, nodes[1:])) + ([(nodes[-1], nodes[0])] if sub["closed"] else [])
    for a, b in pairs:
        if any(a[4:6]) or any(b[2:4]):
            out.append("C%.3f %.3f %.3f %.3f %.3f %.3f" % (a[0] + a[4], a[1] + a[5], b[0] + b[2], b[1] + b[3], b[0], b[1]))
        else:
            out.append("L%.3f %.3f" % (b[0], b[1]))
    return "".join(out) + ("Z" if sub["closed"] else "")


def _hex(c):
    return "#" + "".join(f"{round(v * 255):02x}" for v in c[:3])


def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


# -- components --------------------------------------------------------------------------------------------------------
def scale_for(frame, size):
    """How much a frame is scaled down to fit a canvas of size (w, h) (never up)."""
    fw, fh = frame.get("size") or (1920, 1080)
    return min(1.0, size[0] / max(fw, 1), size[1] / max(fh, 1))


def add_component(root, doc, frame, media_dir=None, k=None):
    """A static component (靜態元件) of a frame of doc, in root's compounds (the one made of the same frame before is used
    again). Returns (its id, warnings); Unsupported when the frame cannot be made."""
    src = {"file": doc["path"], "frame": frame.get("id")}
    comps = root.setdefault("compounds", {})
    for kid, comp in comps.items():
        if comp.get("lunacy") == src:
            return kid, []
    b = Builder(doc, frame, scale_for(frame, (root.get("width", 1920), root.get("height", 1080))) if k is None else k,
                media_dir)
    clips = b.build()
    tracks = [{"id": f"t{i}", "kind": "video", "name": c["name"], "clips": [c]} for i, c in enumerate(clips)] or \
        [{"id": "t0", "kind": "video", "name": "V1", "clips": []}]
    comp = {"name": frame_name(frame), "width": b.cw, "height": b.ch, "duration_us": US, "tracks": tracks,
            "static": True, "component": True, "params": [], "lunacy": src}
    edit.flatten_static(comp, float(root.get("fps") or 30.0))
    kid = project.new_compound_id(root)
    comps[kid] = comp
    return kid, b.warnings


def import_file(root, doc, media_dir=None):
    """匯入 Lunacy: every frame of a .free file (its path, or read()'s doc) as a static component of root. Returns ([ids],
    warnings)."""
    doc = read(doc) if isinstance(doc, str) else doc
    ids, warnings = [], []
    for f in doc["frames"]:
        if f.get("_t") != "FRAME":
            continue
        try:
            kid, w = add_component(root, doc, f, media_dir)
        except Unsupported as e:
            warnings.append(tr("「{name}」有畫不出來的內容（{what}），沒有匯入").format(name=frame_name(f), what=e))
            continue
        ids.append(kid)
        warnings += w
    project.link(root)
    if media_dir:
        assets.restore_project(root, media_dir)
    return ids, warnings


# -- swapping exported pictures -------------------------------------------------------------------------------------
def find_files(roots):
    """Every .free file under the folders roots."""
    out = []
    for r in roots:
        for base, _dirs, files in os.walk(r):
            out += [os.path.join(base, f).replace("\\", "/") for f in files if f.lower().endswith(EXT)]
    return sorted(set(out))


def _picture_size(c):
    m = c.get("media") or {}
    if m.get("width") and m.get("height"):
        return m["width"], m["height"]
    try:
        from PIL import Image
        with Image.open(m["path"]) as im:
            return im.size
    except (OSError, KeyError, ValueError):
        return None


def match(c, frames):
    """(doc, frame) a picture clip was exported from: same name (no "@2x" suffix) and shape, the nearest .free file to the
    picture first. frames: [(doc, frame), ...]."""
    path = (c.get("media") or {}).get("path") or ""
    stem = SUFFIX.sub("", os.path.splitext(os.path.basename(path))[0]).strip().lower()
    size = _picture_size(c)
    if not stem or not size:
        return None
    want = size[0] / max(size[1], 1)
    hits = [(d, f) for d, f in frames if f.get("_t") == "FRAME" and frame_name(f).strip().lower() == stem
            and abs((f["size"][0] / max(f["size"][1], 1)) / want - 1) <= ASPECT_TOL]

    def near(hit):
        folder = os.path.dirname(hit[0]["path"])
        here = os.path.dirname(path.replace("\\", "/"))
        return 0 if here == folder else 1 if here.startswith(folder + "/") or folder.startswith(here + "/") else 2
    hits.sort(key=near)
    return hits[0] if hits else None


def swap_pictures(root, media_dir, roots):
    """Every picture clip of root exported from a frame of a .free file under roots becomes a clip of that frame's static
    component (same place, timing, effects). Returns (how many, warnings)."""
    frames = []
    for p in find_files(roots):
        try:
            doc = read(p)
        except (OSError, ValueError, KeyError, zipfile.BadZipFile):
            continue
        frames += [(doc, f) for f in doc["frames"]]
    made, warnings, failed, n = {}, [], set(), 0
    for c in list(project.all_clips(root)):          # (components are added on the way)
        if c.get("type") != "image" or c.get("asset") or not c.get("media"):
            continue
        hit = match(c, frames)
        if not hit:
            continue
        doc, f = hit
        key = (doc["path"], f.get("id"))
        if key in failed:
            continue
        if key not in made:
            try:
                kid, w = add_component(root, doc, f, media_dir)
            except Unsupported as e:
                failed.add(key)
                warnings.append(tr("「{name}」有畫不出來的內容（{what}），保留原本的圖片").format(name=frame_name(f), what=e))
                continue
            made[key] = kid
            warnings += w
        kid = made[key]
        for k in ("media", "asset", "place", "crop"):
            c.pop(k, None)
        c.update(type="compound", compound_id=kid, compound=root["compounds"][kid])
        n += 1
    project.link(root)
    if media_dir:
        assets.restore_project(root, media_dir)
    return n, warnings
