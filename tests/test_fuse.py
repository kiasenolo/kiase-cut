"""Fused nodes (fuse.py): a group of pointwise nodes drawn in one pass gives the picture the nodes drawn one by one give."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

from kiasecut import fuse, fx, nodegraph as ng  # noqa: E402

def engine():
    try:
        return fx.Engine()
    except fx.FilterError as exc:
        raise unittest.SkipTest(str(exc))


class FuseTests(unittest.TestCase):
    W, H = 64, 48

    def test_precompile_really_compiles(self):
        """fx.precompile finds the GL functions of the engine's own context (an EGL one here): it silently did nothing,
        so every compile held Python's lock - a fused chain of nodes stopped the whole window for seconds."""
        if fx.use_gles():
            self.skipTest("gles.py needs no precompile")
        eng = engine()
        self.assertTrue(fx.precompile(fx.shader_source(fx.get("builtin:nodes/exposure"))))
        self.assertFalse(fx.precompile("#version 330\nvoid main() { nonsense }"))
        self.assertEqual(eng.ctx.error, "GL_NO_ERROR")

    def picture(self):
        rng = np.random.default_rng(3)
        img = (rng.random((self.H, self.W, 4)) * 255).astype(np.uint8)
        img[..., 3] = 255
        return img

    def draw(self, g, params, on):
        eng = engine()
        pool = ng.Pool(eng)
        was, fuse.enabled = fuse.enabled, on
        try:
            with eng.ctx:
                src = eng.ctx.texture((self.W, self.H), 4, self.picture().tobytes())
                src.filter = (eng.mgl.LINEAR, eng.mgl.LINEAR)
                errors = []
                tex, owner = ng.evaluate(eng, g, params, src, self.W, self.H, pool.alloc, pool.free, errors=errors)
                self.assertEqual(errors, [])
                return ng.read_rgba8(tex).copy()
        finally:
            fuse.enabled = was

    def test_each_node_of_a_group_is_worked_out_once(self):
        """A node that reads its picture several times (混合) must not copy the chain before it into every read: the shader
        grew many times longer per node, and five in a row asked the driver for over 10 GB. (The text is checked before
        anything is compiled: a test that compiled the old one would take the whole computer's memory.)"""
        d = fx.get("builtin:nodes/mix")
        n = 8
        built = fuse.build([(d, {"src": ("node", i - 1) if i else ("ext", 0), "b": ("node", i - 1) if i else ("ext", 0)}, 0)
                            for i in range(n)])
        for i in range(n):
            self.assertEqual(built[0].code.count(f"n{i}_effect("), 2)          # (its definition and one call)
        g, ids = self.chain(["mix", "mix", "mix", "exposure", "mix"])
        params = {ids[3] + ".exposure": 0.4, ids[0] + ".fac": 0.3, ids[2] + ".fac": 0.7}
        apart, together = self.draw(g, params, False), self.draw(g, params, True)
        self.assertLessEqual(int(np.abs(apart.astype(int) - together.astype(int)).max()), 1)

    def chain(self, refs):
        g = ng.new_graph()
        prev = "input"
        for i, ref in enumerate(refs):
            n = ng.add_node(g, {"type": ng.FILTER, "ref": "builtin:nodes/" + ref}, i * 200, 0)
            ng.connect(g, prev, n, "src")
            prev = n
        ng.connect(g, prev, "output", "src")
        return g, prev

    def test_a_chain_is_the_same_fused_and_not(self):
        g, _ = self.chain(["exposure", "gamma", "bright_contrast", "hue_sat_value", "exposure", "clamp"])
        params = ng.default_params(g)
        for key, v in (("exposure1.exposure", 0.7), ("gamma2.gamma", 1.6), ("exposure5.exposure", -0.4)):
            if key in params:
                params[key] = v
        a, b = self.draw(g, params, False), self.draw(g, params, True)
        self.assertLessEqual(int(np.abs(a.astype(int) - b.astype(int)).max()), 2)

    def test_a_node_with_two_pictures_in_a_group(self):
        g, last = self.chain(["exposure", "mix", "math", "set_alpha"])
        other = ng.add_node(g, {"type": ng.FILTER, "ref": "builtin:nodes/gamma"}, 0, 300)
        ng.connect(g, "input", other, "src")
        ng.connect(g, other, "mix1", "b")
        params = ng.default_params(g)
        a, b = self.draw(g, params, False), self.draw(g, params, True)
        self.assertLessEqual(int(np.abs(a.astype(int) - b.astype(int)).max()), 2)

    def test_every_fusable_node_compiles_next_to_itself_and_another(self):
        import glob
        eng = engine()
        refs = ["builtin:nodes/" + os.path.basename(f)[:-5] for f in sorted(glob.glob(os.path.join(fx.PKG, "nodes", "*.glsl")))]
        other = fx.get("builtin:nodes/exposure")
        fusable = [fx.get(r) for r in refs if fuse.can_fuse(fx.get(r))]
        self.assertGreater(len(fusable), 20)
        for d in fusable:
            for second in (d, other):
                if fuse.uniforms(d) + fuse.uniforms(second) > fuse.MAX_UNIFORMS:      # (never put in one group)
                    continue
                fused, _ = fuse.build([(d, {"src": ("ext", 0)}, 0), (second, {"src": ("node", 0)}, 0)])
                try:
                    eng._program(fused)
                except fx.FilterError as exc:
                    self.fail(f"{d.name} + {second.name}: {exc}")

    def test_curves_past_the_cards_uniforms_are_not_put_in_one_group(self):
        """Two RGB 曲線 are 8 curves of 128 numbers: more than an NVIDIA card links in one shader."""
        g, _ = self.chain(["rgb_curves", "rgb_curves", "rgb_curves"])
        params = ng.default_params(g)
        fuse.bad.clear()
        a, b = self.draw(g, params, False), self.draw(g, params, True)
        self.assertLessEqual(int(np.abs(a.astype(int) - b.astype(int)).max()), 2)
        self.assertEqual(fuse.bad, set())

    def test_groups_are_found(self):
        g, last = self.chain(["exposure", "gamma", "exposure"])
        d = fx.get("builtin:nodes/exposure")
        self.assertTrue(fuse.can_fuse(d))
        self.assertFalse(fuse.can_fuse(fx.get("builtin:nodes/rotate")))          # (it reads its picture somewhere else than at its pixel)
        self.assertFalse(fuse.can_fuse(fx.get("builtin:blender_glare")))


if __name__ == "__main__":
    unittest.main()
