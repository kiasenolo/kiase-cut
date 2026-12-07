"""路徑節點: 修剪路徑 (a stretch of every outline) and 沿路徑取點 (points spaced along it) - the geometry in vector.py, and the nodes that
take their numbers (nodegraph, render.vector_layers)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, QRectF  # noqa: E402
from PySide6.QtGui import QPainterPath  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import edit, fx, nodegraph as ng, render, vector  # noqa: E402
from test_edit import proj  # noqa: E402

APP = QApplication.instance() or QApplication([])


def line(x0, x1):
    p = QPainterPath()
    p.moveTo(x0, 0)
    p.lineTo(x1, 0)
    return vector.Layer(p, fill=None, stroke=(1.0, 0.0, 0.0, 1.0), width=4.0)


def square(side=100.0):
    p = QPainterPath()
    p.addRect(QRectF(0, 0, side, side))
    return vector.Layer(p, fill=(0.0, 1.0, 0.0, 1.0))


def xs(layer):
    b = layer.path.boundingRect()
    return round(b.left(), 1), round(b.right(), 1)


class GeometryTests(unittest.TestCase):
    def test_a_stretch_of_a_line(self):
        out = vector.trimmed([line(0, 200)], 25, 75)
        self.assertEqual(len(out), 1)
        self.assertEqual(xs(out[0]), (50.0, 150.0))
        self.assertEqual((out[0].width, out[0].stroke, out[0].fill), (4.0, (1.0, 0.0, 0.0, 1.0), None))       # (its own line)

    def test_the_whole_and_none(self):
        self.assertEqual(xs(vector.trimmed([line(0, 200)], 0, 100)[0]), (0.0, 200.0))
        self.assertEqual(vector.trimmed([line(0, 200)], 40, 40), [])
        self.assertEqual(vector.trimmed([line(0, 200)], 80, 20), [])

    def test_offset_moves_the_stretch_along_an_open_line_and_stops_at_its_ends(self):
        self.assertEqual(xs(vector.trimmed([line(0, 200)], 0, 50, offset=25)[0]), (50.0, 150.0))
        self.assertEqual(xs(vector.trimmed([line(0, 200)], 0, 50, offset=75)[0]), (150.0, 200.0))       # (cut at the end: no wrapping)

    def test_a_filled_shape_becomes_a_line_of_its_colour(self):
        out = vector.trimmed([square()], 0, 50)
        self.assertEqual(len(out), 1)
        self.assertIsNone(out[0].fill)
        self.assertEqual((out[0].stroke, out[0].width), ((0.0, 1.0, 0.0, 1.0), 8.0))
        b = out[0].path.boundingRect()
        self.assertAlmostEqual(b.width() + b.height(), 200.0, delta=1.0)          # (half the outline's 400 px: two sides)
        self.assertEqual(vector.trimmed([square()], 0, 50, width=20)[0].width, 20.0)

    def test_a_closed_outline_goes_round(self):
        q = vector.trimmed([square()], 0, 25, offset=87.5)[0].path           # (a quarter, from the middle of the left side round the corner)
        self.assertEqual((q.elementAt(0).x, q.elementAt(0).y), (0.0, 50.0))
        b = q.boundingRect()
        self.assertEqual((round(b.top()), round(b.bottom())), (0, 50))
        full = vector.trimmed([square()], 0, 100)[0].path
        self.assertTrue(full.elementCount() >= 5)

    def test_points_spaced_along_a_line(self):
        out = vector.dotted([line(0, 100)], 5, 0, 100, 10)
        self.assertEqual(len(out), 1)
        self.assertEqual((out[0].fill, out[0].stroke), ((1.0, 0.0, 0.0, 1.0), None))
        b = out[0].path.boundingRect()
        self.assertEqual((round(b.left()), round(b.right())), (-5, 105))          # (a dot at each end: 0 and 100, 10 px across)
        for x in (0, 25, 50, 75, 100):
            self.assertTrue(out[0].path.contains(QPointF(x, 0)), x)
        self.assertFalse(out[0].path.contains(QPointF(12.5, 0)))

    def test_points_round_a_closed_outline_have_no_double_at_the_start(self):
        path = vector.dotted([square()], 4, 0, 100, 6)[0].path
        for pt in ((0, 0), (100, 0), (100, 100), (0, 100)):
            self.assertTrue(path.contains(QPointF(*pt)), pt)
        self.assertEqual(path.elementCount(), 4 * 13)                          # (four circles of Qt's 13 elements)

    def test_one_point_sits_in_the_middle_of_its_stretch(self):
        path = vector.dotted([line(0, 100)], 1, 20, 60, 4)[0].path
        self.assertTrue(path.contains(QPointF(40, 0)))


class InstanceTests(unittest.TestCase):
    def test_points_know_where_they_are_and_which_way_the_outline_goes(self):
        pts = vector.dotted([line(0, 100)], 3, 0, 100, 4)[0].points
        self.assertEqual([(round(x), round(y), round(d)) for x, y, d, _f in pts], [(0, 0, 0), (50, 0, 0), (100, 0, 0)])
        self.assertEqual([round(f, 2) for *_a, f in pts], [0.0, 0.5, 1.0])
        down = QPainterPath()
        down.moveTo(0, 0)
        down.lineTo(0, 100)
        pts = vector.dotted([vector.Layer(down, None, (1.0, 1.0, 1.0, 1.0), 2.0)], 2, 0, 100, 4)[0].points
        self.assertEqual(round(pts[0][2]), 90)                                  # (down the canvas)

    def test_points_follow_a_move_and_a_turn(self):
        lay = vector.dotted([line(0, 100)], 2, 0, 100, 4)
        moved = vector.moved(lay, 10, 20)[0].points
        self.assertEqual([(round(x), round(y)) for x, y, *_ in moved], [(10, 20), (110, 20)])
        turned = vector.rotated(lay, 90, about_frame=True)[0].points
        self.assertEqual([(round(x), round(y), round(d)) for x, y, d, _f in turned], [(0, 0, 90), (0, 100, 90)])

    def test_a_copy_of_the_shape_on_every_point(self):
        pts = vector.dotted([line(0, 100)], 3, 0, 100, 4)
        sq = square(10)
        out = vector.instanced(pts, [sq], follow=False)
        self.assertEqual(len(out), 3)
        centres = sorted(round(o.path.boundingRect().center().x()) for o in out)
        self.assertEqual(centres, [0, 50, 100])                               # (the shape's own centre on each point)
        self.assertEqual(vector.instanced([square()], [sq]), [])              # (outlines that are not points: nothing)

    def test_the_copies_turn_to_the_way_the_line_goes_and_take_scale_and_turn(self):
        down = QPainterPath()
        down.moveTo(0, 0)
        down.lineTo(0, 100)
        pts = vector.dotted([vector.Layer(down, None, (1.0, 1.0, 1.0, 1.0), 2.0)], 2, 0, 100, 4)
        bar = QPainterPath()
        bar.addRect(QRectF(-20, -2, 40, 4))                                    # (a bar pointing right)
        follow = vector.instanced(pts, [vector.Layer(bar)], follow=True)
        box = follow[0].path.boundingRect()
        self.assertAlmostEqual(box.width(), 4.0, delta=0.1)                    # (now pointing down: tall)
        self.assertAlmostEqual(box.height(), 40.0, delta=0.1)
        still = vector.instanced(pts, [vector.Layer(bar)], follow=False)[0].path.boundingRect()
        self.assertAlmostEqual(still.width(), 40.0, delta=0.1)
        big = vector.instanced(pts, [vector.Layer(bar)], follow=False, scale=200)[0].path.boundingRect()
        self.assertAlmostEqual(big.width(), 80.0, delta=0.1)
        extra = vector.instanced(pts, [vector.Layer(bar)], follow=False, rotate=90)[0].path.boundingRect()
        self.assertAlmostEqual(extra.height(), 40.0, delta=0.1)


class NodeTests(unittest.TestCase):
    def graph(self, op, **params):
        p = proj()
        eff = edit.add_effect(p, "c1", fx.GRAPH)
        node = edit.add_graph_node(p, "c1", eff["id"], {"type": "source", "kind": "vector", "op": op})
        shape = edit.add_graph_node(p, "c1", eff["id"], {"type": "source", "kind": "shape", "asset": {"key": "shape.rect", "colors": ("#ffffff", "#000000")}})
        edit.connect_graph(p, "c1", eff["id"], shape, node, "v1")
        for k, v in params.items():
            eff["params"][ng.param_key(node, k)] = v
        return eff, node

    def layers(self, eff, node):
        return render.Renderer().vector_layers(eff, eff["graph"], node, 0, (1920, 1080), 30)

    def test_the_nodes_are_in_the_path_menu_and_take_one_input(self):
        for op in ("trim", "points"):
            self.assertIn(op, ng.SINGLE_OPS)
            self.assertEqual(ng.vecop_def({"op": op, "kind": "vector", "type": "source"}).category, "路徑")
        eff, node = self.graph("trim")
        with self.assertRaises(edit.EditError):
            edit.node_item(proj(), "c1", eff["id"], node, "add")

    def test_trim_node_takes_its_numbers(self):
        eff, node = self.graph("trim", start=0.0, end=50.0, width=12.0)
        out = self.layers(eff, node)
        self.assertEqual(len(out), 1)
        self.assertEqual((out[0].width, out[0].fill), (12.0, None))
        whole = self.layers(*self.graph("trim"))
        self.assertGreater(whole[0].path.length(), out[0].path.length() * 1.8)

    def test_instance_node_puts_the_shape_on_the_points(self):
        p = proj()
        eff = edit.add_effect(p, "c1", fx.GRAPH)
        add = lambda node: edit.add_graph_node(p, "c1", eff["id"], node)
        points = add({"type": "source", "kind": "vector", "op": "points"})
        inst = add({"type": "source", "kind": "vector", "op": "instance"})
        ring = add({"type": "source", "kind": "shape", "asset": {"key": "shape.circle", "colors": ("#ffffff", "#000000")}})
        star = add({"type": "source", "kind": "shape", "asset": {"key": "shape.star", "colors": ("#ffffff", "#000000")}})
        eff["sources"][star].update(w=0.05, h=0.05)
        edit.connect_graph(p, "c1", eff["id"], ring, points, "v1")
        edit.connect_graph(p, "c1", eff["id"], points, inst, "v1")
        edit.connect_graph(p, "c1", eff["id"], star, inst, "v2")
        eff["params"][ng.param_key(points, "count")] = 8
        eff["params"][ng.param_key(inst, "follow")] = False
        out = self.layers(eff, inst)
        self.assertEqual(len(out), 8)
        self.assertEqual([s for s, _ in ng.sockets(eff["graph"]["nodes"][inst]) if s.startswith("v")], ["v1", "v2"])
        with self.assertRaises(edit.EditError):
            edit.node_item(p, "c1", eff["id"], inst, "add")
        self.assertEqual(self.layers(eff, points)[0].path.elementCount(), 8 * 13)     # (the points node alone still gives its dots)

    def test_points_node_takes_its_numbers(self):
        eff, node = self.graph("points", count=6, size=10.0)
        out = self.layers(eff, node)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0].path.elementCount(), 6 * 13)


if __name__ == "__main__":
    unittest.main()
