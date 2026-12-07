"""啟動畫面 (splash.py): it shows at once (a plain widget: QSplashScreen.show() held the program for a second), picks one picture of
images/boot-up/ and decodes only that one, from its scaled copy in boot-up/small/ when the screen needs no more than that, at the
size of the window; and every picture there (copies too) is covered by REUSE.toml with its license."""
import fnmatch
import os
import sys
import time
import tomllib
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSize, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut.ui import splash  # noqa: E402

APP = QApplication.instance() or QApplication([])
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class NoWindow:
    def windowHandle(self):
        return None


class SplashTest(unittest.TestCase):
    def test_pictures_listed_without_the_copies_folder(self):
        names = [os.path.basename(p) for p in splash.pictures()]
        self.assertEqual(names, sorted(names))
        self.assertGreaterEqual(len(names), 5)
        self.assertNotIn(splash.SMALL_FOLDER, names)

    def test_every_picture_has_a_scaled_copy_used_at_normal_size(self):
        for path in splash.pictures():
            copy = splash.smaller(path, splash.SIZE)
            self.assertNotEqual(copy, path, path)
            self.assertTrue(os.path.isfile(copy))
            self.assertEqual(splash.smaller(path, QSize(splash.SMALL_W + 1, splash.SMALL_H)), path)     # a bigger screen: the original

    def test_loaded_at_the_size_asked_and_quickly(self):
        paths = splash.pictures()
        for size in (splash.SIZE, QSize(1886, 752), QSize(2829, 1128)):
            t = time.perf_counter()
            image = splash.load_picture(paths, size)
            took = time.perf_counter() - t
            self.assertFalse(image.isNull())
            self.assertEqual(image.size(), size)
            if size.width() <= splash.SMALL_W:
                self.assertLess(took, 0.5)

    def test_missing_pictures_give_a_null_image(self):
        self.assertTrue(splash.load_picture(["/nonexistent/a.png"], splash.SIZE).isNull())
        self.assertEqual(splash.pictures("/nonexistent"), [])

    def test_copies_look_like_the_originals(self):
        for path in splash.pictures():
            a = splash.load_picture([path], splash.SIZE)
            from PySide6.QtGui import QImageReader
            reader = QImageReader(path)
            b = reader.read().scaled(splash.SIZE, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            worst = 0
            for y in range(0, a.height(), 7):
                for x in range(0, a.width(), 7):
                    p, q = a.pixelColor(x, y), b.pixelColor(x, y)
                    worst = max(worst, abs(p.red() - q.red()), abs(p.green() - q.green()), abs(p.blue() - q.blue()))
            self.assertLessEqual(worst, 12, path)

    def test_shows_at_once_and_paints(self):
        sp = splash.Splash(1.0)
        t = time.perf_counter()
        sp.show()
        self.assertLess(time.perf_counter() - t, 0.5)
        sp.set_status(10, "Loading")
        self.assertFalse(sp.plain)
        self.assertEqual(sp.size(), splash.SIZE)
        self.assertFalse(sp.grab().toImage().isNull())
        sp.close()

    def test_steps_without_a_splash_do_nothing(self):
        splash.step(5, "x")
        splash.finish(NoWindow())

    def test_lingers_for_the_extra_seconds_without_blocking_then_closes(self):
        old = splash.extra_seconds
        splash.extra_seconds = lambda: 1
        try:
            splash._current = sp = splash.Splash(1.0)
            sp.show()
            t = time.perf_counter()
            splash.finish(NoWindow())
            self.assertLess(time.perf_counter() - t, 0.5)        # no waiting inside finish: a timer closes it
            self.assertTrue(sp.isVisible() and sp.lingering)
            splash.finish(NoWindow())                                  # asked again: nothing changes
            self.assertTrue(sp.isVisible())
            deadline = time.monotonic() + 5
            while sp.isVisible() and time.monotonic() < deadline:
                APP.processEvents()
            self.assertFalse(sp.isVisible())
            self.assertIsNone(splash._current)
        finally:
            splash.extra_seconds = old

    def test_a_key_or_click_ends_the_extra_time_but_not_the_start(self):
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QKeyEvent
        old = splash.extra_seconds
        splash.extra_seconds = lambda: 10
        try:
            splash._current = sp = splash.Splash(1.0)
            sp.show()
            sp.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_A, Qt.NoModifier))
            self.assertTrue(sp.isVisible())                      # still starting: ignored
            splash.finish(NoWindow())
            self.assertTrue(sp.lingering)
            sp.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_A, Qt.NoModifier))
            self.assertFalse(sp.isVisible())
            self.assertIsNone(splash._current)
        finally:
            splash.extra_seconds = old

    def test_no_extra_time_closes_at_once_and_setting_is_clamped(self):
        splash._current = sp = splash.Splash(1.0)
        sp.show()
        old = splash.extra_seconds
        splash.extra_seconds = lambda: 0
        try:
            splash.finish(NoWindow())
        finally:
            splash.extra_seconds = old
        self.assertFalse(sp.isVisible())
        self.assertIsNone(splash._current)
        self.assertGreaterEqual(splash.extra_seconds(), 0)
        self.assertLessEqual(splash.extra_seconds(), splash.EXTRA_MAX)


class LicenseTest(unittest.TestCase):
    def test_every_boot_up_picture_is_covered_by_reuse_toml(self):
        with open(os.path.join(ROOT, "REUSE.toml"), "rb") as f:
            notes = tomllib.load(f)["annotations"]
        files = []
        for base, _dirs, names in os.walk(os.path.join(ROOT, "images", "boot-up")):
            files += [os.path.relpath(os.path.join(base, n), ROOT).replace(os.sep, "/") for n in names]
        self.assertGreaterEqual(len(files), 10)
        for rel in files:
            found = []
            for note in notes:
                paths = note["path"] if isinstance(note["path"], list) else [note["path"]]
                if any(fnmatch.fnmatch(rel, p) or rel == p for p in paths):
                    found.append(note["SPDX-License-Identifier"])
            self.assertEqual(found, ["CC-BY-NC-4.0"], rel)


if __name__ == "__main__":
    unittest.main()
