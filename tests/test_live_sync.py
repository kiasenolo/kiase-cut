"""Two-way sync between the preview, the canvas handles and the number fields (ui/livesync.py): a value being
changed shows everywhere at once, nothing writes an older one back over it, and while playing a keyframed one
is recorded."""
import math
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
from kiasecut.ui import ctrlwheel, vfx_panel  # noqa: E402
from kiasecut.ui.main_window import MainWindow  # noqa: E402
from test_edit import S, proj  # noqa: E402

APP = QApplication.instance() or QApplication([])
HOME = tempfile.mkdtemp()                       # (never the user's own Library and root folder)
MainWindow.app_root = lambda self: HOME
MainWindow.default_library_root = lambda self: os.path.join(HOME, "Library")
# no filter thumbnails: every window would start a process of its own for them, which lives as long as this one does
vfx_panel.Thumbs.get = vfx_panel.Thumbs.animation = lambda self, ref: None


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
        sync = getattr(self.win, "sync", None)
        if sync is not None:
            sync.finish()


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


class Curves(unittest.TestCase):
    KEYS = [[0, 0.0, 0, 0, 400_000, 0.9], [S, 1.0, -500_000, 0.2, 100_000, 0], [2 * S, -1.0, -700_000, 0.5, 0, 0]]

    def test_split_keeps_the_curve(self):
        keys = [list(k) for k in self.KEYS]
        for t in (250_000, 900_000, 1_500_000, 2_400_000):
            curves.split_at(keys, t, 100)
        for t in range(0, 2_600_000, 13_000):
            self.assertAlmostEqual(curves.value({"keys": keys}, t), curves.value({"keys": self.KEYS}, t), places=6, msg=t)

    def test_recording_leaves_the_rest_of_the_curve(self):
        samples = [(t, 0.25) for t in range(600_000, 800_001, 33_333)]
        out = {"keys": curves.record(self.KEYS, samples, 33_333, 250_000, 2 * S, 8_333)}
        for t in list(range(0, 566_000, 20_000)) + list(range(1_000_000, 2_000_001, 50_000)):
            self.assertAlmostEqual(curves.value(out, t), curves.value({"keys": self.KEYS}, t), places=6, msg=t)
        self.assertAlmostEqual(curves.value(out, 700_000), 0.25)

    def test_simplify(self):
        ramp = [(i * 1000, i / 100) for i in range(101)] + [(100_000 + i * 1000, 1.0) for i in range(1, 50)]
        self.assertEqual([t for t, _ in curves.simplify(ramp)], [0, 100_000, 149_000])
        steps = [(0, False), (1000, False), (2000, True), (3000, True)]
        self.assertEqual(curves.simplify(steps), [(0, False), (2000, True), (3000, True)])
        wavy = [(i * 1000, math.sin(i / 20)) for i in range(200)]
        out = {"keys": [[t, v, 0, 0, 0, 0] for t, v in curves.simplify(wavy)]}
        self.assertLess(len(out["keys"]), 60)
        for t, v in wavy:
            self.assertLessEqual(abs(curves.value(out, t) - v), 2.0 * curves.RECORD_ERROR + 1e-9)


class NodeFields(Base):
    """The node editor's own (drawn) fields, scrubbed on a keyframed number."""

    def setUp(self):
        super().setUp()
        self.fx = edit.add_effect(self.win.proj, "c1", fx.GRAPH)
        g = self.fx["graph"]
        self.nid = edit.add_graph_node(self.win.proj, "c1", self.fx["id"],
                                       {"type": nodegraph.FILTER, "ref": "builtin:blur"}, 0, 0)
        self.key = nodegraph.param_key(self.nid, "radius")
        self.fx["params"][self.key] = {"keys": [[0, 1.0, 0, 0, 0, 0], [S, 2.0, 0, 0, 0, 0]]}
        self.assertIn(self.nid, g["nodes"])
        self.win.history = edit.History(self.win.proj)
        self.win.panels.show("nodes")
        self.win.refresh_inspector()
        self.win.nodes.show_clip(self.clip(), self.fx["id"], 0)

    def row(self):
        d = nodegraph.node_def(self.win.nodes.graph["nodes"][self.nid])
        return {"kind": "param", "p": next(p for p in d.params if p.name == "radius")}

    def value(self):
        return self.win.nodes.field_number(self.nid, self.row(), 0)

    def test_a_scrubbed_field_shows_and_keeps_its_value(self):
        for playing in (False, True):
            with self.subTest(playing=playing):
                if playing:
                    self.play_at(0.2)
                nodes = self.win.nodes
                nodes.set_number(self.nid, self.row(), 0, 7.0, final=False)
                self.assertAlmostEqual(self.value(), 7.0)
                self.win._playing_props()
                self.assertAlmostEqual(self.value(), 7.0)
                self.assertAlmostEqual(self.views[-1] and edit.holder(edit.find(self.views[-1], "c1")[1],
                                                                      "fx:" + self.fx["id"])[self.key], 7.0)
                nodes.commit_scrub()
                self.settle()
                self.assertAlmostEqual(self.value(), 7.0)
                got = edit.holder(self.clip(), "fx:" + self.fx["id"])[self.key]
                self.assertAlmostEqual(curves.value(got, self.win.clip_time("c1")), 7.0)


class Recording(Base):
    """While playing, a keyframed value that is changed gets its keys as playback goes."""

    def setUp(self):
        super().setUp()
        self.clip()["transform"]["x"] = {"keys": [[0, 0.0, 0, 0, 0, 0], [2 * S, 0.2, 0, 0, 0, 0]]}
        self.win.history = edit.History(self.win.proj)
        self.was = [list(k) for k in self.clip()["transform"]["x"]["keys"]]
        self.held = False
        self.win.held_down = lambda: self.held

    def x(self, t):
        return curves.value(self.clip()["transform"]["x"], t)

    def original(self, t):
        return curves.value({"keys": self.was}, t)

    def test_a_drag_is_recorded_as_one_undo_step(self):
        self.play_at(0.5)
        self.held = True
        for i in range(0, 31):                         # one second of dragging: a ramp, then holding still
            t = 0.5 + i / 30
            self.play_at(t)
            self.win.inspector._queue("transform", "x", 0.5 + min(i, 15) / 100)
        self.held = False
        self.win.sync.poll()                           # let go: the recording ends at once
        keys = self.clip()["transform"]["x"]["keys"]
        self.assertAlmostEqual(self.x(int(1.0 * S)), 0.65, places=2)
        self.assertAlmostEqual(self.x(int(1.4 * S)), 0.65, places=2)
        for t in (0.0, 0.2, 0.4, 1.9, 2 * S / S):       # outside the part that was touched: the original curve
            self.assertAlmostEqual(self.x(int(t * S)), self.original(int(t * S)), places=4, msg=t)
        self.assertLess(len(keys), 12, keys)           # simplified, not a key a frame
        self.assertEqual(len(self.win.history.undo_stack), 1)
        self.win.do_undo()
        self.assertEqual(self.clip()["transform"]["x"]["keys"], self.was)

    def test_the_panels_show_the_held_value_while_recording(self):
        self.play_at(0.5)
        s = self.field()
        wheel(s, 1)
        first = s.value()
        self.play_at(0.8)
        self.win._playing_props()
        self.assertAlmostEqual(s.value(), first)
        wheel(s, 1)
        self.assertAlmostEqual(s.value(), first + ctrlwheel.step_of(s))
        self.assertAlmostEqual(self.shown(), s.value())          # (a plain number: held on every frame drawn ahead)

    def test_a_pause_ends_it(self):
        self.play_at(0.5)
        self.win.inspector._queue("transform", "x", 0.9)
        self.win.inspector._flush()                    # (the panel's own pause is shorter: it must not end it)
        self.assertTrue(self.win.sync.recording)
        self.assertEqual(self.clip()["transform"]["x"]["keys"], self.was)
        self.play_at(0.8)
        self.win.sync.last_change -= 2.0
        self.win.sync.poll()
        self.assertFalse(self.win.sync.recording)
        self.assertAlmostEqual(self.x(int(0.7 * S)), 0.9, places=3)

    def test_a_slow_wheels_notches_are_one_recording(self):
        """Notches 1 s apart: the value must not run back to the old curve between them."""
        self.play_at(0.2)
        s = self.field()
        for i in range(3):
            wheel(s, 1)
            want = s.value()
            self.play_at(0.2 + 0.3 * (i + 1))
            self.win.sync.last_change -= 1.0            # (a second goes by before the next notch)
            self.win.sync.poll()
            self.win.inspector._flush()
            self.win._playing_props()
            self.assertTrue(self.win.sync.recording)
            self.assertAlmostEqual(s.value(), want)
            self.assertAlmostEqual(self.shown(), want)
        self.win.sync.last_change -= 1.0
        self.win.sync.poll()
        self.assertFalse(self.win.sync.recording)
        self.assertEqual(len(self.win.history.undo_stack), 1)

    def test_stopping_ends_it_and_later_changes_are_plain_edits(self):
        self.play_at(0.5)
        self.held = True
        self.win.inspector._queue("transform", "x", 0.9)
        self.play_at(0.9)
        self.win.on_state(False)
        self.assertFalse(self.win.sync.recording)
        self.assertEqual(len(self.win.history.undo_stack), 1)
        self.win.inspector._queue("transform", "x", 0.95)
        self.assertFalse(self.win.sync.recording)

    def test_a_loop_ends_it_and_does_not_record_again_while_held(self):
        self.play_at(1.0)
        self.held = True
        self.win.inspector._queue("transform", "x", 0.9)
        self.play_at(1.2)
        self.play_at(0.1)                              # round to the start of the loop
        self.assertFalse(self.win.sync.recording)
        self.win.inspector._queue("transform", "x", 0.95)
        self.assertFalse(self.win.sync.recording)
        self.assertAlmostEqual(self.x(int(0.1 * S)), self.original(int(0.1 * S)), places=4)

    def test_a_canvas_drag_records_and_commits_once(self):
        self.play_at(0.5)
        self.held = True
        self.win.live_params("c1", "transform", {"x": 0.6, "y": 0.1})
        self.play_at(0.7)
        self.win.live_params("c1", "transform", {"x": 0.7, "y": 0.2})
        self.held = False
        self.win.on_preview_params("c1", "transform", {"x": 0.7, "y": 0.2})
        self.win.sync.poll()
        self.assertEqual(len(self.win.history.undo_stack), 1)
        self.assertAlmostEqual(self.x(int(0.7 * S)), 0.7, places=3)
        self.assertEqual(self.clip()["transform"]["y"], 0.2)       # (no keyframes: just set)

    def test_a_value_without_keyframes_is_not_recorded(self):
        self.play_at(0.5)
        self.win.inspector._queue("transform", "y", 0.4)
        self.assertFalse(self.win.sync.recording)
        self.win.inspector._flush()
        self.assertEqual(self.clip()["transform"]["y"], 0.4)

    def test_an_effects_keyframes(self):
        group = "fx:" + self.eid
        edit.holder(self.clip(), group)["radius"] = {"keys": [[0, 1.0, 0, 0, 0, 0]]}
        self.win.history = edit.History(self.win.proj)
        self.play_at(0.5)
        self.win.effects._queue(group, "radius", 20.0)
        self.play_at(0.9)
        self.settle()
        self.assertAlmostEqual(curves.value(edit.holder(self.clip(), group)["radius"], int(0.8 * S)), 20.0)
        self.assertAlmostEqual(curves.value(edit.holder(self.clip(), group)["radius"], 0), 1.0)

    def test_another_field_ends_it_and_is_not_lost(self):
        self.play_at(0.5)
        self.win.inspector._queue("transform", "x", 0.9)
        self.win.inspector._queue("transform", "y", 0.3)        # another value, nothing held: x is done with
        self.assertFalse(self.win.sync.recording)
        self.win.inspector._flush()
        self.assertEqual(self.clip()["transform"]["y"], 0.3)
        self.assertEqual(len(self.win.history.undo_stack), 2)
        self.assertFalse(self.win.sync.holds)

    def test_a_panels_late_commit_adds_nothing(self):
        self.play_at(0.5)
        self.win.inspector._queue("transform", "x", 0.9)
        self.win.sync.finish()                         # (before the panel's own pause ran out)
        self.win.inspector._flush()
        self.assertEqual(len(self.win.history.undo_stack), 1)
        self.assertFalse(self.win.sync.recording)

    def test_a_panel_does_not_commit_while_the_mouse_is_down(self):
        self.win.playing = False
        self.held = True
        self.win.inspector._queue("transform", "y", 0.3)
        self.win.inspector._paused()
        self.assertEqual(self.clip()["transform"]["y"], 0.0)
        self.held = False
        self.win.inspector._paused()
        self.assertEqual(self.clip()["transform"]["y"], 0.3)

    def test_a_node_field_is_recorded(self):
        key = "fx:" + self.eid
        edit.holder(self.clip(), key)["radius"] = {"keys": [[0, 1.0, 0, 0, 0, 0]]}
        self.win.history = edit.History(self.win.proj)
        self.play_at(0.5)
        self.win.on_fx_param_edited(["c1"], key, "radius", 5.0)       # (an edit with no live part: a node's wheel notch)
        self.assertTrue(self.win.sync.recording)
        self.play_at(0.6)
        self.win.on_fx_param_edited(["c1"], key, "radius", 6.0)
        self.settle()
        self.assertEqual(len(self.win.history.undo_stack), 1)
        self.assertAlmostEqual(curves.value(edit.holder(self.clip(), key)["radius"], int(0.6 * S)), 6.0)

    def test_a_global_parameter_is_recorded(self):
        p = edit.add_rack_param(self.win.proj, "amount")
        p["value"] = {"keys": [[0, 0.0, 0, 0, 0, 0]]}
        rid = p["id"]
        self.win.history = edit.History(self.win.proj)
        self.play_at(0.5)
        self.win.on_rack_action(rid, "value", 0.5)
        self.assertEqual(self.views[-1]["rack"][0]["value"], 0.5)
        self.play_at(0.8)
        self.settle()
        got = next(q for q in self.win.proj["rack"] if q["id"] == rid)["value"]
        self.assertAlmostEqual(curves.value(got, int(0.7 * S)), 0.5)
        self.assertAlmostEqual(curves.value(got, 0), 0.0)
        self.assertEqual(len(self.win.history.undo_stack), 1)

    def test_another_edit_ends_it_first(self):
        self.play_at(0.5)
        self.win.inspector._queue("transform", "x", 0.9)
        self.play_at(0.8)
        self.win.apply("刪除", edit.delete_many, ["c2"])
        self.assertFalse(self.win.sync.recording)
        self.assertEqual(len(self.win.history.undo_stack), 2)


class RamPreview(Base):
    """What the window hands the RAM preview (framecache.py) after an edit, and when it holds off drawing ahead."""

    def cache_of(self, view):
        from PySide6.QtGui import QImage
        from kiasecut import framecache, render
        fc = framecache.FrameCache(1 << 40)
        fc.set_view(view)
        for f in range(render.frame_count(view)):
            fc.put(f, "g", QImage(2, 2, QImage.Format_RGBA8888))
        return fc

    def after(self, edit_it):
        """(frames kept before, after edit_it()) as ranges."""
        from kiasecut import framecache
        self.win.rebuild()
        fc = self.cache_of(self.views[-1])
        before = framecache.runs(fc.positions("g"))
        edit_it()
        self.win.rebuild()
        fc.set_view(self.views[-1])
        return before, framecache.runs(fc.positions("g"))

    def test_time_spent_a_save_and_an_undo_keep_the_other_frames(self):
        win = self.win
        win.isActiveWindow = lambda: True

        def edit_it():
            win._last_tick -= 10
            win._tick()                                  # (the time spent, written every few seconds)
            win.proj["view"] = win.view_state()          # (as every save and autosave does)
        before, after = self.after(edit_it)
        self.assertGreater(win.proj["info"]["time_spent_s"], 0)
        self.assertEqual(after, before)
        move = lambda: win.apply("x", lambda p: edit.set_param(p, "c1", "transform", "x", 0.3, 0))
        _b, moved = self.after(move)
        c = self.clip()
        end = round((c["start_us"] + c["duration_us"]) * win.fps / S)
        self.assertNotEqual(moved, before)
        self.assertIn(before[-1][1] - 1, [b - 1 for _a, b in moved])      # (the frames after the clip stay)
        self.assertTrue(all(any(a <= f < b for a, b in moved) for f in range(end + 2, before[-1][1])))
        _b, undone = self.after(win.do_undo)
        self.assertEqual(undone, moved)

    def test_a_press_or_a_key_holds_drawing_ahead_off_but_a_mouse_only_moving_does_not(self):
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QKeyEvent, QMouseEvent
        got = []
        self.win.player.worker.user_input = lambda: got.append(1)
        w = self.win.timeline
        at = QPointF(5, 5)
        send = lambda e: QApplication.sendEvent(w, e)
        send(QMouseEvent(QEvent.MouseMove, at, at, Qt.NoButton, Qt.NoButton, Qt.NoModifier))
        self.assertEqual(got, [])
        send(QMouseEvent(QEvent.MouseMove, at, at, Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
        self.assertTrue(got)
        del got[:]
        send(QKeyEvent(QEvent.KeyPress, Qt.Key_F13, Qt.NoModifier))
        self.assertTrue(got)



if __name__ == "__main__":
    unittest.main()
