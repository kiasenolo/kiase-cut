"""字元排版 / 段落 / 底線 刪除線 / 自動縮字 of a text."""
import unittest

from kiasecut import textlayout


def spec(**kw):
    return dict({"content": "Hello World\nSecond para", "size": 6.0}, **kw)


def lay(**kw):
    return textlayout._layout(spec(**kw), 1.0, 1080)


class TypographyTests(unittest.TestCase):
    def test_letter_width_scales_advances(self):
        self.assertGreater(lay(scale_h=2.0)["content_w"], lay()["content_w"] * 1.9)
        self.assertAlmostEqual(lay(scale_v=2.0)["content_w"], lay()["content_w"])

    def test_paragraph_spacing_and_indent(self):
        plain, spaced = lay(), lay(space_before=40.0, space_after=10.0)
        self.assertAlmostEqual(spaced["lead"][1] - plain["lead"][1], 50.0)
        self.assertAlmostEqual(lay(indent=30.0)["lines"][0][0][0][0], 30.0)

    def test_small_caps_script_and_baseline(self):
        small = lay(content="abc", small_caps=True)["lines"][0][0]
        self.assertEqual("".join(g[1] for g in small), "ABC")
        self.assertLess(small[0][2].size, lay(content="abc")["lines"][0][0][0][2].size)
        up = lay(content="x", script="super")["gstate"][0][0]["dy"]
        down = lay(content="x", script="sub")["gstate"][0][0]["dy"]
        self.assertLess(up, 0.0)
        self.assertGreater(down, 0.0)
        self.assertEqual(lay(content="x", baseline=10.0)["gstate"][0][0]["dy"], -10.0)

    def test_lines_are_drawn(self):
        a = textlayout.render(spec(), 1.0)
        b = textlayout.render(spec(underline=True, strike=True), 1.0)
        self.assertNotEqual(a.tobytes(), b.tobytes())

    def test_autofit_shrinks_to_the_box(self):
        box = dict(box_w=300.0, box_h=100.0)
        big = lay(**box)
        fit = lay(autofit=True, **box)
        self.assertGreater(big["content_h"], 100.0)
        self.assertLessEqual(fit["content_h"], 100.5)
        self.assertLessEqual(fit["content_w"], 300.5)
        self.assertLess(fit["base_em"], big["base_em"])


if __name__ == "__main__":
    unittest.main()
