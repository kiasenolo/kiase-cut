"""Zones (nodegraph/zones.py): the 迴圈區域 for picture nodes, the 索引 and 隨機值 nodes."""
import os
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from kiasecut import fx, nodegraph as ng  # noqa: E402
from kiasecut.nodegraph import kinds as K, validate, values, zones  # noqa: E402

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

    def test_an_old_loop_end_is_paired_quickly_however_the_links_branch(self):
        g = {"nodes": {"s": {"type": ng.SOURCE, "kind": "vector", "op": "line"}}, "links": []}
        prev = "s"
        for i in range(40):                                               # (2 ** 40 ways up: each node looked at once)
            a, b, c = f"a{i}", f"b{i}", f"c{i}"
            for n in (a, b, c):
                g["nodes"][n] = {"type": ng.SOURCE, "kind": "vector", "op": "add"}
            g["links"] += [{"from": prev, "to": a, "socket": "v1"}, {"from": prev, "to": b, "socket": "v1"},
                           {"from": a, "to": c, "socket": "v1"}, {"from": b, "to": c, "socket": "v2"}]
            prev = c
        g["nodes"]["end"] = {"type": ng.SOURCE, "kind": "vector", "op": "loop_out"}
        g["links"].append({"from": prev, "to": "end", "socket": "v1"})
        self.assertIsNone(zones.bracket_start(g, "end"))
        g["nodes"]["s"]["op"] = "loop_in"
        self.assertEqual(zones.bracket_start(g, "end"), "s")

    def test_many_rounds_of_the_previous_output_alone(self):
        g, a, b = zone()                                                  # (上一次的輸出 straight to the output: nothing, however many)
        g["links"] = [l for l in g["links"] if l["to"] != b] + [{"from": a, "out": "prev", "to": b, "socket": "src"}]
        flat, origin = zones.unroll(g, {**ng.default_params(g), a + ".count": 10 ** 7}, 0, {})
        self.assertFalse([l for l in flat["links"] if l["to"] == b])

    def test_random_value_matches_blender_hash(self):
        g = ng.new_graph()
        r = ng.add_node(g, {"type": ng.FILTER, "ref": zones.RANDOM})
        g["links"] = [{"from": r, "to": "output", "socket": "src"}]
        params = {**ng.default_params(g), r + ".id": 3, r + ".seed": 7}
        out, errors = run(g, params)
        self.assertEqual(errors, [])
        self.assertAlmostEqual(out[4, 4, 0] / 255, zones.random_float(7, 3), delta=0.01)


class SourcesInAZoneTest(unittest.TestCase):
    """What the renderer draws for a source node inside a picture zone - a path node, a shape - is the copy's: its rounds and the
    values read into its parameters (zones.as_copy), not the same picture every round."""

    def setUp(self):
        from PySide6.QtWidgets import QApplication
        self.app = QApplication.instance() or QApplication([])
        from kiasecut import edit, render
        from test_edit import proj
        self.edit, self.render = edit, render
        self.p = proj()
        self.eff = edit.add_effect(self.p, "c1", fx.GRAPH)
        self.out = next(n for n, d in self.eff["graph"]["nodes"].items() if d["type"] == ng.OUTPUT)
        self.eff["graph"]["links"] = []

    def add(self, node):
        return self.edit.add_graph_node(self.p, "c1", self.eff["id"], node)

    def link(self, a, b, sock, out=None):
        self.edit.connect_graph(self.p, "c1", self.eff["id"], a, b, sock, out)

    def square(self):
        sq = self.add({"type": "source", "kind": "shape", "asset": {"key": "shape.rect", "colors": ("#ffffff", "#000000")}})
        self.eff["sources"][sq].update(cx=0.0, cy=0.0, w=0.05, h=0.05)
        return sq

    def times(self, value, src, out=None):
        m = self.add({"type": ng.FILTER, "ref": "builtin:nodes/math"})
        self.eff["params"][ng.param_key(m, "op")] = "相乘"
        self.eff["params"][ng.param_key(m, "value")] = value
        self.link(src, m, "src", out)
        return m

    def zone_of(self, inner, count=3):
        """A 3-round zone: inner (a source) over 上一次的輸出, to the output."""
        a = self.add({"type": ng.FILTER, "ref": zones.LOOP_IN})
        b = self.eff["graph"]["nodes"][a]["pair"]
        self.eff["params"][ng.param_key(a, "count")] = count
        self.eff["graph"]["links"] = [l for l in self.eff["graph"]["links"] if l["to"] != b]
        ov = self.add({"type": ng.FILTER, "ref": "builtin:nodes/alpha_over"})
        self.link(a, ov, "src", "prev")
        self.link(inner, ov, ng.sockets(self.eff["graph"]["nodes"][ov])[1][0])
        self.link(ov, b, "src")
        self.link(b, self.out, "src")
        return a

    def columns(self):
        """The x ranges (of a 192 x 108 picture of the 1920 x 1080 frame) with something drawn."""
        from PySide6.QtGui import QTransform
        r = self.render.Renderer()
        eng = r.engine()
        if eng is None:
            raise unittest.SkipTest("no GPU engine")
        got = r.graph_effect(eng, self.eff, np.zeros((108, 192, 4), np.uint8), 0, 1000000, 30.0, (1920, 1080),
                             QTransform(0.1, 0, 0, 0.1, 96, 54), 0.1)
        self.assertEqual(r.errors, [])
        xs = np.nonzero((got[..., 3] > 128).any(axis=0))[0]
        runs = []
        for x in xs:
            if runs and x == runs[-1][1] + 1:
                runs[-1][1] = int(x)
            else:
                runs.append([int(x), int(x)])
        return [tuple(r) for r in runs]

    def path_move(self, by):
        mv = self.add({"type": "source", "kind": "vector", "op": "move"})
        self.link(self.square(), mv, "v1")
        self.link(by, mv, ng.PARAM + "offset")
        return mv

    def test_a_path_node_reads_the_index_of_the_round(self):
        idx = self.add({"type": ng.FILTER, "ref": zones.INDEX})
        self.zone_of(self.path_move(self.times(150.0, idx, "index")))
        self.assertEqual(self.columns(), [(91, 100), (106, 115), (121, 130)])       # (moved 0, 150, 300 px)

    def test_a_path_node_reads_the_zone_inputs_round(self):
        mv = self.add({"type": "source", "kind": "vector", "op": "move"})
        a = self.zone_of(mv)
        self.link(self.square(), mv, "v1")
        self.link(self.times(150.0, a, "index"), mv, ng.PARAM + "offset")
        self.assertEqual(self.columns(), [(91, 100), (106, 115), (121, 130)])

    def test_a_shape_reads_the_index_of_the_round(self):
        sq = self.square()
        idx = self.add({"type": ng.FILTER, "ref": zones.INDEX})
        self.link(self.times(0.2, idx, "index"), sq, ng.PARAM + "cx")
        self.zone_of(sq)
        cols = self.columns()
        self.assertEqual(len(cols), 3, cols)                                        # (three squares, apart)

    def test_a_path_zone_inside_a_node_effect(self):
        vec = lambda op: self.add({"type": "source", "kind": "vector", "op": op})
        s = vec("for_in")
        e = self.eff["graph"]["nodes"][s]["pair"]
        mv, both = vec("move"), vec("add")
        self.eff["params"][ng.param_key(s, "count")] = 3
        self.link(self.square(), s, "v1")
        self.link(s, mv, "v1")
        self.link(self.times(150.0, s, "index"), mv, ng.PARAM + "offset")
        self.link(s, both, "v1", "prev")
        self.link(mv, both, "v2")
        self.link(both, e, "v1")
        self.link(e, self.out, "src")
        self.assertEqual(self.columns(), [(91, 100), (106, 115), (121, 130)])

    def test_a_bend_keeps_the_previous_output_of_a_path_zone(self):
        vec = lambda op: self.add({"type": "source", "kind": "vector", "op": op})
        s = vec("for_in")
        e = self.eff["graph"]["nodes"][s]["pair"]
        mv, both, bend = vec("move"), vec("add"), self.add({"type": ng.REROUTE})
        self.eff["params"][ng.param_key(s, "count")] = 3
        self.link(self.square(), s, "v1")
        self.link(s, mv, "v1")
        self.link(self.times(150.0, s, "index"), mv, ng.PARAM + "offset")
        self.link(s, bend, "src", "prev")                                           # (the previous output, through a bend)
        self.link(bend, both, "v1")
        self.link(mv, both, "v2")
        self.link(both, e, "v1")
        self.link(e, self.out, "src")
        self.assertEqual(self.columns(), [(91, 100), (106, 115), (121, 130)])

    def test_the_one_zone_carries_outlines_too(self):
        """The 迴圈區域 of the VFX nodes with outlines going round in it: the renderer runs it round by round, as a path zone."""
        vec = lambda op: self.add({"type": "source", "kind": "vector", "op": op})
        s = self.add({"type": ng.FILTER, "ref": zones.LOOP_IN})
        e = self.eff["graph"]["nodes"][s]["pair"]
        mv, both = vec("move"), vec("add")
        self.eff["params"][ng.param_key(s, "count")] = 3
        self.link(self.square(), s, "src")
        self.link(s, mv, "v1", "element")
        self.link(self.times(150.0, s, "index"), mv, ng.PARAM + "offset")
        self.link(s, both, "v1", "prev")
        self.link(mv, both, "v2")
        self.link(both, e, "src")
        self.link(e, self.out, "src")                                               # (its outlines drawn: a picture)
        self.assertEqual(validate.errors(self.eff["graph"]), [])
        self.assertEqual(self.columns(), [(91, 100), (106, 115), (121, 130)])
        tail = vec("move")                                                          # (and read as outlines by a path node after it)
        self.eff["params"][ng.param_key(tail, "offset")] = [150.0, 0.0]
        self.link(e, tail, "v1")
        self.link(tail, self.out, "src")
        self.assertEqual(self.columns(), [(106, 115), (121, 130), (136, 145)])


class ValueZoneTest(unittest.TestCase):
    """The same zone with a value going round in it - a number, words, a list: worked out on the CPU round by round (values.py),
    and the same when the evaluator of pictures has unrolled it."""

    def setUp(self):
        from PySide6.QtWidgets import QApplication
        self.app = QApplication.instance() or QApplication([])
        from kiasecut import render
        self.g = ng.new_graph(path=True)
        self.e = {"id": "e1", "graph": self.g, "params": {}, "sources": {}}
        self.r = render.Renderer()
        self.a, self.b = zones.add_zone(self.g, {"type": ng.FILTER, "ref": zones.LOOP_IN})
        self.g["links"] = [l for l in self.g["links"] if l["to"] != self.b]

    def add(self, name=None, **node):
        nid = ng.add_node(self.g, {"type": ng.FILTER, "ref": "builtin:nodes/" + name} if name else node)
        self.e["params"].update({k: v for k, v in ng.default_params(self.g).items() if k not in self.e["params"]})
        return nid

    def both(self, nid, out=""):
        """What output `out` of node nid gives: asked of the graph as it is, and of the graph unrolled - the same."""
        flat = ng.flatten(self.g)
        one = values.Values(self.r, self.e, flat, 0, (1920, 1080), 30.0).out(nid, out)
        params = dict(self.e["params"])
        rolled, _origin = zones.unroll(flat, params, 0, {})
        two = values.Values(None, {**self.e, "params": params}, rolled, 0, (1920, 1080), 30.0).out(nid, out)
        self.assertEqual(one, two)
        return one

    def test_words_grow_every_round(self):
        word, join = self.add(type=ng.STRING, value="ab"), self.add("str_join")
        self.e["params"][ng.param_key(self.a, "count")] = 3
        ng.connect(self.g, word, self.a, "src")
        ng.connect(self.g, self.a, join, "src", "prev")                             # (上一次的輸出: nothing in the first round)
        ng.connect(self.g, self.a, join, "i2", "element")
        ng.connect(self.g, join, self.b, "src")
        self.assertEqual(self.both(self.b), (K.STRING, "ababab"))
        self.assertEqual(validate.errors(self.g), [])
        rd = validate.reader(self.g)
        self.assertEqual([rd.source(n, o)[1].kind for n, o in ((self.a, "element"), (self.a, "prev"), (self.b, ""))], [K.STRING] * 3)
        self.assertTrue(rd.single(self.b, ""))
        text = self.add(type=ng.SOURCE, kind="text")                                # (a text node writes them)
        ng.connect(self.g, self.b, text, ng.TEXT_SOCKET)
        self.assertEqual(ng.text_of(self.g["nodes"][text], text, self.e["params"], 0, graph=self.g)["content"], "ababab")
        self.e["params"][ng.param_key(self.a, "count")] = 0                         # (no round: nothing)
        self.assertIsNone(self.both(self.b))

    def test_a_number_starts_at_the_sockets_own_value(self):
        add = self.add("math")
        self.e["params"].update({ng.param_key(self.a, "count"): 4, ng.param_key(add, "value_a"): 10.0, ng.param_key(add, "value"): 0.0})
        ng.connect(self.g, self.a, add, "src", "prev")                              # (the first round reads A's own 10)
        ng.connect(self.g, self.a, add, ng.PARAM + "value", "index")
        ng.connect(self.g, add, self.b, "src")
        self.assertEqual(self.both(self.b), (K.FLOAT, 10.0 + 0 + 1 + 2 + 3))
        after = self.add("math")                                                    # (read after the zone, by any node)
        self.e["params"][ng.param_key(after, "value")] = 1.0
        ng.connect(self.g, self.b, after, "src")
        self.assertEqual(self.both(after), (K.FLOAT, 17.0))

    def test_a_zone_inside_a_zone(self):
        a2, b2 = zones.add_zone(self.g, {"type": ng.FILTER, "ref": zones.LOOP_IN})
        self.g["links"] = [l for l in self.g["links"] if l["to"] != b2]
        inner, outer = self.add("math"), self.add("math")
        self.e["params"].update({ng.param_key(self.a, "count"): 3, ng.param_key(a2, "count"): 2, ng.param_key(inner, "value"): 1.0,
                                 ng.param_key(inner, "value_a"): 0.0, ng.param_key(outer, "value_a"): 0.0})
        ng.connect(self.g, a2, inner, "src", "prev")                                # (inner: 1 + 1 = 2 every time)
        ng.connect(self.g, inner, b2, "src")
        ng.connect(self.g, self.a, outer, "src", "prev")                            # (outer: 2 added three times)
        ng.connect(self.g, b2, outer, ng.PARAM + "value")
        ng.connect(self.g, outer, self.b, "src")
        ng.connect(self.g, self.a, a2, "src", "element")                            # (so the inner zone is inside the outer one)
        self.assertEqual(self.both(self.b), (K.FLOAT, 6.0))

    def test_a_wrong_kind_through_the_zone_is_a_wrong_link(self):
        word, text = self.add(type=ng.STRING, value="x"), self.add(type=ng.SOURCE, kind="text")
        ng.connect(self.g, word, self.a, "src")
        ng.connect(self.g, self.a, self.b, "src", "element")
        ng.connect(self.g, self.b, text, ng.FONT_SOCKET)                            # (words into a font: no row in the table)
        self.assertEqual([p.link[2:] for p in validate.errors(self.g)], [(text, ng.FONT_SOCKET)])
        ng.connect(self.g, self.b, text, ng.TEXT_SOCKET)
        self.g["links"] = [l for l in self.g["links"] if l["socket"] != ng.FONT_SOCKET]
        self.assertEqual(validate.errors(self.g), [])

    def test_the_path_menu_and_the_vfx_menu_add_the_same_zone(self):
        from kiasecut import nodemenu

        def zone_items(items):
            for it in items:
                if isinstance(it, tuple) and it[0] == "menu":
                    yield from zone_items(it[2])
                elif isinstance(it, tuple) and "迴圈區域" in str(it[1]):
                    yield it
        got = [it[2] for root in (nodemenu.ROOT, nodemenu.PATH_ROOT) for it in zone_items(root)]
        self.assertGreaterEqual(len(got), 2)
        self.assertTrue(all(n == {"type": ng.FILTER, "ref": zones.LOOP_IN} for n in got), got)


if __name__ == "__main__":
    unittest.main()
