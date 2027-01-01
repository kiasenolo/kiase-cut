import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kiasecut import edit, fx, nodegraph, userlib  # noqa: E402
from tests.test_edit import proj  # noqa: E402


class MergeEffects(unittest.TestCase):
    def test_chosen_effects_become_one_node_effect(self):
        p = proj()
        a = edit.add_effect(p, "c1", "builtin:invert")
        b = edit.add_effect(p, "c1", "builtin:blur")
        c = edit.add_effect(p, "c1", "builtin:invert")
        edit.set_effect_enabled(p, "c1", b["id"], False)
        merged = edit.merge_effects(p, "c1", [a["id"], b["id"]])
        effects = edit.find(p, "c1")[1]["effects"]
        self.assertEqual([e["id"] for e in effects], [merged["id"], c["id"]])      # (where the first was; the other stays)
        self.assertEqual(merged["filter"], fx.GRAPH)
        g = merged["graph"]
        chain = [l["to"] for l in g["links"]]
        self.assertEqual(len(g["nodes"]), 4)                                       # input, two filters, output
        self.assertEqual(chain[-1], "output")
        blur = next(n for n in g["nodes"].values() if n.get("ref") == "builtin:blur")
        self.assertTrue(blur["mute"])                                              # (a disabled one: a muted node)
        nid = next(k for k, n in g["nodes"].items() if n.get("ref") == "builtin:blur")
        for k, v in b["params"].items():
            self.assertEqual(merged["params"][nodegraph.param_key(nid, k)], v)
        self.assertFalse(nodegraph.has_loop(g))

    def test_path_effects_become_one(self):
        p = proj()
        c = edit.find(p, "c1")[1]
        made = [fx.new_effect(f"{fx.PATHFX}:{op}", f"e{i}") for i, op in enumerate(("wave", "round", "wave"))]
        c["effects"] = [*made[:2], fx.new_effect("builtin:invert", "v"), made[2]]
        made[0]["params"]["expose.amplitude"] = {"keys": [[0, 3.0, 0, 0, 0, 0], [1000, 7.0, 0, 0, 0, 0]]}
        made[2]["params"]["expose.amplitude"] = 42.0
        edit.set_effect_enabled(p, "c1", "e1", False)
        merged = edit.merge_effects(p, "c1", ["e0", "e1", "e2"])
        self.assertEqual([e["id"] for e in c["effects"]], [merged["id"], "v"])
        g = merged["graph"]
        ops = [k for k in nodegraph.ordered(g) if nodegraph.is_vecop(g["nodes"][k])]
        self.assertEqual([(g["nodes"][k]["op"], bool(g["nodes"][k].get("mute"))) for k in ops], [("wave", False), ("round", True), ("wave", False)])
        given = {(l["to"], l["socket"]): merged["params"][nodegraph.expose_key(l["out"])] for l in g["links"] if l.get("out")}
        self.assertEqual(given[ops[0], "param:amplitude"]["keys"][1][1], 7.0)
        self.assertEqual(given[ops[2], "param:amplitude"], 42.0)
        self.assertIsNone(nodegraph.single_op(merged))
        self.assertIsNotNone(edit.merge_problem(merged))
        with self.assertRaises(edit.EditError):
            c["effects"].append(fx.new_effect(f"{fx.PATHFX}:wave", "w"))
            edit.merge_effects(p, "c1", ["v", "w"])

    def test_one_whose_switch_has_keyframes_is_not_merged(self):
        p = proj()
        for e in (edit.add_effect(p, "c1", "builtin:invert"), fx.new_effect(f"{fx.PATHFX}:wave", "e")):
            self.assertIsNone(edit.merge_problem(e))
            e["on"] = {"keys": [[0, False], [1000, True]]}
            self.assertIsNotNone(edit.merge_problem(e))

    def test_one_with_something_bound_to_it_is_not_merged(self):
        p = proj()
        a, b = (edit.add_effect(p, "c1", "builtin:invert") for _ in range(2))
        c = edit.find(p, "c1")[1]
        c["expr"] = {f"fx:{b['id']}.amount": "time"}
        self.assertEqual([bool(edit.merge_problem(e, c)) for e in (a, b)], [False, True])
        with self.assertRaises(edit.EditError):
            edit.merge_effects(p, "c1", [a["id"], b["id"]])
        self.assertEqual(len(c["expr"]), 1)

    def test_a_shared_one_is_a_graph_when_it_is_not_shared_any_more(self):
        p = proj()
        c = edit.find(p, "c1")[1]
        c["effects"] = [fx.new_effect(f"{fx.PATHFX}:wave", "e")]
        vid = edit.vfx_from_effect(p, "c1", "e", "波")
        with tempfile.TemporaryDirectory() as folder:                          # (so is its 預設)
            with open(userlib.save_preset(folder, "波", c["effects"]), encoding="utf-8") as fh:
                self.assertTrue(json.load(fh)["effects"][0]["wired"])
        edit.delete_vfx_node(p, vid)
        self.assertEqual(edit.graph_effects(c), c["effects"])

    def test_which_path_effects_are_one_node_by_itself(self):
        one = lambda: fx.new_effect(f"{fx.PATHFX}:wave", "e")
        self.assertEqual(nodegraph.single_op(one())[0], "wave1")
        lace = next(k for k, _n, chain in fx.PATH_PRESETS if len(chain) == 1 and chain[0][0] not in nodegraph.HANDLED)
        self.assertIsNotNone(nodegraph.single_op(fx.new_effect(f"{fx.PATHFX}:@{lace}", "e")))           # (a preset of one node too)
        for broken in ({"graph": None}, {"graph": {}}, {"graph": {"nodes": {"a": {}}, "links": None}}):
            self.assertIsNone(nodegraph.single_op(dict(one(), **broken)))
        for op in ("movepoints", "freedistort", "@sketch"):                       # (handles in the preview, or more than one node)
            self.assertIsNone(nodegraph.single_op(fx.new_effect(f"{fx.PATHFX}:{op}", "e")), op)
        e = one()
        nodegraph.add_node(e["graph"], {"type": "source", "kind": "vector", "op": "round"}, 0, 0)        # (something was put into it)
        self.assertIsNone(nodegraph.single_op(e))
        self.assertIsNone(nodegraph.single_op(fx.new_effect(fx.PATHFX, "e")))
        self.assertIsNone(nodegraph.single_op(fx.new_effect("builtin:invert", "e")))

    def test_what_cannot_be_merged(self):
        p = proj()
        a = edit.add_effect(p, "c1", "builtin:invert")
        a["mix"] = 0.5
        self.assertIsNotNone(edit.merge_problem(a))
        with self.assertRaises(edit.EditError):
            edit.merge_effects(p, "c1", [a["id"]])


class VfxNodeDrag(unittest.TestCase):
    def test_a_merged_effect_can_be_a_vfx_node_and_be_dropped_as_a_filter_clip(self):
        p = proj()
        a = edit.add_effect(p, "c1", "builtin:invert")
        merged = edit.merge_effects(p, "c1", [a["id"]])
        vid = edit.vfx_from_effect(p, "c1", merged["id"], "我的")
        clip = edit.add_vfx_filter_clip(p, vid, 0)
        e = clip["effects"][0]
        self.assertEqual((e["vfx"], clip["type"], clip["name"]), (vid, "filter", "我的"))
        self.assertIs(e["graph"], p["vfx_nodes"][vid]["graph"])                  # (shared, not a copy)

    def test_the_drag_payload(self):
        from kiasecut.ui.vfxnodes import dropped_vfx
        self.assertEqual(dropped_vfx('{"vfx": "vn3"}'), "vn3")
        self.assertIsNone(dropped_vfx("builtin:blur"))
        self.assertIsNone(dropped_vfx('{"effect": {}, "clip": null}'))


if __name__ == "__main__":
    unittest.main()
