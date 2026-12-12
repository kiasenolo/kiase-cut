"""設定 made quick, with 套用: the dialog makes only the page it opens at (the others when shown, or while idle), 確定 writes what
it wrote when every page was made at once, 套用 writes and stays open, Esc with changes not applied asks, the graphics cards'
list coming in is not a change, a theme applied stays on 取消; 新專案's own frame rate steps ±1 with the wheel and a drag either
way; 按鍵行為's 按這裡測試 lights the button tried and the row that fires."""
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tests  # noqa: E402,F401  (a home of its own: run as a plain file too, the user's settings are not touched)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest import mock  # noqa: E402

import shiboken6  # noqa: E402
from PySide6.QtCore import QPoint, QPointF, QSettings, Qt  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QDialogButtonBox, QApplication, QMessageBox  # noqa: E402

from kiasecut import mousemap, theme  # noqa: E402
from kiasecut.ui import habits, settings_dialog  # noqa: E402
from kiasecut.ui.settings_dialog import PAGES, SettingsDialog  # noqa: E402

APP = QApplication.instance() or QApplication([])
NONE = Qt.KeyboardModifier.NoModifier
CARDS = [{"id": "intel:0000:00:02.0", "name": "Intel Iris Xe", "vendor": "intel", "slot": "0000:00:02.0"},
         {"id": "nvidia:0000:01:00.0", "name": "NVIDIA RTX", "vendor": "nvidia", "slot": "0000:01:00.0"}]


def ini_of(path):
    s = QSettings(path, QSettings.IniFormat)
    return {k: s.value(k) for k in s.allKeys() if k not in ("settings_page", "settings_size")}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ini = os.path.join(self.tmp.name, "s.ini")
        patch = mock.patch.object(settings_dialog, "_store", lambda: QSettings(self.ini, QSettings.IniFormat))
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(habits.state.update, dict(habits.state))
        self.addCleanup(theme.use, theme.current(), theme.current_name())

    def make(self, show=False):
        d = os.path.join(self.tmp.name, "root")
        os.makedirs(d, exist_ok=True)
        dlg = SettingsDialog(None, d, d, d, 7, use_gpu=False, autosave_limit=12, autosave_dir=d, cache_mode="project",
                             root_dir=d, ui_scale=120, language="en", new_size=(1080, 1920), new_fps=30, export_dir=d)
        dlg._idle.stop()                                  # (the pages made while idle: when a test says)
        self.addCleanup(lambda: shiboken6.isValid(dlg) and shiboken6.delete(dlg))
        got = []
        dlg.applied.connect(got.append)
        if show:
            dlg.show()
            APP.processEvents()
        return dlg, got


class Lazy(Base):
    def test_opens_with_only_the_pages_it_needs_and_quickly(self):
        SettingsDialog(None, "/x", "/x", "/x", 5).deleteLater()   # (modules loaded once, not timed)
        settings_dialog._store().setValue("settings_page", "habits")
        t = time.perf_counter()
        dlg, _ = self.make()
        took = time.perf_counter() - t
        self.assertEqual(dlg.pages_built(), {"folders", "habits"})
        self.assertLess(took, 0.5)
        dlg.categories.setCurrentRow(dlg.keys.index("theme"))
        self.assertEqual(dlg.pages_built(), {"folders", "habits", "theme"})

    def test_idle_makes_the_rest_but_the_mouse_page(self):
        dlg, _ = self.make()
        while dlg._build_next() or len(dlg.pages_built()) < len(PAGES) - 1:
            dlg._build_next()
        self.assertEqual({k for k, *_ in PAGES} - dlg.pages_built(), {"mouse"})

    def test_ok_writes_what_it_wrote_with_every_page_made(self):
        lazy, got_lazy = self.make()
        lazy._accept()
        written_lazy = ini_of(self.ini)
        os.remove(self.ini)
        full, got_full = self.make()
        full._build_all()
        full._accept()
        self.assertEqual(len(got_lazy), 1)
        self.assertEqual(got_lazy, got_full)
        written_full = ini_of(self.ini)
        self.assertNotIn("mouse_set", written_lazy)               # (its page never made: its set is left as it is - not chosen)
        self.assertEqual(written_full.pop("mouse_set"), "builtin")
        self.assertEqual(written_lazy, written_full)
        self.assertNotIn("mouse", lazy.pages_built())             # (written as it is without making it)

    def test_a_field_of_a_page_not_made_yet(self):
        dlg, _ = self.make()
        self.assertNotIn("edit", dlg.pages_built())
        self.assertEqual(dlg.habit_undo_limit.value(), habits.state["undo_limit"])     # (made for it)
        dlg2, _ = self.make()
        dlg2.show_setting("edit", "habit_still_s")
        self.assertEqual(dlg2.keys[dlg2.categories.currentRow()], "edit")
        self.assertTrue(dlg2.stack.currentWidget().isAncestorOf(dlg2.habit_still_s))
        self.assertFalse(dlg2.changed())


class Apply(Base):
    def test_apply_writes_stays_open_and_turns_off(self):
        dlg, got = self.make(show=True)
        dlg._update_apply()
        self.assertFalse(dlg.apply_btn.isEnabled())
        dlg.autosave.setValue(9)
        dlg._update_apply()
        self.assertTrue(dlg.apply_btn.isEnabled())
        dlg.apply_btn.click()
        self.assertEqual([v["autosave_min"] for v in got], [9])
        self.assertTrue(dlg.isVisible())
        self.assertFalse(dlg.apply_btn.isEnabled())
        dlg.apply()                                               # (nothing changed since: nothing to do)
        self.assertEqual(len(got), 1)

    def test_library_moved_on_apply_is_not_moved_again(self):
        dlg, got = self.make(show=True)
        new = os.path.join(self.tmp.name, "lib2")
        dlg.library.setText(new)
        self.assertFalse(dlg.copy.isHidden())
        dlg.apply()
        self.assertTrue(got[0]["copy_library"])
        self.assertTrue(dlg.copy.isHidden())                      # (the library in use now)
        self.assertFalse(dlg.values()["copy_library"])
        dlg.apply()
        self.assertEqual(len(got), 1)

    def test_esc_with_changes_asks(self):
        for answer, applied, open_ in (("取消", 0, True), ("不套用", 0, False), ("套用", 1, False)):
            dlg, got = self.make(show=True)
            dlg.autosave.setValue(11)
            asked = []

            def exec_(box, answer=answer):
                asked.append(box.text())
                next(b for b in box.buttons() if b.text() == answer).click()

            with mock.patch.object(QMessageBox, "exec", exec_):
                QTest.keyClick(dlg, Qt.Key_Escape)
            self.assertEqual(asked, ["要套用變更嗎？"], answer)
            self.assertEqual(len(got), applied, answer)
            self.assertEqual(dlg.isVisible(), open_, answer)
            dlg.hide()

    def test_esc_then_apply_does_not_get_past_a_turned_off_ok(self):
        """The Library's place emptied turns 確定 and 套用 off; Esc > 套用 applied it all the same - an empty place is the
        folder the program was started in, and the Library moved there."""
        dlg, got = self.make(show=True)
        dlg.library.setText("")
        self.assertFalse(dlg.buttons.button(QDialogButtonBox.Ok).isEnabled())
        with mock.patch.object(QMessageBox, "exec", lambda box: next(b for b in box.buttons() if b.text() == "套用").click()):
            QTest.keyClick(dlg, Qt.Key_Escape)
        self.assertEqual(got, [])
        self.assertTrue(dlg.isVisible())
        dlg.hide()

    def test_esc_without_changes_closes(self):
        dlg, got = self.make(show=True)
        with mock.patch.object(QMessageBox, "exec", lambda box: self.fail("asked")):
            QTest.keyClick(dlg, Qt.Key_Escape)
        self.assertFalse(dlg.isVisible())
        self.assertEqual(got, [])

    def test_the_graphics_cards_coming_in_is_not_a_change(self):
        settings_dialog._store().setValue(settings_dialog.gpuselect.SETTING, CARDS[1]["id"])
        with mock.patch.object(settings_dialog.gpuselect, "unsupported_reason", lambda a=None: ""), \
                mock.patch.object(settings_dialog.gpuselect, "list_adapters", return_value=[]):
            dlg, _ = self.make()
            dlg.categories.setCurrentRow(dlg.keys.index("system"))
            APP.processEvents()                                   # (the thread's empty list)
            dlg.adapters = None
            dlg.adapter.clear()
            dlg.adapter.addItem("自動", "")
            i = dlg.keys.index("system")
            dlg._baseline[i] = dlg._page_state(i)
            self.assertFalse(dlg.changed())
            dlg._adapters_found(CARDS)
            self.assertEqual(dlg.adapter.currentData(), CARDS[1]["id"])
            self.assertFalse(dlg.changed())
            dlg.adapter.setCurrentIndex(1)
            self.assertTrue(dlg.changed())
            dlg2, _ = self.make()                                 # (a change made before the list came stays one)
            dlg2.categories.setCurrentRow(dlg2.keys.index("system"))
            APP.processEvents()
            dlg2.adapters = None
            dlg2.adapter.clear()
            dlg2.adapter.addItem("自動", "")
            dlg2._baseline[i] = dlg2._page_state(i)
            dlg2.node_gl.toggle()
            dlg2._adapters_found(CARDS)
            self.assertTrue(dlg2.changed())
            dlg2.node_gl.toggle()
            self.assertFalse(dlg2.changed())

    def test_a_theme_applied_stays_on_cancel(self):
        dlg, _ = self.make(show=True)
        dlg.categories.setCurrentRow(dlg.keys.index("theme"))
        ed = dlg.theme_editor
        ed._new_set("t1", {"accent": "#ff0000"})
        self.assertEqual(theme.current(), {"accent": "#ff0000"})
        dlg.apply()
        ed.assign("accent", "#00ff00")                           # (shown, not applied)
        self.assertEqual(theme.current(), {"accent": "#00ff00"})
        dlg.buttons.button(dlg.buttons.StandardButton.Cancel).click()
        self.assertEqual((theme.current(), theme.current_name()), ({"accent": "#ff0000"}, "user:t1"))


class Fps(unittest.TestCase):
    def make(self):
        from kiasecut.ui.project_dialogs import FpsChoice
        w = FpsChoice(29.97)
        self.addCleanup(shiboken6.delete, w)
        w.resize(300, 40)
        w.show()
        APP.processEvents()
        return w

    def test_wheel_steps_one(self):
        """Through the program's own wheel (ctrlwheel.py, as in the app: Ctrl + the wheel over a value), not 0.01."""
        from kiasecut.ui import ctrlwheel
        ctrlwheel.install()
        w = self.make()
        for dy, want in ((120, 30.97), (-120, 29.97), (-120, 28.97)):
            pos = QPointF(w.custom.lineEdit().rect().center())
            e = QWheelEvent(pos, QPointF(w.custom.lineEdit().mapToGlobal(pos.toPoint())), QPoint(0, 0), QPoint(0, dy), Qt.NoButton,
                            Qt.ControlModifier, Qt.NoScrollPhase, False)
            QApplication.sendEvent(w.custom.lineEdit(), e)
            self.assertAlmostEqual(w.value(), want)

    def drag(self, w, dx, dy):
        le = w.custom.lineEdit()
        at = le.rect().center()
        QTest.mousePress(le, Qt.LeftButton, NONE, at)
        step = habits.state["drag_px"]
        for k in range(1, 4):                                    # (dx, dy: -1, 0 or 1; three steps of drag_px)
            QTest.mouseMove(le, at + QPoint(dx * step * k, dy * step * k))
        QTest.mouseRelease(le, Qt.LeftButton, NONE, at + QPoint(dx * step * 3, dy * step * 3))

    def test_drag_either_way_steps_one(self):
        for dx, dy, want in ((1, 0, 32.97), (-1, 0, 26.97), (0, -1, 32.97), (0, 1, 26.97)):
            w = self.make()
            with mock.patch.dict(habits.state, drag_px=4):
                self.drag(w, dx, dy)
            self.assertAlmostEqual(w.value(), want, msg=(dx, dy))


class MouseTest(unittest.TestCase):
    def setUp(self):
        from kiasecut.ui.mouse_editor import MouseEditor
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.ed = MouseEditor(root.name, QSettings(os.path.join(root.name, "s.ini"), QSettings.IniFormat))
        self.addCleanup(shiboken6.delete, self.ed)
        self.ed.resize(900, 700)
        self.ed.show()
        self.ed.test_area.setCurrentIndex(self.ed.test_area.findData("timeline"))

    def picked_binding(self):
        r = self.ed.table.currentRow()
        self.assertIn(self.ed.table.selectionModel().selectedRows()[0].row(), [r])
        return self.ed.rows()[self.ed.shown[r]]

    def test_the_button_and_the_row_light_up(self):
        QTest.mousePress(self.ed.pad, Qt.MiddleButton, Qt.ControlModifier, QPoint(20, 20))
        self.assertEqual(self.ed.mouse.lit, "middle")
        found = mousemap.candidates(self.ed.rows(), "timeline", "middle", {"ctrl"}, "drag")[0]
        self.assertEqual(self.picked_binding(), found)
        QTest.mouseRelease(self.ed.pad, Qt.MiddleButton, Qt.ControlModifier, QPoint(20, 20))

    def test_a_row_of_another_button_shows_all(self):
        self.ed.pick_button("left")
        QTest.mousePress(self.ed.pad, Qt.MiddleButton, Qt.ControlModifier, QPoint(20, 20))
        self.assertIsNone(self.ed.button)                          # (全部)
        self.assertEqual(self.ed.mouse.lit, "middle")
        self.assertEqual(self.picked_binding().button, "middle")

    def test_nothing_set_still_lights_the_button(self):
        QTest.mouseClick(self.ed.pad, Qt.BackButton, NONE, QPoint(20, 20))
        self.assertIn("沒有設定", self.ed.pad.label.text())
        self.assertEqual(self.ed.mouse.lit, "back")
        self.ed.pad.wheelEvent(QWheelEvent(QPointF(20, 20), QPointF(20, 20), QPoint(0, 0), QPoint(0, 120), Qt.NoButton, NONE,
                                           Qt.NoScrollPhase, False))
        self.assertEqual(self.ed.mouse.lit, "wheel")

    def test_picking_on_the_drawing_lets_go_of_the_light(self):
        QTest.mouseClick(self.ed.pad, Qt.BackButton, NONE, QPoint(20, 20))
        self.ed.pick_button("right")
        self.assertIsNone(self.ed.mouse.lit)


if __name__ == "__main__":
    unittest.main()
