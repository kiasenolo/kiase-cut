"""A node's colour can be below 0 and above 1: into a graph's float pictures filters pass it on (limits only where Blender has them),
and into 8 bits - an effect on a clip - they hold it as before (limit8)."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kiasecut import fx  # noqa: E402

W, H = 32, 24
OVER = (3.0, -2.0, 0.5, 1.0)
# filters that give this picture back as it is with these settings
PASS = [("nodes/switch", {}), ("nodes/transform", {}), ("nodes/transform", {"interp": "雙三次"}), ("blur", {"radius": 5.0}),
        ("blender_lens_distortion", {}), ("blender_vignette", {"factor": 0.0}), ("blender_sensor_noise", {"luminance": 0.0, "chroma": 0.0}),
        ("nodes/set_alpha", {}), ("color_adjust", {}), ("exposure", {}), ("temperature", {}), ("sharpen", {}), ("sepia", {"amount": 0.0}),
        ("channel_multiply", {}), ("color_separation", {}), ("glitch_effect", {"base_offset": 0.0, "shake": 0.0}), ("blur_number", {"IN_Value": 0.0}),
        ("grain", {"amount": 0.0}), ("split_tone", {"amount": 0.0}), ("hue_cycle", {"speed": 0.0, "spread": 0.0, "offset": 0.0, "saturation": 1.0})]


class OutOfRangeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.eng = fx.Engine()
        except fx.FilterError as exc:
            raise unittest.SkipTest(str(exc))

    def run_float(self, ref, settings, pixel=OVER):
        d = fx.get("builtin:" + ref)
        self.assertIsNone(d.error, ref)
        vals = {p.name: fx.uniform_value(p, settings.get(p.name), 0) for p in d.params}
        with self.eng.ctx:
            src = self.eng.ctx.texture((W, H), 4, np.tile(np.array(pixel, np.float16), (H, W, 1)).tobytes(), dtype="f2")
            src.repeat_x = src.repeat_y = False
            dst = self.eng.ctx.texture((W, H), 4, dtype="f2")
            self.eng.run_tex(d, vals, src, W, H, dest=(dst, self.eng.ctx.framebuffer(color_attachments=[dst])))
            return np.frombuffer(dst.read(), np.float16).reshape(H, W, 4)[H // 2, W // 2].astype(float)

    def near(self, got, want, what):
        np.testing.assert_allclose(got, want, atol=0.02, err_msg=str(what))

    def test_values_outside_0_to_1_pass(self):
        for ref, settings in PASS:
            with self.subTest(ref=ref, settings=settings):
                self.near(self.run_float(ref, settings), OVER, ref)

    def test_set_alpha_is_not_held(self):
        self.near(self.run_float("nodes/set_alpha", {"alpha": 3.0}), (9.0, -6.0, 1.5, 3.0), "alpha 3")
        self.near(self.run_float("nodes/set_alpha", {"alpha": -1.0}), (-3.0, 2.0, -0.5, -1.0), "alpha -1")

    def test_factors_blender_does_not_hold(self):
        self.near(self.run_float("nodes/hue_sat_value", {"sat": 1.5, "fac": 3.0}), (3.0, 4.0, -1.0, 1.0), "as Blender 5.3 gives")

    def test_mix_divides_by_a_negative_number(self):
        d = fx.get("builtin:nodes/mix")
        vals = {p.name: fx.uniform_value(p, "相除" if p.name == "blend" else None, 0) for p in d.params}
        with self.eng.ctx:
            src = self.eng.ctx.texture((W, H), 4, np.tile(np.array(OVER, np.float16), (H, W, 1)).tobytes(), dtype="f2")
            dst = self.eng.ctx.texture((W, H), 4, dtype="f2")
            self.eng.run_tex(d, vals, src, W, H, inputs={"b": src}, dest=(dst, self.eng.ctx.framebuffer(color_attachments=[dst])))
            got = np.frombuffer(dst.read(), np.float16).reshape(H, W, 4)[H // 2, W // 2].astype(float)
        self.near(got, (1.0, 1.0, 1.0, 1.0), "x / x, x = -2 too")

    def test_into_8_bits_the_colour_stays_within_the_alpha(self):
        pic = np.tile(np.array((100, 90, 20, 100), np.uint8), (H, W, 1))
        for ref, settings in [("exposure", {"exposure": 3.0}), ("color_adjust", {"brightness": 1.0}), ("temperature", {"temperature": 1.0})]:
            with self.subTest(ref=ref):
                d = fx.get("builtin:" + ref)
                vals = {p.name: fx.uniform_value(p, settings.get(p.name), 0) for p in d.params}
                out = self.eng.run(d, vals, pic)
                self.assertLessEqual(int(out[..., :3].max()), 100, ref)


if __name__ == "__main__":
    unittest.main()
