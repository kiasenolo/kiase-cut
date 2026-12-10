"""The 進階數學 nodes: 整數數學 (filters/nodes/integer_math.glsl) gives the same on the GPU (every pixel) and on the CPU
(nodegraph/values.py: a 路徑效果, a single-value socket)."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import fx, gpusync, nodegraph as ng, nodemenu, render  # noqa: E402
from kiasecut.nodegraph import kinds as K, validate, values  # noqa: E402

APP = QApplication.instance() or QApplication([])
N = "builtin:nodes/"
TRIPLES = ((7, 2, 5), (-7, 2, 5), (7, -2, 5), (-7, -2, -5), (0, 5, 1), (5, 0, 1), (0, 0, 0), (37, 61, -3), (12, 18, 1), (-12, 18, 2), (9, 3, 0),
           (10, 4, 0), (-10, 4, 0), (10, -4, 0), (15, 10, 0), (-15, 10, 0), (1, 31, 0), (-1, 3, 0), (255, 4, 0), (3, 5, 7), (2, 20, 0), (13, 1, 0))


class IntegerMathTests(unittest.TestCase):
    def test_what_each_operation_gives(self):
        im = values.integer_math
        say = lambda op, a, b=0, c=0: im(op, a, b, c)
        self.assertEqual((say("相除（去尾）", -7, 2), say("相除（向下）", -7, 2), say("相除（向上）", -7, 2), say("相除（四捨五入）", -7, 2)), (-3, -4, -3, -4))
        self.assertEqual((say("相除（去尾）", 7, 2), say("相除（向下）", 7, 2), say("相除（向上）", 7, 2), say("相除（四捨五入）", 7, 2)), (3, 3, 4, 4))
        self.assertEqual((say("相除（四捨五入）", 5, 4), say("相除（四捨五入）", 6, 4), say("相除（四捨五入）", -6, 4)), (1, 2, -2))
        self.assertEqual((say("取餘", -7, 2), say("取餘（向下）", -7, 2), say("取餘", 7, -2), say("取餘（向下）", 7, -2)), (-1, 1, 1, -1))
        self.assertEqual([say(op, 5, 0) for op in ("相除（去尾）", "相除（四捨五入）", "相除（向下）", "相除（向上）", "取餘（向下）", "取餘")], [0] * 6)
        self.assertEqual((say("最大公因數", 12, 18), say("最大公因數", -12, 18), say("最大公因數", 0, 5), say("最小公倍數", 4, 6), say("最小公倍數", 0, 6)), (6, 6, 5, 12, 0))
        self.assertEqual((say("次方", 2, 10), say("次方", -3, 3), say("次方", 2, -1), say("次方", 5, 0)), (1024, -27, 0, 1))
        self.assertEqual((say("階乘", 0), say("階乘", 5), say("階乘", 12), say("階乘", 40), say("階乘", -3)), (1, 120, 479001600, 479001600, 1))
        self.assertEqual((say("位元且", 12, 10), say("位元或", 12, 10), say("位元互斥或", 12, 10), say("位元非", 0), say("左移", 1, 4), say("右移", -16, 2)),
                         (8, 14, 6, -1, 16, -4))
        self.assertEqual((say("乘加", 3, 5, 7), say("絕對值", -4), say("負號", 4), say("正負號", -9), say("最小", 3, -2), say("最大", 3, -2)), (22, 4, -4, -1, -2, 3))
        self.assertEqual(say("相乘", 65536, 65536), 0)                         # (32 bits, as the shader's)

    def gpu(self, op, triples):
        """What the shader gives for every (a, b, c), the numbers set in the node's fields."""
        try:
            eng = fx.Engine()
        except fx.FilterError as exc:
            raise unittest.SkipTest(str(exc))
        g = ng.new_graph()
        n = ng.add_node(g, {"type": ng.FILTER, "ref": N + "integer_math"})
        ng.connect(g, n, "output", "src")
        params = ng.default_params(g)
        params[n + ".op"] = op
        pool, out = ng.Pool(eng), []
        with eng.ctx:
            src = eng.ctx.texture((4, 4), 4, bytes(64))
            for a, b, c in triples:
                params.update({n + ".value_a": a, n + ".value": b, n + ".value3": c})
                errors = []
                tex, owner = ng.evaluate(eng, g, params, src, 4, 4, pool.alloc, pool.free, errors=errors)
                self.assertEqual(errors, [], op)
                data = np.frombuffer(gpusync.read(tex), {"f4": np.float32, "f2": np.float16}[tex.dtype]).reshape(4, 4, 4)
                out.append(int(round(float(data[2, 2, 0]))))
                if owner is not None:
                    pool.free(owner)
        return out

    def test_the_shader_and_the_cpu_give_the_same(self):
        for op in values.INTEGER_OPS:
            if op in ("左移", "位元非"):                                   # (results past what a 32-bit float holds exactly are left out below)
                triples = [t for t in TRIPLES if abs(values.integer_math(op, *t)) < 2 ** 24]
            else:
                triples = [t for t in TRIPLES if abs(values.integer_math(op, *t)) < 2 ** 24 or op == "階乘"]
            want = [values.integer_math(op, *t) for t in triples]
            self.assertEqual(self.gpu(op, triples), want, op)

    def test_in_a_path_effect_and_with_things_linked_in(self):
        g = ng.new_graph(path=True)
        e = {"id": "e1", "graph": g, "params": {}, "sources": {}}
        v, im, arr = ng.add_node(g, {"type": ng.FILTER, "ref": N + "value"}), ng.add_node(g, {"type": ng.FILTER, "ref": N + "integer_math"}), \
            ng.add_node(g, {"type": ng.SOURCE, "kind": "vector", "op": "array"})
        e["params"] = ng.default_params(g)
        e["params"].update({v + ".value": 7.6, im + ".op": "相除（向下）", im + ".value": 3})
        ng.connect(g, v, im, "src")                                      # (7.6: the whole number 8)
        ng.connect(g, im, arr, "param:count")
        self.assertEqual(validate.errors(g), [])
        x = values.Values(render.Renderer(), e, g, 0)
        self.assertEqual(x.out(im), (K.INT, 2))
        self.assertEqual(x.param(arr, "count"), 2)
        self.assertEqual(validate.output_shape(g, im), "single")

    def test_it_is_in_the_menus(self):
        ref = N + "integer_math"
        self.assertIn(ref, nodemenu.placed(nodemenu.ROOT))
        self.assertIn(ref, nodemenu.placed(nodemenu.PATH_ROOT))


if __name__ == "__main__":
    unittest.main()
