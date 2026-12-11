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

    def _lingering(self, seconds):
        old = splash.extra_seconds
        splash.extra_seconds = lambda: seconds
        self.addCleanup(setattr, splash, "extra_seconds", old)
        splash._current = sp = splash.Splash(1.0)
        sp.show()
        self.called = []
        return sp

    def test_the_window_waits_for_the_extra_seconds_without_blocking(self):
        sp = self._lingering(1)
        t = time.perf_counter()
        splash.after(lambda: self.called.append(1))
        self.assertLess(time.perf_counter() - t, 0.5)            # a timer, nothing waits here
        self.assertEqual(self.called, [])
        self.assertTrue(sp.isVisible() and sp.lingering)
        deadline = time.monotonic() + 5
        while not self.called and time.monotonic() < deadline:
            APP.processEvents()
        self.assertEqual(self.called, [1])
        self.assertFalse(sp.isVisible())
        self.assertIsNone(splash._current)

    def test_a_key_or_click_ends_the_extra_time_but_not_the_start(self):
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QKeyEvent
        key = lambda: QKeyEvent(QEvent.KeyPress, Qt.Key_A, Qt.NoModifier)
        sp = self._lingering(10)
        sp.keyPressEvent(key())
        self.assertTrue(sp.isVisible())                          # still starting: ignored
        splash.after(lambda: self.called.append(1))
        sp.keyPressEvent(key())
        self.assertEqual(self.called, [1])
        self.assertFalse(sp.isVisible())
        self.assertIsNone(splash._current)
        sp.end()                                                 # (a timer coming later does nothing more)
        self.assertEqual(self.called, [1])

    def test_no_extra_time_calls_at_once_and_setting_is_clamped(self):
        sp = self._lingering(0)
        splash.after(lambda: self.called.append(1))
        self.assertEqual(self.called, [1])
        splash.finish(NoWindow())
        self.assertFalse(sp.isVisible())
        self.assertIsNone(splash._current)
        self.assertGreaterEqual(splash.extra_seconds(), 0)

    def test_without_a_splash_the_window_is_called_at_once(self):
        splash._current = None
        done = []
        splash.after(lambda: done.append(1))
        self.assertEqual(done, [1])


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


class DialogsComeFirstTest(unittest.TestCase):
    """The picture stays on top of other windows (on Windows it covered them): any dialog that shows while it is up - a
    message, 要不要看入門？, 復原, the project manager - puts it away first."""

    def tearDown(self):
        splash._yield()

    def test_a_message_box_puts_the_picture_away(self):
        from PySide6.QtWidgets import QMessageBox
        splash.show()
        self.assertIsNotNone(splash._current)
        box = QMessageBox(QMessageBox.Information, "t", "a message")
        box.show()
        APP.processEvents()
        self.assertIsNone(splash._current)
        self.assertIsNone(splash._watch)               # (the watch goes with it)
        box.close()

    def test_any_dialog_too_but_not_a_plain_window(self):
        from PySide6.QtWidgets import QDialog, QWidget
        splash.show()
        w = QWidget()
        w.show()
        APP.processEvents()
        self.assertIsNotNone(splash._current)          # (the main window closes it through finish(), not this)
        d = QDialog()
        d.show()
        APP.processEvents()
        self.assertIsNone(splash._current)
        d.close()
        w.close()

    def test_lingering_picture_ends_and_what_follows_runs(self):
        from PySide6.QtWidgets import QMessageBox
        splash.show()
        ran = []
        splash._current.linger(60, lambda: ran.append(1))
        box = QMessageBox(QMessageBox.Information, "t", "a message")
        box.show()
        APP.processEvents()
        self.assertIsNone(splash._current)
        self.assertEqual(ran, [1])
        box.close()

    def test_finish_removes_the_watch(self):
        splash.show()
        splash.finish(NoWindow())
        self.assertIsNone(splash._current)
        self.assertIsNone(splash._watch)
