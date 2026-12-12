"""Wheel events from a touchpad as well as a mouse: zooms and scrolls go as far as the event
moved (a touchpad's many small events, and the empty ones that start and end its gesture, do
not each zoom a whole step), a two-finger scroll moves both ways at once, a pinch zooms, and
lists scroll by pixels."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QNativeGestureEvent, QPointingDevice, QWheelEvent  # noqa: E402
from PySide6.QtWidgets import QAbstractItemView, QApplication, QListWidget  # noqa: E402

from kiasecut.ui import wheel  # noqa: E402
from kiasecut.ui.curve_editor import CurveCanvas  # noqa: E402
from kiasecut.ui.timeline import Timeline  # noqa: E402
from test_edit import S, proj  # noqa: E402

APP = QApplication.instance() or QApplication([])
NONE = Qt.KeyboardModifier.NoModifier
AT = QPointF(500, 200)


def send(w, angle=(0, 0), pixel=(0, 0), phase=Qt.NoScrollPhase, mods=NONE):
    e = QWheelEvent(AT, w.mapToGlobal(AT), QPoint(*pixel), QPoint(*angle), Qt.NoButton, mods, phase, False)
    w.wheelEvent(e)


def pad(w, dx, dy, mods=NONE):
    """A touchpad gesture: begin, the moves (as many small events), end."""
    send(w, phase=Qt.ScrollBegin, mods=mods)
    for _ in range(10):
        send(w, (dx * 8 // 10, dy * 8 // 10), (dx // 10, dy // 10), Qt.ScrollUpdate, mods)
    send(w, phase=Qt.ScrollEnd, mods=mods)


def pinch(w, value):
    e = QNativeGestureEvent(Qt.ZoomNativeGesture, QPointingDevice.primaryPointingDevice(), 2, AT, AT,
                            w.mapToGlobal(AT), value, QPointF(), 0)
    return w.event(e)


class HelperTests(unittest.TestCase):
    def test_notches(self):
        e = QWheelEvent(AT, AT, QPoint(), QPoint(0, 120), Qt.NoButton, NONE, Qt.NoScrollPhase, False)
        self.assertEqual(wheel.notches(e), (0, 1))
        self.assertFalse(wheel.touchpad(e))
        e = QWheelEvent(AT, AT, QPoint(30, -50), QPoint(240, -400), Qt.NoButton, NONE, Qt.ScrollUpdate, False)
        self.assertTrue(wheel.touchpad(e))
        self.assertEqual(wheel.notches(e), (0.3, -0.5))
        self.assertEqual(wheel.notch(e), -0.5)
        self.assertEqual(wheel.pixels(e, 80, 40), (30, -50))

    def test_lists_scroll_by_pixels(self):
        style = wheel.Style("fusion")
        lst = QListWidget()
        lst.setStyle(style)
        self.assertEqual(lst.verticalScrollMode(), QAbstractItemView.ScrollPerPixel)


def glided(tl):
    """Let a mouse wheel's glide run to its end."""
    while tl.__dict__.get("_wheel_queue"):
        tl._wheel_last -= 1.0
        tl._wheel_step()


class TimelineTests(unittest.TestCase):
    def setUp(self):
        self.tl = Timeline()
        self.tl.resize(1000, 400)
        self.tl.set_project(proj())
        self.tl.px_per_s, self.tl.scroll_s = 100.0, 5.0
        self.tl.set_vzoom(3.0)

    def test_empty_events_change_nothing(self):
        z, v = self.tl.px_per_s, self.tl.vzoom
        for mods in (Qt.ControlModifier, Qt.AltModifier):
            send(self.tl, phase=Qt.ScrollBegin, mods=mods)
            send(self.tl, phase=Qt.ScrollEnd, mods=mods)
        self.assertEqual((self.tl.px_per_s, self.tl.vzoom), (z, v))

    def test_ctrl_touchpad_zooms_by_how_far_it_moved(self):
        pad(self.tl, 0, 100, Qt.ControlModifier)                 # a notch's worth, in ten events
        self.assertAlmostEqual(self.tl.px_per_s, 125.0, places=6)
        send(self.tl, (0, 120), mods=Qt.ControlModifier)          # a wheel notch: the same
        glided(self.tl)
        self.assertAlmostEqual(self.tl.px_per_s, 125.0 * 1.25, places=6)

    def test_two_finger_scroll_moves_both_ways(self):
        self.tl.set_vzoom(4.0)
        y = self.tl.scroll_y = 0
        pad(self.tl, 50, -30)
        self.assertAlmostEqual(self.tl.scroll_s, 4.5, places=6)    # 50 px at 100 px/s: earlier
        self.assertEqual(self.tl.scroll_y, y + 30)

    def test_mouse_wheel_steps_as_before(self):
        self.tl.set_vzoom(4.0)
        self.tl.scroll_y = 0
        send(self.tl, (0, -120))
        self.assertEqual(self.tl.scroll_y, 0)                     # (it glides: not there at once)
        glided(self.tl)
        self.assertEqual(self.tl.scroll_y, 40)
        send(self.tl, (0, 120), mods=Qt.ShiftModifier)
        glided(self.tl)
        self.assertAlmostEqual(self.tl.scroll_s, 5.0 - 0.8, places=6)

    def test_pinch_zooms_time_around_the_mouse(self):
        at = self.tl._sec(AT.x())
        self.assertTrue(pinch(self.tl, 0.2))
        self.assertGreater(self.tl.px_per_s, 120)
        self.assertAlmostEqual(self.tl._sec(AT.x()), at, places=6)


class ZoomCentreTests(unittest.TestCase):
    """使用習慣 ▸ 時間線縮放的中心: the pointer (預設), or a fixed place of the track area."""
    def setUp(self):
        from kiasecut.ui import habits
        self.habits = habits
        self.was = dict(habits.state)
        self.addCleanup(habits.state.update, self.was)
        self.tl = Timeline()
        self.tl.resize(1000, 400)
        self.tl.set_project(proj())
        self.tl.px_per_s, self.tl.scroll_s = 100.0, 0.0

    def test_fixed_at_0_keeps_the_start_in_place(self):
        self.habits.state.update(zoom_anchor=self.habits.FIXED, zoom_at=0)
        send(self.tl, (0, 120), mods=Qt.ControlModifier)
        glided(self.tl)
        self.assertAlmostEqual(self.tl.px_per_s, 125.0, places=6)
        self.assertEqual(self.tl.scroll_s, 0.0)                          # (the pointer at 500 px would have moved it)
        self.assertTrue(pinch(self.tl, 0.2))
        self.assertEqual(self.tl.scroll_s, 0.0)

    def test_fixed_place_is_a_percent_of_the_track_area(self):
        self.habits.state.update(zoom_anchor=self.habits.FIXED, zoom_at=50)
        x = self.tl.header_w + (self.tl.width() - self.tl.header_w) / 2
        at = self.tl._sec(x)
        send(self.tl, (0, 120), mods=Qt.ControlModifier)
        glided(self.tl)
        self.assertAlmostEqual(self.tl._sec(x), at, places=6)

    def test_playhead_keeps_the_playhead_in_place(self):
        """播放頭: the playhead's line stays where it is; with it out of view, the pointer is used."""
        self.habits.state.update(zoom_anchor=self.habits.PLAYHEAD)
        self.tl.pos = round(3 * self.tl.fps)
        x = self.tl._x(3.0)
        send(self.tl, (0, 120), mods=Qt.ControlModifier)
        glided(self.tl)
        self.assertAlmostEqual(self.tl._x(3.0), x, places=6)
        self.assertGreater(self.tl.px_per_s, 100.0)
        self.tl.pos = round(500 * self.tl.fps)                           # (far out of view)
        at = self.tl._sec(AT.x())
        send(self.tl, (0, 120), mods=Qt.ControlModifier)
        glided(self.tl)
        self.assertAlmostEqual(self.tl._sec(AT.x()), at, places=6)

    def test_pointer_is_the_default(self):
        self.habits.load(_Empty())
        self.assertEqual(self.habits.state["zoom_anchor"], self.habits.POINTER)
        at = self.tl._sec(AT.x())
        send(self.tl, (0, 120), mods=Qt.ControlModifier)
        glided(self.tl)
        self.assertAlmostEqual(self.tl._sec(AT.x()), at, places=6)

    def test_the_preview_on_the_settings_page(self):
        """A real timeline of clips without names: it zooms around the page's choice (before OK), only the dashed line moves the
        fixed place, the middle button pans as on the timeline, and nothing in it is edited."""
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QMouseEvent
        from kiasecut.ui.zoom_preview import ZoomPreview

        def mouse(kind, x, button=Qt.LeftButton, buttons=None):
            pos = QPointF(x, 60)
            e = QMouseEvent(kind, pos, pv.mapToGlobal(pos), button, button if buttons is None else buttons, NONE)
            {QEvent.MouseButtonPress: pv.mousePressEvent, QEvent.MouseMove: pv.mouseMoveEvent,
             QEvent.MouseButtonRelease: pv.mouseReleaseEvent}[kind](e)

        pv = ZoomPreview()
        pv.resize(1000, pv.height())
        pv.px_per_s, pv.scroll_s = 100.0, 0.0
        self.assertEqual(self.habits.state["zoom_anchor"], self.was["zoom_anchor"])
        pv.set_mode(self.habits.FIXED, 0)                                  # (the page's choice, not the program's)
        send(pv, (0, 120), mods=Qt.ControlModifier)
        glided(pv)
        self.assertAlmostEqual(pv.px_per_s, 125.0, places=6)
        self.assertEqual(pv.scroll_s, 0.0)
        self.assertEqual(pv.clip_label(pv.rows[0]["clips"][0]), "")
        got = []
        pv.atChanged.connect(got.append)
        middle = pv.header_w + (pv.width() - pv.header_w) / 2
        mouse(QEvent.MouseButtonPress, middle)                             # away from the line: nothing
        mouse(QEvent.MouseMove, middle + 50, Qt.NoButton, Qt.LeftButton)
        mouse(QEvent.MouseButtonRelease, middle + 50)
        self.assertEqual(got, [])
        self.assertEqual(pv.selected_ids, set())
        mouse(QEvent.MouseButtonPress, pv.header_w + 3)                    # on the line: it follows
        mouse(QEvent.MouseMove, middle, Qt.NoButton, Qt.LeftButton)
        mouse(QEvent.MouseButtonRelease, middle)
        self.assertEqual(got, [50])
        pv.px_per_s, pv.scroll_s = 100.0, 5.0
        mouse(QEvent.MouseButtonPress, 600, Qt.MiddleButton)               # the middle button pans
        mouse(QEvent.MouseMove, 500, Qt.NoButton, Qt.MiddleButton)
        mouse(QEvent.MouseButtonRelease, 500, Qt.MiddleButton, Qt.NoButton)
        self.assertGreater(pv.scroll_s, 5.0)


class _Empty:
    def value(self, key, default=None):
        return default


class CurveTests(unittest.TestCase):
    def setUp(self):
        self.cv = CurveCanvas()
        self.cv.resize(800, 400)
        keys = [[0, 0.0, 0, 0, 0, 0], [2 * S, 100.0, 0, 0, 0, 0]]
        self.cv.set_curves([{"label": "x", "factor": 1.0, "keys": keys, "static": 0.0}], 2 * S, 30.0, 0)

    def test_empty_events_change_nothing(self):
        before = (self.cv.t0, self.cv.t1, self.cv.vrange)
        for mods in (NONE, Qt.ControlModifier, Qt.AltModifier):
            send(self.cv, phase=Qt.ScrollBegin, mods=mods)
        self.assertEqual((self.cv.t0, self.cv.t1, self.cv.vrange), before)

    def test_two_finger_scroll_follows_the_fingers(self):
        t = self.cv.t_of(300)
        p = self.cv.p_of(200)
        pad(self.cv, 50, -30)
        self.assertAlmostEqual(self.cv.t_of(350), t, delta=1)       # what was under x 300 is at 350
        self.assertAlmostEqual(self.cv.p_of(170), p, places=6)

    def test_mouse_wheel_moves_a_tenth(self):
        span = self.cv.t1 - self.cv.t0
        t0 = self.cv.t0
        send(self.cv, (0, 120), mods=Qt.ShiftModifier)
        self.assertAlmostEqual(self.cv.t0, t0 - span / 10, delta=1)

    def test_pinch_zooms_time(self):
        span = self.cv.t1 - self.cv.t0
        self.assertTrue(pinch(self.cv, 0.2))
        self.assertLess(self.cv.t1 - self.cv.t0, span)


if __name__ == "__main__":
    unittest.main()
