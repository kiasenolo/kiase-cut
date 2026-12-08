"""A node group's interface (Blender's group interface): a group node's number inputs hold their own values (each group node its
own, bound to the members they feed while nothing outside is linked in), and inside a group the 參數 panel lists its inputs and
outputs to rename, move, take away, and a number input's range and default."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import edit, fx, nodegraph as ng, project, render  # noqa: E402
from test_compound_mask import HAVE_GL, Scene, W, H, rgb  # noqa: E402
from test_edit import proj  # noqa: E402

APP = QApplication.instance() or QApplication([])


def grouped():
    """A node effect: 輸入 → a group holding an 曝光 node (its picture and its 曝光 are the group's inputs) → 輸出."""
    p = proj()
    eff = edit.add_effect(p, "c1", fx.GRAPH)
    eid = eff["id"]
    x = edit.add_graph_node(p, "c1", eid, {"type": ng.FILTER, "ref": "builtin:nodes/exposure"})
    edit.connect_graph(p, "c1", eid, "input", x, "src")
    edit.connect_graph(p, "c1", eid, x, "output", "src")
    gid = edit.group_graph_nodes(p, "c1", eid, [x])
    num = edit.group_port(p, "c1", eid, gid, x, socket=ng.PARAM + "exposure")
    project.sync_vfx(p, [eff])                          # (as History does after an edit: the VFX Node takes the group's new input)
    return p, eff, x, gid, num


class GroupValueTests(unittest.TestCase):
    def setUp(self):
        self.p, self.eff, self.x, self.gid, self.num = grouped()
        self.g = self.eff["graph"]

    def test_a_number_input_starts_with_what_the_member_holds_and_binds_it(self):
        key = ng.group_value_key(self.gid, self.num)
        self.assertEqual(self.eff["params"][key], 0.0)
        self.assertEqual(ng.group_input_param(self.g, self.gid, self.num).type, "float")
        picture = next(i["name"] for i in self.g["nodes"][self.gid]["inputs"] if i["name"] != self.num)
        self.assertIsNone(ng.group_input_param(self.g, self.gid, picture))           # (a picture: no field)
        self.assertEqual(ng.binds(self.g, self.eff["params"]), {(self.x, ng.PARAM + "exposure"): ng.group_value_name(self.gid, self.num)})
        self.assertEqual(ng.binds(self.g), {})                                       # (without params: only the effect's own)

    def test_its_value_reaches_the_member_and_a_link_in_takes_over(self):
        edit.set_param(self.p, "c1", "fx:" + self.eff["id"], ng.group_value_key(self.gid, self.num), 2.0, 0)
        bound = ng.binds(self.g, self.eff["params"])
        self.assertEqual(ng.bound_value(self.eff["params"], bound, self.x, "exposure"), 2.0)
        v = edit.add_graph_node(self.p, "c1", self.eff["id"], {"type": ng.FILTER, "ref": "builtin:nodes/value"})
        edit.connect_graph(self.p, "c1", self.eff["id"], v, self.gid, self.num)
        self.assertNotIn((self.x, ng.PARAM + "exposure"), ng.binds(self.g, self.eff["params"]))

    def test_an_old_group_without_a_value_keeps_the_members_own(self):
        self.eff["params"].pop(ng.group_value_key(self.gid, self.num))
        self.eff["params"][ng.param_key(self.x, "exposure")] = 1.25
        self.assertEqual(ng.binds(self.g, self.eff["params"]), {})
        self.assertEqual(ng.group_value(self.g, self.eff["params"], self.gid, self.num), 1.25)
        edit.set_param(self.p, "c1", "fx:" + self.eff["id"], ng.group_value_key(self.gid, self.num), 0.5, 0)     # (the field makes one)
        self.assertEqual(self.eff["params"][ng.group_value_key(self.gid, self.num)], 0.5)

    def test_the_interface_renames_ranges_and_sets_the_default_of_new_group_nodes(self):
        eid, key = self.eff["id"], ng.group_value_key(self.gid, self.num)
        edit.set_param(self.p, "c1", "fx:" + eid, key, 5.0, 0)
        edit.edit_group_socket(self.p, "c1", eid, self.gid, "input", self.num, {"label": "亮度", "lo": -1, "hi": 1, "default": 0.5})
        project.sync_vfx(self.p, [self.eff])
        q = ng.group_input_param(self.g, self.gid, self.num)
        self.assertEqual((q.label, q.lo, q.hi, q.default), ("亮度", -1.0, 1.0, 0.5))
        self.assertEqual(self.eff["params"][key], 1.0)                              # (held inside the new range)
        new = edit.duplicate_graph_nodes(self.p, "c1", eid, [self.gid])[0]
        self.assertEqual(self.eff["params"][ng.group_value_key(new, self.num)], 1.0)  # (a copy keeps the value)
        self.eff["params"].pop(ng.group_value_key(new, self.num))
        ng.fill_group_values(self.g, self.eff["params"])
        self.assertEqual(self.eff["params"][ng.group_value_key(new, self.num)], 0.5)  # (a new one starts at the default)
        with self.assertRaises(edit.EditError):
            picture = next(i["name"] for i in self.g["nodes"][self.gid]["inputs"] if i["name"] != self.num)
            edit.edit_group_socket(self.p, "c1", eid, self.gid, "input", picture, {"lo": 0})

    def test_moving_and_taking_sockets_away(self):
        eid = self.eff["id"]
        names = lambda: [i["name"] for i in self.g["nodes"][self.gid]["inputs"]]
        first = names()[0]
        edit.move_group_socket(self.p, "c1", eid, self.gid, "input", first, 1)
        self.assertEqual(names()[1], first)
        edit.remove_group_socket(self.p, "c1", eid, self.gid, "input", self.num)
        self.assertNotIn(self.num, names())
        self.assertNotIn(ng.group_value_key(self.gid, self.num), self.eff["params"])
        out = self.g["nodes"][self.gid]["outputs"][0]["name"]
        edit.remove_group_socket(self.p, "c1", eid, self.gid, "output", out)
        self.assertEqual(self.g["nodes"][self.gid]["outputs"], [])
        self.assertFalse(any(l["from"] == self.gid for l in self.g["links"]))


@unittest.skipUnless(HAVE_GL, "needs OpenGL")
class GroupValueRenderTests(unittest.TestCase):
    def test_the_group_nodes_value_is_what_the_picture_gets(self):
        from kiasecut import glrender
        s = Scene(tempfile.mkdtemp())
        p, eff, x, gid, num = grouped()
        view = s.view()
        view["tracks"][0]["clips"][0]["effects"] = [eff]
        out = []
        for r in (render.Renderer(), glrender.GLRenderer()):
            plain = rgb(r.render(view, 0, W, H), W // 2, H // 2)
            eff["params"][ng.group_value_key(gid, num)] = -10.0
            dark = rgb(r.render(view, 0, W, H), W // 2, H // 2)
            eff["params"][ng.group_value_key(gid, num)] = 0.0
            self.assertEqual(r.errors, [], type(r).__name__)
            out.append((plain, dark))
            self.assertGreater(sum(plain), 60, type(r).__name__)
            self.assertLess(sum(dark), 6, type(r).__name__)


class GroupPanelTests(unittest.TestCase):
    def test_inside_a_group_the_panel_lists_its_interface(self):
        from test_node_editor import clip_with
        from kiasecut.ui.node_editor import NodeEditor
        _p, eff, x, gid, num = grouped()
        ed = NodeEditor()
        ed.resize(800, 400)
        ed.show()
        ed.show_clip({"id": "c1", "type": "image", "effects": [eff]})
        APP.processEvents()
        it = ed.view.items_by_id[gid]
        self.assertIn(("param", num), [(r["kind"], r["socket"]) for r in it.rows])
        ed.enter(gid)
        ed.panel.show()
        ed.fill_panel()
        self.assertTrue(ed.panel.group)
        xs = ed.group_interface(gid)
        self.assertEqual([x["type"] for x in xs], ["input", "float", "output"])
        got = []
        ed.groupSocketEdited.connect(lambda *a: got.append(a))
        ed.panel.edited.emit("input:" + num, {"label": "亮度"})
        self.assertEqual(got, [(eff["id"], gid, "input", num, {"label": "亮度"})])
        ed.leave()
        ed.fill_panel()
        self.assertFalse(ed.panel.group)
        ed.close()


if __name__ == "__main__":
    unittest.main()
