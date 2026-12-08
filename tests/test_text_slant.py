"""斜體角度 leans every line about its own middle (逐行斜, on unless turned off), or the whole text as one."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402

from kiasecut import edit, project, textlayout  # noqa: E402

WORDS = "\n".join(["IIIIII"] * 5)


def spec(**more):
    return dict({"content": WORDS, "size": 10.0, "color": [1, 1, 1]}, **more)


def line_middles(s):
    """x of the middle of what each of the five lines draws, px from the picture's middle."""
    im = textlayout.render(s, 1.0)
    a = np.asarray(im)[..., 3] > 127
    rows = np.flatnonzero(a.any(1))
    runs = np.split(rows, np.flatnonzero(np.diff(rows) > 1) + 1)
    out = []
    for run in runs:
        cols = np.flatnonzero(a[run].any(0))
        out.append((cols[0] + cols[-1] + 1) / 2 - im.width / 2)
    return out


class Slant(unittest.TestCase):
    def test_each_line_leans_where_it_is(self):
        words = "\n".join(["I", "IIII", "IIIIII", "IIII", "I"])     # (lines of different lengths)
        straight = line_middles(spec(content=words))
        each = line_middles(spec(content=words, italic_deg=30.0))
        self.assertEqual(len(each), 5)
        # (the picture is cut close round the text, so all the middles move together as it widens: each line keeps its own
        # place against the others)
        moved = [b - a for a, b in zip(straight, each)]
        for m in moved:
            self.assertAlmostEqual(m, moved[0], delta=2.0)          # (the default)

    def test_off_the_whole_text_leans_as_one(self):
        whole = line_middles(spec(italic_deg=30.0, italic_each=False))
        self.assertGreater(whole[0] - whole[-1], 100.0)              # (the top goes right, the bottom left)

    def test_one_line_looks_the_same_either_way(self):
        a = textlayout.render(spec(content="Hello", italic_deg=20.0), 1.0)
        b = textlayout.render(spec(content="Hello", italic_deg=20.0, italic_each=False), 1.0)
        self.assertEqual(a.size, b.size)
        self.assertLess(np.abs(np.asarray(a, "i2") - np.asarray(b, "i2")).mean(), 1.0)

    def test_the_size_does_not_depend_on_it_and_many_lines_are_not_cut(self):
        tall = spec(content="\n".join(["IIIIII"] * 14), italic_deg=40.0)
        on, off = textlayout.render(tall, 1.0), textlayout.render(dict(tall, italic_each=False), 1.0)
        self.assertEqual(on.size, off.size)
        straight = np.asarray(textlayout.render(dict(tall, italic_deg=0.0), 1.0))[..., 3].sum()
        self.assertAlmostEqual(np.asarray(on)[..., 3].sum() / straight, 1.0, delta=0.06)

    def test_the_caret_leans_with_its_line(self):
        for on in (True, False):
            lines = textlayout.carets(spec(italic_deg=30.0, italic_each=on))
            middles = [(line[0][1][0] + line[0][2][0] + line[-1][1][0] + line[-1][2][0]) / 4 for line in lines]
            self.assertEqual(abs(middles[0] - middles[-1]) < 1.0, on)

    def test_it_is_a_switch_of_the_text(self):
        p = project.new(640, 360, 30)
        made = edit.add_text(p, 0, "a\nb")
        cid = made if isinstance(made, str) else made["id"]
        edit.set_param(p, cid, "text", "italic_each", False, 0)
        self.assertIs(edit.find(p, cid)[1]["text"]["italic_each"], False)
        edit.set_text(p, cid, italic_each=True)
        self.assertIs(edit.find(p, cid)[1]["text"]["italic_each"], True)

    def test_only_the_drawn_part_is_slanted_and_the_picture_is_the_same(self):
        # (a big title's picture is mostly empty room: transforming all of it took a 5030 px canvas ~4 s a text)
        from PIL import Image
        whole = lambda im, shear, H: im.transform(im.size, Image.AFFINE, (1, shear, -shear * H / 2, 0, 1, 0),
                                                  resample=Image.BICUBIC)
        sizes = []
        transform = Image.Image.transform

        def counted(im, size, *a, **k):
            sizes.append((im.width * im.height, size[0] * size[1]))
            return transform(im, size, *a, **k)

        title = dict(spec(content="KIASE", size=8.15, letter_spacing=0.47, line_spacing=0.02), italic_deg=14.0)
        for s in (title, spec(italic_deg=30.0, italic_each=False), spec(content="Ab", italic_deg=-25.0),
                  dict(title, stroke_on=True, stroke=6, stroke_align="outside"), dict(title, content="斜\nKiase 測試")):
            for scale in (0.4, 1.0, 3.3):
                cut = textlayout._slant
                try:
                    textlayout._slant = whole
                    before = textlayout.render(s, scale)
                finally:
                    textlayout._slant = cut
                Image.Image.transform = counted
                try:
                    sizes.clear()
                    after = textlayout.render(s, scale)
                finally:
                    Image.Image.transform = transform
                self.assertEqual(before.size, after.size)
                self.assertEqual(before.tobytes(), after.tobytes(), (s["content"], s["italic_deg"], scale))
                if s is title and scale == 3.3:
                    area = before.width * before.height
                    self.assertTrue(sizes)
                    self.assertLess(max(max(a, b) for a, b in sizes), 0.6 * area)

    def test_nothing_drawn_stays_empty(self):
        from PIL import Image
        im = Image.new("RGBA", (40, 30), (0, 0, 0, 0))
        self.assertEqual(textlayout._slant(im, 0.3, 30).getbbox(), None)


if __name__ == "__main__":
    unittest.main()
