"""Zones (nodegraph/zones.py): the 迴圈區域 for picture nodes, the 索引 and 隨機值 nodes."""
import os
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kiasecut import fx, nodegraph as ng  # noqa: E402
from kiasecut.nodegraph import zones  # noqa: E402

W = H = 8


def engine():
    try:
        return fx.Engine()
    except fx.FilterError as exc:
        raise unittest.SkipTest(str(exc))


def run(g, params, rgba=(0, 0, 0, 255)):
    eng = engine()
    pool = ng.Pool(eng)
    with eng.ctx:
        arr = np.tile(np.array(rgba, np.uint8), (H, W, 1))
        src = eng.ctx.texture((W, H), 4, arr.tobytes())
        errors = []
        tex, owner = ng.evaluate(eng, g, params, src, W, H, pool.alloc, pool.free, errors=errors)
        out = ng.read_rgba8(tex).copy()
        if owner is not None:
            pool.free(owner)
    return out, errors


def zone(kind="loop"):
    g = ng.new_graph()
    g["links"] = []
    a, b = zones.add_zone(g, {"type": ng.FILTER, "ref": zones.LOOP_IN})
    g["links"].append({"from": "input", "to": a, "socket": "src"})
    g["links"].append({"from": b, "to": "output", "socket": "src"})
    return g, a, b


class DataTest(unittest.TestCase):
    def test_add_zone_pairs_and_links(self):
        g, a, b = zone()
        self.assertEqual(zones.partner(g, a), b)
        self.assertEqual(zones.partner(g, b), a)
        self.assertEqual(zones.zone_pairs(g), [(a, b)])

    def test_body_is_what_depends_on_the_input_and_feeds_the_output(self):
        g, a, b = zone()
        m = ng.add_node(g, {"type": ng.FILTER, "ref": "builtin:nodes/math"})
        v = ng.add_node(g, {"type": ng.FILTER, "ref": "builtin:nodes/value"})       # (feeds the zone, does not depend on it)
        g["links"] = [l for l in g["links"] if l["to"] != b]
        g["links"] += [{"from": a, "out": "element", "to": m, "socket": "src"}, {"from": v, "to": m, "socket": "b"},
                       {"from": m, "to": b, "socket": "src"}]
        self.assertEqual(zones.body(g, a, b), {m})

    def test_random_in_a_for_each_zone_takes_the_index_as_its_id(self):
        g, a, b = zone()
        r = ng.add_node(g, {"type": ng.FILTER, "ref": zones.RANDOM})
        m = ng.add_node(g, {"type": ng.FILTER, "ref": "builtin:nodes/math"})
        g["links"] = [l for l in g["links"] if l["to"] != b]
        g["links"] += [{"from": a, "out": "element", "to": m, "socket": "src"}, {"from": r, "to": m, "socket": "b"},
                       {"from": m, "to": b, "socket": "src"}]
        self.assertEqual(zones.body(g, a, b), {m, r})
        params = {a + ".count": 4}
        flat, origin = zones.unroll(g, params, 0, {})
        ids = sorted(params[c + ".id"] for c, o in origin.items() if o == r)
        self.assertEqual(ids, [0, 1, 2, 3])
        self.assertFalse(any(zones.zone_role(n) for n in flat["nodes"].values()))


class EditTest(unittest.TestCase):
    def make(self):
        from kiasecut import edit, project
        p = project.new(320, 180, 30)
        p["tracks"].append({"id": "v", "kind": "video", "name": "V", "clips": [
            {"id": "c", "type": "image", "name": "g", "start_us": 0, "duration_us": 1_000_000, "source_start_us": 0,
             "media": {"path": "g.png", "width": 320, "height": 180},
             "transform": {"x": 0.0, "y": 0.0, "scale": 1.0, "rotation": 0.0, "opacity": 1.0}}]})
        eid = edit.add_effect(p, "c", fx.GRAPH)["id"]
        return edit, p, eid, lambda: edit.graph_of(p, "c", eid)

    def test_adding_a_zone_input_brings_its_output_and_removing_one_removes_both(self):
        edit, p, eid, g = self.make()
        for node in ({"type": ng.FILTER, "ref": zones.LOOP_IN}, {"type": ng.SOURCE, "kind": "vector", "op": "for_in"}):
            a = edit.add_graph_node(p, "c", eid, node)
            b = g()["nodes"][a]["pair"]
            self.assertEqual(zones.partner(g(), b), a)
            self.assertEqual(zones.zone_role(g()["nodes"][b])[1], "out")
            edit.remove_graph_node(p, "c", eid, b)
            self.assertNotIn(a, g()["nodes"])
            self.assertNotIn(b, g()["nodes"])

    def test_duplicating_a_zone_makes_a_zone_of_its_own(self):
        edit, p, eid, g = self.make()
        a = edit.add_graph_node(p, "c", eid, {"type": ng.FILTER, "ref": zones.LOOP_IN})
        b = g()["nodes"][a]["pair"]
        a2, b2 = edit.duplicate_graph_nodes(p, "c", eid, [a, b])
        self.assertEqual((g()["nodes"][a2]["pair"], g()["nodes"][b2]["pair"]), (b2, a2))
        (lone,) = edit.duplicate_graph_nodes(p, "c", eid, [a])
        self.assertIsNone(zones.partner(g(), lone))
        self.assertEqual(zones.partner(g(), a), b)


class RunTest(unittest.TestCase):
    def add_then(self, g, a, b, index_from=None):
        """Inside zone (a, b): 上一次的輸出 + 第幾次 x 0.05 (index_from: (node, output) giving the round instead of the zone input)."""
        times = ng.add_node(g, {"type": ng.FILTER, "ref": "builtin:nodes/math"})
        plus = ng.add_node(g, {"type": ng.FILTER, "ref": "builtin:nodes/math"})
        src, out = index_from or (a, "index")
        g["links"] = [l for l in g["links"] if l["to"] != b]
        g["links"] += [{"from": src, "out": out, "to": times, "socket": "src"},
                       {"from": a, "out": "prev", "to": plus, "socket": "src"}, {"from": times, "to": plus, "socket": "b"},
                       {"from": plus, "to": b, "socket": "src"}]
        return {times + ".op": "相乘", times + ".value": 0.05, plus + ".op": "相加", plus + ".value_a": 0.0}

    def test_the_previous_output_and_the_round_add_up(self):
        g, a, b = zone()
        params = {**ng.default_params(g), a + ".count": 5, **self.add_then(g, a, b)}
        out, errors = run(g, params)
        self.assertEqual(errors, [])
        self.assertAlmostEqual(out[4, 4, 0] / 255, 0.5, delta=0.01)          # (0 + 0.05 + 0.1 + 0.15 + 0.2)

    def test_an_index_node_anywhere_in_the_zone_says_the_round(self):
        g, a, b = zone()
        idx = ng.add_node(g, {"type": ng.FILTER, "ref": zones.INDEX})      # (linked to nothing of the zone's input)
        params = {**ng.default_params(g), a + ".count": 5, **self.add_then(g, a, b, (idx, "index"))}
        self.assertIn(idx, zones.body(g, a, b))
        out, errors = run(g, params)
        self.assertEqual(errors, [])
        self.assertAlmostEqual(out[4, 4, 0] / 255, 0.5, delta=0.01)

    def test_the_input_is_the_same_every_round(self):
        g, a, b = zone()                                                  # (輸入 straight to the output: the input, whatever the rounds)
        params = {**ng.default_params(g), a + ".count": 7}
        out, errors = run(g, params, (200, 0, 0, 255))
        self.assertEqual(errors, [])
        self.assertEqual(int(out[4, 4, 0]), 200)

    def test_zero_rounds_give_nothing(self):
        g, a, b = zone()
        params = {**ng.default_params(g), a + ".count": 0}
        out, errors = run(g, params, (200, 0, 0, 255))
        self.assertEqual(errors, [])
        self.assertEqual(int(out[4, 4, 3]), 0)

    def test_random_value_matches_blender_hash(self):
        g = ng.new_graph()
        r = ng.add_node(g, {"type": ng.FILTER, "ref": zones.RANDOM})
        g["links"] = [{"from": r, "to": "output", "socket": "src"}]
        params = {**ng.default_params(g), r + ".id": 3, r + ".seed": 7}
        out, errors = run(g, params)
        self.assertEqual(errors, [])
        self.assertAlmostEqual(out[4, 4, 0] / 255, zones.random_float(7, 3), delta=0.01)


if __name__ == "__main__":
    unittest.main()
