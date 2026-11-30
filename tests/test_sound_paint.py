"""What the 聲音 page and its pictures cost to paint again (a splitter or the wheel repaints them at every step):
the page says it hides the editor under it, an effect's curves are worked out once and kept, and a spectrum is
drawn with a point a pixel, not one for every bin."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PySide6.QtCore import QEvent, QObject, QSettings  # noqa: E402
QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, tempfile.mkdtemp())
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tempfile.mkdtemp())
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from kiasecut import dsp, soundfx  # noqa: E402
from kiasecut.ui.main_window import MainWindow  # noqa: E402
from kiasecut.ui.sound_visuals import Analysis, Response  # noqa: E402
from kiasecut.ui.sounddialog import BoxSpectrum  # noqa: E402
from test_soundedit import make  # noqa: E402

APP = QApplication.instance() or QApplication([])
HOME = tempfile.mkdtemp()                       # (never the user's own Library and root folder)
MainWindow.app_root = lambda self: HOME
MainWindow.default_library_root = lambda self: os.path.join(HOME, "Library")


class Painted(QObject):
    """The widgets painted while it is installed."""

    def __init__(self):
        super().__init__()
        self.seen = []

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Paint:
            self.seen.append(obj)
        return False


def settle():
    for _ in range(5):
        APP.processEvents()


@unittest.skipIf(dsp.error(), "the sound effects library is not here")
class CurveTests(unittest.TestCase):
    def setUp(self):
        self.view = Response("eq")
        self.view.resize(400, 210)
        self.view.set_values(soundfx.values(soundfx.new_effect("eq", "e"), 0))
        real = self.view.fx.response
        self.asked = []

        def response(*a):
            self.asked.append(a)
            return real(*a)
        self.view.fx.response = response

    def test_painting_again_works_nothing_out(self):
        self.view.grab()
        first = len(self.asked)
        self.assertGreater(first, 0)
        self.view.feed(np.random.default_rng(1).standard_normal(Analysis.N).astype(np.float32))
        self.view.grab()
        self.assertEqual(len(self.asked), first)

    def test_a_value_or_the_size_does(self):
        self.view.grab()
        before = self.view.curve()
        self.view.set_values(dict(self.view.values, o2=1, g2=9.0))
        self.view.grab()
        self.assertNotEqual(self.view.curve(), before)
        n = len(self.asked)
        self.view.resize(500, 210)
        self.view.grab()
        self.assertGreater(len(self.asked), n)
        self.assertAlmostEqual(self.view.curve().elementAt(self.view.curve().elementCount() - 1).x, 500, delta=1)

    def test_the_curve_goes_where_the_response_says(self):
        self.view.set_values(dict(self.view.values, o2=1, f2=1000.0, g2=12.0))
        path = self.view.curve()
        self.assertEqual(path.elementCount(), len(self.view.hz))
        db = self.view.fx.response(self.view.hz, -1)
        for i in (0, 100, 239):
            self.assertAlmostEqual(path.elementAt(i).y, self.view.y_of(float(db[i])), places=3)


class SpectrumLineTests(unittest.TestCase):
    def test_a_point_a_pixel_and_the_loudest_of_it(self):
        w = BoxSpectrum()
        w.setMinimumSize(0, 0)
        w.resize(200, 100)
        levels = np.full(1025, -80.0)
        levels[600] = -3.0                          # (one loud bin among many that share its pixel)
        path = w._line(levels)
        self.assertLessEqual(path.elementCount(), 200 + 3)
        tops = [path.elementAt(i).y for i in range(path.elementCount())]
        self.assertAlmostEqual(min(tops), w.y_of(-3.0), places=3)


class PageTests(unittest.TestCase):
    def test_repainting_the_page_leaves_the_editor_under_it_alone(self):
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.resize(1400, 900)
        win.show()
        win.set_project(make())
        win.set_audio_page(True)
        settle()
        page = win.audio_page
        painted = Painted()
        APP.installEventFilter(painted)
        self.addCleanup(APP.removeEventFilter, painted)
        page.repaint()
        page.update()
        settle()
        under = [w for w in painted.seen if isinstance(w, QWidget) and w.window() is win and w is not win
                 and w is not page and not page.isAncestorOf(w)
                 and not win.menuBar().isAncestorOf(w) and w is not win.menuBar()
                 and not win.statusBar().isAncestorOf(w) and w is not win.statusBar()
                 and w.mapTo(win, w.rect().center()).y() in range(page.y(), page.y() + page.height())]
        self.assertIn(page, painted.seen)
        self.assertEqual(sorted({type(w).__name__ for w in under}), [])


if __name__ == "__main__":
    unittest.main()
