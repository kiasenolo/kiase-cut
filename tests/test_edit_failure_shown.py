"""An edit that fails with something else than an EditError (a fault of the program: a KeyError, a RecursionError ...) is said
in the status bar as a fault - what it was, and that the project did not change - not swallowed (and the project is as it was)."""
import os
import shutil
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("KIASECUT_NO_WIKI_DEMOS", "1")

from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import assets, edit, i18n, library, project, workspace  # noqa: E402

APP = QApplication.instance() or QApplication([])


def wait(s=0.3):
    end = time.monotonic() + s
    while time.monotonic() < end:
        APP.processEvents()
        time.sleep(0.01)


class EditFailureShown(unittest.TestCase):
    def setUp(self):
        from kiasecut.ui.main_window import MainWindow
        self.tmp = library.norm(tempfile.mkdtemp(prefix="editfail-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.file = self.tmp + "/one/one.kiasecut.json"
        os.makedirs(self.tmp + "/one")
        p = project.new(640, 360, 30)
        workspace.ensure_info(p, self.file)
        params = assets.make(assets.get("solid.2"), "#808080", "#000000", 640, 360)
        path = assets.store(workspace.media_dir(self.tmp + "/one"), params)
        c = library.place_item(p, assets.item(params, path), None, 0)
        c["asset"] = params
        workspace.save(p, self.file, backup=False)
        self.win = w = MainWindow()
        self.addCleanup(self.close_window)
        w.resize(1200, 800)
        w.show()
        self.assertTrue(w.open_path(self.file))
        wait()
        self.cid = w.proj["tracks"][0]["clips"][0]["id"]

    def close_window(self):
        self.win.dirty = False
        if self.win.proj is not None:
            self.win.close_project()
        self.win.close()

    def test_a_fault_of_an_edit_is_said_and_leaves_the_project(self):
        w = self.win
        before = project.dumps(w.proj, sort_keys=True)

        def broken(level):
            edit.set_param(level, self.cid, "transform", "x", 0.5)
            raise KeyError("k1")
        self.assertIsNone(w.apply("移動", broken))
        msg = w.statusBar().currentMessage()
        self.assertIn("KeyError", msg)
        self.assertIn("k1", msg)
        self.assertEqual(project.dumps(w.proj, sort_keys=True), before)

    def test_a_refused_edit_is_said_as_before(self):
        w = self.win

        def refused(level):
            raise edit.EditError("不行")
        self.assertIsNone(w.apply("移動", refused))
        self.assertIn("不行", w.statusBar().currentMessage())
        self.assertNotIn("EditError", w.statusBar().currentMessage())


if __name__ == "__main__":
    unittest.main()
