"""使用習慣's choices besides the zoom centre (habits.CHOICES): they load and save (a bad value is the default), the timeline's
scroll bar, a click on empty track space, and - in the window - what Delete does and where a clip added from a list goes.
The two that were here and are 按鍵行為's now (mousemap.py): the wheel on a value (ctrlwheel.py) and the node editor's wheel."""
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

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QMouseEvent, QWheelEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QDoubleSpinBox, QScrollArea, QVBoxLayout, QWidget  # noqa: E402

from kiasecut import assets, library, mousemap, project, workspace  # noqa: E402
from kiasecut.ui import ctrlwheel, habits, mousebind  # noqa: E402
from kiasecut.ui.timeline import Timeline  # noqa: E402
from test_edit import S, proj  # noqa: E402

APP = QApplication.instance() or QApplication([])
NONE, CTRL = Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ControlModifier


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


class HabitState(unittest.TestCase):
    def setUp(self):
        self.addCleanup(habits.state.update, dict(habits.state))

    def test_defaults_are_the_old_behaviour(self):
        habits.load(Settings())
        self.assertEqual({k: habits.state[k] for k in habits.CHOICES if k in ("hscroll", "delete", "add_at", "empty_click")},
                         {"hscroll": False, "delete": "gap", "add_at": "playhead", "empty_click": "seek"})

    def test_save_and_load_again(self):
        s = Settings()
        habits.state.update(hscroll=True, delete="close", add_at="end", empty_click="deselect")
        habits.save(s)
        habits.load(Settings())
        habits.load(Settings(**{k: ("true" if v is True else v) for k, v in s.values.items()}))   # (QSettings' ini: text)
        self.assertEqual((habits.state["hscroll"], habits.state["delete"], habits.state["empty_click"]), (True, "close", "deselect"))

    def test_a_bad_value_is_the_default(self):
        habits.load(Settings(habit_delete="sideways", habit_add_at=3))
        self.assertEqual((habits.state["delete"], habits.state["add_at"]), ("gap", "playhead"))

    def test_value_wheel_keys(self):
        self.addCleanup(mousemap.state.set, mousemap.BUILTIN, mousemap.default())
        mousemap.state.set(mousemap.BUILTIN, mousemap.default())
        self.assertEqual((mousebind.value_wheel(CTRL), mousebind.value_wheel(NONE)), (True, False))
        self.assertFalse(mousebind.value_wheel(CTRL | Qt.KeyboardModifier.ShiftModifier))
        self.assertTrue(mousebind.value_wheel(CTRL | Qt.KeyboardModifier.KeypadModifier))
        mousemap.state.set("user:x", mousemap.default() + [mousemap.VALUE_DIRECT])       # (使用習慣's old 直接改)
        self.assertEqual((mousebind.value_wheel(CTRL), mousebind.value_wheel(NONE)), (True, True))
        self.assertFalse(mousebind.value_wheel(Qt.KeyboardModifier.ShiftModifier))


class TimelineHabits(unittest.TestCase):
    def setUp(self):
        self.addCleanup(habits.state.update, dict(habits.state))
        self.tl = Timeline()
        self.tl.resize(1000, 400)
        self.tl.set_project(proj())
        self.tl.px_per_s, self.tl.scroll_s = 100.0, 0.0

    def test_scroll_bar_follows_the_view_and_moves_it(self):
        tl = self.tl
        tl.grab()
        self.assertFalse(tl.hbar.isVisibleTo(tl))
        habits.state["hscroll"] = True
        tl.scroll_s = 3.0
        tl.grab()
        self.assertTrue(tl.hbar.isVisibleTo(tl))
        self.assertEqual(tl.hbar.value(), 3000)
        self.assertEqual(tl.hbar.geometry().bottom(), tl.height() - 1)
        moved = []
        tl.viewMovedByHand.connect(lambda: moved.append(1))
        tl.hbar.setValue(1500)
        self.assertAlmostEqual(tl.scroll_s, 1.5)
        self.assertTrue(moved)
        habits.state["hscroll"] = False
        tl.grab()
        self.assertFalse(tl.hbar.isVisibleTo(tl))

    def click(self, x, y):
        for kind, buttons in ((QEvent.MouseButtonPress, Qt.LeftButton), (QEvent.MouseButtonRelease, Qt.NoButton)):
            e = QMouseEvent(kind, QPointF(x, y), self.tl.mapToGlobal(QPointF(x, y)), Qt.LeftButton, buttons, NONE)
            (self.tl.mousePressEvent if kind == QEvent.MouseButtonPress else self.tl.mouseReleaseEvent)(e)

    def test_empty_click_seeks_or_only_deselects(self):
        tl = self.tl
        tl.grab()
        i = next(i for i, r in enumerate(tl.rows) if r["id"] == "t1")       # (an empty track)
        y = tl.tops[i] + tl.row_h(i) / 2
        seeks = []
        tl.seekRequested.connect(seeks.append)
        tl.set_selection({"c1"}, "c1")
        self.click(tl.header_w + 300, y)
        self.assertEqual(len(seeks), 1)
        self.assertFalse(tl.selected_ids)
        habits.state["empty_click"] = "deselect"
        tl.set_selection({"c1"}, "c1")
        self.click(tl.header_w + 300, y)
        self.assertEqual(len(seeks), 1)
        self.assertFalse(tl.selected_ids)


class PreviewScrollBar(unittest.TestCase):
    """The settings page's small timeline shows the 橫向捲軸 as ticked there (before OK), not as the program has it."""
    def setUp(self):
        self.addCleanup(habits.state.update, dict(habits.state))

    def test_ticked_on_the_page(self):
        from kiasecut.ui.zoom_preview import ZoomPreview
        habits.state["hscroll"] = True
        pv = ZoomPreview()
        pv.resize(800, pv.height())
        pv.grab()
        self.assertFalse(pv.hbar.isVisibleTo(pv))
        h = pv.height()
        pv.set_hscroll(True)
        pv.grab()
        self.assertTrue(pv.hbar.isVisibleTo(pv))
        self.assertEqual(pv.height(), h + pv.HBAR_H)
        pv.hbar.setValue(2000)
        self.assertAlmostEqual(pv.scroll_s, 2.0)
        pv.set_hscroll(False)
        pv.grab()
        self.assertFalse(pv.hbar.isVisibleTo(pv))
        self.assertEqual(pv.height(), h)


class ValueWheel(unittest.TestCase):
    def setUp(self):
        self.addCleanup(habits.state.update, dict(habits.state))
        ctrlwheel.install()
        self.area = QScrollArea()
        body = QWidget()
        lay = QVBoxLayout(body)
        self.spin = QDoubleSpinBox()
        self.spin.setRange(0, 10)
        lay.addWidget(self.spin)
        self.area.setWidget(body)
        self.area.resize(200, 200)
        self.area.show()
        wait(0.1)

    def tearDown(self):
        self.area.close()

    def wheel(self, mods):
        at = QPointF(5, 5)
        e = QWheelEvent(at, self.spin.mapToGlobal(at), QPoint(), QPoint(0, 120), Qt.NoButton, mods, Qt.NoScrollPhase, False)
        QApplication.sendEvent(self.spin, e)

    def test_the_wheel_alone_changes_it_only_when_chosen(self):
        self.spin.clearFocus()
        self.wheel(NONE)
        self.assertEqual(self.spin.value(), 0)
        self.wheel(CTRL)
        self.assertGreater(self.spin.value(), 0)
        self.addCleanup(mousemap.state.set, mousemap.BUILTIN, mousemap.default())
        mousemap.state.set("user:x", mousemap.default() + [mousemap.VALUE_DIRECT])
        was = self.spin.value()
        self.wheel(NONE)
        self.assertGreater(self.spin.value(), was)

    def test_the_wheel_makes_the_number_hop(self):
        from kiasecut.ui import motion
        self.wheel(CTRL)
        self.assertEqual(motion.hop_of(self.spin).off, motion.HOP_PX)
        self.spin.setValue(5)
        self.wheel(CTRL)
        self.assertEqual(motion.hop_of(self.spin).off, motion.HOP_PX)       # (again from the offset)


class NodeWheel(unittest.TestCase):
    """The sound node editor's view (the VFX one does the same, with the fields' Ctrl+wheel first)."""
    def setUp(self):
        self.addCleanup(habits.state.update, dict(habits.state))
        from kiasecut.ui.sound_node_editor import GraphView
        self.view = GraphView(None)
        self.view.resize(600, 400)
        self.zooms = []
        self.view.zoom_glide = type("G", (), {"add": lambda _s, k, at: self.zooms.append(k)})()

    def wheel(self, mods):
        at = QPointF(300, 200)
        self.view.wheelEvent(QWheelEvent(at, self.view.mapToGlobal(at), QPoint(), QPoint(0, -120), Qt.NoButton, mods,
                                         Qt.NoScrollPhase, False))

    def test_zoom_is_the_default(self):
        self.wheel(NONE)
        self.assertEqual(len(self.zooms), 1)

    def test_scroll_choice_scrolls_and_ctrl_zooms(self):
        self.addCleanup(mousemap.state.set, mousemap.BUILTIN, mousemap.default())
        mousemap.state.set("user:x", [b for b in mousemap.default() if b.area != "sound_node"] + list(mousemap.NODE_SCROLL["sound_node"]))
        t = self.view.transform()
        self.wheel(NONE)
        self.assertEqual(self.zooms, [])
        self.assertNotEqual(self.view.transform(), t)
        self.wheel(CTRL)
        self.assertEqual(len(self.zooms), 1)


class WindowHabits(unittest.TestCase):
    def setUp(self):
        from kiasecut.ui.main_window import MainWindow
        self.addCleanup(habits.state.update, dict(habits.state))
        self.tmp = library.norm(tempfile.mkdtemp(prefix="habits-"))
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
        w.show()
        self.assertTrue(w.open_path(self.file))
        wait()
        self.track = w.proj["tracks"][0]
        self.ids = [c["id"] for c in sorted(self.track["clips"], key=lambda c: c["start_us"])]

    def close_window(self):
        self.win.dirty = False
        if self.win.proj is not None:
            self.win.close_project()
        self.win.close()

    def starts(self):
        return sorted(c["start_us"] for c in self.win.proj["tracks"][0]["clips"])

    def delete_middle(self, fn):
        self.win.timeline.set_selection({self.ids[1]}, self.ids[1])
        fn()
        wait(0.1)
        starts = self.starts()
        self.win.do_undo()
        wait(0.1)
        return starts

    def test_delete_leaves_a_gap_or_closes_it(self):
        w = self.win
        self.assertEqual(self.delete_middle(w.do_delete), [0, 2 * S])
        self.assertEqual(self.delete_middle(w.do_ripple_delete), [0, S])
        self.assertEqual([a.text() for a in w._delete_actions], ["刪除", "波紋刪除（後面的片段補上空隙）"])
        habits.state["delete"] = "close"
        w.label_delete_actions()
        self.assertEqual(self.delete_middle(w.do_delete), [0, S])
        self.assertEqual(self.delete_middle(w.do_ripple_delete), [0, 2 * S])
        self.assertEqual([a.text() for a in w._delete_actions], ["刪除（後面的片段補上空隙）", "刪除（留下空隙）"])

    def test_where_a_clip_from_a_list_goes(self):
        w = self.win
        self.assertEqual(w.add_spot(), ("", w.edge_us()))
        habits.state["add_at"] = "end"
        w.timeline.set_selection(set(), None)
        self.assertEqual(w.add_spot(), (self.track["id"], 3 * S))
        w.timeline.set_selection({self.ids[0]}, self.ids[0])
        self.assertEqual(w.add_spot(), (self.track["id"], 3 * S))


if __name__ == "__main__":
    unittest.main()
