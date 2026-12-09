"""路徑效果的工具節點: 切換 / 索引切換 / 選單切換 pass on one of their inputs' outlines (or numbers), and the number nodes of the 工具 and
輸入 menus (整數, 布林, 選單, 限制, 映射範圍, 浮點曲線, 混合, 場景時間, 合併 / 分離 XYZ, 向量數學) are worked out on the vector side
(render.Renderer.number_of / vector_of), so they can feed path nodes."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRectF  # noqa: E402
from PySide6.QtGui import QPainterPath  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import edit, fx, nodegraph as ng, nodemenu, render, vector  # noqa: E402
from test_edit import proj  # noqa: E402

APP = QApplication.instance() or QApplication([])
DISP = (1920, 1080)


def square(side=100.0):
    p = QPainterPath()
    p.addRect(QRectF(0, 0, side, side))
    return vector.Layer(p, fill=(0.0, 1.0, 0.0, 1.0))


class PathToolTests(unittest.TestCase):
    def setUp(self):
        self.p = proj()
        self.eff = edit.add_effect(self.p, "c1", fx.PATHFX)
        self.r = render.Renderer()

    def add(self, node):
        return edit.add_graph_node(self.p, "c1", self.eff["id"], node)

    def vec(self, op):
        return self.add({"type": "source", "kind": "vector", "op": op})

    def tool(self, name):
        return self.add({"type": "filter", "ref": "builtin:nodes/" + name})

    def link(self, src, dst, sock, out=None):
        edit.connect_graph(self.p, "c1", self.eff["id"], src, dst, sock, out)

    def set(self, nid, name, v):
        self.eff["params"][ng.param_key(nid, name)] = v

    def out(self, layers=None, t=0):
        return self.r.run_pathfx(self.eff, layers if layers is not None else [square()], t, DISP)

    def number(self, nid, out=""):
        return self.r.number_of(self.eff, self.eff["graph"], nid, 0, DISP, 30, out)

    def two_ways(self, switch, sock):
        """Input → switch's first input, Input → 移動 (500 px right) → switch's `sock`; the switch → Output."""
        move = self.vec("move")
        self.set(move, "offset", [500.0, 0.0])
        self.link("input", move, "v1")
        self.link("input", switch, "src")
        self.link(move, switch, sock)
        self.link(switch, "output", "src")

    def left(self, out):
        return round(vector.add([out])[0].path.boundingRect().left()) if out else None

    def test_switch_passes_on_the_chosen_outline(self):
        sw = self.tool("switch")
        self.two_ways(sw, "yes")
        self.assertEqual(self.left(self.out()), 0)
        self.set(sw, "use_true", True)
        self.assertEqual(self.left(self.out()), 500)

    def test_switch_takes_a_number_and_a_boolean(self):
        sw = self.tool("switch")
        self.two_ways(sw, "yes")
        b = self.tool("boolean")
        self.link(b, sw, ng.PARAM + "use_true")
        self.assertEqual(self.left(self.out()), 0)
        self.set(b, "value", True)
        self.assertEqual(self.left(self.out()), 500)

    def test_index_switch_out_of_range_gives_nothing(self):
        sw = self.tool("index_switch")
        self.two_ways(sw, "i2")
        i = self.tool("integer")
        self.link(i, sw, ng.PARAM + "index")
        self.set(i, "value", 1)
        self.assertEqual(self.left(self.out()), 500)
        self.set(i, "value", 0)
        self.assertEqual(self.left(self.out()), 0)
        self.set(i, "value", 5)
        self.assertEqual(self.out(), [])

    def test_menu_switch_with_a_menu_and_its_selected_outputs(self):
        sw = self.tool("menu_switch")
        self.two_ways(sw, "i2")
        m = self.tool("menu")
        self.link(m, sw, ng.PARAM + "choice")
        self.assertEqual(self.left(self.out()), 0)
        self.set(m, "choice", "選項 2")
        self.assertEqual(self.left(self.out()), 500)
        self.assertEqual(self.number(m), 1.0)
        self.assertEqual((self.number(sw, "sel_src"), self.number(sw, "sel_i2")), (0.0, 1.0))

    def test_a_switch_through_a_path_node_and_a_muted_one(self):
        sw = self.tool("switch")
        move = self.vec("move")
        self.set(move, "offset", [500.0, 0.0])
        self.link("input", sw, "src")
        self.link(sw, move, "v1")                          # (a switch is taken by a path node's outline socket)
        self.link(move, "output", "src")
        self.assertEqual(self.left(self.out()), 500)
        self.set(sw, "use_true", True)                     # (真 has nothing linked)
        self.assertEqual(self.out(), [])
        self.eff["graph"]["nodes"][sw]["mute"] = True
        self.assertEqual(self.left(self.out()), 500)

    def test_numbers_through_the_utility_nodes(self):
        v = self.tool("value")
        self.set(v, "value", 0.75)
        c = self.tool("clamp")
        self.link(v, c, "src")
        self.set(c, "hi", 0.5)
        self.assertEqual(self.number(c), 0.5)
        mr = self.tool("map_range")
        self.link(v, mr, "src")
        self.set(mr, "to_max", 100.0)
        self.assertAlmostEqual(self.number(mr), 75.0)
        self.set(mr, "mode", "階梯")
        self.assertAlmostEqual(self.number(mr), 75.0)        # (4 steps: 0.75 is on one)
        fc = self.tool("float_curve")
        self.link(v, fc, "src")
        self.assertAlmostEqual(self.number(fc), 0.75, places=2)
        mix = self.tool("mix")
        self.set(mix, "data_type", "浮點")
        self.set(mix, "fac", 0.5)
        self.link(v, mix, "b")
        self.assertAlmostEqual(self.number(mix), 0.375)
        tm = self.tool("time")
        self.assertAlmostEqual(self.r.number_of(self.eff, self.eff["graph"], tm, 2 * ng.US, DISP, 30, "frame"), 60.0)
        self.assertAlmostEqual(self.r.number_of(self.eff, self.eff["graph"], tm, 2 * ng.US, DISP, 30, "seconds"), 2.0)

    def test_a_number_switch_feeds_a_path_node(self):
        sw = self.tool("switch")
        a, b = self.tool("value"), self.tool("value")
        self.set(a, "value", 0.0)
        self.set(b, "value", 300.0)
        self.link(a, sw, "src")
        self.link(b, sw, "yes")
        move = self.vec("move")
        self.link("input", move, "v1")
        self.link(sw, move, ng.PARAM + "offset")
        self.link(move, "output", "src")
        self.assertEqual(self.left(self.out()), 0)
        self.set(sw, "use_true", True)
        self.assertEqual(self.left(self.out()), 300)

    def test_vectors_into_a_vector_parameter(self):
        xyz = self.tool("combine_xyz")
        self.set(xyz, "x", 200.0)
        self.set(xyz, "y", -50.0)
        vm = self.tool("vector_math")
        self.set(vm, "op", "縮放")
        self.set(vm, "vec_scale", 2.0)
        self.link(xyz, vm, "src")
        move = self.vec("move")
        self.link("input", move, "v1")
        self.link(vm, move, ng.PARAM + "offset")
        self.link(move, "output", "src")
        box = vector.add([self.out()])[0].path.boundingRect()
        self.assertEqual((round(box.left()), round(box.top())), (400, -100))
        sep = self.tool("separate_xyz")
        self.link(vm, sep, "src")
        self.assertEqual(self.number(sep, "y"), -100.0)
        self.set(vm, "op", "長度")
        self.assertAlmostEqual(self.number(vm, "value"), (200.0 ** 2 + 50.0 ** 2) ** 0.5)

    def test_a_picture_number_is_not_guessed(self):
        c = self.tool("clamp")
        self.link(self.tool("tex_noise"), c, "src")
        self.assertIsNone(self.number(c))

    def test_compare_and_boolean_math(self):
        v = self.tool("value")
        self.set(v, "value", 30.0)
        c = self.tool("compare")
        self.link(v, c, "src")
        self.set(c, "value", 30.0)
        self.assertEqual(self.number(c), 1.0)
        self.set(c, "value", 31.0)
        self.assertEqual(self.number(c), 0.0)
        self.set(c, "op", "不等於")
        self.assertEqual(self.number(c), 1.0)
        self.set(c, "op", "小於")
        self.assertEqual(self.number(c), 1.0)
        self.set(c, "op", "大於等於")
        self.assertEqual(self.number(c), 0.0)
        b = self.tool("boolean_math")
        self.link(c, b, ng.PARAM + "a")                    # (a 0 or 1 into a boolean)
        self.assertEqual(self.number(b), 0.0)              # (0 and false)
        self.set(b, "op", "非")
        self.assertEqual(self.number(b), 1.0)
        self.set(b, "op", "互斥或")
        self.set(b, "b", True)
        self.assertEqual(self.number(b), 1.0)

    def test_the_switches_are_in_the_path_menu(self):
        tools = next(it for it in nodemenu.PATH_ROOT if it[0] == "menu" and it[1] == "工具")[2]
        for name in ("nodes/switch", "nodes/index_switch", "nodes/menu_switch"):
            self.assertIn(name, tools)
        self.assertIn("輸出", [it[1] for it in nodemenu.PATH_ROOT if it[0] == "menu"])


if __name__ == "__main__":
    unittest.main()
