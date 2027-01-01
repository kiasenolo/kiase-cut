"""KiaseDesign: picture files dragged in (kiasedesign/imagedrop.py) - onto the canvas, into a group, onto the layer list - become
layers where they were let go; with Alt onto a picture they replace it, as 取代圖片… does."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tests  # noqa: E402,F401
from PySide6.QtCore import QMimeData, QPointF, QRectF, Qt, QUrl  # noqa: E402
from PySide6.QtGui import QColor, QDragEnterEvent, QDragMoveEvent, QDropEvent, QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from test_kdesign_artboards import Base, on_page  # noqa: E402
from kiasecut import edit  # noqa: E402
from kiasedesign import document, shots  # noqa: E402
from kiasedesign.window import AB  # noqa: E402

FREE = Qt.ControlModifier                                  # (nothing is snapped to)


class DropTests(Base):
    def setUp(self):
        super().setUp()
        self.s.set_level(self.b)
        shots.settle()
        self.steps = len(self.s.history.undo_stack)

    def png(self, name, w, h):
        path = os.path.join(self.dir, name + ".png")
        img = QImage(w, h, QImage.Format_ARGB32)
        img.fill(QColor("#336699"))
        img.save(path)
        return path

    def files(self, *paths):
        md = QMimeData()
        md.setUrls([QUrl.fromLocalFile(p) for p in paths])
        return md

    def drop(self, widget, md, pos, mods=Qt.NoModifier):
        QApplication.sendEvent(widget, QDragEnterEvent(QPointF(pos).toPoint(), Qt.CopyAction, md, Qt.LeftButton, mods))
        QApplication.sendEvent(widget, QDragMoveEvent(QPointF(pos).toPoint(), Qt.CopyAction, md, Qt.LeftButton, mods))
        QApplication.sendEvent(widget, QDropEvent(QPointF(pos), Qt.CopyAction, md, Qt.LeftButton, mods))
        shots.settle()

    def ids(self, kid):
        return [c["id"] for c in edit.layers(self.root["compounds"][kid])]

    def middle(self, kid, cid):
        x0, y0, x1, y1 = on_page(self.root, kid, cid)
        return (x0 + x1) / 2, (y0 + y1) / 2

    def on_widget(self, kid, cid):
        """The widget point layer cid's middle is at."""
        x, y = self.middle(kid, cid)
        return QPointF(self.w.canvas.to_widget(x, y))

    def place(self, *size):
        made = self.w.place_images([self.png("was", *size)])[0]["id"]
        shots.settle()
        self.steps = len(self.s.history.undo_stack)
        return made

    def test_onto_an_artboard(self):
        was = self.ids(self.a)
        p = self.w.canvas.board_rect(self.a).center() + QPointF(30, 20)
        self.drop(self.w.preview, self.files(self.png("a", 60, 40)), p, FREE)
        new = [i for i in self.ids(self.a) if i not in was]
        self.assertEqual(len(new), 1)
        self.assertEqual(self.ids(self.a)[0], new[0])                       # (on top)
        x, y = self.w.canvas.to_page(p)
        self.assertAlmostEqual(self.middle(self.a, new[0])[0], x, delta=1)
        self.assertAlmostEqual(self.middle(self.a, new[0])[1], y, delta=1)
        self.assertEqual(self.s.selection.ids, set(new))

    def test_a_big_one_fits_in_one_undo_step(self):
        self.drop(self.w.preview, self.files(self.png("big", 9000, 3000)), self.w.canvas.board_rect(self.b).center(), FREE)
        new = self.s.primary
        x0, _y0, x1, _y1 = on_page(self.root, self.b, new)
        self.assertAlmostEqual(x1 - x0, self.root["compounds"][self.b]["width"], delta=1)
        self.assertEqual(len(self.s.history.undo_stack), self.steps + 1)

    def test_into_a_group(self):
        ids = []
        for x in (40, 160):
            self.w.add_shape("shape.rect", QRectF(x, 40, 80, 80))
            ids.append(self.s.primary)
        self.s.select(set(ids), ids[0])
        self.w.layer_action("group")
        g = self.s.primary
        self.s.select((), None)
        shots.settle()
        pv, r = self.w.preview, self.w.preview._rect()
        at = QPointF(r.x() + 70 / pv.W * r.width(), r.y() + 70 / pv.H * r.height())
        self.drop(pv, self.files(self.png("in", 20, 20)), at, FREE)
        self.assertEqual(edit.layer_parent(self.s.level(), self.s.primary), g)

    def test_alt_replaces_the_picture(self):
        cid = self.place(200, 100)
        self.s.apply("旋轉", lambda lvl: edit.set_param(lvl, cid, "transform", "rotation", 90))
        shots.settle()
        self.steps += 1
        n, was, mid = len(self.ids(self.b)), on_page(self.root, self.b, cid), self.middle(self.b, cid)
        self.drop(self.w.preview, self.files(self.png("new", 400, 400)), self.on_widget(self.b, cid), Qt.AltModifier)
        c = edit.find(self.s.level(), cid)[1]
        self.assertEqual(len(self.ids(self.b)), n)
        self.assertEqual((c["media"]["width"], c["media"]["height"], c["transform"]["rotation"]), (400, 400, 90))
        now = on_page(self.root, self.b, cid)
        self.assertAlmostEqual(now[2] - now[0], min(was[2] - was[0], was[3] - was[1]), delta=1)        # (fits where the old one was)
        self.assertAlmostEqual(now[3] - now[1], min(was[2] - was[0], was[3] - was[1]), delta=1)
        self.assertAlmostEqual(self.middle(self.b, cid)[0], mid[0], delta=1)
        self.assertEqual(len(self.s.history.undo_stack), self.steps + 1)

    def test_alt_on_a_shape_adds(self):
        self.w.add_shape("shape.rect", QRectF(40, 40, 100, 100))
        shape = self.s.primary
        shots.settle()
        self.drop(self.w.preview, self.files(self.png("new", 20, 20)), self.on_widget(self.b, shape), Qt.AltModifier | FREE)
        self.assertIn(shape, self.ids(self.b))
        self.assertNotEqual(self.s.primary, shape)

    def test_all_of_several_picked_are_replaced(self):
        a, b = self.place(200, 100), self.place(100, 100)
        self.s.select({a, b}, a)
        self.w.image_drop.on_replace(self.png("new", 50, 50), a)
        self.assertEqual([edit.find(self.s.level(), i)[1]["media"]["width"] for i in (a, b)], [50, 50])

    def test_a_file_that_is_no_picture_changes_nothing(self):
        cid = self.place(200, 100)
        path = os.path.join(self.dir, "notes.png")
        with open(path, "w") as fh:
            fh.write("not a picture")
        self.w.image_drop.replace(path, [cid])
        self.assertEqual(len(self.s.history.undo_stack), self.steps)

    def test_onto_the_layer_list(self):
        for x in (40, 160):
            self.w.add_shape("shape.rect", QRectF(x, 40, 80, 80))
        shots.settle()
        order, steps = self.ids(self.b), len(self.s.history.undo_stack)
        self.w.image_drop.on_list([], [self.png("l", 20, 20)], 1, AB + self.b)
        now = self.ids(self.b)
        self.assertEqual([i for i in now if i in order], order)
        self.assertNotIn(now[1], order)
        self.assertEqual(len(self.s.history.undo_stack), steps + 1)
        self.w.image_drop.on_list([], [self.png("m", 20, 20)], 0, AB + self.a)          # (another artboard's rows)
        self.assertEqual(self.s.kid, self.a)
        x, y, w, h = document.rect_of(self.root, self.a)
        self.assertAlmostEqual(self.middle(self.a, self.s.primary)[0], x + w / 2, delta=1)

    def test_the_menu_offers_it_for_pictures_only(self):
        cid = self.place(20, 20)
        replaces = self.w.layers.replaces
        self.assertTrue(replaces(self.s.clip(cid)))
        self.w.add_shape("shape.rect", QRectF(40, 40, 80, 80))
        self.assertFalse(replaces(self.s.clip(self.s.primary)))


if __name__ == "__main__":
    unittest.main()
