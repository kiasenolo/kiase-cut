"""輸出沒有接: a node effect whose 預覽 shows something while its 輸出 takes nothing is asked about before an export."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tests  # noqa: E402,F401
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from kiasecut import edit, fx, nodegraph as ng, project, unwired  # noqa: E402
from kiasecut.ui.main_window import MainWindow  # noqa: E402
from test_drawn_path_node import scene  # noqa: E402
from unittest import mock  # noqa: E402

APP = QApplication.instance() or QApplication([])


def of(p, eid, type_):
    return next(n for n, d in edit.graph_of(p, "a", eid)["nodes"].items() if d["type"] == type_)


def cut_off(p):
    """A node effect on clip a as the user's was: what it makes goes to the 預覽 only. Its id."""
    eid = edit.add_effect(p, "a", fx.GRAPH)["id"]
    out = of(p, eid, ng.OUTPUT)
    edit.graph_of(p, "a", eid)["links"][:] = [l for l in edit.graph_of(p, "a", eid)["links"] if l["to"] != out]
    nid = edit.add_graph_node(p, "a", eid, {"type": ng.VIEWER})
    edit.connect_graph(p, "a", eid, of(p, eid, ng.INPUT), nid, "src")
    return eid


class FoundTests(unittest.TestCase):
    def found(self, p):
        return [(c["id"], e["id"]) for _kid, c, e in unwired.found(p, [p["active_timeline"]])]

    def test_only_what_an_export_would_lack(self):
        p = project.link(scene())
        eid = cut_off(p)
        self.assertEqual(self.found(p), [("a", eid)])
        edit.connect_graph(p, "a", eid, of(p, eid, ng.INPUT), of(p, eid, ng.OUTPUT), "src")
        self.assertEqual(self.found(p), [])                      # (both wired, to whatever: a 預覽 is there to look at something else)

    def test_nothing_looked_at(self):
        """An empty graph, or one without a 預覽: what the editor shows is what the export does."""
        p = project.link(scene())
        eid = cut_off(p)
        g = edit.graph_of(p, "a", eid)
        g["links"][:] = [l for l in g["links"] if l["to"] != of(p, eid, ng.VIEWER)]
        self.assertEqual(self.found(p), [])

    def test_not_what_is_off_or_hidden(self):
        p = project.link(scene())
        eid = cut_off(p)
        e = next(e for e in edit.find(p, "a")[1]["effects"] if e["id"] == eid)
        e["disabled"] = True
        self.assertEqual(self.found(p), [])
        del e["disabled"]
        for key in ("hidden", "reference"):
            edit.find(p, "a")[0][key] = True
            self.assertEqual(self.found(p), [], key)
            del edit.find(p, "a")[0][key]
        self.assertEqual(self.found(p), [("a", eid)])

    def test_inside_a_compound_once(self):
        p = project.link(scene())
        eid = cut_off(p)
        inst = edit.make_compound(p, p, ["a"], 0)
        edit.duplicate_clips(p, p, [inst["id"]])
        self.assertEqual(self.found(p), [("a", eid)])

    def test_a_still_asks_only_what_is_on_it(self):
        p = project.link(scene())
        eid = cut_off(p)
        edit.move(p, "a", 2_000_000, "t")
        kid = [p["active_timeline"]]
        self.assertEqual([len(unwired.found(p, kid, t)) for t in (0, 2_000_000, 5_999_999, 6_000_000)], [0, 1, 1, 0])
        edit.make_compound(p, p, ["a"], 0)                        # (inside one: by the time inside it)
        self.assertEqual([len(unwired.found(p, kid, t)) for t in (0, 2_000_000, 5_999_999, 6_000_000)], [0, 1, 1, 0])
        self.assertEqual(self.found(p), [("a", eid)])

    def test_a_mask_and_a_source(self):
        """A compound that only cuts a clip, or is only read by a node effect."""
        for way in ("mask", "source"):
            p = project.link(scene())
            eid = cut_off(p)
            inst = edit.make_compound(p, p, ["a"], 0)
            kid = inst["compound_id"]
            c = edit.find(p, inst["id"])[1]
            plain = scene()["tracks"][-1]["clips"][0]
            for k in ("compound", "compound_id", "tracks"):
                c.pop(k, None)
            c.update(type="image", media=plain["media"])
            if way == "mask":
                c["mask"] = {"kind": "compound", "compound_id": kid, "enabled": True}
            else:
                other = edit.add_effect(p, c["id"], fx.GRAPH)["id"]
                next(e for e in c["effects"] if e["id"] == other)["sources"] = {"n": {"kind": "compound", "compound_id": kid}}
            self.assertEqual(self.found(p), [("a", eid)], way)
            if way == "mask":
                c["mask"]["enabled"] = False
                self.assertEqual(self.found(p), [])

    def test_the_nodes_of_a_text(self):
        p = project.link(scene())
        t = edit.add_text(p, 0)
        edit.set_text_nodes(p, t["id"], True)
        g = edit.find(p, t["id"])[1]["text"]["nodes"]["graph"]
        src, out = next(l["from"] for l in g["links"]), next(n for n, d in g["nodes"].items() if d["type"] == ng.OUTPUT)
        g["nodes"]["v"] = {"type": ng.VIEWER, "x": 0.0, "y": 0.0}
        g["links"][:] = [dict(l, to="v") if l["to"] == out else l for l in g["links"]]
        self.assertEqual([x[0] for x in self.found(p)], [t["id"]], src)
        edit.set_text_nodes(p, t["id"], False)
        self.assertEqual(self.found(p), [])


class WindowTests(unittest.TestCase):
    def setUp(self):
        self.win = MainWindow()
        self.win.relink = lambda p: True
        self.win.show()
        self.addCleanup(self.win.close)
        self.addCleanup(setattr, self.win, "dirty", False)
        self.asked = []

    def press(self, word):
        def run(box):
            self.asked.append((box.windowTitle(), box.text()))
            next(b for b in box.buttons() if b.text() == word).click()
            return 0
        return mock.patch.object(QMessageBox, "exec", run)

    def test_the_question(self):
        p = project.link(scene())
        eid = cut_off(p)
        self.win.set_project(p)
        with self.press("取消"):
            self.assertFalse(self.win.unwired_output.may_export([None]))
        self.assertEqual(self.asked[0][0], "輸出沒有接")
        self.assertIn("▸ a", self.asked[0][1])
        with self.press("照樣匯出"):
            self.assertTrue(self.win.unwired_output.may_export([None]))
        with self.press("打開節點圖"):
            self.assertFalse(self.win.unwired_output.may_export([None]))
        self.assertEqual((self.win.timeline.selected_id, self.win.nodes.eid), ("a", eid))

    def test_every_export_asks(self):
        p = project.link(scene())
        cut_off(p)
        kid = edit.make_compound(p, p, ["a"], 0)["compound_id"]
        self.win.set_project(p)
        for go in (self.win.export, self.win.export_still, lambda: self.win.export_compound_stills([(kid, None)])):
            self.asked.clear()
            with self.press("取消"), mock.patch("kiasecut.ui.window_export.ExportDialog", side_effect=AssertionError), \
                    mock.patch("kiasecut.ui.window_export.StillDialog", side_effect=AssertionError):
                go()
            self.assertEqual(len(self.asked), 1)

    def test_nothing_to_ask(self):
        self.win.set_project(project.link(scene()))
        with self.press("取消"):
            self.assertTrue(self.win.unwired_output.may_export([None]))
        self.assertEqual(self.asked, [])


if __name__ == "__main__":
    unittest.main()
