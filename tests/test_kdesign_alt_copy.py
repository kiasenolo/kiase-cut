"""KiaseDesign: Alt and a drag on the canvas leaves the layers where they are and puts copies where it is let go, as KiaseCut's canvas does: the
copies show while dragging, they go to the artboard they lie on, it is one undo step, and 再製 goes on by the same distance."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tests  # noqa: E402,F401
from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402

from test_kdesign_artboards import Base, drag, mouse, on_page  # noqa: E402
from kiasecut import edit, project  # noqa: E402
from kiasedesign import shots  # noqa: E402

ALT = Qt.AltModifier


class AltCopyTests(Base):
    def setUp(self):
        super().setUp()
        self.s.set_level(self.b)
        shots.settle()
        self.w.add_shape("shape.rect", QRectF(50, 50, 120, 120))       # (the one layer of 畫板 2)
        shots.settle()
        self.one = self.ids(self.b)[0]
        self.n = len(self.s.history.undo_stack)

    def ids(self, kid):
        return [c["id"] for c in edit.layers(self.root["compounds"][kid])]

    def middle(self, kid, cid):
        x0, y0, x1, y1 = on_page(self.root, kid, cid)
        ox, oy = self.s.origin(kid)
        w, h = self.root["compounds"][kid]["width"], self.root["compounds"][kid]["height"]
        return self.at(kid, ((x0 + x1) / 2 - ox) / w, ((y0 + y1) / 2 - oy) / h)

    def copied(self, a, b, mods=ALT):
        drag(self.w.preview, a, b, mods)
        shots.settle()

    def test_a_copy_where_it_is_let_go(self):
        was, a = on_page(self.root, self.b, self.one), self.middle(self.b, self.one)
        self.copied(a, a + QPointF(0, 90))
        ids = self.ids(self.b)
        self.assertEqual(len(ids), 2)
        new = next(i for i in ids if i != self.one)
        self.assertEqual(on_page(self.root, self.b, self.one), was)
        now = on_page(self.root, self.b, new)
        self.assertGreater(now[1], was[1] + 50)
        self.assertAlmostEqual(now[2] - now[0], was[2] - was[0], places=3)
        self.assertEqual((self.s.selection.ids, self.s.primary), ({new}, new))
        self.assertFalse(self.s.live)
        self.assertEqual(len(self.s.history.undo_stack), self.n + 1)
        self.w.undo()
        self.assertEqual(self.ids(self.b), [self.one])

    def test_again_by_the_same_distance(self):
        a = self.middle(self.b, self.one)
        self.copied(a, a + QPointF(0, 60))
        first = self.s.primary
        self.w.layer_action("copy")
        shots.settle()
        y = [on_page(self.root, self.b, i)[1] for i in (self.one, first, self.s.primary)]
        self.assertEqual(len(self.ids(self.b)), 3)
        self.assertAlmostEqual(y[2] - y[1], y[1] - y[0], delta=1.01)

    def test_again_inside_a_group(self):
        self.w.add_shape("shape.rect", QRectF(200, 50, 60, 60))
        other = self.s.primary
        self.s.select({self.one, other}, self.one)
        self.w.layer_action("group")
        g = self.s.primary
        self.s.apply("縮放", lambda lvl: edit.set_param(lvl, g, "transform", "scale", 0.5))
        self.s.select({self.one}, self.one)
        shots.settle()
        x = lambda cid: self.s.clip(cid)["transform"]["x"]
        first = self.w.copy_dragged({self.one: {"x": x(self.one) + 0.2, "y": self.s.clip(self.one)["transform"]["y"]}})[0]["id"]
        self.w.layer_action("copy")
        second = self.s.primary
        self.w.layer_action("copy")
        third = self.s.primary
        self.assertEqual([edit.layer_parent(self.s.level(), c) for c in (first, second, third)], [g] * 3)
        for a, b in ((self.one, first), (first, second), (second, third)):
            self.assertAlmostEqual(x(b) - x(a), 0.2, delta=0.005)

    def test_onto_another_artboard(self):
        a = self.middle(self.b, self.one)
        self.copied(a, self.at(self.c, 0.5, 0.5))
        self.assertEqual((self.ids(self.b), len(self.ids(self.c)), self.s.kid), ([self.one], 1, self.c))

    def test_shown_while_dragging(self):
        pv, a = self.w.preview, self.middle(self.b, self.one)
        b = a + QPointF(0, 90)
        off = QPointF(8, 5)                                                # (beside the middle, where a line to snap to may be drawn)
        bare, fill = (self.shot().pixelColor((p + off).toPoint()) for p in (b, a))
        mouse(pv, "press", a)
        mouse(pv, "move", a + QPointF(0, 40), ALT)
        mouse(pv, "move", b, ALT)
        both = self.shot()
        self.assertEqual([both.pixelColor((p + off).toPoint()).name() for p in (a, b)], [fill.name()] * 2)
        self.assertNotEqual(bare.name(), fill.name())
        self.assertEqual(self.ids(self.b), [self.one])                     # (nothing is in the document yet)
        mouse(pv, "release", b, ALT)
        shots.settle()
        after = self.shot()
        self.assertEqual([after.pixelColor((p + off).toPoint()).name() for p in (a, b)], [fill.name()] * 2)

    def test_alt_let_go_in_the_middle_moves(self):
        pv, a = self.w.preview, self.middle(self.b, self.one)
        b = a + QPointF(0, 90)
        mouse(pv, "press", a)
        mouse(pv, "move", b, ALT)
        mouse(pv, "move", b)
        self.assertEqual(self.s.live_ids(), {self.one})
        mouse(pv, "release", b)
        shots.settle()
        self.assertEqual(self.ids(self.b), [self.one])

    def test_a_layer_with_a_parent(self):
        """Its numbers are its parent's space's, as the canvas gives them: the copy goes as far as the layer itself would."""
        self.w.add_shape("shape.circle", QRectF(200, 300, 100, 100))
        shots.settle()
        up = next(i for i in self.ids(self.b) if i != self.one)
        def bind(lvl):
            edit.set_param(lvl, up, "transform", "rotation", 30.0)
            edit.set_parent(lvl, self.one, up)
        self.s.apply("綁", bind)
        self.s.select({self.one}, self.one)
        shots.settle()
        was, a = on_page(self.root, self.b, self.one), self.middle(self.b, self.one)
        self.copied(a, a + QPointF(20, 50), Qt.ControlModifier)
        went = [n - w for n, w in zip(on_page(self.root, self.b, self.one), was)]
        self.w.undo()
        self.s.select({self.one}, self.one)
        shots.settle()
        self.copied(a, a + QPointF(20, 50), ALT | Qt.ControlModifier)
        new = next(i for i in self.ids(self.b) if i not in (self.one, up))
        for n, w, d in zip(on_page(self.root, self.b, new), was, went):
            self.assertAlmostEqual(n - w, d, delta=0.5)
        self.assertGreater(went[1], 50)
        self.assertEqual(self.w.copy_dragged({}), [])

    def test_several_and_in_a_group(self):
        self.w.add_shape("shape.circle", QRectF(50, 300, 120, 120))
        shots.settle()
        two = self.ids(self.b)
        self.s.select(set(two), two[0])
        shots.settle()
        a = self.middle(self.b, self.one)
        self.copied(a, a + QPointF(60, 0))
        self.assertEqual(len(self.ids(self.b)), 4)
        self.w.undo()
        self.s.select(set(two), two[0])
        self.w.layer_action("group")
        shots.settle()
        group = self.s.primary
        a = self.middle(self.b, group)
        self.s.select({self.one}, self.one)                                # (a layer in the group: its copy is in the group too)
        self.w.copy_dragged({self.one: {"x": 0.1, "y": 0.2}})
        g = edit.find(self.s.level(), group)[1]
        inside = [c for t in project.all_tracks(g["tracks"]) for c in t["clips"]]
        self.assertEqual((len(inside), len(self.ids(self.b))), (3, 1))
        new = next(c for c in inside if c["id"] == self.s.primary)
        self.assertEqual((new["transform"]["x"], new["transform"]["y"]), (0.1, 0.2))


if __name__ == "__main__":
    unittest.main()
