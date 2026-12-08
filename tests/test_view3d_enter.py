"""The 3D button in a level that is not a scene: it goes into the group / 3D 場景 whose own camera is on (the selected one, else the only one
under the playhead) and opens the 3D 視角 there; Esc comes back."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("KIASECUT_PREVIEW_GL", "0")

from PySide6.QtCore import QSettings  # noqa: E402
QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, tempfile.mkdtemp())
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tempfile.mkdtemp())
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import edit, project  # noqa: E402
from kiasecut.ui.main_window import MainWindow  # noqa: E402
from test_edit import proj  # noqa: E402

APP = QApplication.instance() or QApplication([])
HOME = tempfile.mkdtemp()
MainWindow.app_root = lambda self: HOME
MainWindow.default_library_root = lambda self: os.path.join(HOME, "Library")
MainWindow.show_project_manager = lambda self, *a, **k: None


class EnterSceneTests(unittest.TestCase):
    def window(self, p):
        win = MainWindow()
        win.relink = lambda pr: True                     # (the test clips' media are not there: no dialog)
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.set_project(project.link(p))
        APP.processEvents()
        return win

    def test_the_3d_button_goes_into_the_scene_and_esc_comes_back(self):
        p = proj()
        scene = edit.make_scene(p, p, ["c1"])
        win = self.window(p)
        if True:
            self.assertFalse(win.preview.view3d.available())
            self.assertEqual(win.scene_group()["id"], scene["id"])            # (the only one under the playhead)
            self.assertTrue(win.view3d_btn.isVisibleTo(win))
            win.on_view3d_btn(True)
            APP.processEvents()
            self.assertEqual(win.path_ids, [scene["id"]])
            self.assertTrue(win.preview.view3d_on)
            self.assertTrue(win.view3d_btn.isChecked())
            self.assertIsNotNone(win.preview.render_camera())
            win.leave_compound()
            APP.processEvents()
            self.assertEqual(win.path_ids, [])
            self.assertFalse(win.preview.view3d_on)

    def test_nothing_to_go_into(self):
        win = self.window(proj())
        if True:
            self.assertIsNone(win.scene_group())
            win.on_view3d_btn(True)
            self.assertEqual(win.path_ids, [])
            self.assertFalse(win.view3d_btn.isChecked())


if __name__ == "__main__":
    unittest.main()
