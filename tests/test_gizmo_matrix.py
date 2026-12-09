"""Every node that has handles (gizmos.SPECS and 移動點), in a plain effect, in a node effect (VFX) and in a 路徑效果: the handles are on the
preview and on the node editor's backdrop when that one node (or effect) is picked, a drag on either writes the parameter, and with several
nodes / clips picked there are none."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import assets, edit, fx, gizmos, nodegraph as ng  # noqa: E402
from kiasecut.ui.node_editor import NodeEditor  # noqa: E402
from kiasecut.ui.preview import Preview  # noqa: E402
from test_edit import S, proj  # noqa: E402

APP = QApplication.instance() or QApplication([])
NONE = Qt.KeyboardModifier.NoModifier
BW, BH = 1920.0, 1080.0
EXTRA = {"builtin:blender_glare": {"type": "Sun Beams"}}          # (handles that are there only with some setting)
GRAPH_ONLY = {"builtin:nodes/split"}                               # (a node: no effect of its own)


def to_widget(h):
    x, y = h["local"]
    return QPoint(round(480 + x / 2), round(270 + y / 2))        # (960 x 540 preview: half scale, the clip fills it)


class Base(unittest.TestCase):
    def setUp(self):
        self.p = proj()
        self.clip = edit.find(self.p, "c1")[1]

    def preview(self, eid, nid=None, ids=None):
        pv = Preview()
        pv.resize(960, 540)
        pv.set_scene(self.p, S // 2, "c1", ids)
        pv.set_gizmo(eid, nid)
        return pv

    def drag_on_preview(self, pv, h):
        got = []
        pv.paramsCommitted.connect(lambda *a: got.append(a))
        a = to_widget(h)
        b = a + QPoint(40, 25)
        QTest.mousePress(pv, Qt.LeftButton, NONE, a)
        QTest.mouseMove(pv, QPoint((a.x() + b.x()) // 2, (a.y() + b.y()) // 2))
        QTest.mouseMove(pv, b)
        QTest.mouseRelease(pv, Qt.LeftButton, NONE, b)
        return got

    def drag_on_backdrop(self, pv, nid):
        """The node editor's backdrop fed by the preview as the main window does it."""
        view = NodeEditor().view
        view.resize(400, 300)
        img = QImage(192, 108, QImage.Format_RGB32)
        img.fill(0)
        view.set_backdrop(img)
        view.set_backdrop_visible(True)
        view.gizmo_source = pv.gizmo_frame
        done = []
        view.gizmoCommitted.connect(lambda *a: done.append(a))
        g = pv.gizmo_frame()
        if g is None:
            return None, done
        _cid, e, box, _n = g
        hs = gizmos.handles(e, box.t, box.bw, box.bh)
        if not hs:
            return [], done
        h = hs[-1]
        to_view = view._canvas_to_view(box)
        from PySide6.QtCore import QPointF
        a = to_view.map(box.xf().map(QPointF(*h["local"])))
        if view._gizmo_hit(a) is None:
            return hs, done
        b = a + QPointF(25, 15)
        QTest.mousePress(view.viewport(), Qt.LeftButton, NONE, a.toPoint())
        QTest.mouseMove(view.viewport(), ((a + b) / 2).toPoint())
        QTest.mouseMove(view.viewport(), b.toPoint())
        QTest.mouseRelease(view.viewport(), Qt.LeftButton, NONE, b.toPoint())
        return hs, done


class PlainEffectTests(Base):
    def test_every_effect_with_handles(self):
        for ref in gizmos.SPECS:
            if ref in GRAPH_ONLY:
                continue
            with self.subTest(ref=ref):
                self.p = proj()
                self.clip = edit.find(self.p, "c1")[1]
                e = edit.add_effect(self.p, "c1", ref)
                e["params"].update(EXTRA.get(ref, {}))
                pv = self.preview(e["id"])
                hs = gizmos.handles(pv.gizmo_effect(pv.selected_box()), S // 2, pv.selected_box().dw, pv.selected_box().dh)
                self.assertTrue(hs, "no handles on the preview")
                got = self.drag_on_preview(pv, hs[-1])
                self.assertTrue(got, "drag on the preview wrote nothing")
                self.assertEqual(got[-1][1], "fx:" + e["id"])
                hs, done = self.drag_on_backdrop(self.preview(e["id"]), None)
                self.assertTrue(hs, "no handles on the backdrop")
                self.assertTrue(done, "drag on the backdrop wrote nothing")
                # several clips picked: no handles on either
                multi = self.preview(e["id"], ids={"c1", "c2"})
                self.assertIsNone(multi.gizmo_effect(multi.selected_box()))
                self.assertIsNone(multi.gizmo_frame())
                # another effect picked (or none): none
                self.assertIsNone(self.preview(None).gizmo_effect(self.preview(None).selected_box()))


class NodeEffectTests(Base):
    def test_every_node_with_handles_in_a_node_effect(self):
        for ref in gizmos.SPECS:
            with self.subTest(ref=ref):
                self.p = proj()
                self.clip = edit.find(self.p, "c1")[1]
                eff = edit.add_effect(self.p, "c1", fx.GRAPH)
                n = edit.add_graph_node(self.p, "c1", eff["id"], {"type": "filter", "ref": ref})
                for k, v in EXTRA.get(ref, {}).items():
                    eff["params"][ng.param_key(n, k)] = v
                pv = self.preview(eff["id"], n)
                box = pv.selected_box()
                stand = pv.gizmo_effect(box)
                self.assertIsNotNone(stand, "no handles on the preview")
                hs = gizmos.handles(stand, S // 2, box.dw, box.dh)
                self.assertTrue(hs)
                got = self.drag_on_preview(pv, hs[-1])
                self.assertTrue(got, "drag on the preview wrote nothing")
                keys = got[-1][2]
                self.assertTrue(all(k.startswith(n + ".") for k in keys), keys)
                hs, done = self.drag_on_backdrop(self.preview(eff["id"], n), n)
                self.assertTrue(hs, "no handles on the backdrop")
                self.assertTrue(done, "drag on the backdrop wrote nothing")
                # the handles belong to the picked node only: another node (or none) has none
                other = edit.add_graph_node(self.p, "c1", eff["id"], {"type": "filter", "ref": "builtin:blur"})
                pv2 = self.preview(eff["id"], other)
                self.assertIsNone(pv2.gizmo_effect(pv2.selected_box()))
                pv3 = self.preview(eff["id"], None)
                self.assertIsNone(pv3.gizmo_effect(pv3.selected_box()))
                multi = self.preview(eff["id"], n, ids={"c1", "c2"})
                self.assertIsNone(multi.gizmo_effect(multi.selected_box()))


class MovePointsTests(Base):
    def shape_graph(self):
        eff = edit.add_effect(self.p, "c1", fx.GRAPH)
        shape = edit.add_graph_node(self.p, "c1", eff["id"], {"type": "source", "kind": "shape", "asset": {"key": "shape.rect", "colors": ("#ffffff", "#000000")}})
        eff["sources"][shape].update(cx=0.0, cy=0.0, w=0.2, h=0.2)
        node = edit.add_graph_node(self.p, "c1", eff["id"], {"type": "source", "kind": "vector", "op": "movepoints"})
        edit.connect_graph(self.p, "c1", eff["id"], shape, node, "v1")
        return eff, node

    def check(self, eff, node, n_points):
        pv = self.preview(eff["id"], node)
        box = pv.selected_box()
        stand = pv.gizmo_effect(box)
        self.assertIsNotNone(stand, "no handles on the preview")
        hs = gizmos.handles(stand, S // 2, box.dw, box.dh)
        self.assertEqual(len(hs), n_points)
        got = self.drag_on_preview(pv, hs[0])
        self.assertTrue(got, "drag on the preview wrote nothing")
        self.assertIn(node + ".edits", got[-1][2])
        hs, done = self.drag_on_backdrop(self.preview(eff["id"], node), node)
        self.assertTrue(hs and done, "backdrop: handles %s, drag %s" % (bool(hs), bool(done)))
        self.assertIn(node + ".edits", done[-1][2])
        multi = self.preview(eff["id"], node, ids={"c1", "c2"})
        self.assertIsNone(multi.gizmo_effect(multi.selected_box()))

    def test_in_a_node_effect(self):
        eff, node = self.shape_graph()
        self.check(eff, node, 4)

    def test_in_a_path_effect(self):
        eff = edit.add_effect(self.p, "c1", fx.PATHFX)
        node = edit.add_graph_node(self.p, "c1", eff["id"], {"type": "source", "kind": "vector", "op": "movepoints"})
        edit.connect_graph(self.p, "c1", eff["id"], "input", node, "v1")
        edit.connect_graph(self.p, "c1", eff["id"], node, "output", "src")
        self.clip["asset"] = assets.make(assets.get("shape.rect"), "#ff8800", "", 1920, 1080)
        self.clip["asset"].update(w=960, h=540)
        self.clip["media"] = {"path": "/none.svg", "width": 960, "height": 540}
        self.check(eff, node, 4)

    def test_other_path_nodes_have_none(self):
        eff, node = self.shape_graph()
        eff["graph"]["nodes"][node]["op"] = "wave"
        self.assertIsNone(gizmos.node_effect(eff, node, self.clip))


class MultiSelectTests(unittest.TestCase):
    def test_two_nodes_picked_in_the_node_editor_pick_none(self):
        p = proj()
        eff = edit.add_effect(p, "c1", fx.GRAPH)
        a = edit.add_graph_node(p, "c1", eff["id"], {"type": "filter", "ref": "builtin:swirl"})
        b = edit.add_graph_node(p, "c1", eff["id"], {"type": "filter", "ref": "builtin:bulge"})
        ed = NodeEditor()
        ed.show_clip(edit.find(p, "c1")[1], eff["id"])
        got = []
        ed.nodeSelected.connect(lambda e, n: got.append(n))
        items = ed.view.items_by_id
        self.assertIn(a, items)
        items[a].setSelected(True)
        ed.selection_changed()
        items[b].setSelected(True)
        ed.selection_changed()
        self.assertEqual(got, [a, ""])


if __name__ == "__main__":
    unittest.main()
