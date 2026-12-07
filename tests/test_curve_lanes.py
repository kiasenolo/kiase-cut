"""The curve editor's split view (分行): one row per parameter with its own axis, a speed graph under each."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut.ui.curve_editor import CurveCanvas, CurveEditor  # noqa: E402

APP = QApplication.instance() or QApplication([])
S = 1_000_000


def spec(label, v1, factor=1.0):
    return {"label": label, "factor": factor, "static": 0.0,
            "keys": [[0, 0.0, 0, 0, 0, 0], [2 * S, v1, 0, 0, 0, 0]]}


class LaneTests(unittest.TestCase):
    def setUp(self):
        self.cv = CurveCanvas()
        self.cv.resize(800, 500)
        self.cv.set_curves([spec("a", 100.0), spec("b", 5.0)], 2 * S, 30.0, 0)

    def test_each_curve_gets_its_own_row(self):
        self.cv.set_lanes(True)
        a, b = self.cv.vrect(0), self.cv.vrect(1)
        self.assertGreaterEqual(b[0], a[0] + a[1])
        # the end keys of both curves sit at the same height in their own row (both are normalised)
        k0, k1 = self.cv.key_point(0, 1), self.cv.key_point(1, 1)
        self.assertAlmostEqual(k0.y() - a[0], k1.y() - b[0], places=3)
        self.assertEqual(self.cv.lane_at(k1.y()), 1)

    def test_drag_in_a_row_moves_only_its_key(self):
        self.cv.set_lanes(True)
        k = self.cv.key_point(1, 1)
        got = []
        self.cv.keysCommitted.connect(got.append)
        self.cv.wrapping = False
        QTest.mousePress(self.cv, Qt.LeftButton, Qt.NoModifier, QPoint(int(k.x()), int(k.y())))
        QTest.mouseMove(self.cv, QPoint(int(k.x()), int(k.y()) + 20))
        QTest.mouseRelease(self.cv, Qt.LeftButton, Qt.NoModifier, QPoint(int(k.x()), int(k.y()) + 20))
        self.assertTrue(got)
        self.assertEqual([ci for ci, _ in got[-1]], [1])
        self.assertLess(self.cv.curves[1]["keys"][1][1], 5.0)
        self.assertEqual(self.cv.curves[0]["keys"][1][1], 100.0)

    def test_speed_rows_and_back(self):
        self.cv.set_lanes(True)
        self.cv.set_speed(True)
        sp = self.cv._curve_paths()[3]
        self.assertEqual(len(sp), 2)
        self.assertIsNotNone(sp[0])
        self.assertGreater(self.cv.srect(0)[1], 0)
        self.cv.set_lanes(False)
        self.assertFalse(self.cv.speed)
        self.assertTrue(self.cv.normalize)

    def test_normalize_choice_comes_back(self):
        self.cv.set_normalize(False)
        self.cv.set_lanes(True)
        self.cv.set_lanes(False)
        self.assertFalse(self.cv.normalize)

    def test_many_rows_scroll(self):
        self.cv.set_curves([spec(str(i), 1.0) for i in range(8)], 2 * S, 30.0, 0)
        self.cv.set_lanes(True)
        self.cv.lane_scroll = 1e9
        self.cv.clamp_scroll()
        self.assertGreater(self.cv.lane_scroll, 0)
        self.cv.grab()                                     # paints


class InterpolationTests(unittest.TestCase):
    def setUp(self):
        self.cv = CurveCanvas()
        self.cv.resize(800, 500)
        keys = [[0, 0.0, 0, 0, 0, 0], [S, 10.0, 0, 0, 0, 0], [2 * S, 40.0, 0, 0, 0, 0]]
        self.cv.set_curves([{"label": "a", "factor": 1.0, "static": 0.0, "keys": keys}], 2 * S, 30.0, 0)
        self.got = []
        self.cv.keysCommitted.connect(self.got.append)

    def test_auto_bezier_follows_the_neighbours_and_ends_are_flat(self):
        self.cv.sel = {(0, 0), (0, 1), (0, 2)}
        self.cv.set_interpolation("auto")
        k = self.cv.curves[0]["keys"]
        self.assertEqual((k[0][4], k[0][5]), (S / 3, 0.0))
        self.assertAlmostEqual(k[1][5] / k[1][4], 40.0 / (2 * S))          # the slope through both neighbours
        self.assertEqual((k[1][2], k[1][4]), (-S / 3, S / 3))
        self.assertEqual((k[2][2], k[2][3]), (-S / 3, 0.0))
        self.assertEqual(len(self.got), 1)

    def test_linear_clears_and_flat_keeps_the_ends(self):
        self.cv.sel = {(0, 1)}
        self.cv.set_interpolation("flat")
        self.assertEqual(self.cv.curves[0]["keys"][1][3], 0.0)
        self.cv.set_interpolation("linear")
        self.assertEqual(self.cv.curves[0]["keys"][1][2:6], [0.0, 0.0, 0.0, 0.0])


class SpeedHandleTests(unittest.TestCase):
    def setUp(self):
        self.cv = CurveCanvas()
        self.cv.resize(800, 600)
        self.cv.wrapping = False
        keys = [[0, 0.0, 0, 0, 0, 0], [2 * S, 100.0, 0, 0, 0, 0]]
        self.cv.set_curves([{"label": "a", "factor": 1.0, "static": 0.0, "keys": keys}], 2 * S, 30.0, 0)
        self.cv.set_lanes(True)
        self.cv.set_speed(True)
        self.cv.sel = {(0, 0)}
        self.got = []
        self.cv.keysCommitted.connect(self.got.append)

    def test_handle_stands_for_the_straight_line_until_dragged(self):
        pts = self.cv._speed_points()
        self.assertEqual(len(pts), 1)
        ci, i, side, kx, hp = pts[0]
        self.assertEqual((ci, i, side), (0, 0, "r"))
        self.assertAlmostEqual(self.cv._speed_of(0, hp.y()), 50.0, places=3)      # 100 units over 2 s
        self.assertAlmostEqual(self.cv.t_of(hp.x()), 2 * S / 3, delta=2000)

    def test_dragging_up_makes_it_faster_and_across_longer(self):
        hp = self.cv._speed_points()[0][4]
        a = QPoint(int(hp.x()), int(hp.y()))
        b = QPoint(a.x() + 60, a.y() - 30)
        QTest.mousePress(self.cv, Qt.LeftButton, Qt.NoModifier, a)
        QTest.mouseMove(self.cv, b)
        QTest.mouseRelease(self.cv, Qt.LeftButton, Qt.NoModifier, b)
        k = self.cv.curves[0]["keys"][0]
        self.assertGreater(k[4], 2 * S / 3)
        self.assertGreater(k[5] / (k[4] / S), 50.0)
        self.assertEqual(len(self.got), 1)
        self.assertEqual(self.cv._sfix, {})


class CopyPasteTests(unittest.TestCase):
    def setUp(self):
        from kiasecut.ui import curve_editor
        curve_editor.CLIPBOARD[:] = []
        self.cv = CurveCanvas()
        self.cv.resize(800, 500)
        k = [[0, 1.0, 0, 0, 0, 0], [S // 2, 3.0, 0, 0, 0, 0], [2 * S, 9.0, 0, 0, 0, 0]]
        self.cv.set_curves([{"label": "a", "factor": 1.0, "static": 0.0, "keys": k},
                            {"label": "b", "factor": 1.0, "static": 0.0, "keys": [[0, 5.0, 0, 0, 0, 0]]}],
                           3 * S, 30.0, S)
        self.got = []
        self.cv.keysCommitted.connect(self.got.append)

    def press(self, key):
        QTest.keyClick(self.cv, key, Qt.ControlModifier)

    def test_paste_at_the_playhead_onto_the_same_name(self):
        self.cv.sel = {(0, 0), (0, 1)}
        self.press(Qt.Key_C)
        self.cv.t = int(2.5 * S)
        self.cv.sel = set()
        self.press(Qt.Key_V)
        keys = self.cv.curves[0]["keys"]
        self.assertEqual([(k[0], k[1]) for k in keys], [(0, 1.0), (S // 2, 3.0), (2 * S, 9.0), (int(2.5 * S), 1.0), (3 * S, 3.0)])
        self.assertEqual(self.cv.sel, {(0, 3), (0, 4)})
        self.assertEqual(len(self.got), 1)

    def test_a_single_curve_goes_to_the_selected_one_and_replaces_equal_times(self):
        self.cv.sel = {(0, 1)}
        self.press(Qt.Key_C)
        self.cv.sel = {(1, 0)}
        self.cv.curves[0]["label"] = "z"                    # (no curve of that name now)
        self.cv.t = 0
        self.press(Qt.Key_V)
        self.assertEqual([(k[0], k[1]) for k in self.cv.curves[1]["keys"]], [(0, 3.0)])

    def test_nothing_past_the_clip_and_no_clipboard_no_change(self):
        self.press(Qt.Key_V)
        self.assertFalse(self.got)
        self.cv.sel = {(0, 2)}
        self.press(Qt.Key_C)
        self.cv.t = 2 * S
        self.press(Qt.Key_V)                                 # (same time: replaced by itself - still a change of nothing)
        self.assertEqual(len(self.cv.curves[0]["keys"]), 3)


class NudgeTests(unittest.TestCase):
    def setUp(self):
        self.cv = CurveCanvas()
        self.cv.resize(800, 500)
        k = [[0, 1.0, 0, 0, 0, 0], [S, 3.0, 0, 0, 0, 0], [2 * S, 9.0, 0, 0, 0, 0]]
        self.cv.set_curves([{"label": "a", "factor": 1.0, "static": 0.0, "keys": k}], 2 * S, 30.0, 0)
        self.got = []
        self.cv.keysCommitted.connect(self.got.append)

    def test_arrows_move_whole_frames_and_value_steps(self):
        self.cv.sel = {(0, 1)}
        QTest.keyClick(self.cv, Qt.Key_Right)
        self.assertEqual(self.cv.curves[0]["keys"][1][0], S + round(S / 30))
        QTest.keyClick(self.cv, Qt.Key_Left, Qt.ShiftModifier)
        self.assertEqual(self.cv.curves[0]["keys"][1][0], S + round(S / 30) - round(10 * S / 30))
        v = self.cv.curves[0]["keys"][1][1]
        lo, hi = self.cv.vrange
        QTest.keyClick(self.cv, Qt.Key_Up)
        self.assertAlmostEqual(self.cv.curves[0]["keys"][1][1] - v, self.cv.vv(0, self.cv.pv(0, v) + (hi - lo) / 100) - v)
        self.assertEqual(len(self.got), 3)

    def test_keys_stop_at_the_clip_and_the_neighbours(self):
        self.cv.sel = {(0, 0)}
        QTest.keyClick(self.cv, Qt.Key_Left)
        self.assertEqual(self.cv.curves[0]["keys"][0][0], 0)

    def test_no_selection_no_change(self):
        QTest.keyClick(self.cv, Qt.Key_Right)
        self.assertFalse(self.got)

    def test_paints_the_playhead_dot(self):
        self.cv.t = S // 2
        self.cv.grab()


class EaseTests(unittest.TestCase):
    def test_menu_applies_the_easing_to_the_selected_segment(self):
        from kiasecut.ui.curve_editor import EASES
        ed = CurveEditor()
        keys = [[0, 0.0, 0, 0, 0, 0], [S, 10.0, 0, 0, 0, 0]]
        ed.canvas.set_curves([{"label": "a", "factor": 1.0, "static": 0.0, "keys": keys}], S, 30.0, 0)
        ed.clip, ed.shown = {"id": "x"}, [("transform", "x")]
        ed.canvas.sel = {(0, 0)}
        got = []
        ed.keysChanged.connect(lambda *a: got.append(a))
        ed._set_bezier(EASES[1][1][2])                       # Quad in-out
        self.assertTrue(got)
        k = got[-1][1][0][2]
        self.assertAlmostEqual(k[0][4], 0.45 * S)
        self.assertAlmostEqual(k[1][2], -0.45 * S)

    def test_the_easing_pictures_take_the_accent_colour(self):
        from kiasecut import theme
        from kiasecut.ui.curve_editor import EASES
        theme.use({"accent": "#ff00ff"})
        try:
            img = CurveEditor.ease_icon(EASES[0][1][0], 36).pixmap(36, 36).toImage()
            seen = {img.pixelColor(x, y).name() for x in range(36) for y in range(36) if img.pixelColor(x, y).alpha() == 255}
            self.assertIn("#ff00ff", seen)
        finally:
            theme.use({})

    def test_every_easing_has_three_sides_and_an_icon(self):
        from kiasecut.ui.curve_editor import EASES
        ed = CurveEditor()
        for _name, trio in EASES:
            self.assertEqual(len(trio), 3)
            self.assertFalse(ed.ease_icon(trio[0]).isNull())


class EditorTests(unittest.TestCase):
    def test_buttons(self):
        ed = CurveEditor()
        self.assertFalse(ed.speed_btn.isEnabledTo(ed))
        ed.rows_btn.setChecked(True)
        self.assertTrue(ed.canvas.lanes)
        self.assertFalse(ed.norm.isEnabledTo(ed))
        self.assertTrue(ed.speed_btn.isEnabledTo(ed))
        ed.speed_btn.setChecked(True)
        ed.rows_btn.setChecked(False)
        self.assertFalse(ed.speed_btn.isChecked())
        self.assertTrue(ed.norm.isEnabledTo(ed))


if __name__ == "__main__":
    unittest.main()
