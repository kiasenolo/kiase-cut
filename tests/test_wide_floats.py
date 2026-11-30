"""Pictures between nodes are 16-bit floats, but what carries numbers - chains of numbers alone, coordinates, times, big
constants - is drawn into 32-bit ones (nodegraph.wide_nodes): 5001 stays 5001, pixel 1500.5 stays 1500.5."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kiasecut import fuse, fx, nodegraph as ng  # noqa: E402

P = ng.PARAM


def build(nodes, links, **params):
    """nodes {id: filter name}, links [(from, to, socket[, output])]; "input" and "output" are the graph's own."""
    g = ng.new_graph()
    own = {n["type"]: i for i, n in g["nodes"].items()}
    ids = {"input": own[ng.INPUT], "output": own[ng.OUTPUT]}
    for name, ref in nodes.items():
        ids[name] = ng.add_node(g, {"type": "filter", "ref": "builtin:" + ref}, base=name)
    for link in links:
        f, t, sock = link[:3]
        ng.connect(g, ids[f], ids[t], sock, link[3] if len(link) > 3 else None)
    values = ng.default_params(g)
    for key, v in params.items():
        name, p = key.split("__")
        values[ids[name] + "." + p] = v
    return g, values, ids


class WideFloatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.eng = fx.Engine()
        except fx.FilterError as exc:
            raise unittest.SkipTest(str(exc))
        if ng.WIDE != "f4":
            raise unittest.SkipTest("no 32-bit node pictures here")

    def draw(self, g, values, w=8, h=8, fused=True):
        """(the output's pixels as floats, the dtype it was drawn as)"""
        pool, errors = ng.Pool(self.eng), []
        was, fuse.enabled = fuse.enabled, fused
        try:
            with self.eng.ctx:
                src = self.eng.ctx.texture((w, h), 4, np.full((h, w, 4), 128, np.uint8).tobytes())
                tex, owner = ng.evaluate(self.eng, g, values, src, w, h, pool.alloc, pool.free, errors=errors)
                kind = tex.dtype
                got = np.frombuffer(tex.read(), {"f1": np.uint8, "f2": np.float16, "f4": np.float32}[kind]).reshape(h, w, 4).astype(float)
        finally:
            fuse.enabled = was
        self.assertEqual(errors, [])
        return got, kind

    def number(self, v, **maths):
        """v from a 浮點 node through a 數學 node."""
        return build({"c": "nodes/value", "m": "nodes/math"}, [("c", "m", P + "value_a"), ("m", "output", "src")],
                     c__value=v, **dict({"m__value": 0.0}, **maths))[:2]

    def test_big_and_fine_numbers_stay(self):
        for v in (1500.5, 2049.0, 5001.0, 100000.0, 1000.123, -70000.0):
            with self.subTest(v=v):
                got, kind = self.draw(*self.number(v))
                self.assertEqual(kind, "f4")
                self.assertAlmostEqual(got[0, 0, 0], v, delta=abs(v) * 1e-6)

    def test_a_chain_of_small_numbers_can_grow_big(self):
        g, values = self.number(300.0 / 3, m__op="相乘", m__value=1000.0)
        self.assertEqual(self.draw(g, values)[0][0, 0, 0], 100000.0)

    def test_pixel_coordinates_keep_their_half(self):
        g, values, _ = build({"co": "nodes/coordinate", "m": "nodes/vector_math"},
                             [("co", "m", "src", "pixel"), ("m", "output", "src")])
        got, kind = self.draw(g, values, w=1920, h=2)
        self.assertEqual(kind, "f4")
        np.testing.assert_allclose(got[0, :, 0], np.arange(1920) + 0.5, rtol=0, atol=0.001)

    def test_fused_and_one_by_one_are_the_same(self):
        g, values, _ = build({"co": "nodes/coordinate", "a": "nodes/vector_math", "b": "nodes/vector_math"},
                             [("co", "a", "src", "pixel"), ("a", "b", "src", "vector"), ("b", "output", "src", "vector")],
                             a__op="相乘", a__vector_b=[1.001, 1.001, 1.0], b__op="相加", b__vector_b=[0.25, 0.0, 0.0])
        one, kind = self.draw(g, values, w=1920, h=2, fused=False)
        two = self.draw(g, values, w=1920, h=2)[0]
        self.assertEqual(kind, "f4")
        np.testing.assert_allclose(two, one, rtol=0, atol=0.001)        # (rounded to 16 bits they would be 0.5 apart)

    def kinds(self, nodes, links, **params):
        g, values, ids = build(nodes, links, **params)
        feed = {(l["to"], l["socket"]): (l["from"], l.get("out") or "") for l in g["links"]}
        order = [ids["input"]] + [ids[n] for n in nodes] + [ids["output"]]

        def now(n, d):
            return {p.name: fx.uniform_value(p, values.get(n + "." + p.name), 0) for p in d.params}
        got = ng.wide_nodes(order, g["nodes"], feed, now)
        return {n for n in nodes if ids[n] in got}

    def test_pictures_stay_16_bit(self):
        self.assertEqual(self.kinds({"b": "blur", "x": "nodes/mix", "m": "nodes/math"},
                                    [("input", "b", "src"), ("b", "x", "src"), ("input", "x", "b"), ("x", "m", "src"), ("m", "output", "src")]),
                         set())

    def test_a_small_number_with_a_picture_does_not_widen_it(self):
        nodes = {"c": "nodes/value", "m": "nodes/math", "x": "nodes/mix"}
        links = [("input", "m", "src"), ("c", "m", "b"), ("input", "x", "src"), ("m", "x", "b"), ("c", "x", P + "fac")]
        self.assertEqual(self.kinds(nodes, links, c__value=1.5), {"c"})

    def test_a_big_number_widens_what_is_made_of_it(self):
        nodes = {"c": "nodes/value", "m": "nodes/math", "b": "blur"}
        links = [("input", "m", "src"), ("c", "m", "b"), ("m", "b", "src")]
        self.assertEqual(self.kinds(nodes, links, c__value=5000.0), {"c", "m"})          # (the blur after them is a picture filter)
        self.assertEqual(self.kinds({"m": "nodes/math"}, [("input", "m", "src")], m__value=5000.0), {"m"})      # (typed in a field)

    def test_time_and_coordinates_widen_through_maths_with_a_picture(self):
        nodes = {"t": "nodes/time", "m": "nodes/math", "m2": "nodes/math"}
        links = [("input", "m", "src"), ("t", "m", "b", "frame"), ("m", "m2", "src")]
        self.assertEqual(self.kinds(nodes, links), {"t", "m", "m2"})


if __name__ == "__main__":
    unittest.main()
