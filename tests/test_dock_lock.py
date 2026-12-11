"""鎖定版面 (docks.Panels.set_locked): locked, the user's drags, floats, closes, putting back and tab moves leave the layout as it is and
no drop target comes up; unlocked they work as before; the lock is kept in the settings per window (and not in a layout); switching
layouts works while locked."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QSettings, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow  # noqa: E402

from kiasecut import shortcuts  # noqa: E402
from kiasecut.ui import dockmodel  # noqa: E402
from kiasecut.ui.docks import ORDER, SIDE, Panels  # noqa: E402

APP = QApplication.instance() or QApplication([])


class LockTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ini = os.path.join(self.tmp.name, "settings.ini")
        self.win, self.pn = self.make()

    def make(self, window="main"):
        win = QMainWindow()
        win.resize(1400, 900)
        pn = Panels(win, {k: QLabel(k) for k in ORDER})
        pn.arrange("edit")
        pn.remember_lock(self.settings, window)
        win.show()
        QApplication.processEvents()
        return win, pn

    def settings(self):
        return QSettings(self.ini, QSettings.IniFormat)

    def tearDown(self):
        for pn, win in ((self.pn, self.win),) + tuple(getattr(self, "more", ())):
            for w in list(pn.windows.values()):
                w.close()
            win.close()
        QApplication.processEvents()
        self.tmp.cleanup()

    def group(self, key):
        return self.pn.layout.group_of(key)

    def gw(self, key):
        return self.pn.groupw[self.group(key)]

    def snap(self):
        return self.pn.layout.to_json()["root"], [f.group.to_json() for f in self.pn.layout.floats], self.pn.closed()

    def _drag(self, widget, start, *stops):
        """Press at start (in widget), move through stops (window coordinates), release at the last."""
        QTest.mousePress(widget, Qt.LeftButton, Qt.NoModifier, start)
        for at in stops:
            QTest.mouseMove(widget, widget.mapFromGlobal(self.win.mapToGlobal(at)))
        QTest.mouseRelease(widget, Qt.LeftButton, Qt.NoModifier, widget.mapFromGlobal(self.win.mapToGlobal(stops[-1])))
        QTest.qWait(20)

    def _title_drag_to_tabs_of(self, key, target):
        """The group of key dragged by its title into the tabs of target's group; whether drop targets came up."""
        title = self.gw(key).title
        QTest.mousePress(title, Qt.LeftButton, Qt.NoModifier, QPoint(40, 8))
        QTest.mouseMove(title, QPoint(60, 20))
        up = self.pn.drag is not None
        if up:
            ov = self.pn.drag[1]
            ov.update_pointer(ov.rects[self.group(target)].center())
            end = title.mapFromGlobal(self.win.mapToGlobal(ov.cross(ov.rects[self.group(target)])["center"].center()))
        else:
            end = QPoint(400, 300)
        QTest.mouseMove(title, end)
        QTest.mouseRelease(title, Qt.LeftButton, Qt.NoModifier, end)
        QApplication.processEvents()
        return up

    # -- locked: nothing the user does moves a panel ----------------------------------------------------------
    def test_locked_title_drag_raises_no_targets_and_moves_nothing(self):
        self.pn.set_locked(True)
        before = self.snap()
        self.assertFalse(self._title_drag_to_tabs_of("preview", "inspector"))
        self.assertIsNone(self.pn.drag)
        self.assertEqual(self.snap(), before)
        self.assertFalse(self.pn.begin_drag(["preview"], self.gw("preview").title, None))     # (asked straight: no)

    def test_locked_tab_dragged_out_or_empty_bar_dragged_stays(self):
        self.pn.set_locked(True)
        before = self.snap()
        bar = self.gw("inspector").bar
        at = bar.tabRect(self.group("inspector").panels.index("mask")).center()
        self._drag(bar, at, bar.mapTo(self.win, at) + QPoint(0, 40), QPoint(-60, -60))
        self.pn.root_widget.widget(0).setSizes([300, 400, 700])
        QApplication.processEvents()
        before = self.snap()
        empty = QPoint(bar.width() - 3, bar.height() // 2)
        self.assertLess(bar.tabAt(empty), 0)
        self._drag(bar, empty, bar.mapTo(self.win, empty) + QPoint(-40, 40), QPoint(-60, -60))
        self.assertIsNone(self.pn.drag)
        self.assertEqual(self.snap(), before)
        self.assertEqual(self.pn.windows, {})

    def test_locked_tabs_are_not_reordered_but_still_switch(self):
        self.pn.set_locked(True)
        bar = self.gw("inspector").bar
        self.assertFalse(bar.isMovable())
        order = list(self.group("inspector").panels)
        a, b = bar.tabRect(0).center(), bar.tabRect(2).center()
        self._drag(bar, b, bar.mapTo(self.win, a))
        self.assertEqual(self.group("inspector").panels, order)
        QTest.mouseClick(bar, Qt.LeftButton, Qt.NoModifier, bar.tabRect(1).center())
        self.assertEqual(self.group("inspector").current, order[1])      # (switching tabs is no change of the layout)

    def test_locked_float_and_close_buttons_double_click_do_nothing(self):
        self.pn.set_locked(True)
        before = self.snap()
        t = self.gw("inspector").title
        self.assertFalse(t.buttons["float"].isVisibleTo(t))              # (their place has the padlock)
        self.assertFalse(t.buttons["close"].isVisibleTo(t))
        self.assertTrue(t.lock.isVisibleTo(t))
        t.buttons["float"].click()
        t.buttons["close"].click()
        QTest.mouseDClick(t, Qt.LeftButton, Qt.NoModifier, QPoint(40, 8))
        self.gw("inspector").toggle_float()
        self.gw("inspector").close_front()
        QApplication.processEvents()
        self.assertEqual(self.snap(), before)
        self.assertEqual(self.pn.windows, {})

    def test_a_floating_window_stays_floating_but_is_not_put_back_or_dragged(self):
        self.pn.float_dock(self.pn["effects"])                           # (floated before the lock)
        QApplication.processEvents()
        self.pn.set_locked(True)
        before = self.snap()
        g = self.group("effects")
        fw = self.pn.windows[self.pn.layout.float_of(g)]
        out = []
        real = self.pn.drag_out
        self.pn.drag_out = lambda keys, src: out.append(keys) or real(keys, src)
        self._drag(fw.gw.title, QPoint(40, 8), fw.gw.title.mapTo(self.win, QPoint(40, 8)) + QPoint(30, 30))
        self.assertIsNone(self.pn.dnd)                                   # (no drop targets up anywhere)
        QTest.mouseDClick(fw.strip, Qt.LeftButton, Qt.NoModifier, QPoint(20, 5))
        fw.gw.title.buttons["float"].click()
        QApplication.processEvents()
        self.assertEqual(self.snap(), before)
        self.assertTrue(self.pn["effects"].isFloating())
        moved = []                                                       # (moved and resized as a window still)
        fw.start_move = lambda e: moved.append(1) or False
        QTest.mousePress(fw.strip, Qt.LeftButton, Qt.NoModifier, QPoint(20, 5))
        QTest.mouseRelease(fw.strip, Qt.LeftButton, Qt.NoModifier, QPoint(20, 5))
        self.assertEqual(moved, [1])
        fw.resize(500, 400)
        QApplication.processEvents()
        self.assertEqual(self.pn.layout.float_of(g).geom[2:], [500, 400])

    def test_a_drag_going_on_is_taken_back_when_it_locks(self):
        title = self.gw("preview").title
        QTest.mousePress(title, Qt.LeftButton, Qt.NoModifier, QPoint(40, 8))
        QTest.mouseMove(title, QPoint(60, 20))
        self.assertIsNotNone(self.pn.drag)
        before = self.snap()
        self.pn.set_locked(True)
        self.assertIsNone(self.pn.drag)
        QTest.mouseRelease(title, Qt.LeftButton, Qt.NoModifier, QPoint(60, 20))
        QApplication.processEvents()
        self.assertEqual(self.snap(), before)

    def test_locked_splitters_still_resize(self):
        self.pn.set_locked(True)
        row = self.pn.root_widget.widget(0)
        row.setSizes([300, 400, 700])
        QApplication.processEvents()
        self.pn.sync_sizes()
        self.assertAlmostEqual(self.pn.layout.root.children[0].sizes[0], 300 / 1400, places=2)

    # -- unlocked: as before --------------------------------------------------------------------------------
    def test_unlocked_again_everything_works(self):
        self.pn.set_locked(True)
        self.pn.set_locked(False)
        t = self.gw("inspector").title
        self.assertTrue(t.buttons["close"].isVisibleTo(t))
        self.assertFalse(t.lock.isVisibleTo(t))
        self.assertTrue(self.gw("inspector").bar.isMovable())
        self.assertTrue(self._title_drag_to_tabs_of("preview", "inspector"))
        self.assertIs(self.group("preview"), self.group("inspector"))
        self.gw("inspector").close_front()
        self.assertTrue(self.pn["preview"].user_closed)
        self.gw("inspector").toggle_float()
        QApplication.processEvents()
        self.assertTrue(self.pn["inspector"].isFloating())
        g = self.group("inspector")
        self.pn.windows[self.pn.layout.float_of(g)].gw.title.buttons["float"].click()
        QApplication.processEvents()
        self.assertFalse(self.pn["inspector"].isFloating())

    # -- kept per window in the settings, not in a layout ----------------------------------------------------
    def test_the_lock_is_kept_across_a_restart_per_window(self):
        seen = []
        self.pn.lockedChanged.connect(seen.append)
        self.pn.toggle_locked()
        self.assertEqual(seen, [True])
        self.assertTrue(dockmodel.as_flag(self.settings().value(dockmodel.lock_key("main"))))
        self.more = [self.make("main")[::-1], self.make("audio")[::-1]]
        again, other = self.more[0][0], self.more[1][0]
        self.assertTrue(again.locked)                                   # (the same window, started again: locked)
        self.assertTrue(again.groupw[again.layout.group_of("inspector")].title.lock.isVisibleTo(
            again.groupw[again.layout.group_of("inspector")].title))
        self.assertFalse(other.locked)                                  # (another window has its own)
        self.pn.set_locked(False)
        self.more.append(self.make("main")[::-1])
        self.assertFalse(self.more[-1][0].locked)                        # (unlocked is kept too)

    def test_the_lock_is_not_part_of_a_layout(self):
        self.pn.set_locked(True)
        raw = self.pn.state()
        self.assertNotIn(b"lock", raw)
        self.pn.restore(raw, [])
        self.assertTrue(self.pn.locked)

    def test_switching_layouts_works_while_locked(self):
        self.pn.set_locked(True)
        self.pn.arrange("design")
        QApplication.processEvents()
        self.assertIsNone(self.group("timeline"))                        # (the 製圖 layout's own arrangement)
        self.assertIsNotNone(self.group("tools"))
        self.assertTrue(self.pn.locked)
        self.assertFalse(self.gw("inspector").bar.isMovable())            # (the new groups are locked too)
        self.assertTrue(self.gw("inspector").title.lock.isVisibleTo(self.gw("inspector").title))
        self.pn.arrange("edit")                                          # (a saved layout restored: the same)
        raw = self.pn.state()
        self.pn.arrange("design")
        self.assertTrue(self.pn.restore(raw, ["tools", "layers"]))
        QApplication.processEvents()
        self.assertEqual(set(self.group("inspector").panels), set(SIDE))
        self.assertTrue(self.pn.locked)

    def test_the_program_itself_still_floats_and_puts_back(self):
        self.pn.set_locked(True)                                         # (the 聲音 page's node graph: float_dock / dock_back by the program)
        self.pn.float_dock(self.pn["nodes"])
        self.assertTrue(self.pn["nodes"].isFloating())
        self.pn.dock_back(self.group("nodes"))
        self.assertFalse(self.pn["nodes"].isFloating())

    def test_a_shortcut_with_no_default_key(self):
        self.assertEqual(shortcuts.id_of("鎖定版面"), "window.layout_lock")
        self.assertEqual(shortcuts.defaults()["window.layout_lock"], ())


class FlagTests(unittest.TestCase):
    def test_as_flag(self):
        for v, want in (("true", True), ("false", False), (True, True), (False, False), (None, False), ("1", True), (0, False)):
            self.assertIs(dockmodel.as_flag(v), want, v)

    def test_lock_key_per_window(self):
        self.assertNotEqual(dockmodel.lock_key("main"), dockmodel.lock_key("audio"))


if __name__ == "__main__":
    unittest.main()
