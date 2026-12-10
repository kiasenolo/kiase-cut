"""The 字串 nodes (nodegraph/valuenodes.py): worked out on the CPU, in a node effect and in a 路徑效果; what they give goes into
texts, numbers, ticks and menus by the conversion table, and reaches a picture filter as one value."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("KIASECUT_NODE_GL", "0")

from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import fx, nodegraph as ng, nodemenu, render  # noqa: E402
from kiasecut.nodegraph import kinds as K, validate, valuenodes, values  # noqa: E402

APP = QApplication.instance() or QApplication([])
N = "builtin:nodes/"


class Graph(unittest.TestCase):
    def setUp(self):
        self.g = ng.new_graph(path=True)
        self.e = {"id": "e1", "graph": self.g, "params": {}, "sources": {}}
        self.r = render.Renderer()

    def add(self, name=None, **node):
        nid = ng.add_node(self.g, {"type": ng.FILTER, "ref": N + name} if name else node)
        self.e["params"].update({k: v for k, v in ng.default_params(self.g).items() if k not in self.e["params"]})
        return nid

    def node(self, name, **settings):
        nid = self.add(name)
        for k, v in settings.items():
            self.e["params"][ng.param_key(nid, k)] = v
        return nid

    def out(self, nid, out=""):
        return values.Values(self.r, self.e, ng.flatten(self.g), 0, (1920, 1080), 30.0).out(nid, out)

    def got(self, name, out="", **settings):
        return self.out(self.node(name, **settings), out)


class EachNodeTests(Graph):
    def test_join(self):
        self.assertEqual(self.got("str_join", a="得分", b="12", sep=" "), (K.STRING, "得分 12"))
        self.assertEqual(self.got("str_join", a="a", b="b"), (K.STRING, "ab"))

    def test_length(self):
        self.assertEqual(self.got("str_length", text="你好 ab\n"), (K.INT, 6))
        self.assertEqual(self.got("str_length"), (K.INT, 0))

    def test_slice(self):
        self.assertEqual(self.got("str_slice", text="abcdef", start=1, count=3), (K.STRING, "bcd"))
        self.assertEqual(self.got("str_slice", text="abcdef", start=-2, count=5), (K.STRING, "ef"))
        self.assertEqual(self.got("str_slice", text="abcdef", start=9, count=5), (K.STRING, ""))
        self.assertEqual(self.got("str_slice", text="abcdef", start=2, count=-3), (K.STRING, ""))

    def test_replace(self):
        self.assertEqual(self.got("str_replace", **{"text": "a_b_c", "find": "_", "with": " "}), (K.STRING, "a b c"))
        self.assertEqual(self.got("str_replace", **{"text": "abc", "find": "", "with": "x"}), (K.STRING, "abc"))

    def test_find(self):
        n = self.node("str_find", text="一二三二", find="二")
        self.assertEqual((self.out(n, "position"), self.out(n, "count")), ((K.INT, 1), (K.INT, 2)))
        n = self.node("str_find", text="abc", find="x")
        self.assertEqual((self.out(n, "position"), self.out(n, "count")), ((K.INT, -1), (K.INT, 0)))

    def test_match(self):
        for mode, want in (("包含", True), ("開頭是", False), ("等於", False)):
            self.assertEqual(self.got("str_match", **{"text": "今天夜晚", "with": "夜晚", "mode": mode}), (K.BOOL, want), mode)
        self.assertEqual(self.got("str_match", **{"text": "夜晚", "with": "夜晚", "mode": "等於"}), (K.BOOL, True))
        self.assertEqual(self.got("str_match", **{"text": "夜晚了", "with": "夜晚", "mode": "開頭是"}), (K.BOOL, True))

    def test_split(self):
        n = self.node("str_split", text="紅,綠,藍", sep=",", index=1)
        self.assertEqual((self.out(n, "piece"), self.out(n, "count")), ((K.STRING, "綠"), (K.INT, 3)))
        self.assertEqual(self.got("str_split", "piece", text="紅,綠,藍", sep=",", index=-1), (K.STRING, "藍"))
        self.assertEqual(self.got("str_split", "piece", text="紅,綠,藍", sep=",", index=7), (K.STRING, ""))
        n = self.node("str_split", text="abc", sep="", index=2)                 # (no separator: a character a piece)
        self.assertEqual((self.out(n, "piece"), self.out(n, "count")), ((K.STRING, "c"), (K.INT, 3)))

    def test_lines(self):
        self.assertEqual(self.got("str_line", text="一\n二\n三", index=1), (K.STRING, "二"))
        self.assertEqual(self.got("str_line", text="一\n二\n三", index=5), (K.STRING, ""))
        self.assertEqual(self.got("str_lines", text="一\n二\n三"), (K.INT, 3))
        self.assertEqual(self.got("str_lines", text=""), (K.INT, 1))

    def test_case_trim_reverse_repeat(self):
        self.assertEqual(self.got("str_case", text="hello wOrld", mode="全部大寫"), (K.STRING, "HELLO WORLD"))
        self.assertEqual(self.got("str_case", text="Hello", mode="全部小寫"), (K.STRING, "hello"))
        self.assertEqual(self.got("str_case", text="hello wOrld it's", mode="每字首大寫"), (K.STRING, "Hello WOrld It's"))
        self.assertEqual(self.got("str_trim", text="  a b \n"), (K.STRING, "a b"))
        self.assertEqual(self.got("str_reverse", text="abc"), (K.STRING, "cba"))
        self.assertEqual(self.got("str_repeat", text="ab", count=3), (K.STRING, "ababab"))
        self.assertEqual(self.got("str_repeat", text="ab", count=-1), (K.STRING, ""))
        self.assertEqual(len(self.got("str_repeat", text="abc", count=10000)[1]), 30000)
        self.assertLessEqual(len(self.got("str_repeat", text="x" * 5000, count=10000)[1]), valuenodes.MAX_TEXT)

    def test_typewriter(self):
        for progress, want in ((0.0, ""), (0.5, "ab"), (1.0, "abcd"), (7.0, "abcd"), (-1.0, "")):
            self.assertEqual(self.got("str_typewriter", text="abcd", amount=progress), (K.STRING, want), progress)


class WrittenOutTests(Graph):
    def test_number_to_string(self):
        say = lambda value, **kw: self.got("str_number", value=value, **kw)[1]
        self.assertEqual(say(1234567.891, decimals=2, thousands=True), "1,234,567.89")
        self.assertEqual(say(5, digits=3), "005")
        self.assertEqual(say(7.26, decimals=1, plus=True), "+7.3")
        self.assertEqual(say(-7.26, decimals=1, plus=True), "-7.3")
        self.assertEqual(say(-0.004, decimals=2), "0.00")                   # (no -0.00)
        self.assertEqual(say(1234, digits=8, thousands=True), "00,001,234")
        self.assertEqual(say(999.999, decimals=2, thousands=True), "1,000.00")
        self.assertEqual(say(0.5), "0")                                      # (rounds half to even, as Python writes it)
        v, n = self.node("value", value=41.5), self.add("str_number")
        ng.connect(self.g, v, n, "param:value")
        self.assertEqual(self.out(n), (K.STRING, "42"))

    def test_time_format(self):
        say = lambda seconds, style: self.got("str_time", seconds=seconds, style=style)[1]
        self.assertEqual(say(83.456, "時:分:秒"), "00:01:23")
        self.assertEqual(say(3723.0, "時:分:秒"), "01:02:03")
        self.assertEqual(say(83.456, "分:秒.百分秒"), "1:23.46")
        self.assertEqual(say(59.999, "分:秒.百分秒"), "1:00.00")
        self.assertEqual(say(-5.25, "分:秒.百分秒"), "-0:05.25")
        self.assertEqual(say(83.5, "時間碼（時:分:秒:格）"), "00:01:23:15")       # (30 fps: the evaluator's)
        t, n = self.add("time"), self.node("str_time", style="時間碼（時:分:秒:格）")
        ng.connect(self.g, t, n, "param:seconds", "seconds")
        at = lambda us: values.Values(self.r, self.e, ng.flatten(self.g), us, (1920, 1080), 24.0).out(n)[1]
        self.assertEqual((at(0), at(1_500_000), at(61_000_000)), ("00:00:00:00", "00:00:01:12", "00:01:01:00"))


class ScrambleAndDateTests(Graph):
    def test_scramble_decodes_character_by_character(self):
        say = lambda **kw: self.got("str_scramble", **{"text": "HELLO 世界\nOK", "seed": 1, **kw})[1]
        self.assertEqual(say(amount=1.0), "HELLO 世界\nOK")
        half = say(amount=0.5)
        self.assertEqual((half[:6], len(half)), ("HELLO ", 11))
        none = say(amount=0.0)
        self.assertEqual((none[5], none[8]), (" ", "\n"))                        # (spaces and line breaks stay)
        self.assertTrue(all(c in valuenodes.SCRAMBLE_CHARS for c in none if not c.isspace()))
        self.assertEqual(none, say(amount=0.0))                                   # (the same every time it is asked)
        self.assertNotEqual(none, say(amount=0.0, seed=2))
        self.assertNotEqual(none, say(amount=0.0, phase=1.0))                     # (the phase makes it flicker)
        self.assertEqual(none, say(amount=0.0, phase=0.9))                        # (a whole step of it)
        self.assertEqual(set(say(amount=0.0, chars="01")) - set(" \n"), {"0", "1"})
        self.assertEqual(say(amount=0.0, chars=""), "HELLO 世界\nOK")

    def test_date_runs_with_the_time_of_the_clip(self):
        n = self.node("str_date", start="2026-12-10 21:30:00")
        at = lambda us: values.Values(self.r, self.e, ng.flatten(self.g), us, (1920, 1080), 30.0).out(n)[1]
        self.assertEqual((at(0), at(5_000_000), at(3_605_000_000)), ("2026-12-10 21:30:00", "2026-12-10 21:30:05", "2026-12-10 22:30:05"))
        self.e["params"][ng.param_key(n, "add")] = 86400.0
        self.assertEqual(at(0), "2026-12-11 21:30:00")
        self.e["params"][ng.param_key(n, "add")] = 0.0
        for style, want in (("VHS（DEC. 10 2026 PM 9:30）", "DEC. 10 2026 PM 9:30"), ("時:分:秒", "21:30:00"), ("年/月/日", "2026/12/10")):
            self.e["params"][ng.param_key(n, "style")] = style
            self.assertEqual(at(0), want)
        self.assertEqual(valuenodes._date("2026/12/31 23:59", 90, valuenodes.DATE_STYLES[0]), "2027-01-01 00:00:30")
        self.assertEqual(valuenodes._date("不是日期", 0, valuenodes.DATE_STYLES[0]), "2026-01-01 00:00:00")


class WiringTests(Graph):
    def test_numbers_colours_and_ticks_are_written_out_into_a_string_input(self):
        v, rgb, b, join = self.node("value", value=12.5), self.node("rgb", color=[1.0, 0.0, 0.0, 1.0]), self.node("boolean", value=True), self.add("str_join")
        ng.connect(self.g, v, join, "param:a")
        ng.connect(self.g, rgb, join, "param:b")
        ng.connect(self.g, b, join, "param:sep")
        self.assertEqual(validate.errors(self.g), [])
        self.assertEqual(self.out(join), (K.STRING, "12.51#ff0000"))

    def test_a_string_goes_on_into_numbers_ticks_menus_and_texts(self):
        length, match = self.node("str_length", text="abcd"), self.node("str_match", **{"text": "a", "with": "a", "mode": "等於"})
        math, sw, rot, text = self.add("math"), self.add("switch"), self.add(type=ng.SOURCE, kind="vector", op="rotate"), self.add(type=ng.SOURCE, kind="text")
        ng.connect(self.g, length, math, "src")
        ng.connect(self.g, match, sw, "param:use_true")
        ng.connect(self.g, length, rot, "param:about")                     # (4: past the last option, so the last)
        ng.connect(self.g, length, text, ng.TEXT_SOCKET)
        self.assertEqual(validate.errors(self.g), [])
        x = values.Values(self.r, self.e, ng.flatten(self.g), 0)
        self.assertEqual(x.number(math), 4.5)
        self.assertEqual(x.switch_pick(sw, self.g["nodes"][sw]), "yes")
        self.assertEqual(x.param(rot, "about"), ng.ROTATE_ABOUT[-1])
        self.assertEqual(x.words(text, ng.TEXT_SOCKET), "4")

    def test_a_string_output_is_no_picture_and_a_picture_no_string(self):
        g = self.g = ng.new_graph()
        join, blur = self.add("str_join"), self.add(type=ng.FILTER, ref="builtin:blur")
        ng.connect(g, join, blur, "src")
        self.assertIsNotNone(validate.why(g, join, blur, "src"))
        ng.connect(g, blur, join, "param:a")
        self.assertIsNotNone(validate.why(g, blur, join, "param:a"))

    def test_through_bends_and_effect_parameters(self):
        self.g["exposed"] = [{"name": "t", "label": "T", "type": "string", "default": "abc", "lo": 0, "hi": 0, "items": []}]
        self.e["params"]["expose.t"] = "hello"
        pin, bend, up, bend2, n = self.add(type=ng.PARAMS), self.add(type=ng.REROUTE), self.add("str_case"), self.add(type=ng.REROUTE), self.add("str_length")
        ng.connect(self.g, pin, bend, "src", "t")
        ng.connect(self.g, bend, up, "param:text")
        ng.connect(self.g, up, bend2, "src")
        ng.connect(self.g, bend2, n, "param:text")
        self.assertEqual((self.out(up), self.out(n)), ((K.STRING, "HELLO"), (K.INT, 5)))
        self.assertEqual(validate.output_shape(self.g, n), "single")

    def test_a_picture_into_a_string_node_makes_it_unknown_not_wrong_words(self):
        g = self.g = ng.new_graph()
        blur, math, join = self.add(type=ng.FILTER, ref="builtin:blur"), self.add("math"), self.add("str_join")
        ng.connect(g, blur, math, "src")
        ng.connect(g, math, join, "param:a")
        self.assertIsNone(self.out(join))


class PictureGraphTests(unittest.TestCase):
    """In a node effect: the picture filters are handed the value, the string node itself is never drawn."""
    W = H = 8

    def run_graph(self, g, params):
        try:
            eng = fx.Engine()
        except fx.FilterError as exc:
            raise unittest.SkipTest(str(exc))
        pool = ng.Pool(eng)
        red = np.tile(np.array([255, 0, 0, 255], np.uint8), (self.H, self.W, 1))
        with eng.ctx:
            src = eng.ctx.texture((self.W, self.H), 4, np.ascontiguousarray(red).tobytes())
            errors = []
            tex, owner = ng.evaluate(eng, g, params, src, self.W, self.H, pool.alloc, pool.free, errors=errors)
            out = ng.read_rgba8(tex).copy() if tex is not None else None
            if owner is not None:
                pool.free(owner)
        return out, errors

    def test_a_length_reaches_the_picture_as_a_number(self):
        g = ng.new_graph()
        n = ng.add_node(g, {"type": ng.FILTER, "ref": N + "str_length"})
        m = ng.add_node(g, {"type": ng.FILTER, "ref": N + "math"})
        ng.connect(g, n, m, "src")                                       # (數學's A: the length, × B)
        ng.connect(g, m, "output", "src")
        params = ng.default_params(g)
        params.update({n + ".text": "abcd", m + ".op": "相乘", m + ".value": 0.125})
        self.assertEqual(validate.errors(g), [])
        out, errors = self.run_graph(g, params)
        self.assertEqual(errors, [])
        self.assertTrue(abs(int(out[0, 0, 0]) - 128) <= 1, out[0, 0])     # (4 × 0.125 = 0.5)
        ng.connect(g, n, "output", "src")                                # (and straight to the result: a picture of that number)
        params[n + ".text"] = ""
        out, errors = self.run_graph(g, params)
        self.assertEqual((errors, int(out[0, 0, 0])), ([], 0))

    def test_a_match_sets_a_switch(self):
        g = ng.new_graph()
        match = ng.add_node(g, {"type": ng.FILTER, "ref": N + "str_match"})
        sw = ng.add_node(g, {"type": ng.FILTER, "ref": N + "switch"})
        rgb = ng.add_node(g, {"type": ng.FILTER, "ref": N + "rgb"})
        ng.connect(g, "input", sw, "src")
        ng.connect(g, rgb, sw, "yes")
        ng.connect(g, match, sw, "param:use_true")
        ng.connect(g, sw, "output", "src")
        params = ng.default_params(g)
        params.update({rgb + ".color": [0.0, 0.0, 1.0, 1.0], match + ".text": "夜晚", match + ".with": "夜", match + ".mode": "等於"})
        out, errors = self.run_graph(g, params)
        self.assertEqual((errors, list(out[0, 0])), ([], [255, 0, 0, 255]))       # (not equal: the clip's own picture)
        params[match + ".mode"] = "包含"
        out, errors = self.run_graph(g, params)
        self.assertEqual((errors, list(out[0, 0])), ([], [0, 0, 255, 255]))


class EditorAndMenuTests(unittest.TestCase):
    def test_they_are_in_the_add_menu_of_both_kinds_of_graph(self):
        for ref in valuenodes.REFS:
            self.assertIn(ref, nodemenu.placed(nodemenu.ROOT + nodemenu.AFTER), ref)
            self.assertIn(ref, nodemenu.placed(nodemenu.PATH_ROOT), ref)
            self.assertIn(ref, fx.builtin_refs(nodes=True))
            self.assertNotIn(ref, fx.builtin_refs())                     # (not in the filter library: nothing to draw)
            self.assertIsNone(fx.check(ref))

    def test_a_node_shows_its_fields_and_types_words_into_them(self):
        from kiasecut.ui.node_editor import NodeEditor
        e = fx.new_effect(fx.GRAPH, "e1")
        g = e["graph"]
        join = ng.add_node(g, {"type": ng.FILTER, "ref": N + "str_join"}, 0, 150)
        v = ng.add_node(g, {"type": ng.FILTER, "ref": N + "value"}, -220, 150)
        ng.connect(g, v, join, "param:b")
        e["params"] = ng.default_params(g)
        e["params"][join + ".a"] = "得分"
        ed = NodeEditor()
        ed.resize(900, 600)
        ed.show_clip({"id": "c1", "type": "image", "effects": [e]})
        it = ed.view.items_by_id[join]
        rows = {r["socket"]: r for r in it.rows if r["kind"] == "param"}
        self.assertEqual(sorted(rows), ["param:a", "param:b", "param:sep"])
        self.assertEqual(rows["param:a"]["p"].type, "string")
        self.assertFalse(any(r["socket"] == "src" for r in it.rows))      # (no picture input: it reads none)
        self.assertEqual(it.out_shape(), "single")
        said = []
        ed.paramEdited.connect(lambda *x: said.append(x))
        typed = []
        ed._type_words = lambda item, row, old, done: (typed.append(old), done("分數"))
        from PySide6.QtCore import QPoint
        ed.field_clicked(it, rows["param:a"], 0, QPoint(0, 0))            # (a click on the field: the words are typed in the node)
        ed.grab()                                                        # (it paints)
        self.assertEqual((typed, said), (["得分"], [("e1", join + ".a", "分數")]))


if __name__ == "__main__":
    unittest.main()
