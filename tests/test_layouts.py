"""Panel layouts: the panels as docks (built-in arrangements, side panels leaving their tabs
when the selection has no use for them, the side panel in use) and layout files in
KiaseCut/preset/layout."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QObject, QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QTabBar, QWidget  # noqa: E402

from kiasecut import layouts  # noqa: E402
from kiasecut.ui.docks import ORDER, SIDE, Panels  # noqa: E402

APP = QApplication.instance() or QApplication([])


class FileTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.where = layouts.folder(self.dir)

    def test_folder(self):
        self.assertEqual(self.where, os.path.join(self.dir, "KiaseCut", "preset", "layout"))

    def test_names(self):
        self.assertEqual(layouts.clean_name("  a/b:c  "), "a_b_c")
        for bad in ("", "  ", "製圖", "一般剪片", "..."):
            with self.assertRaises(ValueError):
                layouts.clean_name(bad)

    def test_write_read_rename_remove(self):
        self.assertEqual(layouts.list_user(self.where), [])          # (no folder yet)
        layouts.write(self.where, "B", b"\x00\x01state", ["curves"])
        layouts.write(self.where, "a", b"x", [])
        self.assertEqual(layouts.list_user(self.where), ["a", "B"])
        self.assertEqual(layouts.read(self.where, "B"), (b"\x00\x01state", ["curves"]))
        layouts.rename(self.where, "B", "c")
        self.assertEqual(layouts.list_user(self.where), ["a", "c"])
        with self.assertRaises(ValueError):
            layouts.rename(self.where, "a", "c")
        layouts.remove(self.where, "a")
        self.assertEqual(layouts.list_user(self.where), ["c"])

    def test_not_a_layout(self):
        os.makedirs(self.where)
        with open(os.path.join(self.where, "x.json"), "w") as fh:
            fh.write('{"something": 1}')
        with self.assertRaises(ValueError):
            layouts.read(self.where, "x")

    def test_keys(self):
        self.assertEqual(layouts.title(layouts.builtin_key("design")), "製圖")
        self.assertEqual(layouts.title(layouts.user_key("我的")), "我的")


class _Press(QObject):
    def __init__(self, parent, got):
        super().__init__(parent)
        self.got = got

    def eventFilter(self, obj, e):
        if e.type() == QEvent.MouseButtonPress:
            self.got.append(obj)
        return False


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.win = QMainWindow()
        self.win.resize(1400, 900)
        self.pn = Panels(self.win, {k: QLabel(k) for k in ORDER})
        self.pn.arrange("edit")
        self.win.show()
        QApplication.processEvents()

    def tearDown(self):
        self.win.close()

    def test_library_tabs_for_compounds_stay_and_say_when_empty(self):
        for key in ("compounds",):
            self.pn.set_usable(key, False)
            QApplication.processEvents()
            self.assertTrue(self.pn[key].isVisible(), key)
            self.assertEqual(self.pn[key].stack.currentIndex(), 1)
            self.pn.set_usable(key, True)
            QApplication.processEvents()
            self.assertTrue(self.pn[key].isVisible(), key)
            self.assertEqual(self.pn[key].stack.currentIndex(), 0)
        self.pn["compounds"].close()                                 # (one closed on purpose stays closed)
        self.pn.set_usable("compounds", True)
        self.assertFalse(self.pn["compounds"].isVisible())

    def test_a_stale_mouse_grab_on_a_panel_is_let_go(self):
        from PySide6.QtCore import QEvent, QPointF
        from PySide6.QtGui import QMouseEvent
        dock = self.pn["inspector"]
        dock.grabMouse()
        self.assertIs(QWidget.mouseGrabber(), dock)
        out = QPointF(-50, -50)
        QApplication.sendEvent(dock, QMouseEvent(QEvent.MouseMove, out, dock.mapToGlobal(out), Qt.NoButton, Qt.NoButton, Qt.NoModifier))
        self.assertIsNone(QWidget.mouseGrabber())                       # (no button down: nothing is being dragged)
        dock.grabMouse()
        back = self.pn["preview"]
        at = back.mapToGlobal(QPointF(20, 20).toPoint())
        got = []
        back.installEventFilter(_Press(back, got))
        QApplication.sendEvent(dock, QMouseEvent(QEvent.MouseButtonPress, QPointF(dock.mapFromGlobal(at)), QPointF(at),
                                                 Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
        self.assertIsNone(QWidget.mouseGrabber())
        self.assertTrue(got)                                           # (the press went where the pointer was)

    def test_edit_layout_tabs(self):
        tabs = {d.key for d in self.win.tabifiedDockWidgets(self.pn["library"])}
        self.assertEqual(tabs, {"assets", "vfx", "compounds"})
        self.assertEqual(self.win.dockWidgetArea(self.pn["timeline"]), Qt.BottomDockWidgetArea)
        self.assertFalse(self.pn["library"].isFloating())
        self.assertIs(self.pn["preview"].titleBarWidget(), self.pn["preview"].title)   # on its own: a title
        self.assertIs(self.pn["library"].titleBarWidget(), self.pn["library"].blank)  # in tabs: none

    def test_design_layout_closes_some(self):
        self.pn.arrange("design")
        self.assertEqual(sorted(self.pn.closed()), ["beats", "curves", "subtitles"])
        self.assertFalse(self.pn["curves"].isVisible())
        self.assertTrue(self.pn["compounds"].isVisible())

    def test_unusable_side_panel_keeps_its_tab_and_says_so(self):
        mask = self.pn["mask"]
        self.pn.set_usable("mask", False)
        self.assertFalse(mask.isHidden() or mask.auto_hidden)
        self.assertEqual(mask.stack.currentIndex(), 1)
        self.pn.set_usable("mask", True)
        self.assertEqual(mask.stack.currentIndex(), 0)
        self.assertIn(self.pn["inspector"], self.win.tabifiedDockWidgets(mask))

    def test_unusable_panel_on_its_own_says_so(self):
        mask = self.pn["mask"]
        mask.setFloating(True)
        self.pn.set_usable("mask", False)
        self.assertFalse(mask.isHidden())
        self.assertEqual(mask.stack.currentIndex(), 1)

    def test_closed_on_purpose_stays_closed(self):
        self.pn["beats"].close()
        self.assertTrue(self.pn["beats"].user_closed)
        self.pn.set_usable("beats", True)
        self.assertTrue(self.pn["beats"].isHidden())
        self.pn.show("beats")
        self.assertFalse(self.pn["beats"].isHidden() or self.pn["beats"].user_closed)

    def test_state_round_trip(self):
        self.pn["curves"].setFloating(True)
        self.pn["subtitles"].close()
        self.pn.set_usable("mask", False)                # (says it has nothing to show: not saved as closed)
        state, closed = self.pn.state(), self.pn.closed()
        self.assertEqual(closed, ["subtitles"])
        self.pn.arrange("design")
        self.assertTrue(self.pn.restore(state, closed))
        QApplication.processEvents()
        self.assertTrue(self.pn["curves"].isFloating())
        self.assertTrue(self.pn["subtitles"].isHidden() and self.pn["subtitles"].user_closed)
        self.assertFalse(self.pn["mask"].isHidden())     # back: the selection decides again
        self.assertFalse(self.pn["beats"].user_closed)
        self.assertFalse(self.pn.restore(b"nonsense", []))

    def test_fullscreen_dock_restores_the_original_layout_and_visibility(self):
        self.pn["curves"].setFloating(True)
        self.pn["subtitles"].close()
        QApplication.processEvents()
        floating = {k: d.isFloating() for k, d in self.pn.docks.items()}
        visible = {k: d.isVisible() for k, d in self.pn.docks.items()}
        closed = self.pn.closed()

        self.pn.toggle_fullscreen("nodes")
        QApplication.processEvents()
        self.assertFalse(self.pn["nodes"].isFloating())                  # (in the window, filling it: not a window of its own)
        self.assertFalse(self.pn["nodes"].isFullScreen())
        self.assertGreater(self.pn["nodes"].width(), self.pn.win.width() * 0.9)
        self.assertTrue(all(not d.isVisible() for k, d in self.pn.docks.items() if k != "nodes"))

        self.pn.toggle_fullscreen("nodes")
        QApplication.processEvents()
        self.assertEqual({k: d.isFloating() for k, d in self.pn.docks.items()}, floating)
        self.assertEqual({k: d.isVisible() for k, d in self.pn.docks.items()}, visible)
        self.assertEqual(self.pn.closed(), closed)

    def test_any_panel_maximizes_and_comes_back(self):
        before = {k: d.isVisible() for k, d in self.pn.docks.items()}
        self.pn.toggle_maximized(self.pn["preview"])
        QApplication.processEvents()
        self.assertEqual([k for k, d in self.pn.docks.items() if d.isVisible()], ["preview"])
        self.pn.toggle_maximized()                                       # (again, from anywhere: back)
        QApplication.processEvents()
        self.assertEqual({k: d.isVisible() for k, d in self.pn.docks.items()}, before)

    def test_right_click_on_a_title_or_tab_asks_for_the_panel_menu(self):
        got = []
        for d in self.pn.docks.values():                                 # (the menu itself would wait for a click)
            d.menu_requested.disconnect(self.pn.show_menu)
            d.menu_requested.connect(lambda d, p: got.append(d.key))
        t = self.pn["preview"].title
        t.customContextMenuRequested.emit(QPoint(5, 5))
        self.assertEqual(got, ["preview"])
        bar = next(b for b in self.win.findChildren(QTabBar) if b.metaObject().className() == "QMainWindowTabBar"
                   and "屬性" in [b.tabText(i) for i in range(b.count())])
        from PySide6.QtGui import QContextMenuEvent
        r = bar.tabRect(bar.currentIndex()).center()
        QApplication.sendEvent(bar, QContextMenuEvent(QContextMenuEvent.Mouse, r, bar.mapToGlobal(r)))
        self.assertEqual(got[-1], "inspector")

    def test_tabs_have_float_and_close_buttons_for_the_front_panel(self):
        QApplication.processEvents()
        bar = next(b for b in self.win.findChildren(QTabBar) if b.metaObject().className() == "QMainWindowTabBar"
                   and "時間線" in [b.tabText(i) for i in range(b.count())])
        tb = bar.property("tabbuttons")
        self.assertTrue(tb.isVisible())
        self.assertEqual((tb.x(), tb.y(), tb.width()), (0, 0, bar.width()))          # (a title bar over the tabs)
        self.assertGreaterEqual(bar.tabRect(0).height(), tb.height())
        self.assertEqual(tb.label.text(), bar.tabText(bar.currentIndex()) if False else tb.front().windowTitle())
        tb.buttons["close"].click()
        self.assertTrue(self.pn["timeline"].user_closed)
        self.pn.show("timeline")
        tb.buttons["float"].click()
        self.assertTrue(self.pn["timeline"].isFloating())

    def _drag_to_button(self, drag, zone, target=None):
        d = self.pn[drag]
        QTest.mousePress(d.title, Qt.LeftButton, Qt.NoModifier, QPoint(40, 8))
        QTest.mouseMove(d.title, QPoint(60, 20))
        ov = self.pn.drag[1]                                             # (the targets are up while dragging)
        if target is None:
            r = ov.edges()[zone]
        else:
            ov.update_pointer(ov.rect_of(self.pn[target]).center())
            r = ov.cross(ov.rect_of(self.pn[target]))[zone]
        at = d.mapFromGlobal(self.win.mapToGlobal(r.center()))
        QTest.mouseMove(d, at)
        self.assertIsNotNone(ov.hover)
        QTest.mouseRelease(d, Qt.LeftButton, Qt.NoModifier, at)
        QTest.qWait(50)
        self.assertIsNone(self.pn.drag)                                  # (gone with the drop)
        return d

    def test_drop_targets_put_a_dragged_panel_where_the_button_says(self):
        ins = self.pn["inspector"]
        d = self._drag_to_button("preview", "center", "inspector")
        self.assertIn(ins, self.win.tabifiedDockWidgets(d))
        for zone in ("left", "right", "top", "bottom"):
            self.pn.arrange("edit")
            d = self._drag_to_button("preview", zone, "inspector")
            self.assertFalse(d.isFloating() or self.win.tabifiedDockWidgets(d), zone)
            self.assertIn(self.pn["effects"], self.win.tabifiedDockWidgets(ins), zone)      # (its tabs stayed with it)
            before = {"left": d.x() < ins.x(), "right": d.x() > ins.x(), "top": d.y() < ins.y(), "bottom": d.y() > ins.y()}
            self.assertTrue(before[zone], zone)
        self.pn.arrange("edit")
        d = self._drag_to_button("preview", "left", None)                # the window's left edge
        self.assertFalse(d.isFloating())
        self.assertEqual(d.x(), 0)

    def _drag(self, widget, start, *stops):
        """Press at start in widget, move through stops (window coordinates), release at the last."""
        QTest.mousePress(widget, Qt.LeftButton, Qt.NoModifier, start)
        for at in stops:
            QTest.mouseMove(widget, widget.mapFromGlobal(self.win.mapToGlobal(at)))
        QTest.mouseRelease(widget, Qt.LeftButton, Qt.NoModifier, widget.mapFromGlobal(self.win.mapToGlobal(stops[-1])))
        QTest.qWait(30)

    def test_a_panel_dropped_over_no_target_floats_in_a_pane_and_comes_back(self):
        d = self.pn["preview"]
        self._drag(d.title, QPoint(40, 8), QPoint(100, 330), QPoint(154, 400))        # (in the middle of the library, off its buttons)
        self.assertTrue(d.isFloating())
        pane = d.pane
        self.assertTrue(pane.isVisible() and self.win.rect().contains(pane.geometry()))
        self.assertEqual(pane.title.label.text(), d.windowTitle())
        self.assertIs(d.titleBarWidget(), d.blank)                       # (the pane's bar is its title)
        pane.title.buttons["float"].click()
        QApplication.processEvents()
        self.assertFalse(d.isFloating())
        self.assertEqual(self.pn.panes, [])

    def test_tabs_dragged_out_float_together_and_other_panels_can_join_them(self):
        ins = self.pn["inspector"]
        self.win.resizeDocks([ins, self.pn["preview"]], [800, 500], Qt.Horizontal)   # (room past the last tab)
        QApplication.processEvents()
        bar = next(b for b in self.win.findChildren(QTabBar) if b.metaObject().className() == "QMainWindowTabBar"
                   and "屬性" in [b.tabText(i) for i in range(b.count())])
        self._drag(bar, QPoint(bar.width() - 3, bar.height() // 2), QPoint(100, 330), QPoint(154, 400))
        pane = ins.pane
        self.assertIsNotNone(pane)
        self.assertEqual({d.key for d in pane.docks()}, set(SIDE))                    # (all of them, in one window)
        # one more dropped on its centre button joins its tabs
        pv = self.pn["preview"]
        QTest.mousePress(pv.title, Qt.LeftButton, Qt.NoModifier, QPoint(40, 8))
        QTest.mouseMove(pv.title, QPoint(60, 20))
        ov = self.pn.drag[1]
        ov.update_pointer(pane.geometry().center())
        c = ov.cross_of(pane)["center"].center()
        end = pv.title.mapFromGlobal(self.win.mapToGlobal(c))
        QTest.mouseMove(pv.title, end)
        QTest.mouseRelease(pv.title, Qt.LeftButton, Qt.NoModifier, end)
        QTest.qWait(30)
        self.assertIs(pv.pane, pane)
        # the pane dragged by its title onto a panel's button goes back into the window
        lib = self.pn["library"]
        QTest.mousePress(pane.title, Qt.LeftButton, Qt.NoModifier, QPoint(40, 8))
        QTest.mouseMove(pane.title, QPoint(60, 20))
        ov = self.pn.drag[1]
        ov.update_pointer(ov.rect_of(lib).center())
        r = ov.cross_of(lib)["left"].center()
        end = pane.title.mapFromGlobal(self.win.mapToGlobal(r))
        QTest.mouseMove(pane.title, end)
        end = pane.title.mapFromGlobal(self.win.mapToGlobal(r))          # (the pane moved with the pointer)
        QTest.mouseRelease(pane.title, Qt.LeftButton, Qt.NoModifier, end)
        QTest.qWait(30)
        self.assertEqual(self.pn.panes, [])
        self.assertFalse(ins.isFloating() or pv.isFloating())
        self.assertLess(ins.x(), lib.x())

    def test_dropping_in_a_strip_along_a_panel_edge_or_the_window_edge_docks_there(self):
        lib, pv = self.pn["library"], self.pn["preview"]
        QTest.mousePress(pv.title, Qt.LeftButton, Qt.NoModifier, QPoint(40, 8))
        QTest.mouseMove(pv.title, QPoint(60, 20))
        ov = self.pn.drag[1]
        r = ov.rect_of(self.pn["inspector"])
        ov.update_pointer(QPoint(r.left() + r.width() // 2, r.bottom() - 6))
        self.assertEqual(ov.hover[0], "bottom")                          # (the strip along its lower edge)
        ov.update_pointer(QPoint(r.center().x() - 60, r.center().y() - 60))
        self.assertIsNone(ov.hover)                                      # (the middle, off the buttons: floats)
        ov.update_pointer(QPoint(5, ov.rect_of(lib).center().y()))
        self.assertEqual(ov.hover[0], "edge-left")
        self.pn.end_drag()
        QTest.mouseRelease(pv.title, Qt.LeftButton, Qt.NoModifier, QPoint(60, 20))

    def test_a_panel_with_tall_contents_does_not_hold_its_group_up(self):
        tall = QLabel("tall")
        tall.setMinimumHeight(640)                                       # (the 關鍵幀 panel wanted 636 px, and no timeline group could be made lower)
        self.pn["keysheet"].stack.addWidget(tall)
        self.assertLess(self.pn["keysheet"].minimumSizeHint().height(), 200)

    def test_the_group_title_stays_inside_a_group_whose_tabs_overflow(self):
        ins = self.pn["inspector"]
        self.win.resizeDocks([ins, self.pn["preview"]], [200, 1000], Qt.Horizontal)
        QApplication.processEvents()
        bar = next(b for b in self.win.findChildren(QTabBar) if b.metaObject().className() == "QMainWindowTabBar"
                   and "屬性" in [b.tabText(i) for i in range(b.count())])
        tb = bar.property("tabbuttons")
        tb.place()
        right = ins.mapTo(bar, ins.rect().topRight()).x()
        self.assertLessEqual(tb.geometry().right(), right + 1)
        self.assertTrue(tb.buttons["close"].isVisible())

    def test_a_node_panel_put_back_does_not_cover_the_timeline(self):
        tl = self.pn["timeline"]
        self.assertGreater(tl.x(), -100)
        self.pn["nodes"].setFloating(True)
        self.pn["nodes"].setFloating(False)
        QApplication.processEvents()
        self.assertGreater(tl.x(), -100)                                 # (still the tab in front)
        self.assertIn(self.pn["nodes"], self.win.tabifiedDockWidgets(tl))

    def test_a_layout_saved_with_system_floating_windows_gets_panes(self):
        from PySide6.QtWidgets import QDockWidget
        d = self.pn["curves"]
        QDockWidget.setFloating(d, True)                                 # (what the old layouts saved)
        QApplication.processEvents()
        state = bytes(self.win.saveState(1))
        QDockWidget.setFloating(d, False)
        self.assertTrue(self.pn.restore(state, []))
        QApplication.processEvents()
        self.assertTrue(d.isFloating() and d.pane is not None)
        self.assertFalse(QDockWidget.isFloating(d))

    def test_floating_panes_are_part_of_a_saved_layout_and_a_pane_resizes_by_its_edges(self):
        d = self.pn["curves"]
        d.setFloating(True)
        pane = d.pane
        pane.setGeometry(100, 120, 420, 300)
        self.win.resize(1400, 900)
        state, closed = self.pn.state(), self.pn.closed()
        self.pn.arrange("design")
        self.assertEqual(self.pn.panes, [])
        self.assertTrue(self.pn.restore(state, closed))
        QApplication.processEvents()
        self.assertTrue(d.isFloating())
        self.assertEqual(d.pane.geometry().getRect(), (100, 120, 420, 300))
        pane = d.pane
        QTest.mousePress(pane, Qt.LeftButton, Qt.NoModifier, QPoint(pane.width() - 2, pane.height() - 2))
        QTest.mouseMove(pane, QPoint(pane.width() + 40, pane.height() + 30))
        QTest.mouseRelease(pane, Qt.LeftButton, Qt.NoModifier, QPoint(pane.width() + 40, pane.height() + 30))
        self.assertGreater(pane.width(), 420)

    def test_side_panel_in_use(self):
        got = []
        self.pn.activeChanged.connect(got.append)
        self.pn["mask"].raise_()                         # its tab picked
        QApplication.processEvents()
        self.assertEqual(self.pn.active, "mask")
        self.assertTrue(self.pn.is_active("mask"))
        self.pn["inspector"].setFloating(True)           # side by side: a click picks it
        QApplication.processEvents()
        w = self.pn["inspector"].widget()
        QTest.mouseClick(w, Qt.LeftButton, Qt.NoModifier, QPoint(5, 5))
        self.assertEqual(self.pn.active, "inspector")
        self.assertIn("mask", got)

    def test_a_layout_saved_before_the_rack_gets_it_last_in_the_inspector_tabs(self):
        self.assertEqual(SIDE[-1], "rack")                                            # (the last tab of 屬性 and its mates)
        self.pn["rack"].setObjectName("not_there_yet")                                # a layout saved without it
        old = self.pn.state()
        self.pn["rack"].setObjectName("dock_rack")
        self.assertNotIn("dock_rack".encode("utf-16-be"), old)
        self.pn.arrange("design")
        self.assertTrue(self.pn.restore(old, []))
        QApplication.processEvents()
        tabs = {d.key for d in self.win.tabifiedDockWidgets(self.pn["inspector"])}
        self.assertIn("rack", tabs)
        self.assertFalse(self.pn["rack"].isFloating())

    def test_tabs_dragged_as_one_from_their_bar(self):
        ins, lib = self.pn["inspector"], self.pn["library"]
        self.win.resizeDocks([self.pn["inspector"], self.pn["preview"]], [800, 500], Qt.Horizontal)   # (room past the last tab)
        QApplication.processEvents()
        bar = next(b for b in self.win.findChildren(QTabBar) if b.metaObject().className() == "QMainWindowTabBar"
                   and "屬性" in [b.tabText(i) for i in range(b.count())])
        empty = QPoint(bar.width() - 3, bar.height() // 2)
        self.assertLess(bar.tabAt(empty), 0)
        QTest.mousePress(bar, Qt.LeftButton, Qt.NoModifier, empty)
        QTest.mouseMove(bar, empty + QPoint(-30, 20))
        ov = self.pn.drag[1]                             # (dragged together, the targets up)
        r = ov.cross(ov.rect_of(lib))["left"]            # left of the library
        to = bar.mapFromGlobal(self.win.mapToGlobal(r.center()))
        QTest.mouseMove(bar, to)
        QTest.mouseRelease(bar, Qt.LeftButton, Qt.NoModifier, to)
        QTest.qWait(50)
        self.assertLess(ins.x(), lib.x())
        self.assertFalse(ins.isFloating())
        self.assertEqual({d.key for d in self.win.tabifiedDockWidgets(ins)}, set(SIDE[1:]))


if __name__ == "__main__":
    unittest.main()
