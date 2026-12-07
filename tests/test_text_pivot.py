"""A text clip's 中心點 and 錨點 are kept in widths / heights of its box (transform pivot_rel): -0.5 is the left edge of the box
outlined on the preview and +0.5 the right one, whatever the words, in the panel, on the preview, in both renderers and in
the export. A text clip from before keeps half-canvas units (and its look) until one of them is set again."""
import copy
import os
import re
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QPointF, QSettings, Qt  # noqa: E402
QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, tempfile.mkdtemp())
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tempfile.mkdtemp())
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import build, curves, edit, liveedit, project, render, textlayout, textvars  # noqa: E402
from kiasecut.ui.main_window import MainWindow  # noqa: E402
from kiasecut.ui.preview import Box, Preview, base_size  # noqa: E402
from test_edit import S, proj  # noqa: E402

APP = QApplication.instance() or QApplication([])
HOME = tempfile.mkdtemp()                       # (never the user's own Library and root folder)
MainWindow.app_root = lambda self: HOME
MainWindow.default_library_root = lambda self: os.path.join(HOME, "Library")
W, H = 1920, 1080
CTRL, SHIFT = Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.ShiftModifier


def text_project(words="Hello\nii", **fields):
    """(project with one text clip on top, its id)."""
    p = proj()
    c = edit.add_text(p, 0, words, 4 * S)
    c["text"].update(fields)
    p["tracks"] = [t for t in p["tracks"] if any(k["id"] == c["id"] for k in t["clips"])]
    project.refresh_duration(p)
    return project.link(p), c["id"]


def edges(box):
    xs, ys = [q.x() for q in box.corners()], [q.y() for q in box.corners()]
    return min(xs), max(xs), min(ys), max(ys)


def ink(image):
    """(left, right, top, bottom) of what is drawn, in canvas px."""
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    a = np.frombuffer(bytes(image.constBits()), np.uint8).reshape(image.height(), image.width(), 4)[..., 3]
    ys, xs = np.nonzero(a > 100)
    k = W / image.width()
    return xs.min() * k, (xs.max() + 1) * k, ys.min() * k, (ys.max() + 1) * k


def turn_centre(renderer, p, cid, frame=0, scale=1.0):
    """The canvas point the renderer turns clip cid about: from where a half turn takes what is drawn."""
    shots = []
    for deg in (0.0, 180.0):
        view = copy.deepcopy(p)
        edit.find(view, cid)[1]["transform"]["rotation"] = deg
        shots.append(ink(renderer.render(view, frame, int(W * scale), int(H * scale), alpha=True)))
    a, b = shots
    return (a[0] + b[1]) / 2, (a[2] + b[3]) / 2


def gl_renderer():
    try:
        from kiasecut import glrender
        return glrender.GLRenderer()
    except Exception:
        return None


class BoxSize(unittest.TestCase):
    def test_is_the_frame_without_the_margin_drawn_round_it(self):
        for kw in ({}, {"align": "right"}, {"italic_deg": 20.0}, {"stroke_on": True, "stroke": 12.0, "stroke_align": "outside"},
                   {"shadow_on": True, "shadow_x": 40.0, "shadow_blur": 9.0}, {"bg_on": True, "bg_pad_l": 90.0},
                   {"path_pts": [[0, 0], [400, 100]]}):
            spec = dict({"content": "Hello world\ngy", "size": 6.3, "font_path": project.DEFAULT_FONT}, **kw)
            for canvas_h in (1080, 720):
                drawn = textlayout.render(spec, 1.0, canvas_h).size
                self.assertEqual(textlayout.picture_size(spec, canvas_h), drawn, kw)
                box = textlayout.box_size(spec, canvas_h)
                if "path_pts" in kw:
                    self.assertEqual(box, drawn)
                else:                                       # (as a 文字框 of the same words)
                    self.assertEqual(box, textlayout.frame_size(spec, canvas_h), kw)
                    self.assertLess(box[0], drawn[0])

    def test_a_text_box_is_its_frame(self):
        spec = {"content": "Hello", "size": 5.0, "box_w": 500.0, "box_h": 200.0, "font_path": project.DEFAULT_FONT}
        self.assertEqual(textlayout.box_size(spec, 1080), (500.0, 200.0))


class Panel(unittest.TestCase):
    def setUp(self):
        self.win = win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.player.worker.set_view = lambda view, cache=None: None
        p, self.cid = text_project()
        win.set_project(p)
        win.timeline.select(self.clip())
        win.refresh_inspector()
        win.pos = 0

    def clip(self):
        return edit.find(self.win.proj, self.cid)[1]

    def box(self, c=None):
        return Box(c or self.clip(), self.win.preview.W, self.win.preview.H, 0)

    def field(self, key):
        return self.win.inspector.widgets[("transform", key)]

    def type(self, key, value):
        self.field(key).setValue(value)
        self.field(key).edited.emit(value)
        self.win.inspector._flush()
        self.win.refresh_inspector()

    def assert_on_edges(self, left=True, top=True):
        box = self.box()
        l, r, t, b = edges(box)
        self.assertAlmostEqual(box.pivot_pt().x(), l if left else r, delta=0.01)
        self.assertAlmostEqual(box.pivot_pt().y(), t if top else b, delta=0.01)

    def test_typed_halves_stay_on_the_edges_when_the_text_changes(self):
        self.type("pivot_x", -0.5)
        self.type("pivot_y", 0.5)
        self.assert_on_edges()
        for change in ({"content": "Hello, a much longer line\nii\nthree"}, {"size": 12.0}, {"italic_deg": 25.0},
                       {"stroke_on": True}, {"box_w": 700.0, "box_h": 300.0}):
            self.win.on_text_edited([self.cid], change)
            self.win.refresh_inspector()
            self.assertEqual((self.field("pivot_x").value(), self.field("pivot_y").value()), (-0.5, 0.5), change)
            self.assert_on_edges()
        self.type("pivot_x", 0.5)
        self.type("pivot_y", -0.5)
        self.assert_on_edges(left=False, top=False)

    def test_the_anchor_is_measured_the_same_way(self):
        self.type("anchor_x", -0.5)
        for words in ("Hi", "a much longer line of words"):
            self.win.on_text_edited([self.cid], {"content": words})
            box = self.box()
            self.assertAlmostEqual(edges(box)[0], box.anchor_pt().x(), delta=0.01)    # (位置 keeps placing the left edge)

    def old_clip(self, **tf):
        """The clip as a project from before has it: half-canvas units, no pivot_rel."""
        self.clip()["transform"].update(tf)
        self.clip()["transform"].pop("pivot_rel", None)
        self.win.refresh_inspector()

    def test_an_old_clip_keeps_its_look_until_set_again(self):
        self.old_clip(pivot_x=-0.1, pivot_y=0.05, anchor_x=0.2, rotation=30.0, scale=1.5)
        before = edges(self.box())
        bw, _bh = base_size(self.clip(), W, H, 0)
        self.assertAlmostEqual(self.field("pivot_x").value(), -0.1 * 960 / bw, places=3)     # (shown in widths, as it was)
        self.win.on_text_edited([self.cid], {"color": [1.0, 0.0, 0.0]})
        self.assertNotIn("pivot_rel", self.clip()["transform"])
        self.assertEqual(self.clip()["transform"]["pivot_x"], -0.1)
        shown = self.field("pivot_x").value()
        self.type("pivot_x", shown)                                  # (the same value again: nothing moves)
        self.assertTrue(self.clip()["transform"]["pivot_rel"])
        for a, b in zip(before, edges(self.box())):
            self.assertAlmostEqual(a, b, delta=1.0)
        self.type("pivot_x", -0.5)
        self.type("pivot_y", 0.5)
        box = self.box()
        local = box.xf().inverted()[0].map(box.pivot_pt())
        self.assertAlmostEqual(local.x(), -box.bw / 2, delta=0.01)
        self.assertAlmostEqual(local.y(), -box.bh / 2, delta=0.01)

    def test_typing_shows_it_at_once_on_an_old_clip(self):
        self.old_clip(anchor_x=0.2)
        self.win.inspector.liveEdited.emit([self.cid], "transform", "pivot_x", -0.5)
        shown = edit.find(self.win.preview_view(), self.cid)[1]
        box = self.box(shown)
        self.assertAlmostEqual(box.pivot_pt().x(), edges(box)[0], delta=0.01)
        view = self.win.snapshot()
        self.assertEqual(edit.find(view, self.cid)[1]["transform"]["pivot_x"], -0.5)
        self.assertNotIn("pivot_rel", self.clip()["transform"])      # (the project is not touched before the edit)
        self.assertEqual(self.clip()["transform"]["anchor_x"], 0.2)

    def test_recorded_while_playing_on_an_old_clip(self):
        edit.toggle_key(self.win.proj, self.cid, "transform", "pivot_x", 0)
        self.old_clip()
        self.win.playing = True
        self.win.after_frame(None, 0)
        self.win.inspector.liveEdited.emit([self.cid], "transform", "pivot_x", -0.5)
        self.win.sync.finish()
        self.assertTrue(self.clip()["transform"]["pivot_rel"])
        self.assertEqual(curves.value(self.clip()["transform"]["pivot_x"], 0), -0.5)

    def test_the_ring_dragged_and_the_nine_grid(self):
        self.old_clip(pivot_x=0.1)
        pv = Preview()
        pv.resize(960, 540)
        pv.set_scene(self.win.proj, 0, self.cid)
        pv.paramsCommitted.connect(self.win.on_preview_params)
        box = pv.selected_box()
        l, _r, _t, b = edges(box)
        a, to = box.pivot_pt() / 2, QPointF(l, b) / 2
        QTest.mousePress(pv, Qt.LeftButton, CTRL, a.toPoint())
        QTest.mouseMove(pv, ((a + to) / 2).toPoint())
        QTest.mouseMove(pv, to.toPoint())
        QTest.mouseRelease(pv, Qt.LeftButton, CTRL, to.toPoint())
        tf = self.clip()["transform"]
        self.assertEqual((tf["pivot_x"], tf["pivot_y"], tf["pivot_rel"]), (-0.5, -0.5, True))     # (snapped to the corner)
        self.win.on_preview_params(self.cid, "transform", self.box().anchor_to(1, 0))
        self.assertAlmostEqual(self.clip()["transform"]["anchor_x"], 0.5, places=4)

    def test_two_texts_and_a_picture_selected_together(self):
        win = self.win
        p = win.proj
        second = edit.add_text(p, 5 * S, "a much much longer line", S)["id"]
        pic = edit.find(proj(), "c1")[1]
        pic.update(id="pic", start_us=7 * S)
        next(t for t in p["tracks"] if any(k["id"] == second for k in t["clips"]))["clips"].append(pic)
        win.on_param_edited([self.cid, second, "pic"], "transform", "pivot_x", -0.5)
        for cid in (self.cid, second):                              # each on its own left edge
            self.assertEqual(edit.find(win.proj, cid)[1]["transform"]["pivot_x"], -0.5)
        main_w, _ = base_size(self.clip(), win.preview.W, win.preview.H, 0)
        self.assertAlmostEqual(edit.find(win.proj, "pic")[1]["transform"]["pivot_x"],       # (as before: half-canvas
                               -0.5 * main_w / (win.preview.W / 2))                        # units of the main clip's)

    def test_a_text_box_resized_keeps_the_other_edge(self):
        self.win.on_text_edited([self.cid], {"box_w": 600.0, "box_h": 300.0})
        self.type("pivot_x", 0.25)
        self.type("anchor_x", -0.25)
        pv = Preview()
        pv.resize(960, 540)
        pv.set_scene(self.win.proj, 0, self.cid)
        box = pv.selected_box()
        d = {"side": (1, 0), "m0": QPointF(box.cx + box.w / 2, box.cy), "others": []}
        _group, vals = pv._scale_values(box, d, QPointF(box.cx + box.w / 2 + 200, box.cy), CTRL)
        self.win.on_preview_params(self.cid, "multi", vals)
        l, r, _t, _b = edges(self.box())
        self.assertAlmostEqual(l, edges(box)[0], delta=0.1)
        self.assertAlmostEqual(r, edges(box)[1] + 200, delta=0.1)


class Renderers(unittest.TestCase):
    def check(self, renderer, **fields):
        p, cid = text_project("Hello\nii", **fields)
        c = edit.find(p, cid)[1]
        c["transform"].update(pivot_x=-0.5, pivot_y=0.5, pivot_rel=True, x=-0.1, y=0.1, scale=0.8)
        for words in ("Hello\nii", "WWWWWWWW\nii i"):
            c["text"]["content"] = words
            box = Box(c, W, H, 0)
            l, _r, t, _b = edges(box)
            for scale in (1.0, 0.5):
                x, y = turn_centre(renderer, p, cid, scale=scale)
                self.assertAlmostEqual(x, l, delta=2.0, msg=(words, fields, scale))
                self.assertAlmostEqual(y, t, delta=2.0, msg=(words, fields, scale))

    def test_cpu(self):
        for fields in ({}, {"align": "left"}, {"align": "right", "italic_deg": 15.0},
                       {"box_w": 700.0, "box_h": 260.0, "valign": "middle"}):
            self.check(render.Renderer(), **fields)

    def test_gpu(self):
        gl = gl_renderer()
        if gl is None:
            self.skipTest("no GPU renderer here")
        for fields in ({}, {"align": "left"}, {"box_w": 700.0, "box_h": 260.0, "valign": "middle"}):
            self.check(gl, **fields)

    def test_size_keyframes_keep_the_edge_at_every_frame(self):
        p, cid = text_project()
        c = edit.find(p, cid)[1]
        c["text"]["size"] = {"keys": [[0, 4.0, 0, 0, 0, 0], [2 * S, 9.0, 0, 0, 0, 0]]}
        c["transform"].update(pivot_x=-0.5, pivot_y=0.5, pivot_rel=True, x=-0.1, y=0.1)
        for frame in (0, 30, 60):
            t = frame * S // 60
            box = Box(c, W, H, t)
            x, y = turn_centre(render.Renderer(), p, cid, frame=frame)
            self.assertAlmostEqual(x, edges(box)[0], delta=3.0, msg=frame)
            self.assertAlmostEqual(y, edges(box)[2], delta=3.0, msg=frame)

    def test_export_places_the_text_where_the_preview_does(self):
        p, cid = text_project()
        c = edit.find(p, cid)[1]
        c["transform"].update(pivot_x=-0.5, pivot_y=0.5, pivot_rel=True, rotation=40.0, scale=1.4)
        for size in (6.0, {"keys": [[0, 4.0, 0, 0, 0, 0], [2 * S, 9.0, 0, 0, 0, 0]]}):
            c["text"]["size"] = size
            xml = build.Builder(p, tempfile.mkdtemp(), "native").document()
            rect = re.search(r'name="rect">([^<]+)<', xml).group(1)
            keys = [(int(k.split("=")[0]), k.split("=")[1]) for k in rect.split(";")] if "=" in rect else [(0, rect)]
            for frame, values in keys:
                x, y, w, h = [float(v) for v in values.split()][:4]
                box = Box(c, W, H, round(frame * S / p["fps"]))
                self.assertAlmostEqual(x + w / 2, box.cx, delta=0.6, msg=frame)
                self.assertAlmostEqual(y + h / 2, box.cy, delta=0.6, msg=frame)


class Edits(unittest.TestCase):
    def test_a_project_from_before_keeps_its_look(self):
        """Version 8 had the drawn margin in an automatic text's box: its pivot_rel values are worked into the tighter one."""
        p, cid = text_project()
        c = edit.find(p, cid)[1]
        c["transform"].update(pivot_x=-0.5, anchor_y={"keys": [[0, 0.25, 0, 0, 0, 0], [2 * S, 0.5, 0, 0, 0, 0]]}, pivot_rel=True)
        p["version"] = 8
        spec = textvars.spec_at(c["text"], 0, textlayout.ANIM_FIELDS)
        old, new = textlayout.picture_size(spec), textlayout.box_size(spec)
        path = os.path.join(tempfile.mkdtemp(), "old.kiasecut")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(project.dumps(p))
        got = project.load(path)
        tf = edit.find(got, cid)[1]["transform"]
        self.assertAlmostEqual(tf["pivot_x"] * new[0], -0.5 * old[0], delta=0.01)
        self.assertAlmostEqual(tf["anchor_y"]["keys"][1][1] * new[1], 0.5 * old[1], delta=0.01)
        project.save(got, path)
        self.assertEqual(edit.find(project.load(path), cid)[1]["transform"]["pivot_x"], tf["pivot_x"])     # (once only)

    def test_masks_stay_in_the_drawn_picture(self):
        p, cid = text_project()
        c = edit.find(p, cid)[1]
        box = Box(c, W, H, 0)
        spec = textvars.spec_at(c["text"], 0, textlayout.ANIM_FIELDS)
        self.assertEqual((box.dw, box.dh), textlayout.picture_size(spec))
        self.assertLess(box.bw, box.dw)

    def test_ungroup_keeps_it_in_place(self):
        p, cid = text_project()
        edit.find(p, cid)[1]["transform"].update(pivot_x=-0.5, pivot_y=0.5, pivot_rel=True, x=0.2)
        g = edit.make_group(p, p, [cid])
        g["transform"].update(scale=1.7, x=-0.2, y=0.1)
        inner = render.clip_world(edit.find(p, cid)[1], 0, W, H)
        from PySide6.QtGui import QTransform
        before = (inner * QTransform.fromTranslate(-W / 2, -H / 2) * render.clip_world(g, 0, W, H)).map(QPointF(100, 40))
        edit.ungroup(p, p, g["id"])
        after = render.clip_world(edit.find(p, cid)[1], 0, W, H).map(QPointF(100, 40))
        self.assertAlmostEqual(before.x(), after.x(), delta=0.05)
        self.assertAlmostEqual(before.y(), after.y(), delta=0.05)

    def test_keys_are_changed_over_with_their_own_sizes(self):
        p, cid = text_project()
        c = edit.find(p, cid)[1]
        c["text"]["size"] = {"keys": [[0, 4.0, 0, 0, 0, 0], [2 * S, 9.0, 0, 0, 0, 0]]}
        c["transform"]["pivot_x"] = {"keys": [[0, -0.1, 0, 0, 0, 0], [2 * S, 0.2, 0, 0, 0, 0]]}
        at = lambda t: project.centre_px(dict(project.placed_tf(c, t, W, H), rotation=90.0), t, W, H)
        before = [at(0), at(2 * S)]
        project.own_pivot(c, "pivot_y", 0.0, 0, W, H)
        self.assertTrue(c["transform"]["pivot_rel"])
        for a, b in zip(before, [at(0), at(2 * S)]):
            self.assertAlmostEqual(a[0], b[0], delta=0.01)
            self.assertAlmostEqual(a[1], b[1], delta=0.01)

    def test_an_expression_keeps_the_old_units(self):
        p, cid = text_project()
        c = edit.find(p, cid)[1]
        c["expr"] = {"transform.pivot_y": "0.1"}
        ux = project.pivot_size(c, 0, W, H)[0]
        self.assertAlmostEqual(edit.pivot_value(p, cid, "transform", "pivot_x", -0.5, 0), -0.5 * ux)
        self.assertNotIn("pivot_rel", c["transform"])

    def test_other_clips_are_as_before(self):
        p = proj()
        self.assertEqual(edit.pivot_value(p, "c1", "transform", "pivot_x", -0.3, 0), -0.3)
        self.assertNotIn("pivot_rel", edit.find(p, "c1")[1]["transform"])


if __name__ == "__main__":
    unittest.main()


class TypingKeepsTheAlignedEdge(unittest.TestCase):
    """Typing more words (edit.keep_aligned_edge, as the preview's typing and the panel's 內容 call it) keeps the edge the text's
    對齊 holds where it is on the canvas: left grows rightwards, right leftwards, centre both ways - in the clip's own axes
    when turned or scaled, with any 錨點, and without changing the 錨點."""

    def typed(self, align, more="ooooo", tf=None, **fields):
        p, cid = text_project("Hello", align=align, **fields)
        c = edit.find(p, cid)[1]
        c["transform"].update(tf or {})
        r = render.Renderer()
        before = ink(r.render(p, 0, W, H, alpha=True))
        old = dict(c["text"])
        edit.set_text(p, cid, content=c["text"]["content"] + more)
        edit.keep_aligned_edge(p, cid, old, 0.0)
        return before, ink(r.render(p, 0, W, H, alpha=True)), c

    def test_left_right_centre(self):
        b, a, _ = self.typed("left")
        self.assertAlmostEqual(a[0], b[0], delta=2)
        self.assertGreater(a[1], b[1] + 50)
        b, a, _ = self.typed("right")
        self.assertAlmostEqual(a[1], b[1], delta=2)
        self.assertLess(a[0], b[0] - 50)
        b, a, c = self.typed("center")
        self.assertAlmostEqual(a[0] + a[1], b[0] + b[1], delta=2)
        self.assertEqual(c["transform"].get("x", 0.0), 0.0)

    def test_with_an_anchor_and_a_pivot(self):
        for align in ("left", "right"):
            b, a, c = self.typed(align, tf={"pivot_rel": True, "anchor_x": 0.5, "anchor_y": -0.25, "pivot_x": 0.3})
            edge = 0 if align == "left" else 1
            self.assertAlmostEqual(a[edge], b[edge], delta=2, msg=align)
            self.assertEqual((c["transform"]["anchor_x"], c["transform"]["pivot_x"]), (0.5, 0.3))

    def test_scaled(self):
        for align in ("left", "right"):
            b, a, _ = self.typed(align, tf={"scale": 2.0, "scale_y": 2.0})
            edge = 0 if align == "left" else 1
            self.assertAlmostEqual(a[edge], b[edge], delta=3, msg=align)

    def test_turned_a_quarter(self):
        """Turned 90° clockwise the left edge of the words is at the top: the words grow downwards, and the ink's top stays."""
        b, a, _ = self.typed("left", tf={"rotation": 90.0})
        self.assertAlmostEqual(a[2], b[2], delta=3)
        self.assertGreater(a[3], b[3] + 50)
        self.assertAlmostEqual(a[0] + a[1], b[0] + b[1], delta=3)

    def test_nothing_moves_for_a_fixed_width_or_keys(self):
        b, a, c = self.typed("left", box_w=900.0)
        self.assertEqual(c["transform"].get("x", 0.0), 0.0)
        b, a, c = self.typed("left", tf={"x": {"keys": [[0, 0.1, "linear"], [1000000, 0.2, "linear"]]}})
        self.assertEqual(c["transform"]["x"]["keys"][0][1], 0.1)
