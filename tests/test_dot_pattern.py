"""點點圖樣 (filters/dot_pattern.glsl): the dots it draws."""
import tests  # noqa: F401  (a home of its own)

import unittest

import numpy as np
from PySide6.QtGui import QGuiApplication

from kiasecut import fx

W, H = 320, 240
app = QGuiApplication.instance() or QGuiApplication([])


class DotPattern(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = fx.get("builtin:dot_pattern")
        cls.eng = fx.Engine()

    def draw(self, w=W, h=H, base=None, t=0.0, unit=1.0, sources=None, **over):
        """How much of each pixel is dot (0 - 1): black dots on white unless said otherwise."""
        return self.rgba(w, h, base, t, unit, sources, **over)[..., 0] * -1.0 / 255.0 + 1.0

    def rgba(self, w=W, h=H, base=None, t=0.0, unit=1.0, sources=None, **over):
        e = fx.new_effect("builtin:dot_pattern", "x")
        e["params"].update({"seed": 0, **over})
        vals = {p.name: fx.uniform_value(p, e["params"].get(p.name), int(t * 1e6)) for p in self.d.params}
        arr = base if base is not None else np.full((h, w, 4), 255, np.uint8)
        return self.eng.run(self.d, vals, arr, time=t, unit=unit, sources=sources).astype(np.float64)

    def test_every_shape_and_arrangement_draws_its_own_picture(self):
        self.assertFalse(self.d.error, self.d.error)
        for name in ("arrange", "shape"):
            choices = next(p for p in self.d.params if p.name == name).items
            seen = []
            for choice in choices:
                if choice == "圖片":
                    continue
                a = self.draw(**{name: choice})
                self.assertTrue(0.02 < a.mean() < 0.95, (name, choice, a.mean()))
                for other, b in seen:
                    self.assertGreater(np.abs(a - b).mean(), 0.01, (name, choice, other))
                seen.append((choice, a))

    def test_hard_pixels_have_no_half_tones(self):
        a = self.draw(hard=True, pixel=3.0)
        self.assertTrue(np.all((a < 0.01) | (a > 0.99)))

    def test_a_smaller_preview_is_the_same_pattern(self):
        full = self.draw()
        half = self.draw(W // 2, H // 2, unit=0.5)
        shrunk = full.reshape(H // 2, 2, W // 2, 2).mean(axis=(1, 3))
        self.assertLess(np.abs(shrunk - half).mean(), 0.06)

    def test_range_keeps_or_fills_what_is_see_through(self):
        base = np.zeros((H, W, 4), np.uint8)
        base[:, : W // 2] = 255
        inside = self.rgba(base=base)
        self.assertEqual(inside[:, W // 2:, 3].max(), 0)
        self.assertEqual(self.rgba(base=base, range="鋪滿")[..., 3].min(), 255)


if __name__ == "__main__":
    unittest.main()
