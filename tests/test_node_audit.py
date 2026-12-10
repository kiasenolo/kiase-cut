"""The full node audit: every kind of output linked into every kind of input - straight, through a 繞線, the 繞線 dissolved again,
undone - in a node effect and in a 路徑效果. Nothing may be refused or raise; what nodegraph.validate calls wrong is not rendered
and says why, what it calls fine renders without an error; the editor shows either."""
import copy
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("KIASECUT_NODE_GL", "0")

from PySide6.QtCore import QRectF  # noqa: E402
from PySide6.QtGui import QPainterPath  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import assets, edit, fx, nodegraph as ng, render, vector  # noqa: E402
from kiasecut.nodegraph import validate  # noqa: E402
from test_compound_mask import Scene, W, H  # noqa: E402
from test_edit import proj  # noqa: E402

APP = QApplication.instance() or QApplication([])
N = "builtin:nodes/"
PARAM_KINDS = {"float": 0.25, "int": 2, "bool": True, "color": [0.0, 1.0, 0.0, 1.0], "vec2": [3.0, 4.0], "vec3": [1.0, 2.0, 3.0], "string": "1.5",
               "font": "", "sound": ""}


def filt(g, name, **kw):
    return ng.add_node(g, {"type": ng.FILTER, "ref": name if ":" in name else N + name, **kw})


def vec(g, op):
    return ng.add_node(g, {"type": ng.SOURCE, "kind": "vector", "op": op})


def exposed(g, kind, items=()):
    name = f"x_{kind}"
    if not any(x["name"] == name for x in ng.exposed(g)):
        g.setdefault("exposed", []).append({"name": name, "label": name, "type": kind, "lo": -1000, "hi": 1000, "items": list(items),
                                            "default": items[0] if items else PARAM_KINDS[kind]})
    return name


def param_row(kind, items=()):
    def make(g):
        pin = next((i for i, n in g["nodes"].items() if n["type"] == ng.PARAMS), None) or ng.add_node(g, {"type": ng.PARAMS})
        return pin, exposed(g, kind, items)
    return make


def sound_level(g):
    src, lvl = ng.add_node(g, {"type": ng.SOUND_SOURCE}), ng.add_node(g, {"type": ng.SOUND_LEVEL})
    g["links"].append({"from": src, "to": lvl, "socket": ng.SOUND_SOCKET})
    return lvl, ""


def math_of_a_picture(g):
    m = filt(g, "math")
    g["links"].append({"from": "input", "to": m, "socket": "src"})
    return m, ""


# what a link can come out of: name -> build(graph) -> (node, output)
SOURCES = {
    "輸入": lambda g: ("input", ""),
    **{f"參數 {k}": param_row(k) for k in PARAM_KINDS},
    "參數 menu": param_row("menu", ("甲", "乙", "丙")),
    "數值": lambda g: (filt(g, "value"), ""), "整數": lambda g: (filt(g, "integer"), ""), "布林": lambda g: (filt(g, "boolean"), ""),
    "顏色": lambda g: (filt(g, "rgb"), ""), "向量": lambda g: (filt(g, "vector"), ""), "選單": lambda g: (filt(g, "menu"), ""),
    "曲線": lambda g: (filt(g, "curve"), ""), "場景時間": lambda g: (filt(g, "time"), "seconds"),
    "數學": lambda g: (filt(g, "math"), ""), "數學（圖）": math_of_a_picture, "比較": lambda g: (filt(g, "compare"), ""),
    "切換": lambda g: (filt(g, "switch"), ""), "分離 XYZ": lambda g: (filt(g, "separate_xyz"), "y"),
    "模糊": lambda g: (filt(g, "builtin:blur"), ""),
    "字串": lambda g: (ng.add_node(g, {"type": ng.STRING, "value": "2"}), ""), "字體": lambda g: (ng.add_node(g, {"type": ng.FONT, "value": ""}), ""),
    "聲音來源": lambda g: (ng.add_node(g, {"type": ng.SOUND_SOURCE}), ""), "電平": sound_level,
    "LFO": lambda g: (ng.add_node(g, {"type": ng.LFO}), ""),
    "文字": lambda g: (ng.add_node(g, {"type": ng.SOURCE, "kind": "text"}), ""),
    "形狀": lambda g: (ng.add_node(g, {"type": ng.SOURCE, "kind": "shape", "asset": {"key": assets.ASSETS[0].key, "family": assets.ASSETS[0].family}}), ""),
    "線": lambda g: (vec(g, "line"), ""), "路徑量測": lambda g: (vec(g, "measure"), ""),
    "繞線（空的）": lambda g: (ng.add_node(g, {"type": ng.REROUTE}), ""),
    "接合字串": lambda g: (filt(g, "str_join"), ""), "字串長度": lambda g: (filt(g, "str_length"), ""), "比對字串": lambda g: (filt(g, "str_match"), ""),
    "列表": lambda g: (filt(g, "list_value"), ""), "列表統計": lambda g: (filt(g, "list_stat"), ""),
    "格式化": lambda g: (filt(g, "str_format"), ""), "多輸入統計": lambda g: (filt(g, "stats"), ""), "兩點關係": lambda g: (filt(g, "two_points"), "angle"),
}


def node_socket(make, socket):
    return lambda g: (make(g), socket)


TEXT = lambda g: ng.add_node(g, {"type": ng.SOURCE, "kind": "text"})
# what a link can go into: name -> build(graph) -> (node, socket)
SINKS = {
    "輸出": lambda g: ("output", "src"),
    "模糊 圖像": node_socket(lambda g: filt(g, "builtin:blur"), "src"),
    "模糊 大小（浮點）": node_socket(lambda g: filt(g, "builtin:blur"), "param:radius"),
    "模糊 類型（選單）": node_socket(lambda g: filt(g, "builtin:blur"), "param:kind"),
    "模糊 延伸（開關）": node_socket(lambda g: filt(g, "builtin:blur"), "param:extend"),
    "數學 A": node_socket(lambda g: filt(g, "math"), "src"), "數學 運算": node_socket(lambda g: filt(g, "math"), "param:op"),
    "切換 開關": node_socket(lambda g: filt(g, "switch"), "param:use_true"), "切換 真": node_socket(lambda g: filt(g, "switch"), "yes"),
    "分離 XYZ 向量": node_socket(lambda g: filt(g, "separate_xyz"), "src"),
    "混合 B": node_socket(lambda g: filt(g, "mix"), "b"),
    "合併 XYZ X": node_socket(lambda g: filt(g, "combine_xyz"), "src"),
    "整數 值": node_socket(lambda g: filt(g, "integer"), "param:value"), "顏色 值": node_socket(lambda g: filt(g, "rgb"), "param:color"),
    "向量 值": node_socket(lambda g: filt(g, "vector"), "param:vector"),
    "浮點曲線 曲線": node_socket(lambda g: filt(g, "float_curve"), "param:curve"),
    "色帶 漸層": node_socket(lambda g: filt(g, "builtin:blender_color_ramp"), "param:ramp"),
    "文字 文字": node_socket(TEXT, ng.TEXT_SOCKET), "文字 字體": node_socket(TEXT, ng.FONT_SOCKET),
    "文字 大小": node_socket(TEXT, "param:size"), "文字 顏色": node_socket(TEXT, "param:color"), "文字 位置 X": node_socket(TEXT, "param:cx"),
    "形狀 填充圖片": node_socket(lambda g: SOURCES["形狀"](g)[0], "fill_image"),
    "線 長度": node_socket(lambda g: vec(g, "line"), "param:length"), "線 顏色": node_socket(lambda g: vec(g, "line"), "param:color"),
    "移動 矢量": node_socket(lambda g: vec(g, "move"), "v1"), "移動 位移（二維）": node_socket(lambda g: vec(g, "move"), "param:offset"),
    "陣列 份數（整數）": node_socket(lambda g: vec(g, "array"), "param:count"),
    "旋轉 繞著（選單）": node_socket(lambda g: vec(g, "rotate"), "param:about"),
    "取點連線 封閉（開關）": node_socket(lambda g: vec(g, "connect"), "param:closed"),
    "字串 值": node_socket(lambda g: ng.add_node(g, {"type": ng.STRING, "value": "a"}), ng.WORD_VALUE),
    "字體 值": node_socket(lambda g: ng.add_node(g, {"type": ng.FONT, "value": ""}), ng.WORD_VALUE),
    "聲音來源 來源": node_socket(lambda g: ng.add_node(g, {"type": ng.SOUND_SOURCE}), ng.SOUND_PICK),
    "電平 聲音": node_socket(lambda g: ng.add_node(g, {"type": ng.SOUND_LEVEL}), ng.SOUND_SOCKET),
    "波形 聲音": node_socket(lambda g: ng.add_node(g, {"type": ng.SOURCE, "kind": "waveform"}), ng.SOUND_SOCKET),
    "LFO 時間": node_socket(lambda g: ng.add_node(g, {"type": ng.LFO}), ng.LFO_TIME),
    "繞線": node_socket(lambda g: ng.add_node(g, {"type": ng.REROUTE}), "src"),
    "預覽": node_socket(lambda g: ng.add_node(g, {"type": ng.VIEWER}), "src"),
    "接合字串 A": node_socket(lambda g: filt(g, "str_join"), "src"), "格式化 值": node_socket(lambda g: filt(g, "str_format"), "t:分數"),
    "多輸入統計 2": node_socket(lambda g: filt(g, "stats"), "i2"), "打字機 進度": node_socket(lambda g: filt(g, "str_typewriter"), "param:amount"),
    "擷取字串 位置": node_socket(lambda g: filt(g, "str_slice"), "param:start"), "比對字串 方式": node_socket(lambda g: filt(g, "str_match"), "param:mode"),
    "排序列表 列表": node_socket(lambda g: filt(g, "list_sort"), "param:items"), "取第幾項 第幾項": node_socket(lambda g: filt(g, "list_item"), "param:index"),
}
PATH_SOURCES = ("輸入", "參數 float", "參數 int", "參數 bool", "參數 color", "參數 vec2", "參數 string", "參數 menu", "數值", "整數", "布林", "顏色", "向量",
                "數學", "比較", "切換", "分離 XYZ", "字串", "LFO", "文字", "形狀", "線", "路徑量測", "繞線（空的）", "場景時間",
                "接合字串", "字串長度", "比對字串", "列表", "列表統計", "格式化", "多輸入統計", "兩點關係")
PATH_SINKS = ("輸出", "數學 A", "數學 運算", "切換 開關", "切換 真", "分離 XYZ 向量", "整數 值", "向量 值", "線 長度", "線 顏色", "移動 矢量",
              "移動 位移（二維）", "陣列 份數（整數）", "旋轉 繞著（選單）", "取點連線 封閉（開關）", "LFO 時間", "繞線", "預覽",
              "接合字串 A", "打字機 進度", "擷取字串 位置", "比對字串 方式", "排序列表 列表", "取第幾項 第幾項",
              "格式化 值", "多輸入統計 2")


def reach_output(g, nid):
    """Make what node nid gives reach the 輸出, so that it is worked out: its picture, or - words, a font, a sound - through a
    node that takes those."""
    if nid == "output" or any(l["from"] == nid for l in g["links"]):
        return
    node = g["nodes"][nid]
    if node["type"] in (ng.VIEWER, ng.FRAME):
        return
    path = ng.is_path_graph(g)
    if node["type"] in ng.WORDS:
        t = ng.add_node(g, {"type": ng.SOURCE, "kind": "text"})
        g["links"].append({"from": nid, "to": t, "socket": ng.WORDS[node["type"]]})
        nid = t
    elif node["type"] == ng.SOUND_SOURCE:
        lvl = ng.add_node(g, {"type": ng.SOUND_LEVEL})
        g["links"].append({"from": nid, "to": lvl, "socket": ng.SOUND_SOCKET})
        nid = lvl
    if path and not (ng.is_vecop(g["nodes"][nid]) and g["nodes"][nid].get("op") not in ng.NUMBER_OPS or ng.is_text(g["nodes"][nid]) or ng.is_asset(g["nodes"][nid])
                     or g["nodes"][nid]["type"] == ng.REROUTE or ng.is_switch(g["nodes"][nid])):
        line = vec(g, "line")                               # (a number in a 路徑效果: it drives a path node)
        g["links"].append({"from": nid, "to": line, "socket": "param:length"})
        nid = line
    g["links"] = [l for l in g["links"] if not (l["to"] == "output" and l["socket"] == "src")] + [{"from": nid, "to": "output", "socket": "src"}]


def square():
    p = QPainterPath()
    p.addRect(QRectF(0, 0, 100, 100))
    return vector.Layer(p, fill=(0.0, 1.0, 0.0, 1.0))


class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.scene = Scene(cls.dir)
        cls.r = render.Renderer()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def effect(self, path, source, sink):
        e = fx.new_effect(fx.PATHFX if path else fx.GRAPH, "e1")
        if not e.get("graph"):
            e["graph"] = ng.new_graph(path=path)
        g = e["graph"]
        a, out = SOURCES[source](g)
        b, socket = SINKS[sink](g)
        for x in ng.exposed(g):
            e["params"][ng.expose_key(x["name"])] = copy.deepcopy(x["default"])
        e["params"].update({k: v for k, v in ng.default_params(g).items() if k not in e["params"]})
        return e, g, a, out, b, socket

    def render(self, e, path):
        """What the renderer says went wrong drawing the effect (a list), having drawn it."""
        self.r.errors = []
        if path:
            self.r.run_pathfx(e, [square()], 0, (1920, 1080))
        else:
            v = self.scene.view()
            v["tracks"][0]["clips"][0]["effects"] = [e]
            self.r.render(v, 0, W, H)
        return list(self.r.errors)

    def check(self, e, g, path, what):
        problems = validate.errors(g)
        errors = self.render(e, path)
        if problems:
            self.assertTrue(errors and all(x.startswith("節點效果：") for x in errors), f"{what}: wrong ({problems[0].message}) but drawn: {errors}")
        else:
            self.assertEqual(errors, [], f"{what}: called fine, yet drawing it failed")
        return problems

    def run_matrix(self, path, sources, sinks):
        bad = []
        for source in sources:
            for sink in sinks:
                what = f"{'路徑效果' if path else '節點效果'} {source} → {sink}"
                try:
                    e, g, a, out, b, socket = self.effect(path, source, sink)
                    if a == b:
                        continue
                    ng.connect(g, a, b, socket, out or None)                  # (never refused)
                    key = (a, out, b, ng.canonical(g, b, socket))
                    self.assertIn(key, [validate.link_key(l) for l in g["links"]], what)
                    reach_output(g, b)
                    e["params"].update({k: v for k, v in ng.default_params(g).items() if k not in e["params"]})
                    first = self.check(e, g, path, what)
                    wrong = validate.why(g, a, b, socket, out)
                    # through a 繞線: the same verdict, at the link into the socket
                    bend = ng.add_node(g, {"type": ng.REROUTE})
                    ng.disconnect(g, b, socket)
                    ng.connect(g, a, bend, "src", out or None)
                    ng.connect(g, bend, b, socket)
                    self.check(e, g, path, what + "（經過繞線）")
                    self.assertEqual(validate.why(g, bend, b, socket) is None, wrong is None, what + "（經過繞線）")
                    # the 繞線 dissolved: the link is as it was
                    ng.dissolve(g, bend)
                    self.assertIn(key, [validate.link_key(l) for l in g["links"]], what + "（溶解繞線）")
                    self.assertEqual(sorted(p.message for p in validate.errors(g)), sorted(p.message for p in first), what + "（溶解繞線）")
                    ng.migrate(g)                                             # (and loading it again changes nothing)
                    self.assertIn(key, [validate.link_key(l) for l in g["links"]], what + "（重新載入）")
                except Exception as exc:                                      # (every pair is tried: all that fail are told)
                    bad.append(f"{what}: {type(exc).__name__}: {str(exc)[:300]}")
        self.assertEqual(bad, [], "\n" + "\n".join(bad))

    def test_every_output_into_every_input_of_a_node_effect(self):
        self.run_matrix(False, SOURCES, SINKS)

    def test_the_editor_shows_every_link_without_an_error_of_its_own(self):
        from kiasecut.ui.node_editor import NodeEditor
        ed = NodeEditor()
        ed.resize(900, 600)
        failed, raised = [], []
        ed.failed.connect(failed.append)
        old, sys.excepthook = sys.excepthook, lambda *x: raised.append(f"{x[0].__name__}: {x[1]}")
        bad = []
        try:
            for path, sources, sinks in ((False, SOURCES, SINKS), (True, PATH_SOURCES, PATH_SINKS)):
                for source in sources:
                    for sink in sinks:
                        e, g, a, out, b, socket = self.effect(path, source, sink)
                        if a == b:
                            continue
                        ng.connect(g, a, b, socket, out or None)
                        ed.show_clip({"id": "c1", "type": "image", "effects": [e]})
                        why = validate.why(g, a, b, socket, out)
                        if why or (len(source) + len(sink)) % 5 == 0:         # (painted too: every wrong one, and some of the rest)
                            ed.view.fit()
                            ed.grab()
                        shown = [ln.problem for ln, x, y, sk, o in ed.view.link_items if (x, y, o) == (a, b, out) and ng.canonical(g, b, sk) == ng.canonical(g, b, socket)]
                        if shown != [why] or failed or raised:
                            bad.append(f"{'路徑效果' if path else '節點效果'} {source} → {sink}: shown {shown}, wrong {why!r}, {failed + raised}")
                            del failed[:], raised[:]
            ed.grab()
        finally:
            sys.excepthook = old
        self.assertEqual(bad, [], "\n" + "\n".join(bad[:40]))

    def test_every_output_into_every_input_of_a_path_effect(self):
        self.run_matrix(True, PATH_SOURCES, PATH_SINKS)


class EditAudit(unittest.TestCase):
    """The same through the edit functions the window calls, with undo: a link made, moved and undone leaves the project as it was."""

    def test_connect_relink_dissolve_and_undo(self):
        p = proj()
        h = edit.History(p)
        e = h.do("fx", edit.add_effect, "c1", fx.GRAPH)
        eid = e["id"]
        graph = lambda: edit.find(p, "c1")[1]["effects"][0]["graph"]
        add = lambda node: h.do("add", edit.add_graph_node, "c1", eid, node)
        s, blur, math, bend = add({"type": ng.STRING, "value": "3"}), add({"type": "filter", "ref": "builtin:blur"}), \
            add({"type": "filter", "ref": N + "math"}), add({"type": ng.REROUTE})
        before = copy.deepcopy(graph())
        h.do("link", edit.connect_graph, "c1", eid, s, blur, "param:kind")                 # (a string into a menu: made, and wrong)
        self.assertIsNotNone(validate.why(graph(), s, blur, "param:kind"))
        h.do("move", edit.relink_graph, "c1", eid, s, math, "src", "", blur, "param:kind")  # (moved onto 數學's A: read as a number)
        self.assertEqual(validate.errors(graph()), [])
        self.assertEqual([l for l in graph()["links"] if l["to"] == blur], [])
        h.do("bend", edit.insert_graph_node, "c1", eid, bend, s, math, "src")
        self.assertEqual(validate.errors(graph()), [])
        h.do("dissolve", edit.dissolve_graph_node, "c1", eid, bend)
        self.assertIn({"from": s, "to": math, "socket": "src"}, graph()["links"])
        for _ in range(4):
            h.undo()
        self.assertEqual(graph(), before)
        for _ in range(4):
            h.redo()
        self.assertIn({"from": s, "to": math, "socket": "src"}, graph()["links"])


if __name__ == "__main__":
    unittest.main()
