"""設定: the two-pane dialog keeps every setting; values() is the contract MainWindow.open_settings reads."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest import mock  # noqa: E402

import shiboken6  # noqa: E402
from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import library  # noqa: E402
from kiasecut.ui import inertia, settings_dialog  # noqa: E402
from kiasecut.ui.settings_dialog import SettingsDialog  # noqa: E402

APP = QApplication.instance() or QApplication([])


class Dialog(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        ini = os.path.join(tmp.name, "s.ini")
        patch = mock.patch.object(settings_dialog, "_store", lambda: QSettings(ini, QSettings.IniFormat))
        patch.start()
        self.addCleanup(patch.stop)

    def make(self):
        d = tempfile.mkdtemp()
        dlg = SettingsDialog(None, d, d, d, 7, use_gpu=False, autosave_limit=12, autosave_dir=d, cache_mode="project",
                             root_dir=d, ui_scale=120, node_gl=False, preview_gl=True, preview_direct=False,
                             menu_anim=False, preview_proxy=False, ram_cache=True, ram_idle=False, ram_share=40,
                             language="en")
        self.addCleanup(shiboken6.delete, dlg)
        return dlg, library.norm(d)

    def test_values_are_unchanged(self):
        dlg, d = self.make()
        v = dlg.values()
        self.assertEqual({k: v[k] for k in v if k != "inertia"},
                         {"root": d, "autosave_dir": "", "library": d, "copy_library": False, "project_dir": d,
                          "autosave_min": 7, "autosave_limit": 12, "ui_scale": 120, "language": "en", "gpu": False,
                          "node_gl": False, "preview_gl": True, "preview_direct": False, "menu_anim": False,
                          "preview_proxy": False, "ram_cache": True, "ram_idle": False, "ram_share": 40,
                          "cache_mode": "project", "cache_custom": ""})
        self.assertEqual(set(v["inertia"]), {"separate", "all", *dict(inertia.CHANNELS)})

    def test_every_category_opens(self):
        dlg, _ = self.make()
        dlg.show()
        before = dlg.values()
        self.assertGreaterEqual(dlg.categories.count(), 3)
        for row in range(dlg.categories.count()):
            dlg.categories.setCurrentRow(row)
            self.assertEqual(dlg.stack.currentIndex(), row)
        self.assertEqual(dlg.values(), before)

    def test_library_copy_follows_the_field_from_any_page(self):
        dlg, _ = self.make()
        dlg.library.setText(tempfile.mkdtemp())
        dlg.categories.setCurrentRow(2)                  # (the Library field is on another page)
        self.assertTrue(dlg.values()["copy_library"])
        dlg.copy.setChecked(False)
        self.assertFalse(dlg.values()["copy_library"])

    def test_remembers_the_category_and_size(self):
        dlg, _ = self.make()
        dlg.show()
        dlg.categories.setCurrentRow(1)
        dlg.resize(640, 450)
        dlg.reject()
        again, _ = self.make()
        self.assertEqual(again.categories.currentRow(), 1)
        self.assertEqual((again.width(), again.height()), (640, 450))


if __name__ == "__main__":
    unittest.main()
