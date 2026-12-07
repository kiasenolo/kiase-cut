"""A node group is a VFX Node: a tree with an ID that every group node pointing at it shares (Blender's node-group data-block);
Make Single User copies it. See design/vfx-node-datablock.md."""
import copy
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from kiasecut import edit, fx, nodegraph as ng, project, vfxtree  # noqa: E402
from test_edit import proj  # noqa: E402

MATH = {"type": "filter", "ref": "builtin:nodes/math"}


def effect_with_group(p, h, cid="c1", label="G"):
    """A node effect Input → [Math in a group] → Output; returns (effect, group id, member id)."""
    e = edit.add_effect(p, cid, fx.GRAPH)
    eid = e["id"]
    a = h.do("a", edit.add_graph_node, cid, eid, MATH, 100, 0)
    h.do("l", edit.connect_graph, cid, eid, "input", a, "src")
    h.do("l", edit.connect_graph, cid, eid, a, "output", "src")
    gid = h.do("g", edit.group_graph_nodes, cid, eid, [a], label)
    return e, gid, a


def old_form(p, cid="c1"):
    """The same, as projects were saved before version 10: a group whose members sit in the graph, no tree."""
    e = edit.add_effect(p, cid, fx.GRAPH)
    g = e["graph"]
    a = ng.add_node(g, dict(MATH), 100, 0)
    g["links"] = [{"from": "input", "to": a, "socket": "src"}, {"from": a, "to": "output", "socket": "src"}]
    e["params"].update({ng.param_key(a, k): v for k, v in fx.default_params(fx.for_node(g["nodes"][a])).items()})
    gid = ng.make_group(g, [a], "舊群組")
    return e, gid, a


class Conversion(unittest.TestCase):
    def test_an_old_group_becomes_a_vfx_node_when_the_project_is_loaded(self):
        p = proj()
        e, gid, a = old_form(p)
        self.assertNotIn("vfx", e["graph"]["nodes"][gid])
        before = ng.flatten(copy.deepcopy(e["graph"]))
        q = project.normalize(json.loads(json.dumps(project.detached(p))))
        e2 = edit.find(q, "c1")[1]["effects"][0]
        vid = e2["graph"]["nodes"][gid]["vfx"]
        rec = q["vfx_nodes"][vid]
        self.assertEqual((rec["name"], rec["group"]), ("舊群組", True))
        self.assertIn(a, rec["graph"]["nodes"])
        self.assertEqual(ng.flatten(e2["graph"])["links"], before["links"])         # (evaluates as it did)
        self.assertEqual(q["version"], project.VERSION)
        self.assertEqual(project.dumps(q), project.dumps(project.normalize(json.loads(project.dumps(q)))))   # (one way, and stable)

    def test_nested_groups_and_groups_in_shared_vfx_nodes_convert(self):
        p = proj()
        e, gid, a = old_form(p)
        g = e["graph"]
        b = ng.add_node(g, {**MATH, "group": gid}, 150, 0)
        inner = ng.make_group(g, [b], "裡面")
        self.assertEqual(g["nodes"][inner]["group"], gid)
        vid = edit.vfx_from_effect(p, "c1", e["id"], "共用")
        q = project.normalize(json.loads(json.dumps(project.detached(p))))
        recs = q["vfx_nodes"]
        self.assertEqual(sorted(m["name"] for m in recs.values() if m.get("group")), ["舊群組", "裡面"])
        outer = next(m for m in recs.values() if m.get("name") == "舊群組")
        self.assertTrue(any(vfxtree.is_bound(n) for n in outer["graph"]["nodes"].values()))   # (the outer tree points at the inner one)
        self.assertNotIn("group", recs[vid])                                              # (the shared VFX Node itself keeps its form)
        self.assertEqual(len([i for i in recs[vid]["graph"]["nodes"] if recs[vid]["graph"]["nodes"][i]["type"] == "group"]), 2)

    def test_a_group_with_a_parameter_input_node_stays_a_local_group(self):
        p = proj()
        e, gid, a = old_form(p)
        g = e["graph"]
        pn = ng.add_node(g, {"type": ng.PARAMS, "group": gid}, 0, 0)
        q = project.normalize(json.loads(json.dumps(project.detached(p))))
        n = edit.find(q, "c1")[1]["effects"][0]["graph"]["nodes"][gid]
        self.assertNotIn("vfx", n)
        self.assertEqual(q["vfx_nodes"], {})


class Sharing(unittest.TestCase):
    def setUp(self):
        self.p = proj()
        self.h = edit.History(self.p)
        self.e, self.gid, self.a = effect_with_group(self.p, self.h)
        self.eid = self.e["id"]
        self.vid = self.e["graph"]["nodes"][self.gid]["vfx"]

    def eff(self):
        """The effect as it is now (an edit that fails puts the project back: the objects are new)."""
        return edit.find(self.p, "c1")[1]["effects"][0]

    def copy_group(self):
        pack = edit.pack_graph_nodes(self.p, "c1", self.eid, [self.gid])
        return self.h.do("paste", edit.paste_graph_nodes, "c1", self.eid, pack, 300, 0)[0]

    def test_ctrl_g_makes_a_tree_the_group_node_only_points_at(self):
        rec = self.p["vfx_nodes"][self.vid]
        self.assertEqual((rec["name"], rec["group"]), ("G", True))
        self.assertEqual(list(rec["graph"]["nodes"]), [self.a])
        self.assertEqual(vfxtree.users(self.p), {self.vid: 1})
        stored = json.loads(project.dumps(self.p))
        node = edit.find(stored, "c1")[1]["effects"][0]["graph"]["nodes"][self.gid] if False else \
            stored["compounds"]["tl1"]["tracks"][0]["clips"][0]["effects"][0]["graph"]["nodes"]
        self.assertEqual(node[self.gid]["vfx"], self.vid)
        self.assertNotIn(self.a, node)                                                   # (the members are the tree's alone)

    def test_a_copy_shares_the_tree_and_an_edit_inside_reaches_every_user(self):
        g2 = self.copy_group()
        self.assertEqual(self.e["graph"]["nodes"][g2]["vfx"], self.vid)
        self.assertEqual(vfxtree.users(self.p), {self.vid: 2})
        self.assertEqual(len(self.p["vfx_nodes"]), 1)
        b = self.h.do("in", edit.add_graph_node, "c1", self.eid, {**MATH, "group": self.gid}, 150, 0)
        nodes = self.e["graph"]["nodes"]
        self.assertEqual(sum(1 for i in nodes if i.endswith("/" + b.split("/")[-1])), 2)   # (in both)
        self.assertIn(b.split("/")[-1], self.p["vfx_nodes"][self.vid]["graph"]["nodes"])
        key = [k for k in self.e["params"] if k.startswith(g2 + "/") and k.endswith(".op")][0]
        self.assertTrue(key)

    def test_a_value_inside_is_the_trees_and_shared(self):
        g2 = self.copy_group()
        key1 = ng.param_key(self.a, "value")
        self.h.do("set", edit.set_param, self.p, "c1", "fx:" + self.eid, key1, 0.9) if False else None
        edit.set_param(self.p, "c1", "fx:" + self.eid, key1, 0.9)
        self.h.do("touch", edit.add_graph_node, "c1", self.eid, {"type": "reroute"}, 0, 0)       # (an edit that goes through the effect)
        self.assertEqual(self.e["params"][g2 + "/" + self.a + ".value"], 0.9)

    def test_an_interface_value_is_each_instances_own(self):
        g2 = self.copy_group()
        name = self.h.do("port", edit.group_port, "c1", self.eid, self.gid, self.a, socket="param:value_a")
        k1, k2 = ng.param_key(self.a, "value_a"), g2 + "/" + self.a + ".value_a"
        self.assertIn(name, [i["name"] for i in self.e["graph"]["nodes"][g2]["inputs"]])      # (the other instance has the socket too)
        self.e["params"][k1] = 0.1
        self.e["params"][k2] = 0.7
        self.h.do("touch", edit.add_graph_node, "c1", self.eid, {"type": "reroute"}, 0, 0)
        self.assertEqual((self.e["params"][k1], self.e["params"][k2]), (0.1, 0.7))
        q = project.normalize(json.loads(project.dumps(self.p)))
        e2 = edit.find(q, "c1")[1]["effects"][0]
        self.assertEqual((e2["params"][self.gid + "/" + self.a + ".value_a"], e2["params"][k2]), (0.1, 0.7))   # (kept through saving)

    def test_make_single_user_copies_the_tree_for_this_node_only(self):
        g2 = self.copy_group()
        new = self.h.do("single", edit.single_user_group, "c1", self.eid, g2)
        self.assertNotEqual(new, self.vid)
        self.assertEqual(self.p["vfx_nodes"][new]["name"], "G.001")
        self.assertEqual(self.e["graph"]["nodes"][g2]["vfx"], new)
        self.assertEqual(self.e["graph"]["nodes"][self.gid]["vfx"], self.vid)
        self.assertEqual(vfxtree.users(self.p), {self.vid: 1, new: 1})
        self.assertEqual(self.p["vfx_nodes"][new]["graph"], self.p["vfx_nodes"][self.vid]["graph"])
        self.assertIsNot(self.p["vfx_nodes"][new]["graph"], self.p["vfx_nodes"][self.vid]["graph"])
        self.h.do("in", edit.add_graph_node, "c1", self.eid, {**MATH, "group": g2}, 150, 0)    # (changes only the copy)
        self.assertEqual(len(self.p["vfx_nodes"][self.vid]["graph"]["nodes"]), 1)
        self.assertEqual(len(self.p["vfx_nodes"][new]["graph"]["nodes"]), 2)
        self.h.undo()
        self.h.undo()
        self.assertEqual(self.eff()["graph"]["nodes"][g2]["vfx"], self.vid)
        self.assertEqual(list(self.p["vfx_nodes"]), [self.vid])

    def test_copying_the_clip_shares_the_tree_and_deleting_the_last_use_keeps_it(self):
        copied = self.h.do("copy", edit.put_effect, "c2", copy.deepcopy(self.e))
        self.assertEqual(vfxtree.users(self.p), {self.vid: 2})
        self.h.do("rm", edit.remove_graph_node, "c1", self.eid, self.gid)
        self.h.do("rm", edit.remove_graph_node, "c2", copied["id"], self.gid)
        self.assertEqual(vfxtree.users(self.p), {})
        self.assertIn(self.vid, self.p["vfx_nodes"])                                         # (the data-block stays in the list)

    def test_a_tree_cannot_hold_itself(self):
        self.h.do("in", edit.add_graph_node, "c1", self.eid, {**MATH, "group": self.gid}, 150, 0)
        with self.assertRaises(edit.EditError):
            self.h.do("self", edit.add_vfx_group, "c1", self.eid, self.vid, 0, 0, self.gid)
        other = self.copy_group()
        outer = self.h.do("g", edit.group_graph_nodes, "c1", self.eid, [other], "外")
        ovid = self.eff()["graph"]["nodes"][outer]["vfx"]
        with self.assertRaises(edit.EditError):                                              # (nor through another tree)
            self.h.do("loop", edit.add_vfx_group, "c1", self.eid, ovid, 0, 0, self.gid)

    def test_nested_groups_share_and_save(self):
        outer = self.h.do("g", edit.group_graph_nodes, "c1", self.eid, [self.gid], "外")
        ovid = self.e["graph"]["nodes"][outer]["vfx"]
        self.assertEqual(self.p["vfx_nodes"][ovid]["graph"]["nodes"][self.gid]["vfx"], self.vid)
        self.assertNotIn(self.a, self.p["vfx_nodes"][ovid]["graph"]["nodes"])               # (the inner members are the inner tree's)
        q = project.normalize(json.loads(project.dumps(self.p)))
        e2 = edit.find(q, "c1")[1]["effects"][0]
        self.assertTrue(any(n.get("vfx") == self.vid for n in e2["graph"]["nodes"].values()))
        self.assertTrue(any(i.endswith("/" + self.a) for i in e2["graph"]["nodes"]))
        self.assertIsNone(ng.check(e2["graph"]))

    def test_deleting_the_vfx_node_leaves_the_groups_in_place(self):
        self.h.do("del", edit.delete_vfx_node, self.vid)
        self.assertEqual(self.p["vfx_nodes"], {})
        self.assertNotIn("vfx", self.e["graph"]["nodes"][self.gid])
        self.assertIn(self.a, self.e["graph"]["nodes"])

    def test_a_vfx_node_group_can_be_used_as_an_effect(self):
        e = edit.add_vfx_effect(self.p, "c2", self.vid)
        self.assertNotIn("vfx", e)
        self.assertIsNone(ng.check(e["graph"]))
        self.assertEqual(vfxtree.users(self.p), {self.vid: 2})

    def test_pasting_into_a_project_that_lacks_or_differs(self):
        pack = edit.pack_graph_nodes(self.p, "c1", self.eid, [self.gid])
        q = proj()
        qe = edit.add_effect(q, "c1", fx.GRAPH)
        made = edit.paste_graph_nodes(q, "c1", qe["id"], pack, 0, 0)
        self.assertEqual(qe["graph"]["nodes"][made[0]]["vfx"], self.vid)
        self.assertEqual(q["vfx_nodes"][self.vid]["name"], "G")
        again = edit.paste_graph_nodes(q, "c1", qe["id"], pack, 0, 0)
        self.assertEqual(len(q["vfx_nodes"]), 1)                                            # (the same tree: shared)
        q["vfx_nodes"][self.vid]["graph"]["nodes"]["extra"] = {"type": "reroute", "x": 0.0, "y": 0.0}
        third = edit.paste_graph_nodes(q, "c1", qe["id"], pack, 0, 0)
        self.assertNotEqual(qe["graph"]["nodes"][third[0]]["vfx"], self.vid)                # (another content: another tree)
        self.assertEqual(len(q["vfx_nodes"]), 2)


if __name__ == "__main__":
    unittest.main()
