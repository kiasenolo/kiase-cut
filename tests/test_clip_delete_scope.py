"""X / Delete / Backspace / Ctrl+X remove timeline clips only while the timeline (or the preview, the layer panel) is the
area the keys are in: not from the node editor, a field, or any other panel of the window."""
import os
import shutil
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("KIASECUT_NO_WIKI_DEMOS", "1")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLineEdit, QPushButton  # noqa: E402

from kiasecut import assets, library, project, workspace  # noqa: E402

APP = QApplication.instance() or QApplication([])


def wait(s=0.3):
    end = time.monotonic() + s
    while time.monotonic() < end:
        APP.processEvents()
        time.sleep(0.01)


class ClipDeleteScope(unittest.TestCase):
    def setUp(self):
        from kiasecut.ui.main_window import MainWindow
        self.tmp = library.norm(tempfile.mkdtemp(prefix="delscope-"))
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
        w.resize(1400, 900)
        w.show()
        w.activateWindow()
        self.assertTrue(w.open_path(self.file))
        wait()
        w.activateWindow()
        wait(0.2)
        self.cid = w.proj["tracks"][0]["clips"][0]["id"]

    def close_window(self):
        self.win.dirty = False
        if self.win.proj is not None:
            self.win.close_project()
        self.win.close()

    def clips(self):
        return sum(len(t["clips"]) for t in self.win.proj["tracks"])

    def press(self, widget, key, mods=Qt.NoModifier):
        self.win.timeline.set_selection({self.cid}, self.cid)
        widget.setFocusPolicy(Qt.StrongFocus)
        widget.setFocus(Qt.MouseFocusReason)
        wait(0.15)
        self.assertIs(QApplication.focusWidget(), widget)
        QTest.keyClick(widget, key, mods)
        wait(0.1)

    def test_other_editors_keep_their_keys(self):
        w = self.win
        field = QLineEdit(w)
        field.show()
        panel_button = w.browsers["library"].findChild(QPushButton, "sourcebtn")
        for widget in (panel_button, field):             # (a library panel's button, a text field)
            for key, mods in ((Qt.Key_X, Qt.NoModifier), (Qt.Key_Delete, Qt.NoModifier), (Qt.Key_Backspace, Qt.NoModifier),
                              (Qt.Key_X, Qt.ControlModifier)):
                self.press(widget, key, mods)
                self.assertEqual(self.clips(), 1, (type(widget).__name__, key, mods))
        field.deleteLater()

    def test_the_node_editor_is_not_the_timeline(self):
        w = self.win
        for widget in (w.nodes.view, w.nodes):
            with mock.patch.object(QApplication, "focusWidget", return_value=widget):
                self.assertFalse(w.clip_keys_here())
        with mock.patch.object(QApplication, "focusWidget", return_value=w.timeline):
            self.assertTrue(w.clip_keys_here())

    def test_the_timeline_deletes(self):
        n = self.clips()
        self.press(self.win.timeline, Qt.Key_X)
        self.assertEqual(self.clips(), n - 1, (QApplication.activeWindow(), self.win, self.win.clip_keys_here(), QApplication.focusWidget()))


if __name__ == "__main__":
    unittest.main()
