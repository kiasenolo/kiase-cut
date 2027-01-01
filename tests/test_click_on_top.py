"""A click on the canvas picks what is seen there, also when a selected clip lies under it (a press drags the selected one all the
same)."""""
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


if __name__ == "__main__":
    unittest.main()
