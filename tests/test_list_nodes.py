"""The 列表 kind (lists of numbers) and its nodes (nodegraph/valuenodes.py): worked out on the CPU in both kinds of graph, linked
with numbers, vectors and strings by the conversion table."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("KIASECUT_NODE_GL", "0")

from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import fx, nodegraph as ng, nodemenu, render  # noqa: E402
from kiasecut.nodegraph import kinds as K, validate, valuenodes, values  # noqa: E402

APP = QApplication.instance() or QApplication([])
N = "builtin:nodes/"


class ListNodeTests(unittest.TestCase):
    def setUp(self):
        self.g = ng.new_graph(path=True)
        self.e = {"id": "e1", "graph": self.g, "params": {}, "sources": {}}
        self.r = render.Renderer()

    def node(self, name, **settings):
        nid = ng.add_node(self.g, {"type": ng.FILTER, "ref": N + name})
        self.e["params"].update({k: v for k, v in ng.default_params(self.g).items() if k not in self.e["params"]})
        for k, v in settings.items():
            self.e["params"][ng.param_key(nid, k)] = v
        return nid

    def vals(self):
        return values.Values(self.r, self.e, ng.flatten(self.g), 0, (1920, 1080), 30.0)

    def got(self, name, **settings):
        return self.vals().out(self.node(name, **settings))

    def test_a_list_typed_in_and_a_range(self):
        self.assertEqual(self.got("list_value", items="5, 1, 9"), (K.LIST, [5.0, 1.0, 9.0]))
        self.assertEqual(self.got("list_value", items=""), (K.LIST, []))
        self.assertEqual(self.got("list_range", start=2.0, gap=0.5, count=4), (K.LIST, [2.0, 2.5, 3.0, 3.5]))
        self.assertEqual(self.got("list_range", count=-3), (K.LIST, []))

    def test_item_length_and_statistics(self):
        self.assertEqual(self.got("list_item", items="5, 1, 9", index=1), (K.FLOAT, 1.0))
        self.assertEqual(self.got("list_item", items="5, 1, 9", index=-1), (K.FLOAT, 9.0))
        self.assertEqual(self.got("list_item", items="5, 1, 9", index=4), (K.FLOAT, 0.0))
        self.assertEqual(self.got("list_item", items="5, 1, 9", index=4, wrap=True), (K.FLOAT, 1.0))
        self.assertEqual(self.got("list_item", items="", index=0, wrap=True), (K.FLOAT, 0.0))
        self.assertEqual(self.got("list_length", items="5, 1, 9"), (K.INT, 3))
        for how, want in (("總和", 15.0), ("平均", 5.0), ("最大", 9.0), ("最小", 1.0), ("中位數", 5.0)):
            self.assertEqual(self.got("list_stat", items="5, 1, 9", how=how), (K.FLOAT, want), how)
        self.assertEqual(self.got("list_stat", items="4, 1, 9, 2", how="中位數"), (K.FLOAT, 3.0))
        self.assertEqual(self.got("list_stat", items="", how="平均"), (K.FLOAT, 0.0))

    def test_sort_join_slice_reverse(self):
        self.assertEqual(self.got("list_sort", items="5, 1, 9"), (K.LIST, [1.0, 5.0, 9.0]))
        self.assertEqual(self.got("list_sort", items="5, 1, 9", reverse=True), (K.LIST, [9.0, 5.0, 1.0]))
        self.assertEqual(self.got("list_join", a="1, 2", b="3"), (K.LIST, [1.0, 2.0, 3.0]))
        self.assertEqual(self.got("list_slice", items="1, 2, 3, 4", start=1, count=2), (K.LIST, [2.0, 3.0]))
        self.assertEqual(self.got("list_slice", items="1, 2, 3, 4", start=-1, count=5), (K.LIST, [4.0]))
        self.assertEqual(self.got("list_reverse", items="1, 2, 3"), (K.LIST, [3.0, 2.0, 1.0]))

    def test_lists_meet_numbers_vectors_and_strings(self):
        lst, v, vec = self.node("list_value", items="5, 1, 9"), self.node("value", value=7.0), self.node("vector", vector=[1.0, 2.0, 3.0])
        join, stat, math, move, text = self.node("list_join"), self.node("list_stat"), self.node("math"), \
            ng.add_node(self.g, {"type": ng.SOURCE, "kind": "vector", "op": "move"}), ng.add_node(self.g, {"type": ng.SOURCE, "kind": "text"})
        ng.connect(self.g, v, join, "param:a")                           # (a number: a list of one)
        ng.connect(self.g, vec, join, "param:b")                         # (a vector: its three numbers)
        ng.connect(self.g, join, stat, "param:items")
        ng.connect(self.g, lst, math, "src")                             # (a list into a number: its first)
        ng.connect(self.g, lst, move, "param:offset")                    # (into a vector: its first two)
        ng.connect(self.g, lst, text, ng.TEXT_SOCKET)                    # (into words: written out)
        self.assertEqual(validate.errors(self.g), [])
        x = self.vals()
        self.assertEqual(x.out(join), (K.LIST, [7.0, 1.0, 2.0, 3.0]))
        self.assertEqual(x.out(stat), (K.FLOAT, 13.0))
        self.assertEqual(x.number(math), 5.5)
        self.assertEqual(x.param(move, "offset"), [5.0, 1.0])
        self.assertEqual(x.words(text, ng.TEXT_SOCKET), "5, 1, 9")
        split = self.node("str_split", sep=";", index=1)
        s = ng.add_node(self.g, {"type": ng.STRING, "value": "1, 2; 30, 40"})
        item = self.node("list_item", index=1)
        ng.connect(self.g, s, split, "param:text")
        ng.connect(self.g, split, item, "param:items", "piece")          # (a string that says numbers: a list)
        self.assertEqual(self.vals().out(item), (K.FLOAT, 40.0))

    def test_a_list_is_no_picture_and_no_colour(self):
        g = self.g = ng.new_graph()
        lst = self.node("list_value")
        blur, line = ng.add_node(g, {"type": ng.FILTER, "ref": "builtin:blur"}), ng.add_node(g, {"type": ng.SOURCE, "kind": "vector", "op": "line"})
        ng.connect(g, lst, blur, "src")
        ng.connect(g, lst, line, "param:color")
        ng.connect(g, lst, blur, "param:radius")                         # (a number of a filter: its first, as one value)
        self.assertEqual(validate.why(g, lst, blur, "src"), "列表不能接到圖像")
        self.assertEqual(validate.why(g, lst, line, "param:color"), "列表不能接到顏色")
        self.assertIsNone(validate.why(g, lst, blur, "param:radius"))

    def test_they_are_in_the_menus_and_have_a_colour_of_their_own(self):
        from kiasecut.ui import node_style
        for ref in valuenodes.LIST_REFS:
            self.assertIn(ref, nodemenu.placed(nodemenu.ROOT + nodemenu.AFTER), ref)
            self.assertIn(ref, nodemenu.placed(nodemenu.PATH_ROOT), ref)
            self.assertIsNone(fx.check(ref))
        self.assertNotIn(node_style.type_color("list"), {node_style.type_color(t) for t in ("float", "int", "string", "vector", "image", "other")})
        from kiasecut.ui.node_editor import NodeEditor
        e = fx.new_effect(fx.GRAPH, "e1")
        g = e["graph"]
        a, b = ng.add_node(g, {"type": ng.FILTER, "ref": N + "list_value"}, 0, 150), ng.add_node(g, {"type": ng.FILTER, "ref": N + "list_sort"}, 250, 150)
        ng.connect(g, a, b, "param:items")
        e["params"] = ng.default_params(g)
        ed = NodeEditor()
        ed.show_clip({"id": "c1", "type": "image", "effects": [e]})
        items = ed.view.items_by_id
        self.assertEqual(items[a].out_colour(""), node_style.SOCKET_COLORS["list"])
        self.assertEqual(items[b].in_colour("param:items"), node_style.SOCKET_COLORS["list"])
        ed.grab()


if __name__ == "__main__":
    unittest.main()
