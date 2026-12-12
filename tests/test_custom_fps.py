"""自訂 frame rate for a new project (新專案 dialog, 設定 ▸ 專案與匯出 ▸ 新專案的影格率): the presets as before, 自訂 with a
number box that takes any positive rate (23.976, 12, 120) and refuses 0, below 0 and NaN; the default kept in the settings
comes back as it was, and a project made with it keeps it through save and load."""
import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest import mock  # noqa: E402

import shiboken6  # noqa: E402
from PySide6.QtCore import QSettings, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import project  # noqa: E402
from kiasecut.ui import project_dialogs, settings_dialog  # noqa: E402
from kiasecut.ui.project_dialogs import FPS, FpsChoice, NewProjectDialog, fps_ok  # noqa: E402

APP = QApplication.instance() or QApplication([])


class Choice(unittest.TestCase):
    def make(self, v):
        w = FpsChoice(v)
        self.addCleanup(shiboken6.delete, w)
        return w

    def test_presets_stay_as_they_were(self):
        w = self.make(30)
        self.assertEqual([w.box.itemData(i) for i in range(len(FPS))], list(FPS))
        self.assertEqual(w.value(), 30)
        self.assertTrue(w.custom.isHidden())

    def test_a_rate_of_ones_own(self):
        for v in (23.976, 12.0, 120.0, 0.5):
            w = self.make(v)
            self.assertIsNone(w.box.currentData())                     # (自訂 picked)
            self.assertFalse(w.custom.isHidden())
            self.assertAlmostEqual(w.value(), v)
        w = self.make(60)
        w.box.setCurrentIndex(w.box.count() - 1)
        self.assertFalse(w.custom.isHidden())
        w.custom.setValue(29.97)
        self.assertAlmostEqual(w.value(), 29.97)

    def test_typing_zero_or_below_is_refused(self):
        w = self.make(12.0)
        w.show()
        for typed in ("0", "-5", "nan"):
            w.custom.lineEdit().selectAll()
            QTest.keyClicks(w.custom.lineEdit(), typed)
            QTest.keyClick(w.custom.lineEdit(), Qt.Key_Return)
            self.assertGreater(w.value(), 0, typed)
            self.assertFalse(math.isnan(w.value()), typed)
        w.custom.setValue(-3)
        self.assertGreater(w.value(), 0)

    def test_bad_values_are_not_rates(self):
        for bad in (0, -1, float("nan"), float("inf"), "x", None, 5000):
            self.assertIsNone(fps_ok(bad), bad)
        self.assertEqual(fps_ok("23.976"), 23.976)


class Defaults(unittest.TestCase):
    def setUp(self):
        self.ini = os.path.join(tempfile.mkdtemp(), "s.ini")
        store = lambda *_a: QSettings(self.ini, QSettings.IniFormat)          # noqa: E731
        for target in (mock.patch("PySide6.QtCore.QSettings", store),
                       mock.patch.object(settings_dialog, "_store", store)):
            target.start()
            self.addCleanup(target.stop)

    def put(self, v):
        s = QSettings(self.ini, QSettings.IniFormat)
        s.setValue("new_fps", v)
        s.sync()

    def test_the_default_comes_back(self):
        for kept, got in ((23.976, 23.976), (12.0, 12.0), (30, 30), ("0", 60), ("-2", 60), ("nan", 60), ("x", 60)):
            self.put(kept)
            self.assertEqual(project_dialogs.default_format()[2], got, kept)

    def test_settings_page_gives_it(self):
        d = tempfile.mkdtemp()
        dlg = settings_dialog.SettingsDialog(
            None, d, d, d, 7, use_gpu=False, autosave_limit=12, autosave_dir=d, cache_mode="project", root_dir=d,
            ui_scale=120, node_gl=False, preview_gl=True, preview_direct=False, menu_anim=False, preview_proxy=False,
            ram_cache=True, ram_idle=False, ram_share=40, language="en", new_size=(1920, 1080), new_fps=23.976,
            export_dir=d, snap_on=False)
        self.addCleanup(shiboken6.delete, dlg)
        self.assertAlmostEqual(dlg.values()["new_fps"], 23.976)
        dlg.new_fps.box.setCurrentIndex(dlg.new_fps.box.findData(25))
        self.assertEqual(dlg.values()["new_fps"], 25)


class NewProject(unittest.TestCase):
    def test_new_project_with_a_rate_of_ones_own(self):
        with mock.patch.object(project_dialogs, "default_format", lambda: (1920, 1080, 60)):
            dlg = NewProjectDialog(None, tempfile.mkdtemp(), place=False)
        self.addCleanup(shiboken6.delete, dlg)
        self.assertEqual(dlg.values()[4], 60.0)
        dlg.fps.box.setCurrentIndex(dlg.fps.box.count() - 1)
        dlg.fps.custom.setValue(23.976)
        _loc, _name, w, h, fps = dlg.values()
        self.assertAlmostEqual(fps, 23.976)
        p = project.new(w, h, fps)
        path = os.path.join(tempfile.mkdtemp(), "p.kcut")
        project.save(p, path)
        self.assertAlmostEqual(project.load(path)["fps"], 23.976)

    def test_starts_on_a_default_of_ones_own(self):
        with mock.patch.object(project_dialogs, "default_format", lambda: (1920, 1080, 12.5)):
            dlg = NewProjectDialog(None, tempfile.mkdtemp())
        self.addCleanup(shiboken6.delete, dlg)
        self.assertIsNone(dlg.fps.box.currentData())
        self.assertEqual(dlg.values()[4], 12.5)


class Timecode(unittest.TestCase):
    """A rate that is not a whole number (23.976, 29.97) counts whole frames: each label once, never backwards (frame 23 of
    23.976 read .00 again, then the next second began at .00 once more)."""

    def test_every_frame_has_a_label_of_its_own_in_order(self):
        from kiasecut.ui import habits
        from kiasecut.ui.timeline import clock_code, timecode
        was = habits.state["time_format"]
        self.addCleanup(habits.state.__setitem__, "time_format", was)
        for fps, n in ((23.976, 24), (29.97, 30), (59.94, 60)):
            for form in ("mmss", "hmsf"):
                habits.state["time_format"] = form
                got = [timecode(f / fps * 1_000_000, fps) for f in range(3 * n + 2)]
                self.assertEqual(len(set(got)), len(got), (fps, form))
                self.assertEqual(got, sorted(got), (fps, form))
                self.assertTrue(got[n - 1].endswith(f"{n - 1:02d}") and got[n].endswith("00"), (fps, form, got[n - 1:n + 1]))
        self.assertEqual(clock_code(83.75 * 1_000_000, 60), "01:23.45")          # (whole rates as ever)
        self.assertEqual(clock_code(0.99 * 1_000_000, 30), "00:00.00")


if __name__ == "__main__":
    unittest.main()
