"""點點圖樣 (filters/dot_pattern.glsl): the dots it draws."""
import tests  # noqa: F401  (a home of its own)

import unittest

import numpy as np
from PySide6.QtGui import QGuiApplication

from kiasecut import assets, fx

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

    def halves(self, a):
        return a[:, : W // 4].mean(), a[:, -W // 4:].mean()

    def test_the_direction_gradient_changes_the_size_across(self):
        left, right = self.halves(self.draw(grad="線性", spacing=[20.0, 20.0]))
        self.assertLess(left * 4, right)
        a = self.draw(grad="放射", size_from=1.0, size_to=0.0, spacing=[20.0, 20.0])
        self.assertGreater(a[H // 2 - 20:H // 2 + 20, W // 2 - 20:W // 2 + 20].mean(), a[:40, :40].mean() * 4)

    def test_the_layer_s_light_sizes_the_dots(self):
        base = np.full((H, W, 4), 255, np.uint8)
        base[:, : W // 2, :3] = 40
        for invert in (False, True):
            a = self.rgba(base=base, by_light="圖層內容", light_invert=invert, dot_color=[1.0, 0.0, 0.0, 1.0],
                          spacing=[20.0, 20.0])
            red = (a[..., 0] > 128) & (a[..., 1] < 128)
            left, right = red[:, : W // 2].mean(), red[:, W // 2:].mean()
            self.assertGreater(*((left, right) if invert else (right, left)))

    def test_noise_randomness_and_waves_only_make_dots_smaller(self):
        plain = self.draw()
        for over in ({"noise_amount": 1.0}, {"random_size": 1.0}, {"wave_amount": 1.0}):
            a = self.draw(**over)
            self.assertLess(a.mean(), plain.mean() * 0.9, over)
            self.assertLess((a - plain).max(), 0.02, over)
        self.assertGreater(np.abs(self.draw(wave_amount=1.0) - self.draw(wave_amount=1.0, t=0.25)).mean(), 0.01)

    def test_speeds_move_it_and_jitter_changes_it(self):
        plain = self.draw()
        self.assertEqual(np.abs(plain - self.draw(t=0.5)).max(), 0.0)
        for over in ({"speed_x": 20.0}, {"speed_y": 20.0}, {"spin": 30.0}):
            self.assertGreater(np.abs(self.draw(t=0.5, **over) - plain).mean(), 0.02, over)
        # (a speed goes across the picture, not along the turned pattern)
        still = self.draw(angle=30.0)
        gone = self.draw(angle=30.0, speed_x=20.0, t=0.5)
        self.assertLess(np.abs(gone[:, 10:] - still[:, :-10]).mean(), 0.03)
        for over in ({"jitter_pos": 1.0}, {"jitter_alpha": 1.0}):
            self.assertGreater(np.abs(self.draw(**over) - plain).mean(), 0.02, over)
        self.assertGreater(np.abs(self.draw(shape="方", jitter_turn=1.0) - self.draw(shape="方")).mean(), 0.01)

    def test_the_colour_gradient_goes_on_the_dots_or_the_ground(self):
        dots = self.rgba(color_grad="點", size=3.0)
        self.assertGreater(dots[:, :10, 0].mean(), dots[:, -10:, 0].mean() + 100)
        ground = self.rgba(color_grad="底色", size=0.0)
        self.assertGreater(ground[:, :10, 0].mean(), ground[:, -10:, 0].mean() + 100)

    def test_a_picture_can_be_the_dot(self):
        pic = np.zeros((64, 64, 4), np.uint8)
        pic[:, :32] = (0, 255, 0, 255)                            # a green left half, see-through beside it
        placed = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)
        over = {"shape": "圖片", "arrange": "方格", "size": 1.0, "spacing": [40.0, 40.0]}
        a = self.rgba(sources={"dot_picture": (pic, placed)}, **over)
        green = (a[..., 1] > 200) & (a[..., 0] < 60)
        self.assertAlmostEqual(float(green.mean()), 0.5, delta=0.06)
        self.assertGreater(np.abs(self.draw(**over) - green).mean(), 0.1)      # (none chosen: circles)

    def test_a_picture_s_light_sizes_the_dots(self):
        pic = np.zeros((H, W, 4), np.uint8)
        pic[..., 3] = 255
        pic[:, W // 2:, :3] = 255
        placed = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)
        left, right = self.halves(self.draw(by_light="圖片", sources={"light_picture": (pic, placed)}))
        self.assertLess(left, 0.01)
        self.assertGreater(right, 0.1)
        np.testing.assert_array_equal(self.draw(by_light="圖片"), self.draw())

    def test_every_material_sets_parameters_the_effect_has(self):
        names = {p.name: p for p in self.d.params}
        materials = [a for a in assets.ASSETS if a.cat == "pattern"]
        self.assertTrue(materials)
        for a in materials:
            self.assertLessEqual(set(a.look), set(names), a.key)
            for n, v in a.look.items():
                if names[n].type == "menu":
                    self.assertIn(v, names[n].items, (a.key, n))
            half = assets.look_effect(a.key, 540, "e")
            self.assertEqual(half["params"]["spacing"], [v / 2 for v in a.look["spacing"]], a.key)
        self.assertIsNone(assets.look_effect("solid.0", 1080, "e"))


if __name__ == "__main__":
    unittest.main()
