"""Room for an opened sound graph: the mixer gives its height way, Ctrl+Space enlarges it, closing puts it back."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QSettings, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QKeyEvent  # noqa: E402
QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, tempfile.mkdtemp())
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tempfile.mkdtemp())
from PySide6.QtCore import QEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut.ui.main_window import MainWindow  # noqa: E402
from test_soundedit import make  # noqa: E402

APP = QApplication.instance() or QApplication([])
HOME = tempfile.mkdtemp()
MainWindow.app_root = lambda self: HOME
MainWindow.default_library_root = lambda self: os.path.join(HOME, "Library")
MainWindow.show_project_manager = lambda self, *a, **k: None       # (a modal dialog would wait for a click)


def run_for(seconds):
    loop = QEventLoop()
    QTimer.singleShot(round(seconds * 1000), loop.quit)
    loop.exec()


class RetouchPageTests(unittest.TestCase):
    def test_the_page_shows_the_design_layout_and_gives_it_back(self):
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.resize(1500, 950)
        win.show()
        win.set_project(make())
        run_for(0.3)
        before = win.layout_key
        self.assertNotIn("builtin:design", win.layout_keys())         # (the 剪輯 page's layouts leave it to the 製圖 page)
        win.page_tabs.setCurrentIndex(2)
        run_for(0.3)
        self.assertTrue(win.retouch_open)
        self.assertEqual(win.layout_key, "builtin:design")
        self.assertFalse(win.panels.docks["tools"].user_closed)
        self.assertGreater(win.panels.docks["preview"].width(), 600)  # (the picture is the biggest thing in it)
        self.assertEqual(win.settings().value("layout"), before)      # (the next start opens the 剪輯 page's layout)
        win.page_tabs.setCurrentIndex(1)                              # 聲音 from 製圖: one page at a time
        run_for(0.3)
        self.assertFalse(win.retouch_open)
        self.assertTrue(win.audio_page_open())
        win.page_tabs.setCurrentIndex(2)
        run_for(0.3)
        self.assertTrue(win.retouch_open)
        self.assertFalse(win.audio_page_open())
        win.page_tabs.setCurrentIndex(0)
        run_for(0.3)
        self.assertFalse(win.retouch_open)
        self.assertEqual(win.layout_key, before)
        self.assertTrue(win.panels.docks["tools"].user_closed)


    def test_the_layers_of_a_picture_take_the_timelines_place_on_the_edit_page(self):
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.resize(1500, 950)
        win.show()
        p = make()
        p["compounds"]["k1"] = {"name": "pic", "width": 640, "height": 360, "duration_us": 1, "static": True,
                                "tracks": [{"id": "i0", "kind": "video", "name": "v", "clips": []}]}
        win.set_project(p)
        run_for(0.3)
        win.open_in_tab("k1")
        run_for(0.3)
        self.assertTrue(win.editing_static())
        self.assertEqual(win.lower_stack.currentWidget(), win.layers_slot)       # (the layers are where the timeline was)
        self.assertIs(win.layers.parent(), win.layers_slot)
        self.assertFalse(win.panels.docks["layers"].isVisible())                  # (no tab for them on this page)
        win._fill_panel_actions()
        self.assertNotIn("圖層", [a.text() for a in win.panel_actions])           # (not in 視窗 either)
        win.page_tabs.setCurrentIndex(2)                                          # 製圖: a panel of their own
        run_for(0.3)
        win._fill_panel_actions()
        self.assertIn("圖層", [a.text() for a in win.panel_actions])
        self.assertIs(win.layers.parent(), win.layers_dock)
        self.assertEqual(win.lower_stack.currentWidget(), win.lower_stack.widget(0))
        self.assertTrue(win.panels.docks["layers"].isVisible())
        win.page_tabs.setCurrentIndex(0)
        run_for(0.3)
        self.assertIs(win.layers.parent(), win.layers_slot)
        self.assertEqual(win.lower_stack.currentWidget(), win.layers_slot)
        self.assertFalse(win.panels.docks["layers"].isVisible())

    def test_a_project_saved_on_the_page_keeps_both_layouts(self):
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.resize(1500, 950)
        win.show()
        win.set_project(make())
        run_for(0.3)
        edit_key = win.layout_key
        win.page_tabs.setCurrentIndex(2)
        run_for(0.3)
        ws = win.workspace_state()
        self.assertEqual(ws["page"], "retouch")
        self.assertEqual(ws["layout"], edit_key)                      # (the 剪輯 page's layout: not the 製圖 page's panels over it)
        self.assertIn("tools", ws["panels"]["closed"])
        self.assertNotIn("tools", ws["retouch"]["closed"])
        win.page_tabs.setCurrentIndex(0)
        run_for(0.3)
        ws2 = win.workspace_state()
        self.assertNotIn("page", ws2)
        self.assertIn("tools", ws2["panels"]["closed"])
        self.assertNotIn("tools", ws2["retouch"]["closed"])           # (the 製圖 page's, kept for the next time)
        win.restore_workspace(ws)                                     # (opening it again: back on the 製圖 page, the 剪輯 page as it was)
        run_for(0.3)
        self.assertTrue(win.retouch_open)
        win.page_tabs.setCurrentIndex(0)
        run_for(0.3)
        self.assertEqual(win.layout_key, edit_key)
        self.assertTrue(win.panels.docks["tools"].user_closed)


class SpaceTests(unittest.TestCase):
    def test_open_enlarge_close(self):
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.resize(1400, 1000)
        win.show()
        win.set_project(make())
        win.set_audio_page(True)
        run_for(0.4)
        page = win.audio_page
        page.select(("track", "t0"))
        self.assertFalse(page.graph_shown)
        self.assertIsNotNone(page.panels.layout.group_of("nodes"))     # (its panel is open: a tab of the mixer's, with its note)
        self.assertFalse(page.nodes.isVisible())
        page.add_effect("graph", ("track", "t0"))
        run_for(0.4)
        self.assertTrue(page.graph_shown)
        self.assertIsNotNone(page.panels.layout.group_of("nodes"))
        self.assertTrue(page.nodes.isVisible())
        view = page.nodes.view
        view.setFocus()
        for kind in (QEvent.KeyPress, QEvent.KeyRelease):
            APP.sendEvent(view, QKeyEvent(kind, Qt.Key_Space, Qt.ControlModifier))
        self.assertTrue(page.enlarged)
        page.enlarge_graph()
        self.assertFalse(page.enlarged)
        page.close_graph()
        run_for(0.2)
        self.assertFalse(page.nodes.isVisible())              # (the panel stays, showing its note)


class AddTests(unittest.TestCase):
    def setUp(self):
        win = self.win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.resize(1400, 1000)
        win.show()
        win.set_project(make())
        win.set_audio_page(True)
        run_for(0.3)
        self.page = win.audio_page
        self.page.select(("track", "t0"))
        self.page.add_effect("graph", ("track", "t0"))
        run_for(0.3)
        self.ed = self.page.nodes

    def boxes(self):
        return [(i.pos().x(), i.pos().y(), i.w, i.h) for k, i in self.ed.view.nodes.items()]

    def touching(self):
        b = self.boxes()
        from PySide6.QtCore import QRectF
        r = [QRectF(*x) for x in b]
        return any(r[i].intersects(r[j]) for i in range(len(r)) for j in range(i + 1, len(r)))

    def test_a_node_made_on_another_goes_aside(self):
        from kiasecut import soundedit
        ed = self.ed
        a = ed.edit("x", soundedit.add_node, "eq", 300.0, 40.0)
        run_for(0.1)
        item = ed.view.nodes[a]
        spot = ed.free_spot(a)
        self.assertIsNone(spot)                     # (nothing in the way)
        ed.edit("x", soundedit.add_node, "gain", item.pos().x() + 10, item.pos().y() + 10)
        run_for(0.1)
        made = max((k for k in ed.view.nodes if k[0] == "n"), key=lambda k: int(k[1:]))
        spot = ed.free_spot(made)
        self.assertIsNotNone(spot)
        ed.edit("x", soundedit.move_nodes, {made: spot})
        run_for(0.1)
        self.assertFalse(self.touching())

    def test_the_button_puts_the_node_after_the_selected_one(self):
        ed = self.ed
        ed.view.set_selected({"in"})
        feed = ed.after_selected()
        self.assertEqual(feed[0], "in")
        self.assertEqual(feed[2], ["in", 0, "out", 0])          # (into the wire leaving it)
        ed.view.set_selected({"out"})
        self.assertIsNone(ed.after_selected())                  # (nothing leaves 輸出)
        ed.view.set_selected(())
        self.assertIsNone(ed.after_selected())

    def test_a_node_is_heard_alone_while_its_graph_shows(self):
        from kiasecut import soundedit
        ed, page = self.ed, self.page
        n = ed.edit("x", soundedit.add_node, "gain", 300.0, 40.0, None, None, ["in", 0, "out", 0])
        run_for(0.1)
        self.assertNotIn("sound_probe", self.win.snapshot())
        ed.toggle_probe(n)
        self.assertEqual(self.win.snapshot()["sound_probe"], (ed.eid, n, 0))
        self.assertTrue(ed.probed(n))
        ed.toggle_probe(n)
        self.assertNotIn("sound_probe", self.win.snapshot())
        self.assertFalse(ed.can_probe("out"))
        ed.toggle_probe(n)
        page.close_graph()
        self.assertNotIn("sound_probe", self.win.snapshot())
        self.assertIsNone(page.probe)

    def test_the_add_button_makes_a_node(self):
        from unittest import mock
        from kiasecut.ui import sound_node_editor as m
        ed = self.ed
        before = set(ed.graph()["nodes"])
        orig = m.Menu

        def menu(parent=None):
            mn = orig(parent)

            def run(*_a):
                sub = next(a.menu() for a in mn.actions() if a.menu())
                sub.actions()[0].trigger()
            mn.exec = run
            return mn
        with mock.patch.object(m, "Menu", menu):
            ed.add_from_button()
        self.assertEqual(len(set(ed.graph()["nodes"]) - before), 1)

    def test_dropping_an_effect_in_the_chain_moves_it(self):
        from kiasecut import soundedit
        page = self.page
        page.close_graph()
        for kind in ("gain", "eq"):
            page.add_effect(kind, ("track", "t0"))
        run_for(0.2)
        ids = list(page.chain.boxes)
        self.assertGreaterEqual(len(ids), 2)
        mime = page.chain.drag_mime(ids[0])
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QDropEvent
        last = page.chain.boxes[ids[-1]]
        y = last.mapTo(page.chain, last.rect().bottomLeft()).y() + 2
        page.chain.dropEvent(QDropEvent(QPointF(20, y), Qt.CopyAction | Qt.MoveAction, mime, Qt.LeftButton, Qt.NoModifier))
        run_for(0.2)
        now = [e["id"] for e in soundedit.chain(page.level(), ("track", "t0"))]
        self.assertEqual(now[-1], ids[0])

    def test_the_graph_detaches_to_a_window_and_back(self):
        page, ed = self.page, self.ed
        page.detach_graph()
        run_for(0.2)
        self.assertTrue(page.detached)
        self.assertTrue(ed.window() is not self.win and ed.isVisible())     # (a window of the panels' own, as the editor's)
        self.assertFalse(ed.big_btn.isEnabled())
        page.detach_graph()
        run_for(0.2)
        self.assertFalse(page.detached)
        self.assertTrue(ed.window() is self.win and ed.isVisible())
        page.detach_graph()
        page.close_graph()                                  # (closing the graph from a window too)
        run_for(0.2)
        self.assertFalse(page.detached)
        self.assertFalse(page.graph_shown)

    def test_the_wheel_zoom_follows_the_inertia_settings(self):
        from kiasecut.ui import inertia
        view = self.ed.view
        saved = dict(inertia.state)
        self.addCleanup(inertia.state.update, saved)
        inertia.state.update(separate=True, node_zoom=0)
        before = view.zoom()
        view.zoom_glide.add(1.0, view.viewport().rect().center())
        self.assertGreater(view.zoom(), before)            # (no inertia: all at once)
        inertia.state.update(node_zoom=100)
        before = view.zoom()
        view.zoom_glide.add(1.0, view.viewport().rect().center())
        self.assertAlmostEqual(view.zoom(), before)        # (inertia: it comes over the next frames)
        run_for(0.6)
        self.assertGreater(view.zoom(), before * 1.1)

    def test_an_exposed_parameter_has_a_row_on_the_effects_panel(self):
        from kiasecut import soundedit
        ed, page = self.ed, self.page
        gain = ed.edit("x", soundedit.add_node, "gain", 300.0, 40.0, None, None, ["in", 0, "out", 0])
        self.assertEqual(next(iter(page.chain.boxes.values())).rows, {})
        pid, name = ed.edit("開出參數", soundedit.expose_param, gain, "gain")
        run_for(0.2)
        box = next(iter(page.chain.boxes.values()))
        self.assertIn(name, box.rows)
        spin, slider, _key = box.rows[name]
        box.write(box.spec_of(name), 6.0)                  # (typed on the effect's panel)
        run_for(0.1)
        g = soundedit.graph(page.level(), ("track", "t0"), ed.eid)
        given = ed.numbers().into(gain, __import__("kiasecut.soundnodes", fromlist=["x"]).wire_specs(g["nodes"][gain]))
        self.assertAlmostEqual(given["gain"], 6.0)
        ed.edit("移除參數", soundedit.remove_exposed, pid, name)
        run_for(0.2)
        self.assertEqual(next(iter(page.chain.boxes.values())).rows, {})

    def test_a_strips_slots_have_a_switch_and_take_a_drop(self):
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QDropEvent
        from kiasecut import soundedit
        page = self.page
        page.close_graph()
        page.add_effect("gain", ("track", "t0"))
        run_for(0.3)
        strip = page.strips[("track", "t0")]
        ids = [e["id"] for e in soundedit.chain(page.level(), ("track", "t0"))]
        self.assertEqual(len(ids), 2)
        rows = [strip.slots.itemAt(i).widget() for i in range(strip.slots.count())]
        slot_rows = [w for w in rows if w is not None and w.property("slot")]
        self.assertEqual(len(slot_rows), 2)
        check = slot_rows[0].findChild(type(page.chain.boxes[ids[0]].on))
        check.click()
        run_for(0.2)
        self.assertFalse(soundedit.effect(page.level(), ("track", "t0"), ids[0]).get("enabled", True))
        rows = [strip.slots.itemAt(i).widget() for i in range(strip.slots.count())]      # (rebuilt by the switch)
        last = [w for w in rows if w is not None and w.property("slot")][-1]
        y = last.y() + last.height()
        box = strip.slots.parentWidget()
        mime = strip.slot_mime(ids[0])                      # (the event does not own it)
        box.dropEvent(QDropEvent(QPointF(5, y + 3), Qt.MoveAction, mime, Qt.LeftButton, Qt.NoModifier))
        run_for(0.2)
        self.assertEqual([e["id"] for e in soundedit.chain(page.level(), ("track", "t0"))], [ids[1], ids[0]])

    def test_an_effect_dragged_to_another_strip_is_copied(self):
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QDropEvent
        from kiasecut import soundedit
        page = self.page
        page.close_graph()
        page.add_effect("gain", ("track", "t0"))
        run_for(0.3)
        src = [e["id"] for e in soundedit.chain(page.level(), ("track", "t0"))][-1]
        soundedit.set_param(page.level(), ("track", "t0"), src, "gain", 6.0)
        bus = soundedit.add_bus(page.level())
        page.refresh()
        run_for(0.3)
        strip = page.strips[("bus", bus)]
        mime = page.chain.drag_mime(src)                   # (the grip of the effect's box)
        strip.dropEvent(QDropEvent(QPointF(10, 10), Qt.CopyAction | Qt.MoveAction, mime, Qt.LeftButton, Qt.NoModifier))
        run_for(0.2)
        copy = soundedit.chain(page.level(), ("bus", bus))
        self.assertEqual(len(copy), 1)
        self.assertNotEqual(copy[0]["id"], src)
        self.assertEqual(copy[0]["params"]["gain"], 6.0)
        self.assertIn(src, [e["id"] for e in soundedit.chain(page.level(), ("track", "t0"))])    # (the original stays)

    def test_only_the_effects_picked_are_merged(self):
        from kiasecut import soundedit, soundfx
        page = self.page
        page.close_graph()
        page.edit("x", soundedit.remove_effect, next(iter(page.chain.boxes)))
        for kind in ("gain", "eq", "reverb"):
            page.add_effect(kind, ("track", "t0"))
        run_for(0.2)
        ids = [e["id"] for e in soundedit.chain(page.level(), ("track", "t0"))]
        page.ask_merge = lambda entries: [ids[0], ids[2]]                 # (not the middle one)
        page.chain.to_nodes.click()
        run_for(0.3)
        chain = soundedit.chain(page.level(), ("track", "t0"))
        self.assertEqual([e["effect"] for e in chain], [soundfx.GRAPH, "eq"])      # (in the first picked one's place)
        kinds = sorted(n.get("effect") for n in chain[0]["graph"]["nodes"].values() if n["type"] == "fx")
        self.assertEqual(kinds, ["gain", "reverb"])

    def test_tab_opens_the_add_menu(self):
        from unittest import mock
        view = self.ed.view
        view.setFocus()
        with mock.patch.object(type(self.ed), "add_menu") as menu:
            for kind in (QEvent.KeyPress, QEvent.KeyRelease):
                APP.sendEvent(view, QKeyEvent(kind, Qt.Key_Tab, Qt.NoModifier))
        self.assertEqual(menu.call_count, 1)

    def test_the_chain_button_makes_a_graph_of_the_plain_effects(self):
        from kiasecut import soundedit, soundfx
        page = self.page
        page.close_graph()
        page.edit("x", soundedit.remove_effect, page.chain.boxes and next(iter(page.chain.boxes)))
        page.add_effect("gain", ("track", "t0"))
        page.add_effect("eq", ("track", "t0"))
        run_for(0.2)
        self.assertTrue(page.chain.to_nodes.isVisibleTo(page.chain))
        asked = []
        page.ask_merge = lambda entries: (asked.append([e["effect"] for e in entries]), [e["id"] for e in entries])[1]   # (all ticked)
        page.chain.to_nodes.click()
        run_for(0.3)
        self.assertEqual(asked, [["gain", "eq"]])
        chain = soundedit.chain(page.level(), ("track", "t0"))
        self.assertEqual([e["effect"] for e in chain], [soundfx.GRAPH])
        self.assertTrue(page.nodes.isVisible())
        self.assertFalse(page.chain.to_nodes.isVisibleTo(page.chain))


if __name__ == "__main__":
    unittest.main()
