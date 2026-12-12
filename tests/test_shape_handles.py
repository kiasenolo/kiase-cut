"""Lunacy's parameter handles on a selected shape on the preview's canvas (shapehandles.py), driven by mouse events:

- 橢圓: 弧掃 turns about the centre (below 0 when dragged back past the start), 開始 turns, 比例 makes a hole;
- 星形: 內徑, 角數 (whole, kept to its range), 圓角; 多邊形: 邊數; 矩形: 圓角 from each corner;
- Shift snaps angles to 15° and ratios to 5 %; values stay in their ranges;
- the same inside a moved, turned and unevenly scaled group (a boolean one too): the handles are where the shape shows;
- one drag is one edit (one undo step), a keyframed parameter gets its key at the playhead;
- the label beside the handle under the pointer says the value, in the interface's language;
- the frame's handles are hit first; none while masks are edited or on a locked clip."""
import copy
import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("KIASECUT_PREVIEW_GL", "0")

from PySide6.QtCore import QSettings  # noqa: E402
QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, tempfile.mkdtemp())
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tempfile.mkdtemp())

from PySide6.QtCore import QPointF, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import assets, curves, edit, i18n, project  # noqa: E402
from kiasecut.ui import shapehandles  # noqa: E402
from kiasecut.ui.preview import Preview, unlift  # noqa: E402
from test_edit import S, clip  # noqa: E402
from test_path_edit_in_groups import mouse  # noqa: E402
from test_live_sync import Base  # noqa: E402

APP = QApplication.instance() or QApplication([])
W, H = 1920, 1080
SHIFT = Qt.ShiftModifier


def shape(cid, key, x=0.0, y=0.0, w=400, h=400, **params):
    c = clip(cid, 0, 2 * S)
    a = assets.make(assets.get(key), "#ff8a3d", "#000000", W, H)
    a.update(w=w, h=h, **params)
    c["asset"], c["media"] = a, {"path": "/none.svg", "width": w, "height": h}
    c["transform"].update(x=x, y=y)
    return c


def scene(*clips):
    pr = project.new()
    pr.update(width=W, height=H, fps=30, duration_us=2 * S)
    pr["tracks"] = [{"id": f"t{i}", "kind": "video", "name": "v", "clips": [c]} for i, c in enumerate(clips)]
    project.refresh_duration(pr)
    return project.link(pr)


def apply(pr, last, t=None):
    cid, g, vals = last
    for k, v in vals.items():
        edit.set_param(pr, cid, g, k, v, t)


class Handles(unittest.TestCase):
    T = 0

    def setUp(self):
        self.pv = Preview()
        self.pv.resize(960, 540)
        self.pv.show()
        self.got, self.live = [], []
        self.pv.paramsCommitted.connect(lambda cid, g, vals: self.got.append((cid, g, copy.deepcopy(vals))))
        self.pv.paramsLive.connect(lambda cid, g, vals: self.live.append((cid, g, copy.deepcopy(vals))))

    def tearDown(self):
        self.pv.close()
        i18n.set_language(i18n.SOURCE)

    def use(self, pr, sel):
        self.p, self.sel = pr, sel
        self.pv.set_scene(pr, self.T, sel)

    def box(self):
        self.pv.set_scene(self.p, self.T, self.sel)
        b = self.pv.selected_box()
        self.assertIsNotNone(b)
        return b

    def handles(self):
        """{key: canvas point} of the selected shape's handles, where they show (through its groups)."""
        b = self.box()
        return {key: b.cmap(pt) for key, pt in self.pv.shape_handles(unlift(b), b.local_k(self.pv._k()))}

    def local(self, x, y):
        """A point of the selected clip's own frame (centre origin, clip px) where it shows on the canvas."""
        return self.box().cxf().map(QPointF(x, y))

    def ellipse_pt(self, deg, s=1.0):
        b = self.box()
        return self.local(b.bw / 2 * s * math.cos(math.radians(deg)), b.bh / 2 * s * math.sin(math.radians(deg)))

    def unit_pt(self, ux, uy):
        """A point of the selected star's / polygon's unit circle (assets._star_points) on the canvas."""
        b = self.box()
        q = assets.at(b.clip["asset"], b.t)
        n, inner = (q["points"], q["inner"] / 100) if q["family"] == "star" else (q["sides"], None)
        to, _ = shapehandles._star_frame(n, inner, b.bw, b.bh)
        return b.cxf().map(to(ux, uy))

    def drag(self, key, path, mods=Qt.NoModifier):
        """Press on handle key, move through the points of path (with mods), let go at the last; the one edit it made."""
        a = self.handles()[key]
        mouse(self.pv, "press", a)
        self.assertEqual(self.pv.drag["kind"], "shapeparam")
        for pt in path:
            mouse(self.pv, "move", pt, mods)
        mouse(self.pv, "release", path[-1], mods)
        self.assertEqual(len(self.got), 1)                                 # one drag: one edit, one undo step
        cid, g, vals = self.got.pop()
        self.assertEqual((cid, g), (self.sel, "asset"))
        self.assertTrue(self.live)
        self.live.clear()
        apply(self.p, (cid, g, vals), self.T)
        return vals

    def value(self, f):
        return curves.value(edit.find(self.p, self.sel)[1]["asset"][f], self.T)

    def near(self, a, b, tol=1.5):
        self.assertLess(math.hypot(a.x() - b.x(), a.y() - b.y()), tol, f"{a} is not at {b}")

    @staticmethod
    def arc(a0, a1, steps=12):
        return [(a0 + (a1 - a0) * i / steps) for i in range(1, steps + 1)]


class Ellipse(Handles):
    def setUp(self):
        super().setUp()
        self.use(scene(shape("e", "shape.circle", w=480, h=360, arc_sweep=50)), "e")

    def test_three_handles(self):
        self.assertEqual(set(self.handles()), {"sweep", "start", "ratio"})

    def test_sweep_turns_about_the_centre(self):
        vals = self.drag("sweep", [self.ellipse_pt(a, 0.8) for a in self.arc(180, 270)])
        self.assertAlmostEqual(vals["arc_sweep"], 75.0, places=1)
        self.near(self.handles()["sweep"], self.ellipse_pt(270, 1.0), tol=40)           # (a little inside the rim)

    def test_sweep_goes_below_zero_past_the_start(self):
        vals = self.drag("sweep", [self.ellipse_pt(a, 0.8) for a in self.arc(180, -45, 20)])
        self.assertAlmostEqual(vals["arc_sweep"], -12.5, places=1)
        self.assertTrue(assets.outline_d(assets.at(edit.find(self.p, "e")[1]["asset"], 0), 480, 360))   # (still drawn)

    def test_sweep_is_kept_to_a_full_turn(self):
        vals = self.drag("sweep", [self.ellipse_pt(a, 0.8) for a in self.arc(180, 500, 30)])
        self.assertEqual(vals["arc_sweep"], 100.0)

    def test_shift_snaps_the_sweep_to_15_degrees(self):
        vals = self.drag("sweep", [self.ellipse_pt(a, 0.8) for a in self.arc(180, 248)], SHIFT)
        self.assertAlmostEqual(vals["arc_sweep"] * 3.6, 255.0, places=0)

    def test_start_turns_about_the_centre(self):
        vals = self.drag("start", [self.ellipse_pt(a, 0.5) for a in self.arc(0, 37)])
        self.assertAlmostEqual(vals["arc_start"], 37.0, places=0)
        self.assertNotIn("arc_sweep", vals)

    def test_shift_snaps_the_start_to_15_degrees(self):
        vals = self.drag("start", [self.ellipse_pt(a, 0.5) for a in self.arc(0, 22)], SHIFT)
        self.assertEqual(vals["arc_start"], 15.0)

    def test_ratio_makes_a_hole(self):
        a = self.handles()["ratio"]                                        # (0: a little off the centre, along the arc's middle)
        b = self.box()
        c = b.cxf().map(QPointF(0, 0))
        mid = self.ellipse_pt(90, 1.0)                                     # (start 0, sweep 180°: its middle is straight down)
        self.assertAlmostEqual(math.atan2(a.y() - c.y(), a.x() - c.x()), math.atan2(mid.y() - c.y(), mid.x() - c.x()), places=3)
        to = self.ellipse_pt(90, 0.4)
        vals = self.drag("ratio", [a + (to - a) * (i / 6) for i in range(1, 7)])
        self.assertAlmostEqual(vals["ratio"], 40.0, places=0)
        self.near(self.handles()["ratio"], self.ellipse_pt(90, 0.4))     # (now on the inner rim)

    def test_shift_snaps_the_ratio_to_5(self):
        self.drag("ratio", [self.ellipse_pt(90, 0.33)])
        c, mid = self.box().cxf().map(QPointF(0, 0)), self.ellipse_pt(90, 1.0)
        a = self.handles()["ratio"]
        vals = self.drag("ratio", [a + (mid - c) * 0.04], SHIFT)
        self.assertEqual(vals["ratio"], 35.0)

    def test_ratio_is_kept_to_its_range(self):
        vals = self.drag("ratio", [self.ellipse_pt(90, 3.0)])
        self.assertEqual(vals["ratio"], 100.0)
        vals = self.drag("ratio", [self.box().cxf().map(QPointF(0, 0))])     # (to the centre)
        self.assertEqual(vals["ratio"], 0.0)

    def test_label_shows_the_value(self):
        pt = self.handles()["sweep"]
        mouse(self.pv, "move", self.ellipse_pt(200, 3.0))
        before = self.pv.grab().toImage()
        mouse(self.pv, "move", pt)
        self.assertEqual(self.pv.shape_hover, ("e", "sweep"))
        self.assertEqual(shapehandles.label("arc_sweep", 50.0), "弧掃 50%")
        img = self.pv.grab().toImage()                 # (drawn: light words up and right of the handle, no blue tag)
        sx, sy = self.screen(pt)
        area = [(x, y) for x in range(int(sx) + 8, int(sx) + 90) for y in range(int(sy) - 26, int(sy) - 2)]
        drawn = [q for q in area if img.pixelColor(*q) != before.pixelColor(*q)]
        light = [q for q in drawn if min(img.pixelColor(*q).getRgb()[:3]) > 140]
        blue = [q for q in area if img.pixelColor(*q).blue() > 200 and img.pixelColor(*q).red() < 90]
        self.assertGreater(len(light), 10, f"{len(drawn)} px drawn, {len(light)} light")
        self.assertLess(len(blue), 60)                 # (the old tag filled hundreds; a few: the text's own fringes)
        mouse(self.pv, "move", self.ellipse_pt(200, 3.0))
        self.assertIsNone(self.pv.shape_hover)

    def screen(self, pt):
        r = self.pv._rect()
        return r.x() + pt.x() / W * r.width(), r.y() + pt.y() / H * r.height()

    def test_handles_look_like_the_previews_own(self):
        """White round handles ringed in near-black (as the 圓角 handles), the one held in their pressed blue."""
        def colour(img, pt):
            x, y = self.screen(pt)
            return img.pixelColor(round(x), round(y)).name()
        hs = self.handles()
        img = self.pv.grab().toImage()
        for key, pt in hs.items():
            self.assertEqual(colour(img, pt), "#ffffff", key)
        out = os.environ.get("SHAPE_HANDLES_SHOT")
        if out:
            img.save(os.path.join(out, "idle.png"))
        mouse(self.pv, "press", hs["sweep"])
        img = self.pv.grab().toImage()
        self.assertEqual(colour(img, hs["sweep"]), shapehandles.PRESSED)
        self.assertEqual(colour(img, hs["start"]), "#ffffff")
        if out:
            img.save(os.path.join(out, "dragged.png"))
        mouse(self.pv, "release", hs["sweep"])

    def test_labels_in_english(self):
        i18n.set_language("en")
        self.assertEqual(shapehandles.label("arc_sweep", -92.5), "Sweep -92.5%")
        self.assertEqual(shapehandles.label("ratio", 53.1), "Ratio 53.1%")
        self.assertEqual(shapehandles.label("arc_start", 6.4), "Start 6.4°")
        self.assertEqual(shapehandles.label("points", 4), "Points 4")
        self.assertEqual(shapehandles.label("sides", 6), "Sides 6")
        self.assertEqual(shapehandles.label("inner", 40), "Inner size 40%")
        self.assertEqual(shapehandles.label("radius", 12.5), "Radius 12.5")

    def test_keyframed_sweep_gets_a_key_at_the_playhead(self):
        self.T = S // 2
        c = edit.find(self.p, "e")[1]
        c["asset"]["arc_sweep"] = {"keys": [[0, 50.0, 0, 0, 0, 0], [S, 50.0, 0, 0, 0, 0]]}
        vals = self.drag("sweep", [self.ellipse_pt(a, 0.8) for a in self.arc(180, 270)])
        self.assertAlmostEqual(vals["arc_sweep"], 75.0, places=1)
        keys = c["asset"]["arc_sweep"]["keys"]
        self.assertEqual(len(keys), 3)
        self.assertEqual(curves.value(c["asset"]["arc_sweep"], S // 2), vals["arc_sweep"])
        self.assertEqual(curves.value(c["asset"]["arc_sweep"], 0), 50.0)

    def test_frame_handles_come_first(self):
        b = self.box()
        right = next(pt for sx, sy, pt in b.handles() if (sx, sy) == (1, 0))
        mouse(self.pv, "press", right)
        self.assertEqual(self.pv.drag["kind"], "scale")
        mouse(self.pv, "release", right)

    def test_none_while_masks_are_edited_or_locked(self):
        self.pv.set_mask_mode(True)
        self.assertEqual(self.handles(), {})
        self.pv.set_mask_mode(False)
        self.assertTrue(self.handles())
        self.p["tracks"][0]["locked"] = True
        self.assertEqual(self.handles(), {})

    def test_none_while_the_pen_or_the_shape_tool_is_on(self):
        self.assertTrue(self.pv.pen_begin())
        self.assertEqual(self.handles(), {})
        self.pv.pen_end()
        self.assertTrue(self.handles())
        self.pv.shape_begin("shape.rect")
        self.assertEqual(self.handles(), {})
        self.pv.shape_end()
        self.assertTrue(self.handles())


class Star(Handles):
    def setUp(self):
        super().setUp()
        self.use(scene(shape("s", "shape.star", x=-0.2, w=420, h=400)), "s")

    def test_handles(self):
        self.assertEqual(set(self.handles()), {"inner", "count", "sradius"})

    def test_inner_towards_and_away_from_the_centre(self):
        a = math.radians(-90 + 36)
        vals = self.drag("inner", [self.unit_pt(0.55 * math.cos(a) * f, 0.55 * math.sin(a) * f) for f in (0.9, 1.0)])
        self.assertAlmostEqual(vals["inner"], 55.0, places=0)
        self.near(self.handles()["inner"], self.unit_pt(0.55 * math.cos(a), 0.55 * math.sin(a)))

    def test_inner_shift_and_range(self):
        a = math.radians(-90 + 36)
        vals = self.drag("inner", [self.unit_pt(0.63 * math.cos(a), 0.63 * math.sin(a))], SHIFT)
        self.assertEqual(vals["inner"], 65.0)
        vals = self.drag("inner", [self.unit_pt(3 * math.cos(a), 3 * math.sin(a))])
        self.assertEqual(vals["inner"], 95.0)

    def test_count_follows_the_angle(self):
        a = math.radians(-90 + 45)
        vals = self.drag("count", [self.unit_pt(0.9 * math.cos(a), 0.9 * math.sin(a))])
        self.assertEqual(vals["points"], 8)
        self.assertIsInstance(vals["points"], int)

    def test_count_is_kept_to_its_range(self):
        a = math.radians(-90 + 3)
        self.assertEqual(self.drag("count", [self.unit_pt(0.9 * math.cos(a), 0.9 * math.sin(a))])["points"], 24)
        self.assertEqual(self.drag("count", [self.unit_pt(0.0, 0.9)])["points"], 3)

    def test_a_count_typed_past_the_sliders_range_is_not_cut_by_a_small_drag(self):
        """40 points (the field takes 3 - 100, the slider ends at 24): a nudge of the handle made it 24."""
        edit.set_param(self.p, "s", "asset", "points", 40)
        a = math.radians(-90 + 360 / 30)
        vals = self.drag("count", [self.unit_pt(0.9 * math.cos(a), 0.9 * math.sin(a))])
        self.assertEqual(vals["points"], 30)
        edit.set_param(self.p, "s", "asset", "inner", 98.0)
        b = math.radians(-90 + 180 / 30)
        vals = self.drag("inner", [self.unit_pt(0.9 * math.cos(b), 0.9 * math.sin(b)), self.unit_pt(0.97 * math.cos(b), 0.97 * math.sin(b))])
        self.assertAlmostEqual(vals["inner"], 97.0, delta=0.6)

    def test_radius_rounds_the_tips(self):
        a = self.handles()["sradius"]
        tip = self.unit_pt(0.0, -1.0)
        c = self.unit_pt(0.0, 0.0)
        u = (c - tip) / math.hypot((c - tip).x(), (c - tip).y())
        vals = self.drag("sradius", [a + u * 30 * i / 3 for i in range(1, 4)])
        self.assertGreater(vals["radius"], 5)
        self.near(self.handles()["sradius"], a + u * 30)                # (the handle stays under the mouse)


class Small(Handles):
    def test_a_small_shape_shows_none_and_a_press_in_it_moves_it(self):
        """Under 100 px on screen a shape has no handles of its parameters (at 45 px a third of a circle's inside started
        a drag of one in place of moving it)."""
        self.use(scene(shape("e", "shape.circle", w=150, h=150)), "e")           # (75 px on this preview)
        b = self.box()
        self.assertEqual(self.pv.shape_handles(unlift(b), b.local_k(self.pv._k())), [])
        mouse(self.pv, "press", self.ellipse_pt(0, 0.7))
        self.assertNotEqual((self.pv.drag or {}).get("kind"), "shapeparam")
        mouse(self.pv, "release", self.ellipse_pt(0, 0.7))


class Polygon(Handles):
    def setUp(self):
        super().setUp()
        self.use(scene(shape("g", "shape.hexagon", y=0.2)), "g")

    def test_sides(self):
        self.assertEqual(set(self.handles()), {"sides"})
        vals = self.drag("sides", [self.unit_pt(0.9, 0.0)])                # (a quarter turn from the top)
        self.assertEqual(vals["sides"], 4)


class Rect(Handles):
    def setUp(self):
        super().setUp()
        self.use(scene(shape("r", "shape.rect", w=500, h=300)), "r")

    def test_four_corners_one_radius(self):
        hs = self.handles()
        self.assertEqual(set(hs), {"radius0", "radius1", "radius2", "radius3"})
        a = hs["radius2"]                                                  # (bottom right: inwards is up and left)
        self.near(a, self.local(250 - 14 * 2, 150 - 14 * 2))             # (a square corner: 14 screen px in, 2 canvas px each)
        vals = self.drag("radius2", [a + QPointF(-30, -30) * (i / 3) for i in range(1, 4)])
        self.assertAlmostEqual(vals["radius"], 58.0, places=0)          # (the handle is where it was let go: 58 px in)
        self.near(self.handles()["radius2"], a + QPointF(-30, -30))
        self.near(self.handles()["radius0"], self.local(-250 + 58, -150 + 58))
        a = self.handles()["radius0"]                                      # (back in: from where it is, no jump)
        vals = self.drag("radius0", [a + QPointF(-10, -10)])
        self.assertAlmostEqual(vals["radius"], 48.0, places=0)

    def test_radius_is_kept_to_half_the_short_side(self):
        a = self.handles()["radius0"]
        self.assertEqual(self.drag("radius0", [a + QPointF(600, 600)])["radius"], 150.0)
        self.assertEqual(self.drag("radius0", [self.local(-900, -900)])["radius"], 0.0)


class InGroup(Handles):
    """The ellipse inside a boolean group, in a group moved, turned and scaled unevenly (so the ellipse is sheared)."""

    def setUp(self):
        super().setUp()
        pr = scene(shape("e", "shape.circle", x=-0.1, w=420, h=300, arc_sweep=50), shape("b", "shape.rect", x=0.3, w=200, h=200))
        e = edit.find(pr, "e")[1]
        e["transform"]["rotation"] = 20.0
        inner = edit.make_group(pr, pr, ["e", "b"])
        edit.set_group_boolean(pr, inner["id"], "union")
        inner["transform"].update(rotation=15.0, scale=1.1)
        outer = edit.make_group(pr, pr, [inner["id"]])
        outer["transform"].update(x=0.05, y=-0.04, rotation=-30.0, scale=0.9, scale_y=1.3, scale_link=False)
        self.use(pr, "e")
        self.assertTrue(self.box().lifted and self.box().pxf is not None)

    def test_sweep(self):
        vals = self.drag("sweep", [self.ellipse_pt(a, 0.8) for a in self.arc(180, 300)])
        self.assertAlmostEqual(vals["arc_sweep"], 300 / 3.6, places=1)

    def test_ratio_follows_the_mouse(self):
        vals = self.drag("ratio", [self.ellipse_pt(90, 0.5)])
        self.assertAlmostEqual(vals["ratio"], 50.0, delta=0.6)          # (pressed a little off the centre: relative)
        self.near(self.handles()["ratio"], self.ellipse_pt(90, 0.5), tol=3)

    def test_start(self):
        vals = self.drag("start", [self.ellipse_pt(a, 0.5) for a in self.arc(0, -40)])
        self.assertAlmostEqual(vals["arc_start"], -40.0, places=0)



class InTheWindow(Base):
    """What the window makes of a handle's drag: shown live, then one undo step named 形狀控制點 (a keyframed value: its key)."""

    def test_one_undo_step(self):
        win = self.win
        p = scene(shape("e", "shape.circle", arc_sweep=50))
        win.set_project(p)
        win.history = edit.History(win.proj)
        c = lambda: edit.find(win.proj, "e")[1]      # noqa: E731
        for v in (60.0, 70.0, -20.0):
            win.preview.paramsLive.emit("e", "asset", {"arc_sweep": v})
        win.preview.paramsCommitted.emit("e", "asset", {"arc_sweep": -20.0})
        win.sync.poll()
        self.assertEqual(c()["asset"]["arc_sweep"], -20.0)
        self.assertEqual(len(win.history.undo_stack), 1)
        self.assertEqual(win.history.undo_stack[-1][0], "形狀控制點")
        win.do_undo()
        self.assertEqual(c()["asset"]["arc_sweep"], 50)


if __name__ == "__main__":
    unittest.main()
