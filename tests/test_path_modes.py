"""文字沿路徑 / 路徑跟隨's modes (textlayout.PATH, pathfollow's loop, reverse and distance)."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402

from kiasecut import edit, pathfollow, textlayout  # noqa: E402
from test_path_follow import APP, scene  # noqa: E402,F401
from test_edit import clip  # noqa: E402

LINE = [[-500.0 + 1000.0 * i / 100, 0.0] for i in range(101)]
RING = [[200 * math.sin(i / 200 * 2 * math.pi), -200 * math.cos(i / 200 * 2 * math.pi)] for i in range(201)]


def spec(pts=LINE, **kw):
    return dict({"content": "ABCDE", "size": 5.0, "path_pts": pts}, **kw)


def runs(s):
    lay = textlayout._layout(s, 1.0, 1080)
    m = textlayout._margins(s, 1.0, 1080, lay)
    return lay, m["geo"], textlayout._path_run(s, lay, m["geo"], 0)


def ink(s):
    """(x0, y0, x1, y1) of what is drawn, from the picture's centre."""
    im = textlayout.render(s, 1.0)
    box = im.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
    return box and (box[0] - im.width / 2, box[1] - im.height / 2, box[2] - im.width / 2, box[3] - im.height / 2)


class Spacing(unittest.TestCase):
    def test_fit_fills_the_line_between_its_margins(self):
        x0, _y, x1, _b = ink(spec(path_fit="fit"))
        self.assertAlmostEqual(x0, -500, delta=8)
        self.assertAlmostEqual(x1, 500, delta=8)
        x0, _y, x1, _b = ink(spec(path_fit="fit", path_margin_a=0.2, path_margin_b=0.1))
        self.assertAlmostEqual(x0, -300, delta=8)
        self.assertAlmostEqual(x1, 400, delta=8)

    def test_repeat_covers_the_line_and_stays_on_it(self):
        x0, _y, x1, _b = ink(spec(path_fit="repeat"))
        self.assertLess(x0, -450)
        self.assertGreater(x1, 450)
        self.assertGreater(x0, -540)
        self.assertLess(x1, 540)

    def test_repeat_round_a_ring_has_no_seam(self):
        _lay, geo, run = runs(spec(RING, path_fit="repeat", content="AB "))
        starts = sorted(s % geo.length for i, s in run["spots"] if i == 0)
        steps = np.diff(starts + [starts[0] + geo.length])
        self.assertGreater(len(starts), 3)
        self.assertLess(steps.max() - steps.min(), 0.01)


class PastTheEnds(unittest.TestCase):
    def test_extend_wrap_and_hide(self):
        s = spec(path_offset=1.0)                          # (centred on the end: half past it)
        self.assertGreater(ink(s)[2], 520)                  # (not cut off at the picture's edge)
        self.assertLess(ink(dict(s, path_overflow="hide"))[2], 540)
        wrapped = ink(dict(s, path_overflow="wrap"))
        self.assertLess(wrapped[0], -450)
        self.assertGreater(wrapped[2], 450)

    def test_hidden_altogether_draws_nothing(self):
        for style in ("rotate", "bend"):
            self.assertIsNone(ink(spec(path_offset=3.0, path_overflow="hide", path_style=style)))


class Shapes(unittest.TestCase):
    def test_every_style_draws_with_an_outline(self):
        for style in textlayout.PATH_CHOICES["path_style"]:
            self.assertIsNotNone(ink(spec(RING, path_style=style, stroke_on=True, stroke_align="outside")), style)

    def test_bent_on_a_straight_line_is_the_same_as_turned(self):
        a = np.asarray(textlayout.render(spec(), 1.0), np.float32)
        b = np.asarray(textlayout.render(spec(path_style="bend"), 1.0), np.float32)
        self.assertEqual(a.shape, b.shape)
        self.assertLess(np.abs(a[..., 3] - b[..., 3]).mean(), 1.0)

    def test_skew_keeps_upright_strokes_upright(self):
        slope = [[-300.0 + 6 * i, -150.0 + 3 * i] for i in range(101)]
        _lay, geo, _run = runs(spec(slope, path_style="skew"))
        _at, (a, b, c, d) = textlayout._path_frame(spec(slope, path_style="skew"), geo, 100.0, 0.0)
        self.assertEqual((b, d), (0.0, 1.0))
        self.assertAlmostEqual(c / a, 0.5, delta=0.01)

    def test_side_distance_and_reverse(self):
        base = ink(spec())
        self.assertLess(base[3], 15)                        # (on the line: above it)
        self.assertGreater(ink(spec(path_side="below"))[1], -5)
        self.assertAlmostEqual(ink(spec(path_shift=100.0))[3], base[3] - 100, delta=2)
        self.assertGreater(ink(spec(path_reverse=True))[1], -15)    # (run backwards: the other side)

    def test_the_caret_follows_the_mode(self):
        plain = textlayout.carets(spec())[0]
        spread = textlayout.carets(spec(path_fit="fit"))[0]
        self.assertAlmostEqual(spread[0][1][0], -500, delta=1)
        self.assertGreater(spread[-1][1][0] - spread[0][1][0], plain[-1][1][0] - plain[0][1][0])


class Settings(unittest.TestCase):
    def test_set_and_cleared_with_the_path(self):
        p, _f, _path = scene()
        t = clip("txt", 0, 5_000_000)
        t["type"], t["text"] = "text", {"content": "Hi", "size": 5.0}
        p["tracks"][0]["clips"].append(t)
        edit.set_text_path(p, "txt", "path")
        edit.set_param(p, "txt", "text", "path_style", "bend", 0)
        edit.set_param(p, "txt", "text", "path_reverse", True, 0)
        edit.set_param(p, "txt", "text", "path_shift", 20, 0)
        with self.assertRaises(edit.EditError):
            edit.set_param(p, "txt", "text", "path_fit", "nonsense", 0)
        edit.set_text_path(p, "txt", None)
        self.assertFalse([k for k in t["text"] if k.startswith("path_") or k == "on_path"])


class Follow(unittest.TestCase):
    def place(self, **tf):
        p, f, _path = scene()
        edit.set_path_follow(p, "fol", "path")
        f["transform"].update(tf)
        got = pathfollow.resolved(p)["tracks"][0]["clips"][0]["transform"]
        self.assertFalse([k for k in got if k.startswith("path_")])
        return 960 + got["x"] * 960, 540 - got["y"] * 540, got["rotation"]

    def test_loop_reverse_and_distance(self):
        self.assertAlmostEqual(self.place(path_progress=1.25)[0], 1460, delta=1)
        self.assertAlmostEqual(self.place(path_progress=1.25, path_loop=True)[0], 710, delta=1)
        self.assertAlmostEqual(self.place(path_progress=-0.25, path_loop=True)[0], 1210, delta=1)
        self.assertAlmostEqual(self.place(path_progress=0.25, path_reverse=True)[0], 1210, delta=1)
        self.assertAlmostEqual(self.place(path_progress=0.5, path_shift=100)[1], 440, delta=1)
        x, y, turn = self.place(path_progress=0.5, path_shift=100, path_reverse=True, path_rotate=True)
        self.assertAlmostEqual(y, 640, delta=1)             # (going the other way, its left is below)
        self.assertAlmostEqual(abs(turn), 180, delta=0.1)


if __name__ == "__main__":
    unittest.main()
