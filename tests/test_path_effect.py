"""路徑效果: a node graph of path nodes that works on the outline of a shape clip (render.Renderer.pathfx_asset)."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import assets, edit, fx, nodegraph as ng, project, render  # noqa: E402
from test_compound_mask import HAVE_GL, Scene  # noqa: E402
from test_edit import proj  # noqa: E402

APP = QApplication.instance() or QApplication([])


def build(scene, op=None):
    """A view whose top clip is a rectangle shape with a 路徑效果: its Input through `op` (a path node) to its Output."""
    p = proj()
    eff = edit.add_effect(p, "c1", fx.PATHFX)
    if op:
        node = edit.add_graph_node(p, "c1", eff["id"], {"type": "source", "kind": "vector", "op": op})
        edit.connect_graph(p, "c1", eff["id"], "input", node, "v1")
        edit.connect_graph(p, "c1", eff["id"], node, "output", "src")
        if op == "round":
            eff["params"][ng.param_key(node, "radius")] = 300.0
    view = scene.view()
    top = view["tracks"][0]["clips"][0]
    top["asset"] = assets.make(assets.get("shape.rect"), "#ff8800", "", 1920, 1080)
    top["asset"].update(w=960, h=540)
    top["media"] = {"path": "/none.svg", "width": 960, "height": 540}
    top["effects"] = [eff]
    return view, eff


def count(img, test):
    return sum(1 for y in range(img.height()) for x in range(img.width()) if test(img.pixelColor(x, y)))


class PathEffectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.scene = Scene(cls.dir)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def test_new_effect_is_a_path_graph(self):
        e = fx.new_effect(fx.PATHFX, "e1")
        self.assertTrue(ng.is_path_graph(e["graph"]))
        self.assertIn(project.PATH_FILTER, project.PLACE_FILTERS)

    def test_a_thin_shape_sent_far_up_or_down_is_not_cut(self):
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QPainterPath
        from kiasecut import vector
        p = proj()
        eff = edit.add_effect(p, "c1", fx.PATHFX)
        mv = edit.add_graph_node(p, "c1", eff["id"], {"type": "source", "kind": "vector", "op": "move"})
        edit.connect_graph(p, "c1", eff["id"], "input", mv, "v1")
        edit.connect_graph(p, "c1", eff["id"], mv, "output", "src")
        eff["params"][ng.param_key(mv, "offset")] = [0.0, 300.0]

        def line():
            path = QPainterPath(QPointF(-400, 0))
            path.lineTo(QPointF(400, 0))
            return [vector.Layer(path, None, (1.0, 1.0, 1.0, 1.0), 8.0)]
        _im, rect = render.Renderer().pathfx_picture({"id": "c1", "effects": [eff]}, line, 800, 8, 800, 0)   # (a line: 8 px high)
        self.assertGreaterEqual(rect.bottom(), 300 + 4)

    def test_a_direct_effect_changes_the_outline(self):
        view, _ = build(self.scene)
        plain, _ = build(self.scene)
        plain["tracks"][0]["clips"][0]["effects"] = []
        view["tracks"][0]["clips"][0]["effects"] = [fx.new_effect("nodes:pathfx:wave", "w1")]
        view["tracks"][0]["clips"][0]["effects"][0]["params"]["wave1.amplitude"] = 60.0
        a = render.Renderer().render(view, 0, 480, 270)
        b = render.Renderer().render(plain, 0, 480, 270)
        orange = lambda c: c.red() > 200 and 100 < c.green() < 200 and c.blue() < 80
        self.assertNotEqual(count(a, orange), count(b, orange))

    def test_a_preset_keeps_a_path_effect(self):
        from kiasecut import userlib
        e = fx.new_effect("nodes:pathfx:wave", "w1")
        e["params"]["wave1.amplitude"] = 44.0
        d = tempfile.mkdtemp()
        path = userlib.save_preset(d, "my wave", [e])
        got = userlib.load_preset(path)[0]
        self.assertEqual((got["filter"], got["name"], got["params"]["wave1.amplitude"]), (fx.PATHFX, "波浪", 44.0))
        self.assertTrue(ng.is_path_graph(got["graph"]))
        view, _ = build(self.scene)
        view["tracks"][0]["clips"][0]["effects"] = [dict(got, id="p1")]
        img = render.Renderer().render(view, 0, 480, 270)
        self.assertGreater(count(img, lambda c: c.red() > 200 and c.blue() < 80), 100)
        shutil.rmtree(d, ignore_errors=True)

    def test_it_is_not_a_missing_file(self):
        from kiasecut import relink
        view, _ = build(self.scene)
        pr = project.new()
        pr["tracks"] = view["tracks"]
        self.assertEqual(relink.missing(pr), set())

    def test_input_straight_to_output_changes_nothing(self):
        view, _ = build(self.scene)
        plain, _ = build(self.scene)
        plain["tracks"][0]["clips"][0]["effects"] = []
        a = render.Renderer().render(view, 0, 480, 270)
        b = render.Renderer().render(plain, 0, 480, 270)
        orange = lambda c: c.red() > 200 and c.blue() < 80
        self.assertGreater(count(a, orange), 100)
        self.assertAlmostEqual(count(a, orange), count(b, orange), delta=count(b, orange) * 0.03)

    def test_a_reroute_in_the_link_changes_nothing(self):
        view, eff = build(self.scene)
        g = eff["graph"]
        g["nodes"]["r"] = {"type": "reroute", "x": 0, "y": 0}
        g["links"] = [{"from": "input", "to": "r", "socket": "src"}, {"from": "r", "to": "output", "socket": "src"}]
        img = render.Renderer().render(view, 0, 480, 270)
        self.assertEqual(img.pixelColor(240, 135).name(), "#ff8800")

    def test_line_node_draws_a_line(self):
        view, eff = build(self.scene)
        g = eff["graph"]
        g["nodes"]["ln"] = {"type": "source", "kind": "vector", "op": "line", "x": 0, "y": 0}
        g["links"] = [{"from": "ln", "to": "output", "socket": "src"}]
        eff["params"][ng.param_key("ln", "length")] = 600.0
        eff["params"][ng.param_key("ln", "color")] = [0.0, 1.0, 0.0, 1.0]
        eff["params"][ng.param_key("ln", "width")] = 20.0
        img = render.Renderer().render(view, 0, 480, 270)
        green = lambda c: c.green() > 200 and c.red() < 80
        self.assertGreater(count(img, green), 100)
        self.assertTrue(green(img.pixelColor(240, 135)))
        self.assertFalse(green(img.pixelColor(240, 40)))
        eff["params"][ng.param_key("ln", "angle")] = 90.0
        img = render.Renderer().render(view, 0, 480, 270)
        self.assertTrue(green(img.pixelColor(240, 90)))

    def test_a_number_linked_into_a_shape_node_sets_its_size(self):
        view, eff = build(self.scene)
        g = eff["graph"]
        g["nodes"]["v"] = {"type": "filter", "ref": "builtin:nodes/value", "x": 0, "y": 0}
        g["nodes"]["sh"] = {"type": "source", "kind": "shape", "asset": {"key": "shape.rect", "family": "rect"}, "x": 0, "y": 0}
        eff.setdefault("sources", {})["sh"] = {"kind": "shape", "cx": 0.0, "cy": 0.0, "w": 0.5, "h": 0.5, "rotation": 0.0}
        g["links"] = [{"from": "v", "to": "sh", "socket": "param:w"}, {"from": "sh", "to": "output", "socket": "src"}]
        sizes = []
        for w in (0.25, 0.75):
            eff["params"]["v.value"] = w
            img = render.Renderer().render(view, 0, 480, 270)
            sizes.append(count(img, lambda c: c.red() > 150 and c.green() > 150 and c.blue() > 150))
        self.assertGreater(sizes[0], 100)
        self.assertAlmostEqual(sizes[1] / sizes[0], 3.0, delta=0.4)      # (three times as wide: three times the area)

    def test_a_number_can_pick_the_option_of_a_path_node_or_math(self):
        view, eff = build(self.scene)
        g = eff["graph"]
        g["nodes"]["v"] = {"type": "filter", "ref": "builtin:nodes/value", "x": 0, "y": 0}
        g["nodes"]["bo"] = {"type": "source", "kind": "vector", "op": "boolean", "x": 0, "y": 0}
        g["nodes"]["m"] = {"type": "filter", "ref": "builtin:nodes/math", "x": 0, "y": 0}
        g["links"] = [{"from": "v", "to": "bo", "socket": "param:operation"}, {"from": "v", "to": "m", "socket": "param:clamp_on"}]
        r = render.Renderer()
        pv = lambda nid, name, d: r.pvalue(eff, g, nid, 0, (480, 270), 30.0, name, d)
        eff["params"]["v.value"] = 1.0
        self.assertEqual(pv("bo", "operation", "聯集"), "差集")             # (the second option)
        self.assertIs(pv("m", "clamp_on", False), True)
        eff["params"]["v.value"] = 0.3
        self.assertIs(pv("m", "clamp_on", False), False)

    def test_an_effect_parameter_feeds_math_and_menus_of_path_nodes(self):
        view, eff = build(self.scene)
        g = eff["graph"]
        g["nodes"]["p"] = {"type": "params", "x": 0, "y": 0}
        g["nodes"]["m"] = {"type": "filter", "ref": "builtin:nodes/math", "x": 0, "y": 0}
        g["exposed"] = [{"name": "a", "type": "float", "label": "A", "default": 2.0}, {"name": "c", "type": "float", "label": "C", "default": 0.0}]
        ng.connect(g, "p", "m", "param:value_a", "a")
        ng.connect(g, "p", "m", "param:clamp_on", "c")                  # (a number into a tick)
        r = render.Renderer()
        eff["params"]["expose.a"] = 5.0
        eff["params"]["expose.c"] = 1.0
        self.assertEqual(r.number_of(eff, g, "m", 0, (480, 270), 30.0), 1.0)
        eff["params"]["expose.c"] = 0.0
        self.assertEqual(r.number_of(eff, g, "m", 0, (480, 270), 30.0), 5.5)

    def test_a_parameter_goes_through_a_reroute(self):
        view, eff = build(self.scene)
        g = eff["graph"]
        g["nodes"]["p"] = {"type": "params", "x": 0, "y": 0}
        g["nodes"]["r"] = {"type": "reroute", "x": 0, "y": 0}
        g["nodes"]["m"] = {"type": "filter", "ref": "builtin:nodes/math", "x": 0, "y": 0}
        g["links"] += [{"from": "r", "to": "m", "socket": "param:value_a"}]
        name = ng.expose(g, eff["params"], "p", "r", "src")                 # (the empty socket onto a reroute: what it feeds gives the type)
        self.assertEqual(name, "value_a")
        self.assertEqual(ng.binds(g)[("m", "param:value_a")], "value_a")
        self.assertIn({"from": "r", "to": "m", "socket": "src"}, g["links"])       # (數學's A: stored by the input's name)
        eff["params"]["expose.value_a"] = 7.0
        self.assertEqual(render.Renderer().number_of(eff, g, "m", 0, (480, 270), 30.0), 7.5)
        g["nodes"]["r2"] = {"type": "reroute", "x": 0, "y": 0}
        ng.connect(g, "p", "r2", "src", "value_a")                          # (an existing one onto a reroute)
        self.assertIn({"from": "p", "to": "r2", "socket": "src", "out": "value_a"}, g["links"])

    def test_deleting_a_reroute_with_ctrl_x_keeps_the_parameter_linked(self):
        view, eff = build(self.scene)
        g = eff["graph"]
        g["nodes"]["r"] = {"type": "reroute", "x": 0, "y": 0}
        g["nodes"]["m"] = {"type": "filter", "ref": "builtin:nodes/math", "x": 0, "y": 0}
        g["exposed"] = [{"name": "k", "label": "k", "type": "float", "default": 1.0, "lo": 0, "hi": 9, "items": []}]
        g["links"] += [{"from": "input", "to": "r", "socket": "src", "out": "k"}, {"from": "r", "to": "m", "socket": "src"}]
        ng.dissolve(g, "r")
        self.assertIn({"from": "input", "to": "m", "socket": "src", "out": "k"}, g["links"])    # (數學's A: stored by the input's name)
        self.assertNotIn("r", g["nodes"])

    def test_a_linked_parameter_can_change_its_kind(self):
        view, eff = build(self.scene)
        g = eff["graph"]
        g["nodes"]["p"] = {"type": "params", "x": 0, "y": 0}
        g["nodes"]["m"] = {"type": "filter", "ref": "builtin:nodes/math", "x": 0, "y": 0}
        g["exposed"] = [{"name": "v", "label": "V", "type": "vec2", "default": [0.0, 0.0], "lo": -1000.0, "hi": 1000.0, "items": []}]
        eff["params"]["expose.v"] = [0.0, 0.0]
        g["links"].append({"from": "p", "to": "m", "socket": "param:value_a", "out": "v"})
        ng.edit_exposed(g, eff["params"], "v", {"type": "float"})                    # (no longer refused: the link does not fit a float? it does)
        self.assertEqual(g["exposed"][0]["type"], "float")
        self.assertIn({"from": "p", "to": "m", "socket": "src", "out": "v"}, g["links"])        # (數學's A: stored by the input's name)

    def test_a_parameter_on_a_reroute_that_feeds_nothing_yet(self):
        view, eff = build(self.scene)
        g = eff["graph"]
        g["nodes"]["p"] = {"type": "params", "x": 0, "y": 0}
        g["nodes"]["r"] = {"type": "reroute", "x": 0, "y": 0}
        g["nodes"]["s"] = {"type": "source", "kind": "vector", "op": "scale", "x": 0, "y": 0}
        name = ng.expose(g, eff["params"], "p", "r", "src")
        self.assertEqual(g["exposed"][0]["type"], "float")
        ng.connect(g, "r", "s", "param:factor")                             # (a number into 縮放's two numbers: the same on both)
        self.assertIsNone(ng.validate.why(g, "r", "s", "param:factor"))
        eff["params"][ng.expose_key(name)] = 3.0
        self.assertEqual(render.Renderer().pvalue(eff, g, "s", 0, (480, 270), 30.0, "factor", [1.0, 1.0]), [3.0, 3.0])
        ng.edit_exposed(g, eff["params"], name, {"type": "vec2"})
        self.assertIn({"from": "r", "to": "s", "socket": "param:factor"}, g["links"])       # (its links stay when its kind changes)
        self.assertEqual(ng.binds(g)[("s", "param:factor")], name)

    def test_the_viewer_node_shows_what_flows_into_it(self):
        view, eff = build(self.scene)
        g = eff["graph"]
        g["nodes"]["ln"] = {"type": "source", "kind": "vector", "op": "line", "x": 0, "y": 0}
        g["nodes"]["vw"] = {"type": "viewer", "x": 0, "y": 0}
        g["links"] = [{"from": "input", "to": "output", "socket": "src"}, {"from": "ln", "to": "vw", "socket": "src"}]
        eff["params"][ng.param_key("ln", "color")] = [0.0, 1.0, 0.0, 1.0]
        green = lambda c: c.green() > 200 and c.red() < 80
        view["editing"] = False
        self.assertEqual(count(render.Renderer().render(view, 0, 480, 270), green), 0)
        view["editing"] = True
        self.assertGreater(count(render.Renderer().render(view, 0, 480, 270), green), 100)

    def test_a_reroute_can_go_into_a_path_node(self):
        view, eff = build(self.scene, "scale")
        g = eff["graph"]
        node = next(n for n, v in g["nodes"].items() if v.get("op") == "scale")
        g["nodes"]["r"] = {"type": "reroute", "x": 0, "y": 0}
        ng.insert_on_link(g, "r", "input", node, "v1", None)
        self.assertIn({"from": "r", "to": node, "socket": "v1"}, [{k: l[k] for k in ("from", "to", "socket")} for l in g["links"]])

    def test_round_takes_the_corners_off(self):
        view, _ = build(self.scene, "round")
        plain, _ = build(self.scene)
        a = render.Renderer().render(view, 0, 480, 270)
        b = render.Renderer().render(plain, 0, 480, 270)
        orange = lambda c: c.red() > 200 and 100 < c.green() < 200 and c.blue() < 80
        self.assertLess(count(a, orange), count(b, orange) * 0.95)
        self.assertGreater(count(a, orange), 100)

    @unittest.skipUnless(HAVE_GL, "needs moderngl")
    def test_gl_matches(self):
        from kiasecut import glrender
        view, _ = build(self.scene, "round")
        r = glrender.GLRenderer() if hasattr(glrender, "GLRenderer") else None
        if r is None:
            self.skipTest("no GL renderer class")
        a = r.render(view, 0, 480, 270)
        b = render.Renderer().render(view, 0, 480, 270)
        self.assertLess(abs(count(a, lambda c: c.red() > 200) - count(b, lambda c: c.red() > 200)), 400)


class PathEffectToolsTests(unittest.TestCase):
    def test_bake_puts_the_path_where_it_is_drawn(self):
        scene = Scene(tempfile.mkdtemp())
        view, eff = build(scene, "round")
        node = next(n for n, d in eff["graph"]["nodes"].items() if d.get("op") == "round")
        r = render.Renderer()
        img = r.render(view, 0, 480, 270)
        got = r.bake_vector(view, 0, 480, 270, eff["id"], node)
        self.assertEqual(len(got), 1)
        box = got[0][1].boundingRect()
        xs = [x for y in range(270) for x in range(480) if img.pixelColor(x, y).red() > 200 and img.pixelColor(x, y).blue() < 80
              and 100 < img.pixelColor(x, y).green() < 200]
        self.assertAlmostEqual(box.left(), min(xs), delta=2.0)
        self.assertAlmostEqual(box.right(), max(xs), delta=2.0)

    def test_move_points_handles_sit_on_the_outline(self):
        from kiasecut import gizmos
        scene = Scene(tempfile.mkdtemp())
        view, eff = build(scene, "movepoints")
        c = view["tracks"][0]["clips"][0]
        nid = next(n for n, d in eff["graph"]["nodes"].items() if d.get("op") == "movepoints")
        stand = gizmos.node_effect(eff, nid, c)
        hs = gizmos.handles(stand, 0, 960, 540)
        self.assertEqual(len(hs), 4)                                  # (a rectangle's corners)
        self.assertTrue(all(abs(abs(h["local"][0]) - 480) < 1 and abs(abs(h["local"][1]) - 270) < 1 for h in hs))


class TextAndSvgTests(unittest.TestCase):
    def view(self, clip, op="offset"):
        p = proj()
        eff = edit.add_effect(p, "c1", fx.PATHFX)
        node = edit.add_graph_node(p, "c1", eff["id"], {"type": "source", "kind": "vector", "op": op})
        edit.connect_graph(p, "c1", eff["id"], "input", node, "v1")
        edit.connect_graph(p, "c1", eff["id"], node, "output", "src")
        clip["effects"] = [eff]
        return {"width": 640, "height": 360, "fps": 30, "duration_us": 2_000_000,
                "tracks": [{"id": "t0", "kind": "video", "name": "v", "clips": [clip]}]}, eff

    def text(self):
        return {"id": "tx", "type": "text", "name": "tx", "start_us": 0, "duration_us": 2_000_000, "source_start_us": 0,
                "text": {"content": "MMMM", "font_path": project.DEFAULT_FONT, "size": 14.0, "color": [1.0, 0.5, 0.0]},
                "transform": {"x": 0.0, "y": 0.0, "scale": 1.0, "rotation": 0.0, "opacity": 1.0}}

    @unittest.skipUnless(project.DEFAULT_FONT, "no default font")
    def test_text_goes_through_the_path_effect(self):
        view, eff = self.view(self.text())
        node = next(n for n, d in eff["graph"]["nodes"].items() if d.get("op") == "offset")
        r = render.Renderer()
        with_fx = r.render(view, 0, 320, 180)
        view["tracks"][0]["clips"][0]["effects"] = []
        plain = render.Renderer().render(view, 0, 320, 180)
        lit = lambda im: count(im, lambda c: c.red() > 120)
        self.assertGreater(lit(plain), 50)
        self.assertGreater(lit(with_fx), 50)
        self.assertTrue(assets.has_outline(self.text()))

    @unittest.skipUnless(project.DEFAULT_FONT, "no default font")
    def test_text_letters_fly_in(self):
        view, eff = self.view(self.text(), "stagger")
        node = next(n for n, d in eff["graph"]["nodes"].items() if d.get("op") == "stagger")
        lit = lambda im: count(im, lambda c: c.red() > 120)
        eff["params"][ng.param_key(node, "progress")] = 100.0
        done = lit(render.Renderer().render(view, 0, 320, 180))
        eff["params"][ng.param_key(node, "progress")] = 0.0
        start = lit(render.Renderer().render(view, 0, 320, 180))
        self.assertGreater(done, 50)
        self.assertEqual(start, 0)                           # (all letters still invisible at the start)

    def test_svg_has_outlines(self):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "a.svg")
        with open(path, "w") as fh:
            fh.write('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><rect x="10" y="10" width="80" height="80" fill="#ff8800"/></svg>')
        clip = {"id": "im", "type": "image", "name": "a", "start_us": 0, "duration_us": 2_000_000, "source_start_us": 0,
                "media": {"path": path, "width": 100, "height": 100}, "transform": {"x": 0.0, "y": 0.0, "scale": 1.0, "rotation": 0.0, "opacity": 1.0}}
        self.assertTrue(assets.has_outline(clip))
        view, eff = self.view(clip, "round")
        with_fx = render.Renderer().render(view, 0, 320, 180)
        self.assertGreater(count(with_fx, lambda c: c.red() > 200 and c.blue() < 80), 50)
        shutil.rmtree(d, ignore_errors=True)


class PathEffectUiTests(unittest.TestCase):
    def shape_clip(self):
        view, eff = build(Scene(tempfile.mkdtemp()), "round")
        return view["tracks"][0]["clips"][0], eff

    def test_panel_has_two_kinds_only_for_outlines(self):
        from kiasecut.ui.effects_panel import EffectsPanel
        c, eff = self.shape_clip()
        panel = EffectsPanel()
        panel.show_clips([c], 0, 30)
        self.assertFalse(panel.cat_bar.isHidden())
        self.assertEqual(panel.category, "visual")
        self.assertEqual(len(panel.boxes), 0)                 # (the 路徑效果 is on the other side)
        panel._set_category("path")
        self.assertEqual(len(panel.boxes), 1)
        panel._fill_menu()
        names = [a.text() for a in panel.add_btn.menu().actions() if a.text()]
        self.assertEqual(names[0], "路徑效果（用節點編輯器組合）")
        self.assertIn("變形", names)
        pic = dict(c, asset=None, effects=[], media={"path": "/none.png", "width": 10, "height": 10})
        panel.show_clips([pic], 0, 30)                          # a picture: one kind, no buttons
        self.assertTrue(panel.cat_bar.isHidden())
        self.assertEqual(panel.category, "visual")

    def test_direct_path_effects_are_in_the_menu_with_their_rows(self):
        from kiasecut.ui.effects_panel import EffectsPanel
        c, eff = self.shape_clip()
        c["effects"] = []
        panel = EffectsPanel()
        panel.show_clips([c], 0, 30)
        panel._set_category("path")
        panel._fill_menu()
        subs = {a.text(): a.menu() for a in panel.add_btn.menu().actions() if a.menu()}
        self.assertIn("外觀與輪廓", subs)
        self.assertIn("波浪", [a.text() for a in subs["變形"].actions()])
        c["effects"] = [fx.new_effect("nodes:pathfx:wave", "w1")]
        panel.show_clips([c], 0, 30)
        self.assertEqual(len(panel.boxes), 1)
        self.assertIn(("fx:w1", "expose.amplitude"), panel.widgets)
        self.assertEqual(c["effects"][0]["name"], "波浪")
        self.assertEqual(panel.widgets[("fx:w1", "expose.amplitude")].value(), 10.0)       # (the rows show what the node holds)
        self.assertEqual(panel.widgets[("fx:w1", "expose.wavelength")].value(), 60.0)
        # (only what a 參數輸入 gives has a row: a node's own settings stay inside, like a node effect's)
        self.assertNotIn(("fx:w1", "wave1.amplitude"), panel.widgets)

    def test_node_editor_shows_it_with_path_nodes_only(self):
        from PySide6.QtCore import QPoint, QPointF
        from kiasecut.ui.node_editor import NodeEditor
        c, eff = self.shape_clip()
        ed = NodeEditor()
        ed.resize(900, 500)
        ed.show()
        ed.show_clip(c)
        self.assertEqual(ed.eid, eff["id"])
        menus = []
        ed.popup = lambda menu, pos: menus.append(menu)
        ed.add_menu(QPointF(0, 0), QPoint(0, 0))
        labels = [r["shown"] for it in ed.view.scene().items() if hasattr(it, "rows") for r in it.rows]
        self.assertIn("路徑輪廓", labels)
        from kiasecut.ui.node_style import SOCKET_COLORS
        items = {it.nid: it for it in ed.view.scene().items() if hasattr(it, "rows") and hasattr(it, "nid")}
        self.assertEqual(items["input"].out_colour(""), SOCKET_COLORS["outline"])
        self.assertEqual(items["output"].in_colour("src"), SOCKET_COLORS["outline"])
        top = [a.text() for a in menus[0].actions() if a.menu()]
        self.assertIn("路徑", top)
        self.assertNotIn("色彩", top)


class NoPlaceBoxTests(unittest.TestCase):
    def test_a_path_node_has_no_box_to_place(self):
        import test_bake_vector as B
        from kiasecut.ui.main_window import MainWindow
        view, eff = build(Scene(tempfile.mkdtemp()), "reverse")
        node = next(n for n, d in eff["graph"]["nodes"].items() if d.get("op") == "reverse")
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.resize(1500, 950)
        win.show()
        pr = project.new()
        pr["width"], pr["height"] = 1920, 1080
        pr["tracks"] = view["tracks"]
        pr["compounds"] = view["compounds"]
        win.set_project(project.link(pr))
        B.run_for(0.3)
        clip = next(c for c in project.walk_clips(win.container()["tracks"]) if c["id"] == "top")
        win.timeline.select(clip)
        win.open_node_editor(clip["effects"][0]["id"])
        B.run_for(0.2)
        win.on_node_selected(clip["effects"][0]["id"], node)
        self.assertIsNone(win.node_source)

    def test_built_in_presets(self):
        from kiasecut.ui.effects_panel import EffectsPanel
        for key, name, chain in fx.PATH_PRESETS:
            e = fx.new_effect(f"nodes:pathfx:@{key}", "p1")
            self.assertEqual(e["name"], name)
            ops = [d["op"] for n, d in sorted(e["graph"]["nodes"].items(), key=lambda kv: kv[1]["x"]) if d.get("op")]
            self.assertEqual(ops, [op for op, _v in chain], key)
            self.assertEqual(len([l for l in e["graph"]["links"] if l["from"] != "params1"]), len(chain) + 1, key)
            first = chain[0]
            nid = next(n for n, d in e["graph"]["nodes"].items() if d.get("op") == first[0])
            for k, v in first[1].items():
                given = next(l["out"] for l in e["graph"]["links"] if l["to"] == nid and l["socket"] == f"param:{k}")
                self.assertEqual(e["params"][f"expose.{given}"], v)          # (a 參數輸入 gives each setting)
        view, _eff = build(Scene(tempfile.mkdtemp()), "round")
        c = view["tracks"][0]["clips"][0]
        c["effects"] = []
        panel = EffectsPanel()
        panel.show_clips([c], 0, 30)
        panel._set_category("path")
        panel.set_path_presets([("my one", "/x.kcfx")])
        panel._fill_menu()
        subs = {a.text(): a.menu() for a in panel.add_btn.menu().actions() if a.menu()}
        self.assertIn("手繪抖動", [a.text() for a in subs["路徑預設"].actions()])
        self.assertEqual([a.text() for a in subs["我的預設（Library）"].actions()], ["my one"])
        c["effects"] = [fx.new_effect("nodes:pathfx:@sketch", "s1")]       # (two nodes: a section for each)
        panel.show_clips([c], 0, 30)
        self.assertEqual(len([k for k in panel.widgets if k[0] == "fx:s1" and k[1].startswith("expose.")]),
                         len(ng.exposed(c["effects"][0]["graph"])))

    def test_my_presets_list_the_path_effect_ones(self):
        from types import SimpleNamespace
        from kiasecut import userlib
        from kiasecut.ui.main_window import MainWindow
        d = tempfile.mkdtemp()
        mine = userlib.save_preset(d, "my wave", [fx.new_effect("nodes:pathfx:wave", "w1")])
        other = userlib.save_preset(d, "my blur", [fx.new_effect("builtin:invert", "b1")])
        stub = SimpleNamespace(ulib=SimpleNamespace(lib=lambda key: {"items": [{"name": "my wave", "path": mine}, {"name": "my blur", "path": other}]}))
        self.assertEqual(MainWindow.path_presets(stub), [("my wave", mine)])
        shutil.rmtree(d, ignore_errors=True)

    def test_a_row_of_a_direct_effect_edits_the_node(self):
        import test_bake_vector as B
        from kiasecut.ui.main_window import MainWindow
        view, _eff = build(Scene(tempfile.mkdtemp()))
        view["tracks"][0]["clips"][0]["effects"] = [fx.new_effect("nodes:pathfx:wave", "w1")]
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.resize(1500, 950)
        win.show()
        pr = project.new()
        pr["width"], pr["height"] = 1920, 1080
        pr["tracks"], pr["compounds"] = view["tracks"], view["compounds"]
        win.set_project(project.link(pr))
        B.run_for(0.3)
        top = lambda: next(c for c in project.walk_clips(win.container()["tracks"]) if c["id"] == "top")
        win.timeline.select(top())
        win.on_fx_param_edited(["top"], "fx:w1", "wave1.amplitude", 33.0)
        B.run_for(0.2)
        self.assertEqual(top()["effects"][0]["params"]["wave1.amplitude"], 33.0)

    def test_move_points_shows_its_handles_while_selected(self):
        import test_bake_vector as B
        from kiasecut.ui.main_window import MainWindow
        view, eff = build(Scene(tempfile.mkdtemp()), "movepoints")
        node = next(n for n, d in eff["graph"]["nodes"].items() if d.get("op") == "movepoints")
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.resize(1500, 950)
        win.show()
        pr = project.new()
        pr["width"], pr["height"] = 1920, 1080
        pr["tracks"] = view["tracks"]
        pr["compounds"] = view["compounds"]
        win.set_project(project.link(pr))
        B.run_for(0.3)
        clip = next(c for c in project.walk_clips(win.container()["tracks"]) if c["id"] == "top")
        win.timeline.select(clip)
        win.open_node_editor(clip["effects"][0]["id"])
        B.run_for(0.3)
        win.on_node_selected(clip["effects"][0]["id"], node)
        B.run_for(0.2)
        self.assertIsNone(win.node_source)
        self.assertIsNotNone(win.preview.gizmo_frame())


if __name__ == "__main__":
    unittest.main()
