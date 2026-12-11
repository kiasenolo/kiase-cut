"""The seven settings added on 2026-12-11 (habits.py CHOICES / NUMBERS): the length of a new picture / text, what opens
at start, 跟隨's start, the px a step of a number drag, the undo steps kept, where the playhead goes after adding a clip,
and how time codes read. Each one's default is the behaviour from before."""
import os
import shutil
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("KIASECUT_NO_WIKI_DEMOS", "1")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import assets, edit, lengths, library, project, workspace  # noqa: E402
from kiasecut.ui import habits  # noqa: E402
from test_edit import S, proj  # noqa: E402

APP = QApplication.instance() or QApplication([])


def wait(s=0.3):
    end = time.monotonic() + s
    while time.monotonic() < end:
        APP.processEvents()
        time.sleep(0.01)


class Settings:
    def __init__(self, **values):
        self.values = dict(values)

    def value(self, key, default=None):
        return self.values.get(key, default)

    def setValue(self, key, value):
        self.values[key] = value


def keep_state(test):
    test.addCleanup(habits.apply)
    test.addCleanup(habits.state.update, dict(habits.state))


class Defaults(unittest.TestCase):
    def setUp(self):
        keep_state(self)

    def test_defaults_are_the_old_behaviour(self):
        habits.load(Settings())
        self.assertEqual({k: habits.state[k] for k in ("start", "follow", "after_add", "time_format")},
                         {"start": "manager", "follow": False, "after_add": "stay", "time_format": "mmss"})
        self.assertEqual({k: habits.state[k] for k in habits.NUMBERS},
                         {"still_s": 5.0, "text_s": 3.0, "drag_px": 2, "undo_limit": 200})
        self.assertEqual((lengths.still_us(), lengths.text_us()), (library.IMAGE_DEFAULT_US, 3 * S))

    def test_numbers_save_load_and_clamp(self):
        s = Settings()
        habits.state.update(still_s=2.5, text_s=8.0, drag_px=6, undo_limit=50)
        habits.save(s)
        habits.load(Settings())
        habits.load(s)
        self.assertEqual({k: habits.state[k] for k in habits.NUMBERS},
                         {"still_s": 2.5, "text_s": 8.0, "drag_px": 6, "undo_limit": 50})
        habits.load(Settings(habit_still_s="abc", habit_drag_px="0", habit_undo_limit="99999"))
        self.assertEqual((habits.state["still_s"], habits.state["drag_px"], habits.state["undo_limit"]), (5.0, 1, 9999))
        self.assertIsInstance(habits.state["drag_px"], int)
        habits.load(Settings(habit_still_s="2.5"))          # (an ini file gives text back)
        self.assertEqual(habits.state["still_s"], 2.5)


class StillLengths(unittest.TestCase):
    def setUp(self):
        keep_state(self)

    def test_picture_and_text_lengths(self):
        it = {"kind": "image", "name": "p", "path": "p.png", "width": 10, "height": 10}
        self.assertEqual(library.clip_from(it, 0)["duration_us"], 5 * S)
        p = proj()
        self.assertEqual(edit.add_text(p, 0)["duration_us"], 3 * S)
        habits.state.update(still_s=2.0, text_s=7.5)
        habits.apply()
        self.assertEqual(library.clip_from(it, 0)["duration_us"], 2 * S)
        self.assertEqual(edit.add_text(p, 20 * S)["duration_us"], 7.5 * S)
        self.assertEqual(edit.add_text(p, 40 * S, duration_us=S)["duration_us"], S)      # (a length given is kept)
        video = dict(it, kind="video", duration_us=9 * S)
        self.assertEqual(library.clip_from(video, 0)["duration_us"], 9 * S)               # (a video keeps its own)

    def test_static_compound(self):
        habits.state.update(still_s=1.5)
        habits.apply()
        p = proj()
        clip = edit.new_compound(p, p, 30 * S, static=True)
        self.assertEqual(clip["duration_us"], 1.5 * S)


class Window(unittest.TestCase):
    """A window with a project of three 1 s pictures on one track."""
    def setUp(self):
        from kiasecut.ui.main_window import MainWindow
        keep_state(self)
        self.tmp = library.norm(tempfile.mkdtemp(prefix="more-settings-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.file = self.tmp + "/one/one.kiasecut.json"
        os.makedirs(self.tmp + "/one")
        p = project.new(640, 360, 30)
        workspace.ensure_info(p, self.file)
        params = assets.make(assets.get("solid.2"), "#808080", "#000000", 640, 360)
        path = assets.store(workspace.media_dir(self.tmp + "/one"), params)
        for at in (0, S, 2 * S):
            c = library.place_item(p, assets.item(params, path), p["tracks"][0]["id"] if p["tracks"] else None, at)
            c["asset"] = params
            c["duration_us"] = S
        workspace.save(p, self.file, backup=False)
        self.win = w = MainWindow()
        self.addCleanup(self.close_window)
        w.resize(1400, 900)

    def open(self):
        self.win.show()
        self.assertTrue(self.win.open_path(self.file))
        wait()

    def close_window(self):
        self.win.dirty = False
        if self.win.proj is not None:
            self.win.close_project()
        self.win.close()

    def test_start_opens_the_manager_or_the_last_project(self):
        w = self.win
        shown = []
        w.show_project_manager = lambda: shown.append(True)
        w.settings().setValue("recent", [self.file])
        w.start_without_file()                              # (the default: the manager)
        self.assertEqual((shown, w.proj), ([True], None))
        habits.state["start"] = "last"
        shown.clear()
        w.start_without_file()
        self.assertEqual((shown, w.path and library.norm(w.path)), ([], self.file))
        w.close_project()
        w.settings().setValue("recent", [self.tmp + "/gone/gone.kiasecut.json", self.file])
        w.start_without_file()                              # (the last one is gone: the manager)
        self.assertEqual((shown, w.proj), ([True], None))


class FollowAtStart(unittest.TestCase):
    def setUp(self):
        self.addCleanup(lambda: habits.save(QSettings("KiaseCut", "KiaseCut")))     # (after the state is back: cleanups go last first)
        keep_state(self)

    def make(self, on):
        from kiasecut.ui.main_window import MainWindow
        habits.state["follow"] = on
        habits.save(QSettings(*MainWindow.SETTINGS))       # (tests/__init__.py keeps the settings in a folder of their own)
        w = MainWindow()
        self.addCleanup(w.close)
        return w

    def test_off_by_default_or_on(self):
        w = self.make(False)
        self.assertEqual((w.follow_btn.isChecked(), w.timeline.follow_play), (False, False))
        w = self.make(True)
        self.assertEqual((w.follow_btn.isChecked(), w.timeline.follow_play), (True, True))
        w.follow_btn.setChecked(False)
        self.assertFalse(w.timeline.follow_play)


if __name__ == "__main__":
    unittest.main()
