"""預覽鎖定 (CapsLock, as After Effects): while on, no preview picture is computed or kept - the playhead, the sound
and everything else go on - and off again the frame there is drawn at once; where the keyboard's light can be read the
lock follows it, else each press of the key switches it."""
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QSettings, Qt  # noqa: E402
QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, tempfile.mkdtemp())
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tempfile.mkdtemp())
from PySide6.QtGui import QImage, QKeyEvent, QWindow  # noqa: E402
from PySide6.QtWidgets import QApplication, QDoubleSpinBox, QLineEdit, QWidget  # noqa: E402

from kiasecut import capslock, gpu  # noqa: E402
from kiasecut.ui import androidbar, previewlock  # noqa: E402
from kiasecut.ui.main_window import MainWindow  # noqa: E402
from test_edit import proj  # noqa: E402

APP = QApplication.instance() or QApplication([])
HOME = tempfile.mkdtemp()                       # (never the user's own Library and root folder)
MainWindow.app_root = lambda self: HOME
MainWindow.default_library_root = lambda self: os.path.join(HOME, "Library")


def pump(until, seconds=8.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        APP.processEvents()
        if until():
            return True
        time.sleep(0.01)
    return False


def rest(seconds=0.4):
    pump(lambda: False, seconds)


class LightTests(unittest.TestCase):
    def test_linux_leds(self):
        folder = tempfile.mkdtemp()
        pattern = os.path.join(folder, "*capslock")
        self.assertIsNone(capslock._linux(pattern))                 # (no light to look at)
        for name, value in (("a-capslock", "0"), ("b-capslock", "0")):
            with open(os.path.join(folder, name), "w") as fh:
                fh.write(value + "\n")
        self.assertIs(capslock._linux(pattern), False)
        with open(os.path.join(folder, "b-capslock"), "w") as fh:
            fh.write("1\n")
        self.assertIs(capslock._linux(pattern), True)               # (any keyboard's light)

    def test_follows_the_light(self):
        light = [True]
        lock = previewlock.PreviewLock(read=lambda: light[0])
        self.addCleanup(lock.stop)
        said = []
        lock.changed.connect(said.append)
        lock.start()                                                # (already on as the program starts)
        self.assertTrue(lock.on)
        lock.toggle()                                               # (a button)
        lock.poll()
        self.assertFalse(lock.on)                                   # (the light did not change: the button's choice stays)
        light[0] = False
        lock.poll()
        light[0] = True
        lock.poll()
        self.assertTrue(lock.on)
        self.assertEqual(said, [True, False, True])
        self.press(QWindow())                                       # (with a light, the key's presses are not counted)
        self.assertTrue(lock.on)

    @staticmethod
    def press(target, repeat=False):
        QApplication.sendEvent(target, QKeyEvent(QEvent.KeyPress, Qt.Key_CapsLock, Qt.NoModifier, "", repeat))

    def test_counts_presses_without_a_light(self):
        lock = previewlock.PreviewLock(read=lambda: None)
        self.addCleanup(lock.stop)
        lock.start()
        self.assertFalse(lock.timer.isActive())
        window = QWindow()
        self.press(window)
        self.assertTrue(lock.on)
        self.press(window, repeat=True)
        widget = QWidget()
        self.addCleanup(widget.deleteLater)
        self.press(widget)                                          # (the widgets the key is passed to count nothing)
        self.assertTrue(lock.on)
        self.press(window)
        self.assertFalse(lock.on)


class TypingTests(unittest.TestCase):
    def test_while_words_are_typed_the_key_does_nothing(self):
        light, typing = [False], [False]
        lock = previewlock.PreviewLock(read=lambda: light[0], typing=lambda: typing[0])
        self.addCleanup(lock.stop)
        lock.start()
        typing[0] = True
        lock.focus_moved()
        light[0] = True                                             # (capitals)
        lock.poll()
        self.assertFalse(lock.on)
        typing[0] = False
        lock.focus_moved()
        lock.poll()
        self.assertFalse(lock.on)                                   # (left on: still not locked)
        light[0] = False
        lock.poll()
        light[0] = True
        lock.poll()
        self.assertTrue(lock.on)                                    # (pressed again, outside: it locks)
        typing[0] = True
        lock.focus_moved()
        self.assertFalse(lock.on)                                   # (the words show as they are typed)
        light[0] = False
        lock.poll()
        typing[0] = False
        lock.focus_moved()
        self.assertTrue(lock.on)                                    # (as before the typing)

    def test_without_a_light_a_press_while_typing_is_not_counted(self):
        typing = [True]
        lock = previewlock.PreviewLock(read=lambda: None, typing=lambda: typing[0])
        self.addCleanup(lock.stop)
        LightTests.press(QWindow())
        typing[0] = False
        lock.focus_moved()
        self.assertFalse(lock.on)

    def test_a_field_of_words_counts_and_a_number_does_not(self):
        host = QWidget()
        line, number = QLineEdit(host), QDoubleSpinBox(host)
        number.move(0, 40)
        host.show()
        host.activateWindow()
        self.addCleanup(host.close)
        rest(0.1)
        for field, words in ((line, True), (number, False)):
            field.setFocus()
            rest(0.05)
            self.assertIs(previewlock.typing_words(), words)


class LockTests(unittest.TestCase):
    def setUp(self):
        was = gpu.enabled
        self.addCleanup(setattr, gpu, "enabled", was)
        self.win = win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        gpu.enabled = False
        win.relink = lambda pr: True
        self.worker = win.player.worker
        self.worker.set_cache(True, False, 0.25)                    # (no drawing ahead: every frame drawn is one shown)
        self.drawn = []
        make = self.worker._renderer

        def counted():
            r = make()
            real = r.render
            r.render = lambda view, frame, w, h, **kw: (self.drawn.append(frame), real(view, frame, w, h, **kw))[1]
            return r

        self.worker._renderer = counted
        self.assertTrue(pump(lambda: hasattr(self.worker, "renderer")))     # (made as the player's thread starts)
        old = self.worker.renderer.render
        self.worker.renderer.render = lambda view, frame, w, h, **kw: (self.drawn.append(frame), old(view, frame, w, h, **kw))[1]
        self.shown, self.skipped = [], []
        self.worker.frameReady.connect(lambda _img, pos: self.shown.append(pos))
        self.worker.skipped.connect(self.skipped.append)
        moving = proj()                                             # (a still picture is kept once for all its frames)
        for track in moving["tracks"]:
            for clip in track["clips"]:
                if track["kind"] != "audio":
                    clip.setdefault("transform", {})["x"] = {"keys": [[0, -0.5, 0, 0, 0, 0],
                                                                      [clip["duration_us"], 0.5, 0, 0, 0, 0]]}
        win.set_project(moving)
        self.assertTrue(pump(lambda: self.shown))
        rest()
        self.worker.set_cache(True, False, 0.25)                    # (again: opening the project applied the settings)
        self.worker.clear_cache()                                   # (what was drawn ahead before this)
        rest()

    def clear(self):
        del self.drawn[:], self.shown[:], self.skipped[:]

    def test_nothing_drawn_while_locked_and_drawn_on_unlock(self):
        win = self.win
        before = win.preview.img
        win.preview_lock.set(True)
        self.assertTrue(win.preview.locked)
        rest()
        self.clear()
        win.seek(7)
        self.assertTrue(pump(lambda: 7 in self.skipped))
        self.assertTrue(pump(lambda: win.pos == 7))                 # (the playhead and numbers go on)
        self.assertEqual(win.timeline.pos, 7)
        win.rebuild()                                               # (an edit)
        rest()
        self.assertEqual((self.drawn, self.shown), ([], []))
        self.assertIs(win.preview.img, before)                      # (the picture is the one it had)
        win.preview_lock.set(False)
        self.assertTrue(pump(lambda: 7 in self.shown))              # (at once, where the playhead is)
        self.assertIn(7, self.drawn)
        self.assertFalse(win.preview.locked)

    def test_playing_goes_on(self):
        win = self.win
        win.preview_lock.set(True)
        rest()
        self.clear()
        self.worker.set_playing(True)
        self.assertTrue(pump(lambda: len(set(self.skipped)) >= 4))
        self.worker.set_playing(False)
        rest()
        self.assertEqual((self.drawn, self.shown), ([], []))
        self.assertIsNone(self.worker.real_fps)

    def test_frames_not_drawn_are_not_kept(self):
        win = self.win
        win.seek(3)
        self.assertTrue(pump(lambda: 3 in self.shown))
        rest()
        key = self.worker._cache_key(*self.worker._geometry())
        self.assertTrue(self.worker.cache.has(3, key))
        win.preview_lock.set(True)
        rest()
        win.seek(9)
        self.assertTrue(pump(lambda: 9 in self.skipped))
        self.worker.set_cache(True, True, 0.25)                     # (drawing ahead, were it not locked)
        rest(0.8)
        self.assertFalse(self.worker.cache.has(9, key))
        self.assertFalse(self.worker.cache.has(10, key))
        # an edit while locked lets go of what it changed: the bar must not go on showing it as kept
        bars = []
        self.worker.cacheChanged.connect(bars.append)
        clip = win.proj["tracks"][0]["clips"][0]
        clip.setdefault("transform", {})["x"] = 0.4
        win.rebuild()
        self.assertTrue(pump(lambda: not self.worker.cache.has(3, key)))
        self.assertTrue(pump(lambda: bars and not any(a <= 3 < b for a, b in bars[-1])))
        win.preview_lock.set(False)
        self.assertTrue(pump(lambda: self.worker.cache.has(10, key)))       # (drawing ahead goes on again)

    def test_fullscreen_and_status(self):
        win = self.win
        win.preview_lock.set(True)
        win.toggle_fullscreen()
        self.addCleanup(lambda: win.fullscreen and win.fullscreen.close())
        self.assertTrue(win.fullscreen.canvas.locked)
        win.status.refresh()
        self.assertEqual(win.status.strip.text("frame"), "預覽已鎖定")
        win.preview_lock.set(False)
        self.assertFalse(win.fullscreen.canvas.locked)
        self.assertFalse(win.updatesEnabled())                    # (covered: not painted behind it, which held pictures up)
        win.toggle_fullscreen()
        self.assertTrue(win.updatesEnabled() and win.preview.updatesEnabled())

    def test_android_top_bar_button(self):
        win = self.win
        win.resize(1280, 800)
        bar = androidbar.install(win)
        button = bar.buttons["lock"]
        self.assertEqual(button.geometry().right() + 1, win.width())        # (at the right end of the top bar)
        button.click()
        self.assertTrue(win.preview_lock.on and win.preview.locked and button.isChecked())
        button.click()
        self.assertFalse(win.preview_lock.on or button.isChecked())
        win.preview_lock.set(True)                                          # (a keyboard's CapsLock: the button shows it)
        self.assertTrue(button.isChecked())


if __name__ == "__main__":
    unittest.main()
