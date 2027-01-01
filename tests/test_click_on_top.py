"""A click on the canvas picks what is seen there, also when a selected clip lies under it (a press drags the selected one all the
same); and Shift keeps a shape's proportions from its edges as from its corners."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tests  # noqa: E402,F401
from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402

from test_kdesign_artboards import Base, click, drag  # noqa: E402
from kiasecut import edit  # noqa: E402
from kiasecut.ui.preview import Preview  # noqa: E402
from kiasedesign import shots  # noqa: E402
from test_edit import S, clip, proj  # noqa: E402

SHIFT = Qt.ShiftModifier


class OnTheTimeline(unittest.TestCase):
    """KiaseCut's preview: c4 (small) lies on c1 (the whole canvas)."""

    def setUp(self):
        self.p = proj()
        c4 = clip("c4", 0, 2 * S)
        c4["transform"].update(scale=0.2, x=0.5)                # about (720, 270) on the widget
        self.p["tracks"][1]["clips"].append(c4)
        self.pv = Preview()
        self.pv.resize(960, 540)
        self.addCleanup(self.pv.deleteLater)
        self.picked, self.moved = [], []
        self.pv.clipPicked.connect(lambda c: self.picked.append(c["id"]))
        self.pv.selectionPicked.connect(lambda ids, primary: self.picked.append(ids))
        self.pv.movesCommitted.connect(lambda m: self.moved.append(set(m)))
        self.pv.paramsCommitted.connect(lambda cid, g, v: self.moved.append({cid}))

    def select(self, *ids):
        self.pv.set_scene(self.p, S // 2, ids[0], set(ids))

    def test_a_click_picks_what_lies_on_the_selected_one(self):
        self.select("c1")
        click(self.pv, QPointF(730, 280))
        self.assertEqual(self.picked, ["c4"])

    def test_a_drag_there_still_moves_the_selected_one(self):
        self.select("c1")
        drag(self.pv, QPointF(730, 280), QPointF(790, 300))
        self.assertEqual(self.picked, [])
        self.assertEqual(self.moved, [{"c1"}])

    def test_a_click_on_the_pivot_of_the_selected_one(self):
        edit.find(self.p, "c4")[1]["transform"]["x"] = 0.0       # (c4 is right on c1's 中心點)
        self.select("c1")
        click(self.pv, QPointF(480, 270))
        self.assertEqual(self.picked, ["c4"])

    def test_what_lies_under_is_not_picked(self):
        self.select("c4")
        click(self.pv, QPointF(730, 280))
        self.assertEqual(self.picked, [])

    def test_shift_click_adds_the_one_that_is_seen(self):
        self.select("c1")
        click(self.pv, QPointF(730, 280), SHIFT)
        self.assertEqual(self.picked, [{"c1", "c4"}])

    def test_several_selected_stay_selected(self):
        self.select("c1", "c4")
        click(self.pv, QPointF(730, 280))
        self.assertEqual(self.pv.selected_ids, {"c1", "c4"})


class InKiaseDesign(Base):
    def setUp(self):
        super().setUp()
        self.s.set_level(self.b)
        self.w.add_shape("shape.rect", QRectF(50, 50, 200, 100))
        self.rect = self.s.primary
        shots.settle()

    def box(self, cid):
        return next(b for b in self.w.preview.visible_boxes() if b.clip["id"] == cid)

    def at(self, x, y):
        pv = self.w.preview
        r = pv._rect()
        return QPointF(r.x() + x / pv.W * r.width(), r.y() + y / pv.H * r.height())

    def test_a_turned_text_on_the_selected_shape(self):
        self.w.add_shape("shape.rect", QRectF(100, 80, 40, 30))
        top = self.s.primary
        self.s.apply("旋轉", lambda lvl: edit.set_param(lvl, top, "transform", "rotation", 90))
        self.s.select({self.rect}, self.rect)
        shots.settle()
        click(self.w.preview, self.at(118, 98))
        self.assertEqual(self.s.selection.ids, {top})

    def sized(self, side, by, mods):
        b = self.box(self.rect)
        a = self.at(b.cx + side[0] * b.w / 2, b.cy + side[1] * b.h / 2)
        drag(self.w.preview, a, a + by, mods | Qt.ControlModifier)          # (Ctrl: nothing is snapped to)
        shots.settle()
        return self.box(self.rect)

    def test_shift_on_an_edge_keeps_the_proportions(self):
        was = self.box(self.rect)
        now = self.sized((1, 0), QPointF(40, 0), SHIFT)
        self.assertGreater(now.w, was.w + 10)
        self.assertAlmostEqual(now.w / now.h, was.w / was.h, delta=0.03)
        self.assertAlmostEqual(now.cx - now.w / 2, was.cx - was.w / 2, delta=1)       # (the other edge stays)
        self.assertAlmostEqual(now.cy, was.cy, delta=1)

    def test_an_edge_alone_goes_its_own_way(self):
        was = self.box(self.rect)
        now = self.sized((0, 1), QPointF(0, 30), Qt.NoModifier)
        self.assertGreater(now.h, was.h + 10)
        self.assertAlmostEqual(now.w, was.w, delta=0.6)

    def test_shift_on_an_artboards_edge(self):
        self.s.select_artboard(self.b)
        shots.settle()
        was = self.s.root["compounds"][self.b]
        w, h = was["width"], was["height"]
        r = self.w.canvas.board_rect(self.b)
        a = QPointF(r.right(), r.center().y())
        drag(self.w.preview, a, a + QPointF(50, 0), SHIFT)
        now = self.s.root["compounds"][self.b]
        self.assertGreater(now["width"], w + 10)
        self.assertAlmostEqual(now["width"] / now["height"], w / h, delta=0.01)


if __name__ == "__main__":
    unittest.main()
