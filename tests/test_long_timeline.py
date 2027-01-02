"""A timeline longer than 35:47: a time in microseconds is past what Qt's int holds there (2 ** 31), and a signal declared with int
was lost - a clip could not be made longer, moved or dropped past it, and nothing said so."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import edit, project  # noqa: E402
from kiasecut.ui import subtitle_list, track_control  # noqa: E402
from kiasecut.ui.timeline import Timeline  # noqa: E402

APP = QApplication.instance() or QApplication([])
US = 1_000_000
FAR = 3 * 3600 * US
# every signal of the timeline that carries a time, with FAR where the time is
TIMELINE = {
    "groupMoveRequested": (["c"], FAR, 1), "dupMoveRequested": (["c"], -FAR, 1), "matteOffsetLive": ("c", FAR),
    "matteOffsetEdited": ("c", -FAR), "keyMoveRequested": ("c", FAR, FAR + 1), "markerAdd": (FAR,), "markerMoved": ("m", FAR),
    "moveRequested": ("c", FAR, "v"), "trimRequested": ("c", "end", FAR), "trimManyRequested": (["c"], "end", FAR),
    "intoGroupRequested": (["c"], "g", "v", FAR), "groupDropped": ([], [], "g", "v", FAR, True), "mediaDropped": ("m", "v", FAR),
    "mediaManyDropped": (["m"], "v", FAR, True), "compoundDropped": ("k", "v", FAR), "assetDropped": ("asset:x", "v", FAR),
    "filterDropped": ("f", "", "v", FAR), "filesDropped": (["a"], "v", FAR, True), "newTrackRequested": ("c", FAR, True),
    "besideRequested": ("c", FAR, "v"), "fixedRequested": (FAR, FAR + 1, True), "overlapRequested": ("c", FAR, "v"),
    "clipDragging": ("c", FAR, FAR + 1)}


class SignalTests(unittest.TestCase):
    def check(self, owner, name, args):
        got, signal = [], getattr(owner, name)
        signal.connect(lambda *a: got.append(a))
        signal.emit(*args)
        self.assertEqual(got, [args])

    def test_the_timelines_signals(self):
        tl = Timeline()
        for name, args in TIMELINE.items():
            with self.subTest(name):
                self.check(tl, name, args)

    def test_the_subtitle_list_and_the_tracking(self):
        self.check(subtitle_list.CharStrip(), "seek", (FAR,))
        self.check(subtitle_list.SubtitleList(), "seekRequested", (FAR,))
        self.check(track_control.Task(None, None, 0, 0, 30.0), "found", (None, FAR, []))


class DragTests(unittest.TestCase):
    def setUp(self):
        self.tl = Timeline()
        self.tl.resize(1000, 300)
        self.clip = {"id": "c", "type": "text", "name": "x", "start_us": 0, "duration_us": 2100 * US, "source_start_us": 0,
                     "text": {"content": "x"}, "transform": {"x": 0, "y": 0, "scale": 1, "rotation": 0, "opacity": 1}}
        self.proj = project.link(dict(project.new(), tracks=[{"id": "v", "kind": "video", "name": "v", "clips": [self.clip]}]))
        self.tl.set_project(self.proj)
        self.tl.px_per_s, self.tl.scroll_s, self.tl.snapping = 0.1, 0.0, False
        self.tl.trimRequested.connect(lambda cid, e, t: edit.trim_end(self.proj, cid, t))
        self.tl.moveRequested.connect(lambda cid, t, tid: edit.move(self.proj, cid, t, tid))

    def drag(self, x, by):
        at = QPoint(round(x), int(self.tl.tops[0]) + 20)
        QTest.mousePress(self.tl, Qt.LeftButton, Qt.NoModifier, at)
        for part in (20, by):
            QTest.mouseMove(self.tl, at + QPoint(part, 0))
        QTest.mouseRelease(self.tl, Qt.LeftButton, Qt.NoModifier, at + QPoint(by, 0))

    def test_a_clip_is_made_longer(self):
        self.drag(self.tl._x(2100) - 2, 300)
        self.assertAlmostEqual(self.clip["duration_us"] / US, 5100, delta=30)

    def test_a_clip_is_moved(self):
        self.drag(self.tl._x(1000), 300)
        self.assertAlmostEqual(self.clip["start_us"] / US, 3000, delta=30)


if __name__ == "__main__":
    unittest.main()
