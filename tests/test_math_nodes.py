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


class PointNodeTests(unittest.TestCase):
    """兩點關係, 座標轉換, 曲線上取點: the shader and the CPU alike, angles in degrees."""

    def run_node(self, name, settings, out=""):
        """(what the shader gives, what the CPU gives) for output `out` of node `name` with its fields set."""
        try:
            eng = fx.Engine()
        except fx.FilterError as exc:
            raise unittest.SkipTest(str(exc))
        g = ng.new_graph()
        n = ng.add_node(g, {"type": ng.FILTER, "ref": N + name})
        ng.connect(g, n, "output", "src", out or None)
        params = ng.default_params(g)
        params.update({n + "." + k: v for k, v in settings.items()})
        pool = ng.Pool(eng)
        with eng.ctx:
            src = eng.ctx.texture((4, 4), 4, bytes(64))
            errors = []
            tex, owner = ng.evaluate(eng, g, params, src, 4, 4, pool.alloc, pool.free, errors=errors)
            self.assertEqual(errors, [])
            data = np.frombuffer(gpusync.read(tex), {"f4": np.float32, "f2": np.float16}[tex.dtype]).reshape(4, 4, 4)
            gpu = [float(x) for x in data[2, 2, :3]]
            if owner is not None:
                pool.free(owner)
        e = {"id": "e", "graph": g, "params": params, "sources": {}}
        kind, cpu = values.Values(render.Renderer(), e, g, 0).out(n, out)
        return gpu, ([cpu] * 3 if kind == K.FLOAT else list(cpu))

    def same(self, name, settings, out="", want=None):
        gpu, cpu = self.run_node(name, settings, out)
        for a, b in zip(gpu, cpu):
            self.assertAlmostEqual(a, b, delta=1e-3 * max(1.0, abs(b)), msg=f"{name} {settings} {out}: {gpu} / {cpu}")
        if want is not None:
            for a, b in zip(cpu, want):
                self.assertAlmostEqual(a, b, places=4, msg=f"{name} {settings} {out}")

    def test_two_points(self):
        ab = {"vector_a": [1.0, 2.0, 0.0], "vector_b": [4.0, 6.0, 0.0]}
        self.same("two_points", ab, "distance", [5.0] * 3)
        self.same("two_points", ab, "angle", [53.130102] * 3)
        self.same("two_points", ab, "direction", [0.6, 0.8, 0.0])
        up = {"vector_a": [0.0, 0.0, 0.0], "vector_b": [0.0, 3.0, 0.0]}
        self.same("two_points", up, "angle", [90.0] * 3)                      # (straight up: Y is up)
        self.same("two_points", {"vector_a": [0.0, 0.0, 0.0], "vector_b": [-2.0, 0.0, 0.0]}, "angle", [180.0] * 3)
        same = {"vector_a": [2.0, 2.0, 2.0], "vector_b": [2.0, 2.0, 2.0]}
        self.same("two_points", same, "direction", [0.0, 0.0, 0.0])
        self.same("two_points", same, "angle", [0.0] * 3)

    def test_coords(self):
        self.same("coords", {"way": "直角→極座標", "vec_in": [3.0, 4.0, 7.0]}, "vector", [53.130102, 5.0, 7.0])
        self.same("coords", {"way": "直角→極座標", "vec_in": [3.0, 4.0, 7.0]}, "first", [53.130102] * 3)
        self.same("coords", {"way": "直角→極座標", "vec_in": [3.0, 4.0, 7.0]}, "second", [5.0] * 3)
        self.same("coords", {"way": "極座標→直角", "vec_in": [90.0, 2.0, 0.0]}, "vector", [0.0, 2.0, 0.0])
        self.same("coords", {"way": "角度→方向", "vec_in": [180.0, 9.0, 9.0]}, "vector", [-1.0, 0.0, 0.0])
        self.same("coords", {"way": "方向→角度", "vec_in": [0.0, -5.0, 0.0]}, "first", [-90.0] * 3)
        self.same("coords", {"way": "方向→角度", "vec_in": [0.0, 0.0, 0.0]}, "first", [0.0] * 3)

    def test_curve_point(self):
        pts = {"point_a": [0.0, 0.0, 0.0], "point_b": [2.0, 4.0, 0.0], "point_c": [6.0, 4.0, 0.0], "point_d": [8.0, 0.0, 2.0]}
        self.same("curve_point", {"kind": "兩點直線", "where": 0.25, **pts}, "", [0.5, 1.0, 0.0])
        self.same("curve_point", {"kind": "兩點直線", "where": 1.5, **pts}, "", [3.0, 6.0, 0.0])        # (past the end)
        self.same("curve_point", {"kind": "二次貝茲", "where": 0.5, **pts}, "", [2.5, 3.0, 0.0])
        self.same("curve_point", {"kind": "三次貝茲", "where": 0.5, **pts}, "", [4.0, 3.0, 0.25])
        self.same("curve_point", {"kind": "三次貝茲", "where": 0.0, **pts}, "", [0.0, 0.0, 0.0])
        self.same("curve_point", {"kind": "三次貝茲", "where": 1.0, **pts}, "", [8.0, 0.0, 2.0])
        arc = {"kind": "圓弧", "point_a": [1.0, 1.0, 0.0], "radius": 2.0, "angle_from": 0.0, "angle_to": 180.0}
        self.same("curve_point", {**arc, "where": 0.5}, "", [1.0, 3.0, 0.0])
        self.same("curve_point", {**arc, "where": 1.0}, "", [-1.0, 1.0, 0.0])

    def test_linked_into_each_other_on_the_cpu_and_in_the_menus(self):
        g = ng.new_graph(path=True)
        e = {"id": "e1", "graph": g, "params": {}, "sources": {}}
        add = lambda name: ng.add_node(g, {"type": ng.FILTER, "ref": N + name})
        va, vb, tp, rot, cp, mv = add("vector"), add("vector"), add("two_points"), ng.add_node(g, {"type": ng.SOURCE, "kind": "vector", "op": "rotate"}), \
            add("curve_point"), ng.add_node(g, {"type": ng.SOURCE, "kind": "vector", "op": "move"})
        e["params"] = ng.default_params(g)
        e["params"].update({va + ".vector": [0.0, 0.0, 0.0], vb + ".vector": [0.0, 5.0, 0.0], cp + ".where": 0.5})
        ng.connect(g, va, tp, "src")
        ng.connect(g, vb, tp, "b")
        ng.connect(g, tp, rot, "param:angle", "angle")                       # (face the other point)
        ng.connect(g, va, cp, "a")
        ng.connect(g, vb, cp, "b")
        ng.connect(g, cp, mv, "param:offset")
        self.assertEqual(validate.errors(g), [])
        x = values.Values(render.Renderer(), e, g, 0)
        self.assertAlmostEqual(x.param(rot, "angle"), 90.0)
        self.assertEqual(x.param(mv, "offset"), [0.0, 2.5])
        for name in ("two_points", "coords", "curve_point"):
            self.assertIn(N + name, nodemenu.placed(nodemenu.ROOT))
            self.assertIn(N + name, nodemenu.placed(nodemenu.PATH_ROOT))


class StatsTests(unittest.TestCase):
    """多輸入統計: as many inputs as are added, the shader (every pixel) and the CPU alike; an input with nothing linked in does not count."""

    def test_the_shader_and_the_cpu_give_the_same(self):
        try:
            eng = fx.Engine()
        except fx.FilterError as exc:
            raise unittest.SkipTest(str(exc))
        g = ng.new_graph()
        st = ng.add_node(g, {"type": ng.FILTER, "ref": N + "stats"})
        params = ng.default_params(g)
        socks = ["src", "i2"] + [ng.add_item(g, params, st) for _ in range(3)]          # (five inputs; the fourth stays empty)
        self.assertEqual([s for s, _l in ng.sockets(g["nodes"][st])][:5], socks)
        numbers = (4.0, -1.5, 9.0, None, 2.5)
        for sock, x in zip(socks, numbers):
            if x is not None:
                v = ng.add_node(g, {"type": ng.FILTER, "ref": N + "value"})
                ng.connect(g, v, st, sock)
                params[v + ".value"] = x
        ng.connect(g, st, "output", "src")
        params.update({k: v for k, v in ng.default_params(g).items() if k not in params})
        self.assertEqual(validate.errors(g), [])
        pool = ng.Pool(eng)
        want = {"總和": 14.0, "平均": 3.5, "最大": 9.0, "最小": -1.5, "中位數": 3.25}
        e = {"id": "e", "graph": g, "params": params, "sources": {}}
        with eng.ctx:
            src = eng.ctx.texture((4, 4), 4, bytes(64))
            for how, value in want.items():
                params[st + ".how"] = how
                errors = []
                tex, owner = ng.evaluate(eng, g, params, src, 4, 4, pool.alloc, pool.free, errors=errors)
                self.assertEqual(errors, [], how)
                data = np.frombuffer(gpusync.read(tex), {"f4": np.float32, "f2": np.float16}[tex.dtype]).reshape(4, 4, 4)
                self.assertAlmostEqual(float(data[2, 2, 0]), value, places=3, msg=how)
                if owner is not None:
                    pool.free(owner)
                self.assertAlmostEqual(values.Values(render.Renderer(), e, g, 0).number(st), value, places=6, msg=how)
        self.assertEqual(values.stats("中位數", [3.0, 1.0, 2.0]), 2.0)
        self.assertEqual(values.stats("平均", []), 0.0)

    def test_pictures_are_worked_out_at_every_pixel(self):
        try:
            eng = fx.Engine()
        except fx.FilterError as exc:
            raise unittest.SkipTest(str(exc))
        g = ng.new_graph()
        st, grey = ng.add_node(g, {"type": ng.FILTER, "ref": N + "stats"}), ng.add_node(g, {"type": ng.FILTER, "ref": N + "value"})
        ng.connect(g, "input", st, "src")                                # (the clip's picture: left half white, right half black)
        ng.connect(g, grey, st, "i2")
        ng.connect(g, st, "output", "src")
        params = ng.default_params(g)
        params.update({st + ".how": "最大", grey + ".value": 0.5})
        pic = np.zeros((4, 4, 4), np.uint8)
        pic[..., 3] = 255
        pic[:, :2, :3] = 255
        pool = ng.Pool(eng)
        with eng.ctx:
            src = eng.ctx.texture((4, 4), 4, pic.tobytes())
            tex, owner = ng.evaluate(eng, g, params, src, 4, 4, pool.alloc, pool.free)
            out = ng.read_rgba8(tex).copy()
        self.assertEqual((int(out[1, 0, 0]), abs(int(out[1, 3, 0]) - 128) <= 1), (255, True))     # (the larger of the two, pixel by pixel)
        self.assertEqual(validate.output_shape(g, st), "field")
        self.assertIn(N + "stats", nodemenu.placed(nodemenu.ROOT))
        self.assertIn(N + "stats", nodemenu.placed(nodemenu.PATH_ROOT))


if __name__ == "__main__":
    unittest.main()
