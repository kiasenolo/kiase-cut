"""轉成路徑片段: a vector node of a node effect becomes real path clips (render.Renderer.bake_vector, MainWindow.bake_vector_node)."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QSettings, QTimer  # noqa: E402
QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, tempfile.mkdtemp())
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tempfile.mkdtemp())
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import edit, fx, nodegraph as ng, project, render  # noqa: E402
from kiasecut.ui import pentool  # noqa: E402
from kiasecut.ui.main_window import MainWindow  # noqa: E402
from test_compound_mask import HAVE_GL, Scene  # noqa: E402
from test_edit import proj  # noqa: E402

APP = QApplication.instance() or QApplication([])
HOME = tempfile.mkdtemp()
MainWindow.app_root = lambda self: HOME
MainWindow.default_library_root = lambda self: os.path.join(HOME, "Library")
MainWindow.show_project_manager = lambda self, *a, **k: None


def run_for(seconds):
    loop = QEventLoop()
    QTimer.singleShot(round(seconds * 1000), loop.quit)
    loop.exec()


def build(scene, op="round"):
    """A view whose only clip has a node effect: a rectangle (centre 0.3, 0.2 of the half frame; 0.4 x 0.3) through 圓角, to the output."""
    p = proj()
    eff = edit.add_effect(p, "c1", fx.GRAPH)
    a = edit.add_graph_node(p, "c1", eff["id"], {"type": "source", "kind": "shape", "asset": {"key": "shape.rect", "colors": ("#ff8800", "#0000ff")}})
    eff["sources"][a].update(cx=0.3, cy=0.2, w=0.4, h=0.3)
    node = edit.add_graph_node(p, "c1", eff["id"], {"type": "source", "kind": "vector", "op": op})
    if op == "round":
        eff["params"][ng.param_key(node, "radius")] = 80.0
    edit.connect_graph(p, "c1", eff["id"], a, node, "v1")
    edit.connect_graph(p, "c1", eff["id"], node, "output", "src")
    view = scene.view()
    view["tracks"][0]["clips"][0]["effects"] = [eff]
    return view, eff, node


@unittest.skipUnless(HAVE_GL, "needs moderngl")
class BakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.scene = Scene(cls.dir)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def test_the_path_is_where_the_node_draws_it(self):
        view, eff, node = build(self.scene)
        r = render.Renderer()
        img = r.render(view, 0, 480, 270)
        got = r.bake_vector(view, 0, 480, 270, eff["id"], node)
        self.assertEqual(len(got), 1)
        box = got[0][1].boundingRect()
        orange = [(x, y) for y in range(270) for x in range(480)
                  if img.pixelColor(x, y).red() > 200 and 100 < img.pixelColor(x, y).green() < 200 and img.pixelColor(x, y).blue() < 80]
        xs, ys = [p[0] for p in orange], [p[1] for p in orange]
        self.assertAlmostEqual(box.left(), min(xs), delta=1.5)
        self.assertAlmostEqual(box.right(), max(xs), delta=1.5)
        self.assertAlmostEqual(box.top(), min(ys), delta=1.5)
        self.assertAlmostEqual(box.bottom(), max(ys), delta=1.5)
        self.assertEqual(r.bake_vector(view, 0, 480, 270, eff["id"], "nope"), [])

    def test_paint_goes_to_the_path_clip(self):
        view, eff, node = build(self.scene)
        lay = render.Renderer().bake_vector(view, 0, 480, 270, eff["id"], node)[0][0]
        look = pentool.look_of(lay)
        self.assertEqual(look["color"], "#ff8800ff")
        self.assertTrue(look["fill"])

    def test_main_window_makes_a_path_clip(self):
        view, eff, node = build(self.scene)
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.resize(1500, 950)
        win.show()
        p = project.new()
        p["width"], p["height"] = 1920, 1080
        p["tracks"] = view["tracks"]
        p["compounds"] = view["compounds"]
        win.set_project(project.link(p))
        run_for(0.3)
        win.timeline.selected_ids = {"top"}
        win.node_clip = lambda: "top"
        n = len(list(project.walk_clips(win.container()["tracks"])))
        win.bake_vector_node(eff["id"], node)
        run_for(0.3)
        clips = list(project.walk_clips(win.container()["tracks"]))
        self.assertEqual(len(clips), n + 1)
        new = next(c for c in clips if (c.get("asset") or {}).get("family") == "path")
        self.assertTrue(new["asset"]["fill"])
        win.do_undo()
        self.assertEqual(len(list(project.walk_clips(win.container()["tracks"]))), n)

    def test_several_outlines_are_one_undo_step(self):
        view, eff, node = build(self.scene, "array")                # (陣列: 5 copies, 5 outlines)
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.resize(1500, 950)
        win.show()
        p = project.new()
        p["width"], p["height"] = 1920, 1080
        p["tracks"] = view["tracks"]
        p["compounds"] = view["compounds"]
        win.set_project(project.link(p))
        run_for(0.3)
        win.timeline.selected_ids = {"top"}
        win.node_clip = lambda: "top"
        n = len(list(project.walk_clips(win.container()["tracks"])))
        win.bake_vector_node(eff["id"], node)
        run_for(0.3)
        self.assertEqual(len(list(project.walk_clips(win.container()["tracks"]))), n + 5)
        win.do_undo()
        self.assertEqual(len(list(project.walk_clips(win.container()["tracks"]))), n)

    def test_a_drag_on_a_point_handle_is_one_edit_of_the_node(self):
        view, eff, node = build(self.scene, "movepoints")
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.resize(1500, 950)
        win.show()
        p = project.new()
        p["width"], p["height"] = 1920, 1080
        p["tracks"] = view["tracks"]
        p["compounds"] = view["compounds"]
        win.set_project(project.link(p))
        run_for(0.3)
        win.timeline.selected_ids = {"top"}
        win.node_clip = lambda: "top"
        win.on_node_selected(eff["id"], node)
        self.assertEqual(win.node_gizmo, (eff["id"], node))
        clip = next(c for c in project.walk_clips(win.container()["tracks"]) if c["id"] == "top")
        from kiasecut import gizmos
        hs = gizmos.handles(gizmos.node_effect(clip["effects"][0], node), 0, 1920, 1080)
        self.assertEqual(len(hs), 4)
        vals = gizmos.dragged(hs[1], (hs[1]["local"][0] + 20.0, hs[1]["local"][1]), 1920, 1080, {})
        win.on_preview_params("top", "fx:" + eff["id"], {f"{node}.{k}": v for k, v in vals.items()})
        run_for(0.2)
        clip = next(c for c in project.walk_clips(win.container()["tracks"]) if c["id"] == "top")
        self.assertEqual(len(clip["effects"][0]["params"][ng.param_key(node, "edits")]), 1)
        win.do_undo()
        clip = next(c for c in project.walk_clips(win.container()["tracks"]) if c["id"] == "top")
        self.assertEqual(clip["effects"][0]["params"][ng.param_key(node, "edits")], [])


if __name__ == "__main__":
    unittest.main()
