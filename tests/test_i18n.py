"""Translations (i18n.py): none is missing, and the language changes only what is on screen - the
sound effect panel, the filters' panel and both node editors in English write the same project
as in Chinese. A search in English finds the Chinese names too."""
import json
import os
import re
import shutil
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QPointF, QSettings, Qt  # noqa: E402
QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, tempfile.mkdtemp())
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tempfile.mkdtemp())
from PySide6.QtWidgets import QAbstractButton, QApplication, QCheckBox, QComboBox, QLabel, QMenu, QWidget  # noqa: E402

import i18n_check  # noqa: E402
from kiasecut import assets, dsp, dynamic, edit, fx, i18n, nodegraph as ng, nodemenu, soundedit, soundfx, soundnodes, soundnumbers  # noqa: E402
from kiasecut import lights, project, textvars, viz  # noqa: E402
from kiasecut import lfo, mapping, rack  # noqa: E402
from kiasecut.ui import layers, rack_panel, timeline  # noqa: E402
from kiasecut.ui.beat_dialog import BeatDialog  # noqa: E402
from kiasecut.ui.beat_panel import BeatPanel  # noqa: E402
from kiasecut.ui.curve_editor import CurveEditor  # noqa: E402
from kiasecut.ui.layers import LayerPanel  # noqa: E402
from kiasecut.ui.rack_panel import RackPanel  # noqa: E402
from kiasecut.ui.assets_panel import AssetsPanel  # noqa: E402
from kiasecut.ui.inspector import Inspector  # noqa: E402
from kiasecut.ui.subtitle_panel import SubtitlePanel  # noqa: E402
from kiasecut.ui import sound_follow  # noqa: E402
from kiasecut.ui.audio_page import effect_menu, effect_title  # noqa: E402
from kiasecut.ui.effects_panel import EffectsPanel  # noqa: E402
from kiasecut.ui.node_editor import NodeEditor, node_refs  # noqa: E402
from kiasecut.ui import sound_node_editor as sne  # noqa: E402
from kiasecut.ui.vfx_panel import ROLE_REF, VfxPanel  # noqa: E402
from kiasecut.ui.main_window import MainWindow  # noqa: E402
from test_edit import proj  # noqa: E402
from test_soundedit import make  # noqa: E402

APP = QApplication.instance() or QApplication([])
HOME = tempfile.mkdtemp()                       # (never the user's own Library and root folder)
MainWindow.app_root = lambda self: HOME
MainWindow.default_library_root = lambda self: os.path.join(HOME, "Library")
CHINESE = re.compile("[㐀-鿿]")
CLIP = ("clip", "c1")


def menu_texts(menu):
    out = []
    for a in menu.actions():
        out.append(a.text())
        if a.menu() is not None:
            out += menu_texts(a.menu())
    return out


def widget_texts(root):
    """Everything written on root's widgets: labels, buttons, boxes' choices, tooltips."""
    out = []
    for w in root.findChildren(QWidget):
        out.append(w.toolTip())
        if isinstance(w, (QLabel, QAbstractButton)):
            out.append(w.text())
        if isinstance(w, QComboBox):
            out += [w.itemText(i) for i in range(w.count())]
    return [t for t in out if t]


class TranslationTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language(i18n.SOURCE)

    def test_nothing_is_missing_left_over_or_misfilled(self):
        for code in i18n.LANGUAGES:
            if code != i18n.SOURCE:
                self.assertEqual(i18n_check.problems(code), ([], [], []), code)
                self.assertEqual(i18n_check.repeated(code), [], code)
        self.assertEqual(i18n_check.hidden_tr(), [])

    def test_lookup(self):
        self.assertEqual(i18n.tr("限制器"), "限制器")
        i18n.set_language("en")
        self.assertEqual(i18n.tr("限制器"), "Limiter")
        self.assertEqual(i18n.tr("預設", "preset"), "Presets")
        self.assertEqual(i18n.tr("沒有翻譯的字"), "沒有翻譯的字")
        self.assertEqual(i18n.tr("限制器", "nothing says this"), "Limiter")
        i18n.set_language("xx")
        self.assertEqual((i18n.language(), i18n.tr("限制器")), (i18n.SOURCE, "限制器"))

    def test_a_name_the_user_gave_stays(self):
        i18n.set_language("en")
        self.assertEqual(effect_title({"effect": soundfx.GRAPH, "name": "混響"}), "混響")
        self.assertEqual(effect_title({"effect": soundfx.GRAPH}), "Sound node effect")
        self.assertEqual(effect_title({"effect": "reverb"}), "Reverb")


class FilterTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language(i18n.SOURCE)

    def build(self, code):
        """Every built-in filter on one clip in a language, every choice menu set to its last
        choice. -> (the effects as saved, without ids and the seeds taken from the clock; what is
        written on the panel and its 新增效果 menu)."""
        i18n.set_language(code)
        p = proj()
        panel = EffectsPanel()
        for ref in fx.builtin_refs():
            edit.add_effect(p, "c1", ref)
        host = types.SimpleNamespace(container=lambda: p, clip_time=lambda cid: 0, clip_times=lambda ids: {i: 0 for i in ids},
                                     take_commit=lambda items, source: False,
                                     apply=lambda name, fn, *a, merge=None: fn(p, *a))
        for name in ("on_fx_param_edited", "fx_targets", "fx_each"):
            setattr(host, name, getattr(MainWindow, name).__get__(host))
        panel.paramEdited.connect(host.on_fx_param_edited)
        panel.show_clips([edit.find(p, "c1")[1]], 0, 30)
        used = 0
        for e in edit.find(p, "c1")[1]["effects"]:
            for q in fx.get(e["filter"]).params:
                box = panel.widgets.get(("fx:" + e["id"], q.name))
                if q.type == "menu" and box is not None:
                    box.activated.emit(box.count() - 1)
                    used += 1
        self.assertGreater(used, 12)
        panel._fill_menu()
        texts = widget_texts(panel) + widget_texts(panel.header) + menu_texts(panel.add_btn.menu())
        saved = [{"filter": e["filter"], "params": {k: v for k, v in e["params"].items() if k != "seed"}}
                 for e in edit.find(p, "c1")[1]["effects"]]
        return json.dumps(saved, ensure_ascii=False, sort_keys=True), texts

    def test_english_writes_the_same_project_and_shows_no_chinese(self):
        chinese_saved, chinese_texts = self.build("zh_TW")
        english_saved, english_texts = self.build("en")
        self.assertEqual(english_saved, chinese_saved)
        self.assertIn("漩渦", chinese_texts)
        self.assertIn("Swirl", english_texts)
        self.assertEqual(sorted({t for t in english_texts if CHINESE.search(t)}), [])

    def test_no_two_choices_of_a_menu_read_the_same(self):
        i18n.set_language("en")                        # (a grouped menu finds the picked choice by what it reads)
        defs = [fx.get(ref) for ref in set(fx.builtin_refs(nodes=True)) | set(node_refs())]
        defs += [ng.text_def()] + [ng.node_def({"type": ng.SOURCE, "kind": k}) for k in ng.SOUND_PICTURES]
        for d in defs:
            for q in d.params:
                shown = [fx.words(d, c) for c in q.items]
                self.assertEqual(len(set(shown)), len(shown), (d.ref, q.name))

    def test_a_users_own_filter_stays_as_written(self):
        i18n.set_language("en")
        mine = fx.parse('// @filter 模糊\nvec4 effect(vec2 uv) { return src(uv); }\n', "/home/me/mine.glsl")
        self.assertEqual(fx.words(mine, mine.name), "模糊")
        self.assertEqual(fx.words(fx.get("builtin:blur"), "模糊"), "Blur")

    def test_the_menus_search_finds_english_and_chinese(self):
        i18n.set_language("en")
        panel = EffectsPanel()
        panel._fill_menu()
        box = panel.add_btn.menu()._search_box
        for typed in ("swirl", "漩渦"):
            box.search.setText(typed)
            found = [box.results.item(i).text() for i in range(box.results.count())]
            self.assertTrue(found and found[0].startswith("Swirl"), (typed, found))

    def test_the_filter_library_search_finds_english_and_chinese(self):
        i18n.set_language("en")
        panel = VfxPanel()
        panel.rebuild()
        for typed in ("swirl", "漩渦"):
            panel.search.setText(typed)
            shown = [lst.item(i).data(ROLE_REF) for _head, lst in panel.cats for i in range(lst.count())
                     if not lst.item(i).isHidden()]
            self.assertEqual(shown, ["builtin:swirl"], typed)


def graph_nodes():
    """One of every picture node: the node filters, and the ones nodegraph.py makes."""
    refs = sorted((set(fx.builtin_refs(nodes=True)) - set(fx.builtin_refs()) | set(node_refs())))
    nodes = [{"type": ng.FILTER, "ref": r} for r in refs]
    nodes += [{"type": ng.SOURCE, "kind": "text"}] + [{"type": ng.SOURCE, "kind": "vector", "op": op} for op, _n in ng.VECOPS]
    nodes += [{"type": t} for t in (ng.STRING, ng.FONT, ng.REROUTE, ng.PARAMS)]
    nodes += [{"type": ng.SOURCE, "kind": k} for k in ("image", "video", "compound", "track")]
    nodes += [{"type": ng.SOURCE, "kind": "shape", "asset": {"key": a.key}} for a in assets.ASSETS if a.cat == "shape"]
    return nodes


class NodeTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language(i18n.SOURCE)

    def editor(self):
        clip = {"id": "c1", "type": "image", "effects": [fx.new_effect(fx.GRAPH, "e1")]}
        graph = clip["effects"][0]["graph"]
        for i, node in enumerate(graph_nodes()):
            ng.add_node(graph, node, (i % 10) * 400, (i // 10) * 900)
        ed = NodeEditor()
        self.addCleanup(ed.deleteLater)
        ed.show_clip(clip)
        APP.processEvents()
        return ed

    def use_menus(self, code):
        """Every node's menu rows clicked, the last choice picked. -> (what was asked to be set, what the nodes read)."""
        i18n.set_language(code)
        ed = self.editor()
        asked, texts = [], []
        ed.paramEdited.connect(lambda _eid, key, value: asked.append((key, value)))

        def popup(menu, _pos):
            actions = [a for a in menu.actions() if a.isEnabled() and not a.isSeparator()]
            texts.extend(a.text() for a in actions)
            actions[-1].trigger()
        ed.popup = popup
        for item in list(ed.view.items_by_id.values()):
            if not hasattr(item, "rows"):
                continue
            for panel in [r for r in item.rows if r["kind"] == "panel"]:
                ed.set_panel_opened(item.nid, panel["label"], True)
        ed.rebuild()
        for nid, item in sorted(ed.view.items_by_id.items()):
            if not hasattr(item, "rows"):
                continue
            texts.append(item.title)
            texts += [r["shown"] for r in item.rows]
            for r in item.rows:
                q = r["p"] if r["kind"] == "param" else None
                if q is None or q.type != "menu" or not item.has_field(r):
                    continue
                texts.extend(item.say_choice(q, c) for c in q.items)
                ed.field_clicked(item, r, 0, ed.mapToGlobal(ed.rect().center()))
                group = getattr(ed, "group_menu", None)
                if group is not None:                      # (a grouped menu gives back what it showed)
                    last = group.lists[-1]
                    group.pick(last.item(last.count() - 1).text())
                    group.close()
                    ed.group_menu = None
        return asked, [t for t in texts if t]

    def test_english_asks_for_the_same_values_and_shows_no_chinese(self):
        chinese_asked, chinese_texts = self.use_menus("zh_TW")
        english_asked, english_texts = self.use_menus("en")
        self.assertGreater(len(chinese_asked), 40)
        self.assertEqual(english_asked, chinese_asked)
        self.assertIn("數學", chinese_texts)
        self.assertIn("Math", english_texts)
        theirs = set(dynamic.DEFAULT_NAMES)            # (a new Menu Switch's options: saved in the node, the user's to rename)
        self.assertEqual(sorted({t for t in english_texts if CHINESE.search(t)} - theirs), [])

    def test_a_menu_switchs_options_stay_as_the_user_named_them(self):
        i18n.set_language("en")
        graph = fx.new_effect(fx.GRAPH, "e1")["graph"]
        nid = ng.add_node(graph, {"type": ng.FILTER, "ref": "builtin:nodes/menu_switch"})
        graph["nodes"][nid]["items"][0]["name"] = "模糊"          # (a word there is a translation of)
        clip = {"id": "c1", "type": "image", "effects": [{"id": "e1", "filter": fx.GRAPH, "graph": graph, "params": {}}]}
        ed = NodeEditor()
        self.addCleanup(ed.deleteLater)
        ed.show_clip(clip)
        item = ed.view.items_by_id[nid]
        shown = [r["shown"] for r in item.rows]
        self.assertIn("模糊", shown)
        self.assertNotIn("Blur", shown)
        self.assertEqual(item.title, "Menu Switch")

    def add_menu(self):
        ed = self.editor()
        got = []
        ed.popup = lambda menu, _pos: got.append(menu)
        ed.add_menu(ed.view.mapToScene(ed.view.rect().center()), ed.mapToGlobal(ed.rect().center()))
        return ed, got[0]

    def test_the_add_menu_is_english_and_its_search_finds_both(self):
        i18n.set_language("en")
        _ed, menu = self.add_menu()
        self.assertEqual([t for t in menu_texts(menu) if CHINESE.search(t)], [])
        for typed, first in (("math", "Math"), ("數學", "Math"), ("brick texture", "Brick Texture"), ("磚塊紋理", "Brick Texture"),
                             ("floor", "Math ▸ Floor"), ("向下取整", "Math ▸ Floor"), ("parallelogram", "Parallelogram"),
                             ("平行四邊形", "Parallelogram"), ("煙花彈", "Firework shell")):
            menu.search.setText(typed)
            found = [menu.results.item(i).text() for i in range(menu.results.count())]
            self.assertTrue(any(f.startswith(first) for f in found[:3]), (typed, found[:5]))

    def test_every_add_menu_label_has_a_translation(self):
        i18n.set_language("en")

        def labels(items):
            for item in items:
                if isinstance(item, tuple):
                    yield item[1]
                    if item[0] == "menu":
                        yield from labels(item[2])
        self.assertEqual([t for t in labels(nodemenu.ROOT + nodemenu.AFTER) if CHINESE.search(i18n.tr(t))], [])


class MainWindowTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language(i18n.SOURCE)

    def window(self, code):
        i18n.set_language(code)
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.set_project(make())
        APP.processEvents()
        return win

    def menus(self, win):
        """Every menu of the menu bar, filled as when it opens: [(menu, its items' texts)]."""
        out = []

        def walk(menu):
            menu.aboutToShow.emit()
            out.append((menu, [a.text() for a in menu.actions() if not a.isSeparator()]))
            for a in menu.actions():
                if a.menu() is not None and a.menu() is not win.recent_menu:       # (that one lists the user's projects)
                    walk(a.menu())
        for a in win.menuBar().actions():
            walk(a.menu())
        return out

    def test_the_menu_bar_tabs_and_panel_titles_are_english(self):
        win = self.window("en")
        texts = [a.text() for a in win.menuBar().actions()]
        texts += [t for _menu, items in self.menus(win) for t in items]
        texts += [tabs.tabText(i) for tabs in (win.page_tabs, win.layout_tabs) for i in range(tabs.count())]
        texts += [dock.windowTitle() for dock in win.panels.docks.values()]
        texts += [w.toolTip() for w in (win.play_btn, win.snap_btn, win.follow_btn, win.pen_btn, win.guides_btn, win.overflow_btn,
                                        win.rate_box, win.quality_box, win.play_mode, win.edit_fps_box, win.timebase_btn,
                                        *win.buttons.values())]
        texts += [box.itemText(i) for box in (win.quality_box, win.play_mode) for i in range(box.count())]
        texts.append(win.play_btn_menu.text())
        self.assertIn("&File", texts)
        self.assertEqual(sorted({t for t in texts if CHINESE.search(t)}), [])

    def test_every_menus_shortcut_letters_differ(self):
        win = self.window("en")
        lettered = 0
        for menu, _items in self.menus(win):
            letters = [t[t.index("&") + 1].upper() for t in (a.text() for a in menu.actions()) if "&" in t[:-1]]
            self.assertEqual(len(letters), len(set(letters)), [a.text() for a in menu.actions()])
            lettered += len(letters)
        self.assertGreater(lettered, 80)

    def test_the_keys_that_work_everywhere_still_do(self):
        def everywhere(win):
            return sorted(a.shortcut().toString() for menu, _items in self.menus(win) for a in menu.actions()
                          if a.shortcutContext() == Qt.ApplicationShortcut and not a.shortcut().isEmpty())
        chinese = everywhere(self.window("zh_TW"))
        self.assertEqual(len(chinese), 5)
        self.assertEqual(everywhere(self.window("en")), chinese)


@unittest.skipIf(dsp.error(), "the sound effects library is not here")
class SoundNodeTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language(i18n.SOURCE)

    def editor(self, code):
        """The sound page with a 聲音節點效果 on the clip holding one of every node."""
        i18n.set_language(code)
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.set_project(make())
        win.set_audio_page(True)
        page = win.audio_page
        page.select(CLIP)
        page.add_effect(soundfx.GRAPH)
        eid = soundedit.chain(page.level(), CLIP)[0]["id"]
        kinds = list(soundfx.EFFECTS) + ["ext", "split", "merge", "mix", "crossover", "ms_split", "ms_merge"] + list(soundnumbers.TYPES)
        for i, kind in enumerate(kinds):
            page.edit_target(CLIP, "x", soundedit.add_node, eid, kind, (i % 8) * 320.0, (i // 8) * 500.0)
        page.open_graph(eid)
        APP.processEvents()
        return page, page.nodes

    def use(self, code):
        """Every choice row pressed, its last choice picked. -> (the graph as saved, what the nodes and menus read)."""
        page, editor = self.editor(code)
        texts = widget_texts(editor)

        class PickLast(QMenu):                   # (a menu that picks its last item instead of waiting to be clicked)
            def exec(self, *_):
                actions = [a for a in self.actions() if a.isEnabled() and not a.isSeparator()]
                texts.extend(a.text() for a in actions)
                if actions:
                    actions[-1].trigger()
        where = types.SimpleNamespace(globalPosition=lambda: QPointF(0, 0), modifiers=lambda: Qt.NoModifier)
        ids = sorted(editor.view.nodes)
        with mock.patch.object(sne, "Menu", PickLast):
            for nid in ids:
                names = [r.name for r in editor.view.nodes[nid].rows if r.spec and r.spec.get("choices")]
                for name in names:
                    row = next((r for r in editor.view.nodes[nid].rows if r.name == name), None)
                    if row is not None:
                        editor.view.press_row(editor.view.nodes[nid], row, QPointF(), where)
                        editor.refresh()
        editor.refresh()
        for nid in ids:
            item = editor.view.nodes[nid]
            if not hasattr(item, "rows"):
                continue
            texts.append(sne.title_text(item.node))
            texts += [sne.input_text(item.node, i, label) for i, (label, _k) in enumerate(soundnodes.inputs(item.node))]
            texts += [sne.say(item.node, label) for label, _k in soundnodes.outputs(item.node)]
            for r in item.rows:
                texts.append(r.text)
                if r.spec:
                    texts.append(sne.say(item.node, r.spec["label"]))
        menus = []

        class Keep(QMenu):
            def exec(self, *_):
                menus.append(menu_texts(self))
        with mock.patch.object(sne, "Menu", Keep):
            editor.add_menu(QPoint(0, 0), QPointF(0, 0))
        texts += menus[0]
        graph = editor.graph()
        saved = sorted(json.dumps(n, ensure_ascii=False, sort_keys=True) for n in graph["nodes"].values())
        return saved, [t for t in texts if t]

    def test_english_writes_the_same_graph_and_shows_no_chinese(self):
        chinese_saved, chinese_texts = self.use("zh_TW")
        english_saved, english_texts = self.use("en")
        self.assertEqual(english_saved, chinese_saved)
        self.assertIn("混音", chinese_texts)
        self.assertIn("Mixer", english_texts)
        self.assertIn("Option 1", english_texts)
        self.assertEqual(sorted({t for t in english_texts if CHINESE.search(t)}), [])

    def test_a_name_the_user_gave_an_option_stays(self):
        i18n.set_language("en")
        node = {"type": "menuswitch", "names": {"v0": "混響"}}
        self.assertEqual(sne.say(node, "混響"), "混響")
        self.assertEqual(sne.say(node, soundnumbers.MENU_NAMES[1]), "Option 2")

    def test_the_enlarge_button_keeps_its_language(self):
        page, editor = self.editor("en")
        self.assertEqual(editor.big_btn.text(), "Enlarge")
        page.enlarge_graph()
        self.assertEqual(editor.big_btn.text(), "Shrink back")
        page.enlarge_graph()
        self.assertEqual(editor.big_btn.text(), "Enlarge")


@unittest.skipIf(dsp.error(), "the sound effects library is not here")
class PanelTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language(i18n.SOURCE)

    def build(self, code):
        """The sound page in a language, every effect on one clip, every choice box used.
        -> (the chain as saved, without ids; what is written on the panel and its menus)."""
        i18n.set_language(code)
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.set_project(make())
        win.set_audio_page(True)
        page = win.audio_page
        page.select(CLIP)
        for kind in soundfx.EFFECTS:
            page.add_effect(kind)
        page.chain.refresh()
        APP.processEvents()
        for eid in [e["id"] for e in soundedit.chain(page.level(), CLIP)]:
            for name in list(page.chain.boxes[eid].choices):
                box = page.chain.boxes[eid].choices.get(name)
                if isinstance(box, QCheckBox):
                    box.click()
                elif box is not None:
                    box.activated.emit(box.count() - 1)
                page.chain.refresh()
                APP.processEvents()
        APP.processEvents()
        texts = widget_texts(page.chain)
        texts += menu_texts(effect_menu(page, lambda kind: None))
        menu = QMenu()
        sound_follow.add_items(menu, page, CLIP, soundedit.chain(page.level(), CLIP)[0]["id"],
                               soundfx.EFFECTS["gain"]["params"][0], 0)
        texts += menu_texts(menu)
        saved = [{k: v for k, v in e.items() if k != "id"} for e in soundedit.chain(page.level(), CLIP)]
        return json.dumps(saved, ensure_ascii=False, sort_keys=True), texts

    def test_english_writes_the_same_project_and_shows_no_chinese(self):
        chinese_saved, chinese_texts = self.build("zh_TW")
        english_saved, english_texts = self.build("en")
        self.assertEqual(english_saved, chinese_saved)
        self.assertIn("限制器", " ".join(chinese_texts))
        self.assertIn("Limiter", " ".join(english_texts))
        self.assertEqual(sorted({t for t in english_texts if CHINESE.search(t)}), [])


class InspectorTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language(i18n.SOURCE)

    def build(self, code):
        """The properties and mask panels for several kinds of clip. -> (what the choice boxes hold as data; what is written)."""
        i18n.set_language(code)
        level = project.new()
        text = edit.add_text(level, 0, "HI")
        for kind in textvars.KINDS:
            edit.add_text_var(level, text["id"], kind)
        sounds = project.link(dict(project.new(), tracks=[{"id": "ta", "kind": "audio", "name": "A1", "clips": []}]))
        shown = [("main", text)]
        shown += [("main", edit.add_visualizer(sounds, kind, {"type": "track", "id": "ta"}, "x.png", n * 1_000_000, 1_000_000, 1920, 1080))
                  for n, kind in enumerate(viz.KINDS)]
        blank = assets.make(assets.get("empty.small"), "#ffffff", "#000000", 1920, 1080)
        scene = proj()
        shown.append(("main", edit.new_primitive(scene, "torus", blank, "e.png", 0)))
        shown += [("main", edit.new_light(scene, kind, blank, "e.png", 0)) for kind in lights.KINDS]
        video = {"id": "v", "type": "video", "name": "v", "start_us": 0, "duration_us": 1_000_000, "source_start_us": 0, "transform": {},
                 "volume": 1.0, "media": {"path": "/nowhere.mp4", "width": 100, "height": 100, "duration_us": 4_000_000}}
        shown.append(("main", video))
        shown.append(("main", {"id": "g", "type": "group", "name": "g", "start_us": 0, "duration_us": 1_000_000, "source_start_us": 0,
                               "transform": {}, "matte": {"on": True}, "compound": {"tracks": []}}))
        shown += [("main", dict(video, id=a.key, type="image", asset=assets.make(a, "#ffffff", "#000000", 1920, 1080)))
                  for a in assets.ASSETS if a.cat in ("shape", "particle", "empty") or a.key == "gradient.0"]
        shown += [("mask", dict(video, mask={"kind": kind})) for kind in ("rectangle", "image", "video", "track", "compound", "path")]
        data, texts = [], []
        for part, clip in shown:
            panel = Inspector(part=part)
            self.addCleanup(panel.deleteLater)
            panel.scene_check = lambda c: True
            panel.sound_tracks = [("ta", "A1")]
            panel.show_clip(clip, 0, 30)
            texts += widget_texts(panel)
            texts += [box.placeholderText() for box in panel.findChildren(QComboBox)]
            data.append([[repr(box.itemData(i)) for i in range(box.count())] for box in panel.findChildren(QComboBox)])
        return data, texts

    def test_the_properties_panel_is_english_and_chooses_the_same_values(self):
        chinese_data, chinese_texts = self.build("zh_TW")
        english_data, english_texts = self.build("en")
        self.assertEqual(english_data, chinese_data)
        self.assertIn("混合模式", chinese_texts)
        self.assertIn("Blend mode", english_texts)
        self.assertEqual(sorted({t for t in english_texts if CHINESE.search(t)}), [])


class SidePanelTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language(i18n.SOURCE)

    def test_the_assets_subtitles_and_time_base_are_english(self):
        i18n.set_language("en")
        panel, subs = AssetsPanel(), SubtitlePanel()
        for w in (panel, subs):
            self.addCleanup(w.deleteLater)
        texts = widget_texts(panel) + widget_texts(subs)
        for lst in panel.lists.values():
            texts += [t for i in range(lst.count()) for t in (lst.item(i).text(), lst.item(i).toolTip())]
        self.assertIn("Sun light", texts)
        self.assertEqual(sorted({t for t in texts if CHINESE.search(t)}), [])

    def test_the_effects_side_panels_are_english(self):
        i18n.set_language("en")
        asked, texts = [], []

        class Quiet(QMenu):
            def exec(self, *_a):
                asked.append(self)

        level = proj()
        title = edit.add_text(level, 0, "HI")
        edit.add_effect(level, title["id"], "builtin:blur")
        for n, kind in enumerate(rack.KINDS):
            edit.add_rack_param(level, f"p{n}", kind=kind)

        racks, beats, curves_, layers_ = RackPanel(), BeatPanel(), CurveEditor(), LayerPanel()
        edit.set_beat(level, "c3", on=True, bpm=120.0, div=2)
        edit.add_beat_point(level, "c3", 2_000_000, bpm=90.0)
        dialog = BeatDialog("c3")
        racks.fill(level, 0)
        beats.show_clips([edit.find(level, "c3")[1]])
        curves_.set_clip(title, 0, 30)
        dialog.show_clip(level)
        layers_.set_layers(level, {title["id"]}, title["id"])
        with mock.patch.object(rack_panel, "Menu", Quiet), mock.patch.object(layers, "Menu", Quiet):
            kinds = {row.kind: rid for rid, row in racks.rows.items()}
            for kind in ("number", "menu"):
                racks.row_menu(kinds[kind], racks)
            layers_._menu(QPoint(10, 10))
        for panel in (racks, beats, curves_, layers_, dialog):
            self.addCleanup(panel.deleteLater)
            texts += widget_texts(panel)
        texts += [curves_.params.item(i).text() for i in range(curves_.params.count())]
        texts += [t for m in asked + [racks.add_menu] for t in menu_texts(m)]
        self.assertIn("    Position X", texts)          # (the curve editor's list, with its keyframe mark's room)
        self.assertIn("Vector 3", texts)
        # (a menu parameter's first choices are saved values: they stay as written)
        self.assertEqual(sorted({t for t in texts if CHINESE.search(t)}), sorted(rack.DEFAULT_ITEMS))

    def test_the_timelines_menus_are_english_and_do_the_same(self):
        class Quiet(QMenu):
            def exec(self, *_a):
                asked.append(self)

        def run(code):
            i18n.set_language(code)
            win = MainWindow()
            self.addCleanup(win.close)
            self.addCleanup(setattr, win, "dirty", False)
            win.relink = lambda pr: True
            win.set_project(make())
            APP.processEvents()
            with mock.patch.object(timeline, "Menu", Quiet):
                tl = win.timeline
                row = next(i for i, track in enumerate(tl.rows) if track["clips"])
                y = int(tl.tops[row] + 8)
                for x in (10, int(tl._x(0.2)), int(tl._x(30.0))):           # the track's header, a clip, a free spot
                    tl._menu(QPoint(x, y), QPoint(10, 10))
                tl._marker_menu(None, QPoint(10, 10))
            return [t for m in asked for t in menu_texts(m)]

        asked = []
        chinese = run("zh_TW")
        asked = []
        english = run("en")
        self.assertEqual(len(english), len(chinese))
        self.assertIn("Split at playhead", english)
        self.assertIn("Delete track", english)
        self.assertEqual(sorted({t for t in english if CHINESE.search(t)}), [])


class DialogTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language(i18n.SOURCE)

    def dialogs(self):
        from kiasecut.ui.export_dialog import ExportDialog
        from kiasecut.ui.lfodialog import LfoDialog
        from kiasecut.ui.mapdialog import MapDialog
        from kiasecut.ui.project_dialogs import CompoundSizeDialog, NewProjectDialog, ProjectInfoDialog
        from kiasecut.ui.project_manager import ProjectManager
        from kiasecut.ui.settings_dialog import QuestionsDialog, SettingsDialog
        from kiasecut.ui.still_dialog import StillDialog
        from kiasecut.ui.tools import BezierTool, PaletteTool
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        level = proj()
        return [SettingsDialog(None, folder, folder, folder, 5), QuestionsDialog(None),
                ExportDialog(None, os.path.join(folder, "out.mp4"), 30, 300, None, None),
                StillDialog(None, os.path.join(folder, "out.png"), 1920, 1080), NewProjectDialog(None, folder),
                CompoundSizeDialog(None, "x", 1920, 1080), ProjectManager(None, folder),
                ProjectInfoDialog(None, level, os.path.join(folder, "x.kiasecut.json"), ""),
                LfoDialog(None, "LFO", lfo.make()), MapDialog(None, "m", mapping.make(src="a"), "a"),
                BezierTool(lambda: folder), PaletteTool(lambda: folder)]

    def test_the_other_windows_are_english(self):
        i18n.set_language("en")
        left = {}
        for dialog in self.dialogs():
            self.addCleanup(dialog.deleteLater)
            found = {t for t in widget_texts(dialog) + [dialog.windowTitle()] if CHINESE.search(t)}
            # (the language's own names, the note written in both, and a new project's name: it is saved)
            found -= {"語言 / Language", "繁體中文", "新專案"}
            found = {t for t in found if not t.endswith(os.sep + "新專案")}
            found = {t for t in found if "Takes effect after a restart" not in t}
            if found:
                left[type(dialog).__name__] = sorted(found)
        self.assertEqual(left, {})

    def test_the_undo_names_and_errors_are_english(self):
        i18n.set_language("en")
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.set_project(make())
        APP.processEvents()
        said = []
        with mock.patch.object(win.statusBar(), "showMessage", lambda text, *_a: said.append(text)):
            first = win.container()["tracks"]
            clip = next(c for track in first for c in track["clips"])
            win.apply("刪除片段", edit.delete_many, [clip["id"]])
            win.do_undo()
            win.do_redo()
            win.apply("分割", edit.delete_tracks, [])
            win.set_track_flags("muted", [first[0]["id"]], True)
        self.assertIn("Delete clip", said)
        self.assertIn("Undone: Delete clip", said)
        self.assertIn("Redone: Delete clip", said)
        self.assertIn("Mute track", said)
        self.assertEqual([t for t in said if CHINESE.search(t)], [])
        with self.assertRaises(edit.EditError) as raised:
            edit.set_param(win.container(), "no such clip", "transform", "x", 0)
        self.assertNotRegex(str(raised.exception), CHINESE)


class NewNameTests(unittest.TestCase):
    """What a new thing is called is saved as words, in the language it was made in."""
    def setUp(self):
        self.addCleanup(i18n.set_language, i18n.language())

    def made(self):
        p = project.new()
        edit.add_text(p, 0)
        clip = edit.add_filter_clip(p, "builtin:blur", 10_000_000, own_track=True)
        names = [c.get("name") for c in project.all_clips(p)]
        self.assertTrue(clip)
        edit.add_marker(p, 0)
        return names + [t["name"] for _, t in project.timelines(p)] + [m["name"] for m in edit.markers_of(p)] + [
            edit.new_name({}, False), ng.frame_defaults({})["label"]]

    def test_english_names_in_english(self):
        i18n.set_language("en")
        self.assertEqual([n for n in self.made() if CHINESE.search(n)], [])
        with open(fx.template_path(), encoding="utf-8") as fh:
            self.assertIsNone(CHINESE.search(fh.read()))

    def test_chinese_names_in_chinese(self):
        i18n.set_language("zh_TW")
        self.assertIn("時間線 1", self.made())
        self.assertEqual(fx.template_path(), fx.TEMPLATE_PATH)


if __name__ == "__main__":
    unittest.main()
