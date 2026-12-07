"""Room for an opened sound graph: the mixer gives its height way, Ctrl+Space enlarges it, closing puts it back."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QSettings, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QKeyEvent  # noqa: E402
QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, tempfile.mkdtemp())
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tempfile.mkdtemp())
from PySide6.QtCore import QEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut.ui.main_window import MainWindow  # noqa: E402
from test_soundedit import make  # noqa: E402

APP = QApplication.instance() or QApplication([])
HOME = tempfile.mkdtemp()
MainWindow.app_root = lambda self: HOME
MainWindow.default_library_root = lambda self: os.path.join(HOME, "Library")


def run_for(seconds):
    loop = QEventLoop()
    QTimer.singleShot(round(seconds * 1000), loop.quit)
    loop.exec()


class SpaceTests(unittest.TestCase):
    def test_open_enlarge_close(self):
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.resize(1400, 1000)
        win.show()
        win.set_project(make())
        win.set_audio_page(True)
        run_for(0.4)
        page = win.audio_page
        page.select(("track", "t0"))
        before = page.vsplit.sizes()
        page.add_effect("graph", ("track", "t0"))
        run_for(0.4)
        after = page.vsplit.sizes()
        self.assertGreaterEqual(after[0], before[0])
        self.assertLessEqual(page.right.sizes()[1], page.GRAPH_CHAIN)
        view = page.nodes.view
        view.setFocus()
        for kind in (QEvent.KeyPress, QEvent.KeyRelease):
            APP.sendEvent(view, QKeyEvent(kind, Qt.Key_Space, Qt.ControlModifier))
        self.assertTrue(page.enlarged)
        page.enlarge_graph()
        page.close_graph()
        run_for(0.2)
        self.assertEqual(page.vsplit.sizes(), before)


if __name__ == "__main__":
    unittest.main()
