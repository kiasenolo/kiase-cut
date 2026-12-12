"""Parameter handles on a selected shape (a built-in asset clip) on the preview's canvas, as Lunacy has them.

Besides the frame's handles, round handles sit on the shape itself, drawn as the preview's own (the 圓角 handles':
white, blue while dragged); dragging one changes a parameter of the shape
(assets.FIELDS), shown live (paramsLive, group "asset") and one edit on release (paramsCommitted: one undo step; a
keyframed parameter gets its key at the playhead, as an edit in the inspector does). While the pointer is over one, or
drags it, the value is written beside it as the preview writes its own while dragging (圓角, the angle), named as the inspector names the field (assets.FIELD_INFO, tr()).

- 橢圓 (ellipse): 弧掃 (arc_sweep) at the arc's end on the outer rim - turned about the centre, back past the start it
  goes below 0 (an anticlockwise arc); 開始 (arc_start) on the start edge - turned about the centre; 比例 (ratio) on the
  inner rim - towards / away from the centre: a hole (a ring).
- 星形 (star): 內徑 (inner) on an inner corner - towards / away from the centre; 角數 (points) on the tip after the top one -
  turned about the centre (the closer to the top, the more points); 圓角 (radius) on the top tip - along it to the centre.
- 多邊形 (polygon): 邊數 (sides) on the corner after the top one, as 角數.
- 矩形 (rect): 圓角 (radius) inside each corner, all four the same radius.

Shift snaps angles to 15° and ratios to 5 %. A handle on the outline sits a little inside it, off the frame's own
handles (those are hit first); the frame's handles and the rest stay as they were. The handles work in the clip's own
frame: through its group's canvas (a clip inside moved, turned or unevenly scaled groups, booleans too: the preview's
lifted box, _in_box) the mouse is taken back into it, so they follow the shape however it shows. None show while the pen,
the shape tool or masks are being edited, for a locked clip, or when the shape is too small on screen."""
import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor

from .. import assets
from ..i18n import tr

PRESSED = "#5881fe"                   # (a handle held: as the preview's 圓角 handles)
FAMILIES = ("ellipse", "star", "polygon", "rect")
INSET_PX = 12                         # screen px a handle on the outline sits inside it
FLOOR_PX = 14                         # screen px a radius / ratio handle keeps from its corner / the centre at 0
MIN_PX = 100                          # a shape smaller than this on screen (its short side) shows none: a press in it moves it
                                      # (at 45 px a third of a circle's inside started a drag of a handle)
FIELDS = {"sweep": "arc_sweep", "start": "arc_start", "ratio": "ratio", "inner": "inner", "count": "points",
          "sides": "sides", "sradius": "radius", "radius0": "radius", "radius1": "radius", "radius2": "radius",
          "radius3": "radius"}
RECT_SIGNS = ((-1, -1), (1, -1), (1, 1), (-1, 1))


def fmt(v, whole=False):
    """A value as the label shows it: whole numbers plain, else one decimal ("-92.5", "6.4", "40")."""
    if whole:
        return str(int(round(v)))
    return f"{v:.1f}".rstrip("0").rstrip(".") if abs(v) >= 0.05 else "0"


def label(field, v):
    """The label of a handle: the inspector's name of the field with its value - "弧掃 -92.5%", "開始 6.4°", "角數 5"."""
    if field == "radius":
        return tr("圓角 {v}").format(v=fmt(v))
    name = tr(assets.FIELD_INFO[field][0], "node")                 # (as the inspector names it)
    unit = ""
    for u in ("%", "°"):
        if name.endswith(" " + u):
            name, unit = name[:-len(u) - 1], u
    return f"{name} {fmt(v, field in ('points', 'sides'))}{unit}"


def _star_frame(n, inner, w, h):
    """(unit -> local, local -> unit) of a star's (inner) or polygon's (None) points fitted into w x h (assets._fit),
    local: the clip's own frame (centre origin, y down)."""
    pts = assets._star_points(n, inner)
    xs, ys = [x for x, _ in pts], [y for _, y in pts]
    x0, y0 = min(xs), min(ys)
    lx, ly = (max(xs) - x0) or 1, (max(ys) - y0) or 1
    to = lambda ux, uy: QPointF((ux - x0) / lx * w - w / 2, (uy - y0) / ly * h - h / 2)     # noqa: E731
    back = lambda q: ((q.x() + w / 2) / max(w, 1e-9) * lx + x0, (q.y() + h / 2) / max(h, 1e-9) * ly + y0)  # noqa: E731
    return to, back


def _polar(deg, r=1.0):
    return r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg))


def _wrap(a):
    return (a + 180.0) % 360.0 - 180.0


def _clamp(v, lo, hi):
    return min(max(v, lo), hi)


def _soft(field):
    info = assets.FIELD_INFO[field]
    return info[2], info[3]


class ShapeHandlesMixin:
    """The handles of Preview (preview.py): shape_handles(), what a press, a drag, a hover and painting do with them."""
    shape_hover = None                # (clip id, handle key) under the pointer: its label shows

    def _shape_params(self, box):
        """assets.at() of box's shape if it has handles now, else None."""
        c = box.clip if box is not None else None
        a = c.get("asset") if c else None
        if (not a or a.get("family") not in FAMILIES or getattr(box, "group", False) or getattr(box, "locked", False)
                or getattr(box, "followed", False) or self.pen is not None or self.shape_tool is not None or self.mask_mode
                or self.multi()):
            return None
        if min(box.w, box.h) / box.local_k(self._k()) < MIN_PX:
            return None
        return assets.at(a, box.t)

    def shape_handles(self, box, k):
        """[(key, canvas point)] of box's parameter handles (box: in its group's canvas, unlift(); k there), [] if none."""
        q = self._shape_params(box)
        if q is None:
            return []
        w, h = box.bw, box.bh
        xf = box.xf()
        centre = xf.map(QPointF(0, 0))
        fam = q["family"]
        sc = max(min(abs(box.s), abs(box.sy)), 1e-6)

        def inset(local, o=None):                     # (moved in towards o - the centre - on the canvas)
            pt, c = xf.map(local), (centre if o is None else o)
            v = c - pt
            n = math.hypot(v.x(), v.y())
            return pt + v / n * min(INSET_PX * k, n / 2) if n > 1e-9 else pt

        out = []
        if fam == "ellipse":
            rx, ry = w / 2, h / 2
            start, sweep, kk = q["arc_start"], q["arc_sweep"] * 3.6, q["ratio"] / 100
            at = lambda a, s: QPointF(rx * s * math.cos(math.radians(a)), ry * s * math.sin(math.radians(a)))   # noqa: E731
            out.append(("sweep", inset(at(start + sweep, 1.0))))
            out.append(("start", xf.map(at(start, (1 + kk) / 2))))
            mid = start + sweep / 2
            v = xf.map(at(mid, 1.0)) - centre                                # (kk of the way out: off the centre and the rim)
            n = math.hypot(v.x(), v.y())
            out.append(("ratio", centre + v * _clamp(kk, min(FLOOR_PX * k / n, 0.5), max(1 - INSET_PX * k / n, 0.5))
                        if n > 1e-9 else centre))
        elif fam in ("star", "polygon"):
            n = q["points"] if fam == "star" else q["sides"]
            inner = q["inner"] / 100 if fam == "star" else None
            to, _ = _star_frame(n, inner, w, h)
            o = to(0.0, 0.0)
            oc = xf.map(o)
            if fam == "star":
                out.append(("inner", xf.map(to(*_polar(-90 + 180 / n, inner)))))
                out.append(("count", inset(to(*_polar(-90 + 360 / n)), oc)))
                tip, d = self._star_tip(q, w, h)
                u = o - tip
                un = math.hypot(u.x(), u.y()) or 1e-9
                along = min(max(d, FLOOR_PX * k / sc), un * 0.9)
                out.append(("sradius", xf.map(tip + u / un * along)))
            else:
                out.append(("sides", inset(to(*_polar(-90 + 360 / n)), oc)))
        elif fam == "rect":
            r = min(q["radius"], w / 2, h / 2)
            ins = min(max(r, FLOOR_PX * k / sc), min(w, h) / 2)
            for i, (sx, sy) in enumerate(RECT_SIGNS):
                out.append((f"radius{i}", xf.map(QPointF(sx * (w / 2 - ins), sy * (h / 2 - ins)))))
        return out

    @staticmethod
    def _star_tip(q, w, h):
        """(the top tip, local; how far in from it the rounding of radius px reaches, local px) of a star."""
        n, inner = q["points"], q["inner"] / 100
        to, _ = _star_frame(n, inner, w, h)
        tip, a, b = to(*_polar(-90)), to(*_polar(-90 - 180 / n, inner)), to(*_polar(-90 + 180 / n, inner))
        half = ShapeHandlesMixin._half(tip, a, b)
        s = math.sin(half)
        return tip, (q["radius"] * (1 - s) / s if s > 1e-6 else 0.0)

    @staticmethod
    def _half(tip, a, b):
        """Half the angle of the corner at tip between a and b (radians)."""
        ux, uy, vx, vy = a.x() - tip.x(), a.y() - tip.y(), b.x() - tip.x(), b.y() - tip.y()
        la, lb = math.hypot(ux, uy) or 1e-9, math.hypot(vx, vy) or 1e-9
        return math.acos(_clamp((ux * vx + uy * vy) / (la * lb), -1.0, 1.0)) / 2

    def shape_handle_hit(self, box, m, k):
        """The key of the parameter handle under canvas point m (box, m, k in its group's canvas), the nearest of those
        there; None."""
        near = [(math.hypot(pt.x() - m.x(), pt.y() - m.y()), i, key) for i, (key, pt) in enumerate(self.shape_handles(box, k))
                if self._near(pt, m, k)]
        return min(near)[2] if near else None

    def shape_drag(self, box, key, m, k):
        """What a drag of handle key from canvas point m (box's group's canvas, k there) keeps: the values it started from,
        and for a handle moved towards / away from something, how far it was (d0) and the nearest / furthest it shows
        (floor, ceil: it stays off the centre, a corner, the rim), all in that handle's own measure (_measure)."""
        q = self._shape_params(box)
        inv, _ = box.xf().inverted()
        p = inv.map(m)
        d = {"kind": "shapeparam", "handle": key, "q0": q, "p0": p}
        w, h = box.bw, box.bh
        sc = max(min(abs(box.s), abs(box.sy)), 1e-6)
        if key in ("sweep", "start"):
            a = self._ellipse_angle(box, p)
            d["last"] = a
            d["acc"] = q["arc_start"] + (q["arc_sweep"] * 3.6 if key == "sweep" else 0.0)
            return d
        if key == "ratio":
            mid = q["arc_start"] + q["arc_sweep"] * 1.8
            xf = box.xf()
            v = xf.map(QPointF(w / 2 * math.cos(math.radians(mid)), h / 2 * math.sin(math.radians(mid)))) - xf.map(QPointF(0, 0))
            n = math.hypot(v.x(), v.y()) or 1e-9
            d0, floor, ceil = q["ratio"] / 100, min(FLOOR_PX * k / n, 0.5), max(1 - INSET_PX * k / n, 0.5)
        elif key == "inner":
            d0, floor, ceil = q["inner"] / 100, 0.0, math.inf
        elif key == "sradius":
            tip, d0 = self._star_tip(q, w, h)
            to, _ = _star_frame(q["points"], q["inner"] / 100, w, h)
            u = to(0.0, 0.0) - tip
            floor, ceil = FLOOR_PX * k / sc, math.hypot(u.x(), u.y()) * 0.9
        elif key.startswith("radius"):
            d0, floor, ceil = min(q["radius"], w / 2, h / 2), FLOOR_PX * k / sc, min(w, h) / 2
        else:
            return d
        shown = _clamp(d0, floor, ceil)
        d.update(d0=d0, floor=floor, ceil=ceil, off=self._measure(box, key, q, p) - shown)
        return d

    def _measure(self, box, key, q, p):
        """How far local point p is along handle key's way: ratio / inner as a fraction of the radius, a star's 圓角 the
        local px in from its top tip, a rectangle's in from its corner."""
        w, h = box.bw, box.bh
        if key == "ratio":
            return self._ellipse_rho(box, p)
        if key == "inner":
            _, back = _star_frame(q["points"], q["inner"] / 100, w, h)
            return math.hypot(*back(p))
        if key == "sradius":
            tip, _ = self._star_tip(q, w, h)
            to, _ = _star_frame(q["points"], q["inner"] / 100, w, h)
            u = to(0.0, 0.0) - tip
            un = math.hypot(u.x(), u.y()) or 1e-9
            return ((p.x() - tip.x()) * u.x() + (p.y() - tip.y()) * u.y()) / un
        sx, sy = RECT_SIGNS[int(key[-1])]
        return ((w / 2 - sx * p.x()) + (h / 2 - sy * p.y())) / 2

    @staticmethod
    def _reach(d, target):
        """What a handle shown no nearer than floor and no further than ceil stands for with the mouse at target: where the
        mouse is, between them; below floor (above ceil) from what it was at the press to 0 (on outwards), so it neither
        jumps when taken hold of nor lags the mouse once past them."""
        floor, ceil, d0 = d["floor"], d["ceil"], d["d0"]
        if target < floor:
            return min(d0, floor) * max(target, 0.0) / floor if floor > 0 else max(target, 0.0)
        if target > ceil:
            return max(d0, ceil) + target - ceil
        return target

    @staticmethod
    def _ellipse_angle(box, p):
        return math.degrees(math.atan2(p.y() / max(box.bh / 2, 1e-9), p.x() / max(box.bw / 2, 1e-9)))

    @staticmethod
    def _ellipse_rho(box, p):
        return math.hypot(p.x() / max(box.bw / 2, 1e-9), p.y() / max(box.bh / 2, 1e-9))

    def shape_handle_values(self, box, d, m, mods):
        """("asset", {field: value}) of dragging handle d["handle"] to canvas point m (in box's group's canvas)."""
        key, q = d["handle"], d["q0"]
        snap = bool(mods & Qt.ShiftModifier)
        inv, _ = box.xf().inverted()
        p = inv.map(m)
        field = FIELDS[key]
        w, h = box.bw, box.bh
        if key in ("sweep", "start"):
            a = self._ellipse_angle(box, p)
            d["acc"] += _wrap(a - d["last"])
            d["last"] = a
            if key == "sweep":
                start = q["arc_start"]
                d["acc"] = _clamp(d["acc"], start - 360.0, start + 360.0)
                deg = d["acc"] - start
                if snap:
                    deg = round(deg / 15) * 15
                return "asset", {field: round(_clamp(deg / 3.6, -100.0, 100.0), 1)}
            v = d["acc"]
            if snap:
                v = round(v / 15) * 15
            while v > 360:
                v -= 360
            while v < -360:
                v += 360
            return "asset", {field: round(v, 1)}
        if key in ("ratio", "inner"):
            v = self._reach(d, self._measure(box, key, q, p) - d["off"]) * 100
            return "asset", {field: self._ratio(v, field, snap, q[field])}
        if key in ("count", "sides"):
            n0 = q[field]
            _, back = _star_frame(n0, q["inner"] / 100 if key == "count" else None, w, h)
            ux, uy = back(p)
            turn = (math.degrees(math.atan2(uy, ux)) + 90) % 360          # (clockwise from the top)
            lo, hi = _soft(field)
            lo, hi = min(lo, n0), max(hi, n0)                             # (a value typed past the slider's range is not cut to it)
            n = hi if turn < 1e-6 else round(360 / turn)
            return "asset", {field: int(_clamp(n, lo, hi))}
        dist = self._reach(d, self._measure(box, key, q, p) - d["off"])
        if key == "sradius":
            tip, _ = self._star_tip(q, w, h)
            to, _ = _star_frame(q["points"], q["inner"] / 100, w, h)
            n = q["points"]
            s = math.sin(self._half(tip, to(*_polar(-90 - 180 / n, q["inner"] / 100)), to(*_polar(-90 + 180 / n, q["inner"] / 100))))
            r = dist * s / (1 - s) if s < 1 - 1e-6 else dist
            return "asset", {field: round(_clamp(r, 0.0, min(w, h) / 2), 1)}
        return "asset", {field: round(_clamp(dist, 0.0, min(w, h) / 2), 1)}        # 矩形 圓角: how far in from its corner

    @staticmethod
    def _ratio(v, field, snap, now=None):
        if snap:
            v = round(v / 5) * 5
        lo, hi = _soft(field)
        if now is not None:                                               # (a value typed past the slider's range is not cut to it)
            lo, hi = min(lo, now), max(hi, now)
        return round(_clamp(v, lo, hi), 1)

    def paint_shape_handles(self, p, box, k):
        """The handles of the selected shape (box: the live one, lifted or not) and, over the one hovered or dragged, its
        label."""
        lb, lk = (box, k) if box.pxf is None else (self._unlifted(box), box.local_k(k))
        hs = self.shape_handles(lb, lk)
        if not hs:
            return
        dragged = self.drag["handle"] if self.drag and self.drag.get("kind") == "shapeparam" else None
        hover = self.shape_hover[1] if self.shape_hover and self.shape_hover[0] == box.clip["id"] else None
        shown = dragged or hover
        q = assets.at(box.clip["asset"], box.t)
        tag = None
        for key, pt in hs:
            pt = box.cmap(pt)
            self._handle(p, pt, k, round_=True, color=PRESSED if key == dragged else "#ffffff")
            if key == shown:
                tag = pt, label(FIELDS[key], q[FIELDS[key]])
        if tag is not None:                                             # (over the handles)
            self._paint_shape_label(p, *tag, k)
        p.setBrush(Qt.NoBrush)

    @staticmethod
    def _unlifted(box):
        from ..canvasgeo import unlift
        return unlift(box)

    @staticmethod
    def _paint_shape_label(p, pt, text, k):
        """The value beside the handle at pt, as the preview writes 圓角 or the angle while dragging."""
        f = p.font()
        f.setPixelSize(max(1, round(14 * k)))
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        p.drawText(pt + QPointF(12 * k, -8 * k), text)
