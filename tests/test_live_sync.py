"""Two-way sync between the preview, the canvas handles and the number fields (ui/livesync.py): a value being
changed shows everywhere at once and nothing writes an older one back over it."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QPointF, QSettings, Qt  # noqa: E402
QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, tempfile.mkdtemp())
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tempfile.mkdtemp())
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import curves, edit, fx, nodegraph  # noqa: E402
from kiasecut.ui import ctrlwheel  # noqa: E402
from kiasecut.ui.main_window import MainWindow  # noqa: E402
from test_edit import S, proj  # noqa: E402

APP = QApplication.instance() or QApplication([])
HOME = tempfile.mkdtemp()                       # (never the user's own Library and root folder)
MainWindow.app_root = lambda self: HOME
MainWindow.default_library_root = lambda self: os.path.join(HOME, "Library")


def wheel(w, notches):
    at = QPointF(w.width() / 2, w.height() / 2)
    ev = QWheelEvent(at, w.mapToGlobal(at.toPoint()), QPoint(0, 0), QPoint(0, 120 * notches), Qt.NoButton,
                     Qt.ControlModifier, Qt.NoScrollPhase, False)
    QApplication.sendEvent(w, ev)


class Base(unittest.TestCase):
    def setUp(self):
        ctrlwheel.install()
        self.win = win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        p = proj()
        self.eid = edit.add_effect(p, "c1", "builtin:blur")["id"]
        win.set_project(p)
        win.timeline.select(edit.find(win.proj, "c1")[1])
        win.refresh_inspector()
        win.pos = 0
        self.views = []
        win.player.worker.set_view = lambda view, cache=None: self.views.append(view)

    def clip(self):
        return edit.find(self.win.proj, "c1")[1]

    def shown(self, path=("transform", "x")):
        """The value the last view sent to the renderer has."""
        c = edit.find(self.views[-1], "c1")[1]
        group, key = path
        v = edit.holder(c, group)[key]
        return v

    def field(self, key=("transform", "x"), panel=None):
        return (panel or self.win.inspector).widgets[key]

    def play_at(self, seconds):
        """Playback shows the frame at `seconds` (no sound, no thread: the signals it would send)."""
        self.win.playing = True
        self.win.after_frame(None, round(seconds * self.win.fps))

    def settle(self):
        """The pause that ends an interaction has passed."""
        for panel in (self.win.inspector, self.win.mask_panel, self.win.effects):
            panel._flush()


class SnapBack(Base):
    """The values a refresh or another source's write-back used to put back."""

    def test_wheel_while_playing_is_not_written_back(self):
        self.play_at(0.0)
        s = self.field()
        step = ctrlwheel.step_of(s)
        wheel(s, 1)
        first = s.value()
        self.assertAlmostEqual(first, step)
        self.win._playing_props()                      # the panels' refresh of playback, before the edit is made
        self.assertAlmostEqual(s.value(), first)
        wheel(s, 1)
        self.assertAlmostEqual(s.value(), 2 * step)

    def test_effect_wheel_while_playing_is_not_written_back(self):
        self.play_at(0.0)
        s = self.field(("fx:" + self.eid, "radius"), self.win.effects)
        was = s.value()
        wheel(s, 1)
        now = s.value()
        self.assertNotAlmostEqual(now, was)
        self.win._playing_props()
        self.assertAlmostEqual(s.value(), now)

    def test_the_preview_keeps_every_pending_value(self):
        self.win.inspector._queue("transform", "x", 0.25)
        self.win.inspector._queue("transform", "y", -0.5)
        self.assertEqual(self.shown(("transform", "x")), 0.25)
        self.assertEqual(self.shown(("transform", "y")), -0.5)
        self.win.effects._queue("fx:" + self.eid, "radius", 33.0)
        self.assertEqual(self.shown(("transform", "x")), 0.25)
        self.assertEqual(self.shown(("fx:" + self.eid, "radius")), 33.0)

    def test_a_rebuild_keeps_the_pending_values(self):
        self.win.inspector._queue("transform", "x", 0.25)
        self.win.rebuild()                             # (sound measured, a filter's file changed, ...)
        self.assertEqual(self.shown(), 0.25)

    def test_another_panels_commit_leaves_a_pending_value(self):
        group = "fx:" + self.eid
        s = self.field((group, "radius"), self.win.effects)
        s.setValue(33.0)
        s.edited.emit(33.0)
        self.win.inspector._queue("transform", "x", 0.25)
        self.win.inspector._flush()                    # the other panel's edit: every panel is shown again
        self.assertAlmostEqual(s.value(), 33.0)
        self.assertEqual(self.shown((group, "radius")), 33.0)
        self.win.effects._flush()
        self.assertEqual(edit.holder(self.clip(), group)["radius"], 33.0)
        self.assertEqual(self.clip()["transform"]["x"], 0.25)

    def test_the_canvas_handles_follow_a_pending_value(self):
        self.win.inspector._queue("transform", "x", 0.25)
        seen = edit.find(self.win.preview_view(), "c1")[1]
        self.assertEqual(seen["transform"]["x"], 0.25)
        self.assertEqual(self.clip()["transform"]["x"], 0.0)       # (not an edit yet)

    def test_a_canvas_drag_shows_in_the_fields_through_a_refresh(self):
        self.play_at(0.0)
        self.win.live_params("c1", "transform", {"x": 0.3})
        self.win._playing_props()
        self.assertAlmostEqual(self.field().value(), 0.3, places=2)
        self.win.on_preview_params("c1", "transform", {"x": 0.3})
        self.assertAlmostEqual(self.clip()["transform"]["x"], 0.3)

    def test_a_cancelled_drag_goes_back(self):
        self.win.live_params("c1", "transform", {"x": 0.3})
        self.win.preview.grabCancelled.emit()
        self.assertEqual(self.shown(), 0.0)
        self.assertEqual(edit.find(self.win.preview_view(), "c1")[1]["transform"]["x"], 0.0)

    def test_undo_takes_back_a_pending_value(self):
        self.win.inspector._queue("transform", "x", 0.25)
        self.win.do_undo()
        self.win.inspector._flush()
        self.assertEqual(self.clip()["transform"]["x"], 0.0)

    def test_typing_while_playing_is_not_wiped(self):
        self.win.show()
        self.play_at(0.0)
        s = self.field()
        s.setFocus()
        s.editing = True
        s.lineEdit().selectAll()
        s.lineEdit().insert("0.7")                     # half typed: Enter is not pressed yet
        self.win._playing_props()
        self.assertIn("0.7", s.lineEdit().text())


class OtherSources(Base):
    def test_the_curve_editors_drag_stays_through_a_rebuild(self):
        keys = [[0, 0.1, 0, 0, 0, 0], [S, 0.4, 0, 0, 0, 0]]
        self.win.on_curve_keys("c1", [("transform", "x", keys, 0.1)], False)
        self.win.rebuild()
        self.assertEqual(self.shown(), {"keys": keys})
        self.win.on_curve_keys("c1", [("transform", "x", keys, 0.1)], True)
        self.assertFalse(self.win.sync.holds)
        self.assertEqual(self.clip()["transform"]["x"], {"keys": keys})

    def test_dragged_copies_stay_through_a_rebuild(self):
        self.win.live_dup({"c1": {"x": 0.5}})
        self.win.rebuild()
        self.assertIn("~copies", [t["id"] for t in self.views[-1]["tracks"]])
        self.win.preview.grabCancelled.emit()
        self.assertNotIn("~copies", [t["id"] for t in self.views[-1]["tracks"]])

    def test_linked_scale_goes_together(self):
        self.clip()["transform"]["scale_y"] = 0.5
        self.win.refresh_inspector()
        self.win.inspector._queue("transform", "scale", 2.0)
        self.assertEqual(self.shown(("transform", "scale_y")), 1.0)
        self.win.inspector._flush()
        self.assertEqual((self.clip()["transform"]["scale"], self.clip()["transform"]["scale_y"]), (2.0, 1.0))
        self.assertFalse(self.win.sync.holds)

    def test_a_node_fields_keyframed_value_shows_while_scrubbed(self):
        """The node editor's own copy takes the value too (it kept the curve's old one)."""
        from kiasecut import liveedit
        p = {"keys": [[0, 1.0, 0, 0, 0, 0]]}
        self.assertEqual(curves.value(liveedit.with_value(p, 500, 3.0), 500), 3.0)
        self.assertEqual(p, {"keys": [[0, 1.0, 0, 0, 0, 0]]})


if __name__ == "__main__":
    unittest.main()
