"""KiaseDesign's shell (kiasedesign/, an experiment: see kiasedesign/WALLS.md), laid out as Lunacy v15: the window builds
offscreen from KiaseCut's UI kit; the canvas fills it and the icon rail, tool bar, context tool bar and right panel are cards
over it; a click on a shape on the canvas selects it in the layers and the right panel; a move is one undo step; Alt+1 opens
and closes 圖層; a tool group's flyout picks a tool; the context tool bar is there only with a selection; each document tab
keeps its own selection; the node editor floats and docks back."""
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


def layer_ids(w):
    lst = w.layers.list
    return [lst.item(i).data(Qt.UserRole) for i in range(lst.count())]


class SkeletonTests(unittest.TestCase):
    def setUp(self):
        self.w = DesignWindow()
        self.w.show()
        shots.settle(10)
        self.w.fit_all()
        shots.settle()
        self.addCleanup(self.close)

    def close(self):
        self.w.shutdown()
        self.w.close()
        self.w.deleteLater()
        shots.settle()

    def x(self, widget):
        return widget.mapTo(self.w.stage, QPoint()).x()

    # -- the layout ------------------------------------------------------------------------------------
    def test_the_canvas_fills_the_window_and_the_cards_are_over_it(self):
        w = self.w
        self.assertEqual(w.preview.geometry(), w.stage.rect())
        self.assertFalse(w.side.isVisible(), "the rail's panel is closed as the window opens")
        self.assertLess(self.x(w.rail), self.x(w.tools))
        self.assertLess(self.x(w.tools), self.x(w.design))
        self.assertGreater(w.design.geometry().right(), w.stage.width() - 20)          # (the right panel along the right edge)
        for card in (w.rail, w.tools, w.design):
            self.assertTrue(card.isVisible())
            self.assertTrue(w.stage.rect().contains(card.geometry()))
        self.assertFalse(w.context.isVisible(), "no selection: no context tool bar")
        gw = next(gw for g, gw in w.panels.groupw.items() if g.panels == ["canvas"])
        self.assertFalse(gw.title.isVisible(), "the canvas has no dock title bar")
        self.assertEqual([w.topbar.menus.actions()[i].text() for i in range(6)], ["檔案", "編輯", "圖層", "文字", "檢視", "說明"])
        self.assertTrue(w.label.text().startswith("畫板 1") and "1280×840" in w.label.text())

    def test_alt_1_opens_and_closes_the_layers(self):
        w = self.w
        x0 = self.x(w.tools)
        QTest.keyClick(w, Qt.Key_1, Qt.AltModifier)
        shots.settle()
        self.assertTrue(w.side.isVisible())
        self.assertIs(w.side.stack.currentWidget(), w.layers_page)
        self.assertTrue(w.rail.buttons["layers"].isChecked())
        self.assertGreater(self.x(w.tools), x0)                             # (the tool bar moves over beside it)
        QTest.keyClick(w, Qt.Key_2, Qt.AltModifier)                          # (one panel at a time)
        shots.settle()
        self.assertIs(w.side.stack.currentWidget(), w.side.pages["components"])
        QTest.keyClick(w, Qt.Key_2, Qt.AltModifier)                          # (its key again: closed)
        shots.settle()
        self.assertFalse(w.side.isVisible())
        w.rail.buttons["layers"].click()
        self.assertTrue(w.side.isVisible())
        w.rail.buttons["layers"].click()
        self.assertFalse(w.side.isVisible())

    def test_the_side_panel_width_is_dragged(self):
        w = self.w
        w.toggle_rail("layers")
        before = w.side.width()
        w.side.grip.moved.emit(60)
        shots.settle()
        self.assertEqual(w.side.width(), before + 60)

    def test_the_node_editor_floats_and_docks_back(self):
        lay = self.w.panels.layout
        g = lay.group_of("nodes")
        self.assertIsNotNone(lay.float_of(g), "the node editor is a window of its own by default")
        self.w.dock_nodes()
        shots.settle()
        g = self.w.panels.layout.group_of("nodes")
        self.assertIsNone(self.w.panels.layout.float_of(g))

    def test_the_canvas_shows_the_document(self):
        self.w.canvas.redraw()
        img = self.w.preview.image()
        self.assertIsNotNone(img)
        self.assertGreater(img.width(), 100)
        self.assertEqual(self.w.layers.list.count(), 6)                # (the top level's layers, groups closed)

    # -- selection -------------------------------------------------------------------------------------
    def test_a_click_on_a_shape_selects_it_in_the_layers_and_the_right_panel(self):
        rect = named(self.w, "Rectangle")
        QTest.mouseClick(self.w.preview, Qt.LeftButton, Qt.NoModifier, centre(self.w, rect))
        shots.settle()
        self.assertEqual(self.w.session.selected_ids, {rect["id"]})
        picked = [it.data(Qt.UserRole) for it in self.w.layers.list.selectedItems()]
        self.assertEqual(picked, [rect["id"]])
        self.assertEqual(self.w.design.clip_ids, [rect["id"]])
        self.assertEqual(round(self.w.design.fields["W"].value()), 300)
        self.assertEqual(round(self.w.design.fields["H"].value()), 180)

    def test_a_layer_picked_in_the_list_is_selected_on_the_canvas(self):
        ell = named(self.w, "Ellipse")
        row = layer_ids(self.w).index(ell["id"])
        self.w.layers.list.item(row).setSelected(True)
        shots.settle()
        self.assertEqual(self.w.session.selected_ids, {ell["id"]})
        self.assertEqual(self.w.preview.selected_id, ell["id"])
        self.assertEqual(self.w.design.clip_ids, [ell["id"]])

    def test_a_shape_inside_a_group_opens_the_group_and_its_node_effect(self):
        star = self.w.pick("Star")
        shots.settle()
        self.assertIn(star["id"], layer_ids(self.w))
        self.assertEqual(self.w.nodes.clip["id"], star["id"])
        effect = star["effects"][0]["id"]
        self.assertIn("nodes:" + effect, self.w.design.fields)         # (效果: its node effect opens the node editor)

    def test_boolean_children_show_their_operation(self):
        self.w.pick("Hole")
        shots.settle()
        lst = self.w.layers.list
        row = lst.itemWidget(lst.item(layer_ids(self.w).index(named(self.w, "Hole")["id"])))
        self.assertEqual(row.op_icon.text(), "−")

    def test_the_layer_search_hides_the_others(self):
        self.w.layers_page.search.setText("ell")
        shots.settle()
        lst = self.w.layers.list
        shown = [lst.item(i).data(Qt.UserRole) for i in range(lst.count()) if not lst.item(i).isHidden()]
        self.assertEqual(shown, [named(self.w, "Ellipse")["id"]])

    # -- edits -----------------------------------------------------------------------------------------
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
        self.assertEqual(self.w.session.selected_ids, {rect["id"]})
        self.w.redo()
        self.assertEqual(self.w.session.clip(rect["id"])["transform"]["x"], moved["x"])

    def test_a_panel_edit_is_undone(self):
        rect = self.w.pick("Rectangle")
        shots.settle()
        self.w.design._set("W", 420.0)
        self.assertEqual(self.w.session.clip(rect["id"])["asset"]["w"], 420.0)
        self.assertEqual(round(self.w.design.fields["W"].value()), 420)
        self.w.undo()
        self.assertEqual(self.w.session.clip(rect["id"])["asset"]["w"], 300)

    def test_the_context_tool_bar_is_there_only_with_a_selection_and_its_union_makes_a_boolean_group(self):
        w = self.w
        self.assertFalse(w.context.isVisible())
        rect, ell = named(w, "Rectangle"), named(w, "Ellipse")
        w.session.select({rect["id"]}, rect["id"])
        shots.settle()
        self.assertTrue(w.context.isVisible())
        self.assertFalse(w.context.boolean.isVisible(), "one shape: no boolean")
        w.session.select({rect["id"], ell["id"]}, rect["id"])
        shots.settle()
        self.assertTrue(w.context.boolean.isVisible())
        w.context.actions["union"].trigger()
        g = w.session.clip(w.session.primary)
        self.assertEqual((g["type"], g["matte"]["boolean"]), ("group", "union"))
        self.assertEqual({k["id"] for k in project.walk_clips(g["tracks"])}, {rect["id"], ell["id"]})
        self.assertTrue(w.context.flatten.isVisible())
        w.session.select(set())
        shots.settle()
        self.assertFalse(w.context.isVisible())

    # -- tools -----------------------------------------------------------------------------------------
    def test_the_shape_flyout_picks_the_ellipse(self):
        w = self.w
        f = w.tools.open_flyout("shape")
        shots.settle()
        self.assertTrue(f.isVisible())
        self.assertEqual(list(f.buttons), ["rect", "line", "arrow", "ellipse", "triangle", "polygon", "star"])
        f.buttons["ellipse"].click()
        shots.settle()
        self.assertEqual(w.tool, "ellipse")
        self.assertEqual(w.preview.shape_tool["key"], "shape.circle")
        self.assertTrue(w.tools.buttons["shape"].isChecked())
        self.assertEqual(w.tools.current["shape"], "ellipse")            # (the group's button shows it from now on)
        self.assertFalse(f.isVisible())
        QTest.keyClick(w, Qt.Key_Escape)
        self.assertEqual(w.tool, "select")

    def test_a_tool_key_pressed_again_goes_on_in_its_group(self):
        w = self.w
        w.key_tool("rect")
        self.assertEqual(w.tool, "rect")
        w.key_tool("rect")
        self.assertEqual(w.tool, "line")
        w.key_tool("select")
        self.assertEqual(w.tool, "select")
        w.set_tool("artboard")                                         # (not made yet: nothing happens)
        self.assertEqual(w.tool, "select")

    def test_the_shape_tool_draws_a_rectangle(self):
        before = len(list(project.walk_clips(self.w.session.level()["tracks"])))
        self.w.set_tool("rect")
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

    # -- documents and view ----------------------------------------------------------------------------
    def test_document_tabs_keep_their_own_selection(self):
        w = self.w
        rect = w.pick("Rectangle")
        w.topbar.plus.click()
        shots.settle()
        self.assertEqual((len(w.docs), w.current, w.topbar.tabs.count()), (2, 1, 2))
        self.assertEqual(w.session.selected_ids, set())
        self.assertEqual(w.layers.list.count(), 0)                    # (an empty document)
        w.add_shape("shape.star")
        star = w.session.primary
        self.assertIsNotNone(star)
        w.topbar.tabs.setCurrentIndex(0)
        shots.settle()
        self.assertEqual(w.session.selected_ids, {rect["id"]})
        self.assertEqual(w.design.clip_ids, [rect["id"]])
        self.assertIs(w.stage.canvases.currentWidget(), w.preview)
        w.cycle_tab(1)                                                 # (Ctrl+Tab)
        self.assertEqual(w.session.selected_ids, {star})
        self.assertEqual(layer_ids(w), [star])
        w.close_document(1)
        self.assertEqual(len(w.docs), 1)
        self.assertEqual(w.session.selected_ids, {rect["id"]})

    def test_zoom_to_100_percent_and_fit(self):
        w = self.w
        w.zoom_percent(100)
        self.assertAlmostEqual(w.zoom_percent_now(), 100, delta=0.5)
        w.fit_all()
        r = w.preview._rect()
        vis = w.visible_rect()
        self.assertTrue(vis.adjusted(-2, -2, 2, 2).contains(r), "fitted where no card covers it")

    def test_pages(self):
        s = self.w.session
        first = s.kid
        s.add_page()
        self.assertNotEqual(s.kid, first)
        self.assertEqual([n for _k, n in s.pages()], ["頁面 1", "頁面 2"])
        self.assertEqual(self.w.layers_page.pages.count(), 2)
        s.undo()
        self.assertEqual(s.kid, first)


if __name__ == "__main__":
    unittest.main()
