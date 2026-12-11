"""KiaseDesign's shell (kiasedesign/, an experiment: see kiasedesign/WALLS.md): the window builds offscreen from KiaseCut's
UI kit, its panels are where Lunacy has them, a click on a shape on the canvas selects it in the layers and the inspector,
a move on the canvas is one undo step, and the node editor floats and docks back."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from kiasedesign.app import make_app  # noqa: E402

APP = make_app([])

from kiasecut import project  # noqa: E402
from kiasecut.ui.dockmodel import Split  # noqa: E402
from kiasedesign import shots  # noqa: E402
from kiasedesign.window import DesignWindow  # noqa: E402


def named(w, name):
    return next(c for c in project.walk_clips(w.session.level()["tracks"]) if c.get("name") == name)


def centre(w, c):
    """Where clip c's centre is on the canvas widget."""
    lvl = w.session.level()
    W, H = lvl["width"], lvl["height"]
    tf = c["transform"]
    return w.preview.canvas_to_widget(W / 2 + tf["x"] * W / 2, H / 2 - tf["y"] * H / 2).toPoint()


class SkeletonTests(unittest.TestCase):
    def setUp(self):
        self.w = DesignWindow()
        self.w.show()
        shots.settle(10)
        self.addCleanup(self.close)

    def close(self):
        self.w.shutdown()
        self.w.close()
        self.w.deleteLater()
        shots.settle()

    def test_the_panels_are_where_lunacy_has_them(self):
        lay = self.w.panels.layout
        root = lay.root
        self.assertIsInstance(root, Split)
        self.assertEqual(root.orient, "h")
        left, middle, right = root.children
        self.assertEqual((left.panels, right.panels), (["layers"], ["inspector"]))
        self.assertEqual(middle.orient, "v")                       # the tool bar above the canvas
        self.assertEqual([g.panels for g in middle.children], [["tools"], ["canvas"]])
        for key in ("layers", "canvas", "inspector", "tools"):
            self.assertTrue(self.w.panels[key].isVisible(), key)
        self.assertLess(self.w.layers.mapTo(self.w, QPoint()).x(), self.w.preview.mapTo(self.w, QPoint()).x())
        self.assertLess(self.w.preview.mapTo(self.w, QPoint()).x(), self.w.inspector.mapTo(self.w, QPoint()).x())
        self.assertLess(self.w.toolbar.mapTo(self.w, QPoint()).y(), self.w.preview.mapTo(self.w, QPoint()).y())

    def test_the_node_editor_floats_and_docks_back(self):
        lay = self.w.panels.layout
        g = lay.group_of("nodes")
        self.assertIsNotNone(lay.float_of(g), "the node editor is a window of its own by default")
        self.assertEqual(len(self.w.panels.windows), 1)
        self.w.dock_nodes()
        shots.settle()
        g = self.w.panels.layout.group_of("nodes")
        self.assertIsNone(self.w.panels.layout.float_of(g))
        self.assertIn("inspector", g.panels)                         # (back among its kind: the side panels)

    def test_the_canvas_shows_the_document(self):
        self.w.canvas.redraw()
        img = self.w.preview.image()
        self.assertIsNotNone(img)
        self.assertGreater(img.width(), 100)
        self.assertEqual([c["name"] for c in project.walk_clips(self.w.session.level()["tracks"]) if c["type"] == "group"],
                         ["Boolean", "Group"])
        self.assertEqual(self.w.layers.list.count(), 6)                # (the top level's layers, groups closed)

    def test_a_click_on_a_shape_selects_it_in_the_layers_and_the_inspector(self):
        rect = named(self.w, "Rectangle")
        QTest.mouseClick(self.w.preview, Qt.LeftButton, Qt.NoModifier, centre(self.w, rect))
        shots.settle()
        self.assertEqual(self.w.session.selected_ids, {rect["id"]})
        picked = [it.data(Qt.UserRole) for it in self.w.layers.list.selectedItems()]
        self.assertEqual(picked, [rect["id"]])
        self.assertEqual(self.w.inspector.clip_ids, [rect["id"]])
        self.assertEqual(self.w.inspector.widgets[("asset", "w")].value(), 300)      # (its own values: 素材參數)

    def test_a_layer_picked_in_the_list_is_selected_on_the_canvas(self):
        ell = named(self.w, "Ellipse")
        row = next(i for i in range(self.w.layers.list.count()) if self.w.layers.list.item(i).data(Qt.UserRole) == ell["id"])
        self.w.layers.list.item(row).setSelected(True)
        shots.settle()
        self.assertEqual(self.w.session.selected_ids, {ell["id"]})
        self.assertEqual(self.w.preview.selected_id, ell["id"])
        self.assertEqual(self.w.inspector.clip_ids, [ell["id"]])

    def test_a_shape_inside_a_group_opens_the_group_in_the_list(self):
        star = self.w.pick("Star")
        shots.settle()
        ids = [self.w.layers.list.item(i).data(Qt.UserRole) for i in range(self.w.layers.list.count())]
        self.assertIn(star["id"], ids)
        self.assertTrue(self.w.panels.docks["nodes"].stack.currentIndex() == 0)   # (it has a node effect: the editor shows it)
        self.assertEqual(self.w.nodes.clip["id"], star["id"])

    def test_a_move_on_the_canvas_is_one_undo_step(self):
        rect = named(self.w, "Rectangle")
        x0, y0 = rect["transform"]["x"], rect["transform"]["y"]
        a = centre(self.w, rect)
        b = a + QPoint(80, 40)
        QTest.mousePress(self.w.preview, Qt.LeftButton, Qt.NoModifier, a)
        for i in range(1, 11):
            QTest.mouseMove(self.w.preview, a + (b - a) * i / 10)
        QTest.mouseRelease(self.w.preview, Qt.LeftButton, Qt.NoModifier, b)
        shots.settle()
        moved = self.w.session.clip(rect["id"])["transform"]
        self.assertGreater(moved["x"], x0)
        self.assertLess(moved["y"], y0)
        self.assertEqual([u[0] for u in self.w.session.history.undo_stack], ["移動位置"])
        QTest.keyClick(self.w, Qt.Key_Z, Qt.ControlModifier)
        shots.settle()
        back = self.w.session.clip(rect["id"])["transform"]
        self.assertEqual((back["x"], back["y"]), (x0, y0))
        self.assertEqual(self.w.session.selected_ids, {rect["id"]})         # (still selected: the clip is still there)
        self.w.redo()
        self.assertEqual(self.w.session.clip(rect["id"])["transform"]["x"], moved["x"])

    def test_an_inspector_edit_and_a_boolean_are_undone(self):
        rect = self.w.pick("Rectangle")
        shots.settle()
        self.w.inspector.paramEdited.emit([rect["id"]], "asset", "w", 420.0)
        self.assertEqual(self.w.session.clip(rect["id"])["asset"]["w"], 420.0)
        ell = named(self.w, "Ellipse")
        self.w.session.select({rect["id"], ell["id"]}, rect["id"])
        self.w.boolean("union", "聯集")
        g = self.w.session.clip(self.w.session.primary)
        self.assertEqual((g["type"], g["matte"]["boolean"]), ("group", "union"))
        self.w.undo()
        self.w.undo()
        self.assertEqual(self.w.session.clip(rect["id"])["asset"]["w"], 300)
        self.assertNotIn(g["id"], {c["id"] for c in project.walk_clips(self.w.session.level()["tracks"])})

    def test_the_shape_tool_draws_a_rectangle(self):
        before = len(list(project.walk_clips(self.w.session.level()["tracks"])))
        self.w.use_tool("rect")
        pv = self.w.preview
        a, b = pv.canvas_to_widget(900, 600).toPoint(), pv.canvas_to_widget(1100, 760).toPoint()
        QTest.mousePress(pv, Qt.LeftButton, Qt.NoModifier, a)
        for i in range(1, 6):
            QTest.mouseMove(pv, a + (b - a) * i / 5)
        QTest.mouseRelease(pv, Qt.LeftButton, Qt.NoModifier, b)
        shots.settle()
        self.assertEqual(len(list(project.walk_clips(self.w.session.level()["tracks"]))), before + 1)
        new = self.w.session.clip(self.w.session.primary)
        self.assertEqual(new["asset"]["family"], "rect")
        self.assertEqual(self.w.tool, "select")                      # (one shape, then back to 選取)


if __name__ == "__main__":
    unittest.main()
