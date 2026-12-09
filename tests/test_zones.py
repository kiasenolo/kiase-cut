"""Zones (nodegraph/zones.py): Blender's Repeat and For Each Element zones for picture nodes, and the 隨機值 node."""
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


def zone(kind):
    g = ng.new_graph()
    g["links"] = []
    a, b = zones.add_zone(g, {"type": ng.FILTER, "ref": zones.REPEAT_IN if kind == "repeat" else zones.EACH_IN})
    g["links"].append({"from": "input", "to": a, "socket": "src"})
    g["links"].append({"from": b, "to": "output", "socket": "src"})
    return g, a, b


class DataTest(unittest.TestCase):
    def test_add_zone_pairs_and_links(self):
        g, a, b = zone("repeat")
        self.assertEqual(zones.partner(g, a), b)
        self.assertEqual(zones.partner(g, b), a)
        self.assertEqual(zones.zone_pairs(g), [(a, b)])

    def test_body_is_what_depends_on_the_input_and_feeds_the_output(self):
        g, a, b = zone("repeat")
        m = ng.add_node(g, {"type": ng.FILTER, "ref": "builtin:nodes/math"})
        v = ng.add_node(g, {"type": ng.FILTER, "ref": "builtin:nodes/value"})       # (feeds the zone, does not depend on it)
        g["links"] = [l for l in g["links"] if l["to"] != b]
        g["links"] += [{"from": a, "out": "image", "to": m, "socket": "src"}, {"from": v, "to": m, "socket": "b"},
                       {"from": m, "to": b, "socket": "src"}]
        self.assertEqual(zones.body(g, a, b), {m})

    def test_random_in_a_for_each_zone_takes_the_index_as_its_id(self):
        g, a, b = zone("each")
        r = ng.add_node(g, {"type": ng.FILTER, "ref": zones.RANDOM})
        m = ng.add_node(g, {"type": ng.FILTER, "ref": "builtin:nodes/math"})
        g["links"] = [l for l in g["links"] if l["to"] != b]
        g["links"] += [{"from": a, "out": "image", "to": m, "socket": "src"}, {"from": r, "to": m, "socket": "b"},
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
        for node in ({"type": ng.FILTER, "ref": zones.EACH_IN}, {"type": ng.SOURCE, "kind": "vector", "op": "loop_in"}):
            a = edit.add_graph_node(p, "c", eid, node)
            b = g()["nodes"][a]["pair"]
            self.assertEqual(zones.partner(g(), b), a)
            self.assertEqual(zones.zone_role(g()["nodes"][b])[1], "out")
            edit.remove_graph_node(p, "c", eid, b)
            self.assertNotIn(a, g()["nodes"])
            self.assertNotIn(b, g()["nodes"])

    def test_duplicating_a_zone_makes_a_zone_of_its_own(self):
        edit, p, eid, g = self.make()
        a = edit.add_graph_node(p, "c", eid, {"type": ng.FILTER, "ref": zones.REPEAT_IN})
        b = g()["nodes"][a]["pair"]
        a2, b2 = edit.duplicate_graph_nodes(p, "c", eid, [a, b])
        self.assertEqual((g()["nodes"][a2]["pair"], g()["nodes"][b2]["pair"]), (b2, a2))
        (lone,) = edit.duplicate_graph_nodes(p, "c", eid, [a])
        self.assertIsNone(zones.partner(g(), lone))
        self.assertEqual(zones.partner(g(), a), b)


class RunTest(unittest.TestCase):
    def test_repeat_zone_feeds_each_round_back(self):
        g, a, b = zone("repeat")
        m = ng.add_node(g, {"type": ng.FILTER, "ref": "builtin:nodes/math"})
        g["links"] = [l for l in g["links"] if l["to"] != b]
        g["links"] += [{"from": a, "out": "image", "to": m, "socket": "src"}, {"from": m, "to": b, "socket": "src"}]
        params = {**ng.default_params(g), a + ".count": 5, m + ".op": "相加", m + ".value": 0.1}
        out, errors = run(g, params)
        self.assertEqual(errors, [])
        self.assertAlmostEqual(out[4, 4, 0] / 255, 0.5, delta=0.01)          # (0 + 0.1 five times)

    def test_for_each_zone_stacks_every_copy_with_its_index(self):
        g, a, b = zone("each")
        m = ng.add_node(g, {"type": ng.FILTER, "ref": "builtin:nodes/math"})
        g["links"] = [l for l in g["links"] if l["to"] != b]
        g["links"] += [{"from": a, "out": "index", "to": m, "socket": "src"}, {"from": m, "to": b, "socket": "src"}]
        params = {**ng.default_params(g), a + ".count": 5, m + ".op": "相乘", m + ".value": 0.05, b + ".blend": "相加"}
        out, errors = run(g, params)
        self.assertEqual(errors, [])
        self.assertAlmostEqual(out[4, 4, 0] / 255, 0.5, delta=0.01)          # (0 + 0.05 + 0.1 + 0.15 + 0.2)

    def test_an_index_node_anywhere_in_the_zone_says_the_copy(self):
        g, a, b = zone("each")
        idx = ng.add_node(g, {"type": ng.FILTER, "ref": zones.INDEX})      # (linked to nothing of the zone's input)
        m = ng.add_node(g, {"type": ng.FILTER, "ref": "builtin:nodes/math"})
        g["links"] = [l for l in g["links"] if l["to"] != b]
        g["links"] += [{"from": idx, "out": "index", "to": m, "socket": "src"}, {"from": m, "to": b, "socket": "src"}]
        self.assertEqual(zones.body(g, a, b), {idx, m})
        params = {**ng.default_params(g), a + ".count": 5, m + ".op": "相乘", m + ".value": 0.05, b + ".blend": "相加"}
        out, errors = run(g, params)
        self.assertEqual(errors, [])
        self.assertAlmostEqual(out[4, 4, 0] / 255, 0.5, delta=0.01)          # (0 + 0.05 + 0.1 + 0.15 + 0.2, as from 第幾份)

    def test_zero_rounds_give_the_start(self):
        g, a, b = zone("repeat")
        params = {**ng.default_params(g), a + ".count": 0}
        out, errors = run(g, params, (200, 0, 0, 255))
        self.assertEqual(errors, [])
        self.assertEqual(int(out[4, 4, 0]), 200)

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
