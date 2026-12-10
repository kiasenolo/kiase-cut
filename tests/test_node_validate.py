"""Links are never refused for their kind (眾生平等): a link the conversion table has no row for is stored, nodegraph.validate says
why it is wrong, and the node effect it is in is not rendered while it is there (the other effects go on)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRectF  # noqa: E402
from PySide6.QtGui import QPainterPath  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import nodegraph as ng, render, vector  # noqa: E402
from kiasecut.nodegraph import kinds as K, validate  # noqa: E402

APP = QApplication.instance() or QApplication([])
N = "builtin:nodes/"
TYPES = {K.INT: ("int", 3), K.FLOAT: ("float", 0.5), K.BOOL: ("bool", True), K.VEC2: ("vec2", [1.0, 2.0]), K.VEC3: ("vec3", [1.0, 2.0, 3.0]),
         K.COLOR: ("color", [1.0, 0.5, 0.0, 1.0]), K.STRING: ("string", "12"), K.FONT: ("font", "/x/a.ttf"), K.SOUND: ("sound", "")}


class Graph(unittest.TestCase):
    path = False

    def setUp(self):
        self.g = ng.new_graph(path=self.path)
        self.e = {"id": "e1", "graph": self.g, "params": {}, "sources": {}}

    def add(self, name=None, **node):
        nid = ng.add_node(self.g, {"type": ng.FILTER, "ref": N + name} if name else node)
        self.e["params"].update({k: v for k, v in ng.default_params(self.g).items() if k not in self.e["params"]})
        return nid

    def expose(self, kind, items=()):
        name = f"p{len(ng.exposed(self.g)) + 1}"
        typ, value = ("menu", items[0]) if kind == K.MENU else TYPES[kind]
        self.g.setdefault("exposed", []).append({"name": name, "label": name, "type": typ, "default": value, "lo": -1000, "hi": 1000, "items": list(items)})
        self.e["params"][ng.expose_key(name)] = value
        return name

    def why(self, src, dst, socket, out=""):
        return validate.why(self.g, src, dst, socket, out)


class TableTests(Graph):
    """An effect parameter of every kind into a socket of every kind: wrong exactly where the table has no row."""

    def sockets(self):
        text, line, rot, conn, move = (self.add(type=ng.SOURCE, kind="text"), self.add(type=ng.SOURCE, kind="vector", op="line"),
                                       self.add(type=ng.SOURCE, kind="vector", op="rotate"), self.add(type=ng.SOURCE, kind="vector", op="connect"),
                                       self.add(type=ng.SOURCE, kind="vector", op="move"))
        arr, sep, src = self.add(type=ng.SOURCE, kind="vector", op="array"), self.add("separate_xyz"), self.add(type=ng.SOUND_SOURCE)
        return {K.INT: (arr, "param:count"), K.FLOAT: (line, "param:length"), K.BOOL: (conn, "param:closed"), K.MENU: (rot, "param:about"),
                K.VEC2: (move, "param:offset"), K.VEC3: (sep, "param:vec_in"), K.COLOR: (line, "param:color"), K.STRING: (text, ng.TEXT_SOCKET),
                K.FONT: (text, ng.FONT_SOCKET), K.SOUND: (src, ng.SOUND_PICK)}

    def test_every_pair_follows_the_table(self):
        socks = self.sockets()
        pin = self.add(type=ng.PARAMS)
        names = {k: self.expose(k) for k in TYPES}
        names[K.MENU] = self.expose(K.MENU, ["甲", "乙"])
        for a, name in names.items():
            for b, (dst, socket) in socks.items():
                was = [dict(l) for l in self.g["links"]]
                ng.connect(self.g, pin, dst, socket, name)                  # (never refused)
                self.assertEqual(self.why(pin, dst, socket, name) is None, K.can_convert(a, b), (a, b, self.why(pin, dst, socket, name)))
                self.g["links"][:] = was

    def test_the_reason_names_the_two_kinds(self):
        pin, line = self.add(type=ng.PARAMS), self.add(type=ng.SOURCE, kind="vector", op="line")
        s = self.expose(K.STRING)
        ng.connect(self.g, pin, line, "param:color", s)
        self.assertEqual(self.why(pin, line, "param:color", s), "字串不能接到顏色")

    def test_through_bends_the_wrong_link_is_the_one_into_the_socket(self):
        pin, bend, line = self.add(type=ng.PARAMS), self.add(type=ng.REROUTE), self.add(type=ng.SOURCE, kind="vector", op="line")
        s = self.expose(K.STRING)
        ng.connect(self.g, pin, bend, "src", s)
        ng.connect(self.g, bend, line, "param:color")
        ng.connect(self.g, bend, line, "param:length")                      # (a string is read as a number: fine)
        self.assertIsNone(self.why(pin, bend, "src", s))
        self.assertIsNotNone(self.why(bend, line, "param:color"))
        self.assertIsNone(self.why(bend, line, "param:length"))

    def test_a_parameter_that_changes_its_kind_changes_what_is_wrong(self):
        pin, line = self.add(type=ng.PARAMS), self.add(type=ng.SOURCE, kind="vector", op="line")
        s = self.expose(K.STRING)
        ng.connect(self.g, pin, line, "param:color", s)
        self.assertEqual(len(validate.errors(self.g)), 1)
        self.g["exposed"][0]["type"] = "float"
        self.assertEqual(validate.errors(self.g), [])


class PictureTests(Graph):
    def test_pictures_numbers_and_outlines(self):
        blur, math, value, rgb = self.add(type=ng.FILTER, ref="builtin:blur"), self.add("math"), self.add("value"), self.add("rgb")
        line, move, text = (self.add(type=ng.SOURCE, kind="vector", op="line"), self.add(type=ng.SOURCE, kind="vector", op="move"),
                            self.add(type=ng.SOURCE, kind="text"))
        string, curve = self.add(type=ng.STRING), self.add("curve")
        fine = ((blur, math, "src"), (value, blur, "src"), (rgb, blur, "src"), (blur, math, "param:clamp_on"), (line, move, "v1"), (text, move, "v1"),
                (line, blur, "src"), (text, blur, "src"), (value, text, ng.TEXT_SOCKET), (string, text, ng.TEXT_SOCKET), (string, math, "src"),
                (move, "output", "src"))
        wrong = ((blur, move, "v1"), (value, move, "v1"), ("input", move, "v1"), (blur, text, ng.TEXT_SOCKET), (string, blur, "src"),
                 (string, "output", "src"), (string, text, ng.FONT_SOCKET), (curve, blur, "src"), (value, self.add("float_curve"), "param:curve"))
        for ok, links in ((True, fine), (False, wrong)):
            for a, b, socket in links:
                was = [dict(l) for l in self.g["links"]]
                ng.connect(self.g, a, b, socket)
                self.assertEqual(self.why(a, b, socket) is None, ok, (a, b, socket, self.why(a, b, socket)))
                self.g["links"][:] = was

    def test_a_switch_hands_on_outlines_when_that_is_what_it_is_given(self):
        sw, line, move, blur = (self.add("switch"), self.add(type=ng.SOURCE, kind="vector", op="line"),
                                self.add(type=ng.SOURCE, kind="vector", op="move"), self.add(type=ng.FILTER, ref="builtin:blur"))
        ng.connect(self.g, sw, move, "v1")
        self.assertIsNone(self.why(sw, move, "v1"))                          # (nothing into it yet: it may hand on anything)
        ng.connect(self.g, line, sw, "src")
        self.assertIsNone(self.why(sw, move, "v1"))
        ng.connect(self.g, blur, sw, "yes")
        self.assertIsNotNone(self.why(sw, move, "v1"))

    def test_a_group_socket_is_checked_at_what_is_behind_it(self):
        string, blur, text = self.add(type=ng.STRING), self.add(type=ng.FILTER, ref="builtin:blur"), self.add(type=ng.SOURCE, kind="text")
        gid = ng.make_group(self.g, [blur])
        name = ng.group_input(self.g, gid, blur, "src")
        ng.connect(self.g, string, gid, name)
        self.assertIsNotNone(self.why(string, gid, name))                    # (words into the picture input of the blur inside)
        ng.connect(self.g, "input", gid, name)
        self.assertEqual(validate.errors(self.g), [])
        self.assertIsNone(self.why(text, "output", "src"))


class WholeGraphTests(Graph):
    def test_a_new_graph_has_nothing_wrong(self):
        self.assertEqual(validate.errors(self.g), [])
        self.assertEqual(validate.errors(ng.new_graph(path=True)), [])

    def test_the_output_with_nothing_into_it(self):
        self.g["links"].clear()
        got = validate.errors(self.g)
        self.assertEqual([(p.node, p.link) for p in got], [("output", None)])

    def test_a_loop_marks_its_links_only(self):
        a, b, c = self.add("math"), self.add("math"), self.add("math")
        ng.connect(self.g, a, b, "src"), ng.connect(self.g, b, c, "src"), ng.connect(self.g, c, a, "src")
        links, nodes = validate.bad_links(self.g)
        self.assertEqual(set(links), {(a, "", b, "src"), (b, "", c, "src"), (c, "", a, "src")})
        self.assertEqual(nodes, {})

    def test_a_long_chain_is_checked_without_recursion(self):
        prev = "input"
        for _ in range(3000):
            n = self.add(type=ng.REROUTE)
            self.g["links"].append({"from": prev, "to": n, "socket": "src"})
            prev = n
        ng.connect(self.g, prev, "output", "src")
        self.assertEqual(validate.errors(self.g), [])

    def test_shapes_are_worked_out_from_what_is_linked(self):
        v, m, blur, m2 = self.add("value"), self.add("math"), self.add(type=ng.FILTER, ref="builtin:blur"), self.add("math")
        ng.connect(self.g, v, m, "src")
        ng.connect(self.g, blur, m2, "src")
        self.assertEqual(validate.output_shape(self.g, m), "single")          # (a number of numbers: one value)
        self.assertEqual(validate.output_shape(self.g, m2), "field")          # (of a picture: a value for every pixel)
        self.assertEqual(validate.output_shape(self.g, blur), "field")

    def test_what_is_kept_follows_the_graph(self):
        string = self.add(type=ng.STRING)
        self.assertEqual(validate.errors(self.g), [])
        ng.connect(self.g, string, "output", "src")
        self.assertEqual(len(validate.errors(self.g)), 1)
        ng.connect(self.g, "input", "output", "src")
        self.assertEqual(validate.errors(self.g), [])


class NotRenderedTests(Graph):
    path = True

    def square(self):
        p = QPainterPath()
        p.addRect(QRectF(0, 0, 100, 100))
        return vector.Layer(p, fill=(0.0, 1.0, 0.0, 1.0))

    def test_a_path_effect_with_a_wrong_link_passes_the_outlines_as_they_came(self):
        move = self.add(type=ng.SOURCE, kind="vector", op="move")
        self.e["params"][ng.param_key(move, "offset")] = [500.0, 0.0]
        ng.connect(self.g, "input", move, "v1")
        ng.connect(self.g, move, "output", "src")
        r = render.Renderer()
        left = lambda: round(vector.add([r.run_pathfx(self.e, [self.square()], 0, (1920, 1080))])[0].path.boundingRect().left())
        self.assertEqual(left(), 500)
        string = self.add(type=ng.STRING, value="x")
        ng.connect(self.g, string, move, "param:offset")                      # (a string is no vector)
        self.assertEqual(left(), 0)
        self.assertEqual(r.errors, ["節點效果：字串不能接到二維向量"])
        self.assertEqual(left(), 0)
        self.assertEqual(len(r.errors), 1)                                     # (said once)
        ng.disconnect(self.g, move, "param:offset")
        self.assertEqual(left(), 500)


if __name__ == "__main__":
    unittest.main()
