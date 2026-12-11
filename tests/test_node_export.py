"""匯出節點圖 (ui/node_export.py): the node graph as SVG / PNG drawn in tiles - a tiled PNG is the picture drawn in one
go pixel for pixel, an SVG reads back, the selected nodes or the whole graph, and every option."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("KIASECUT_PREVIEW_GL", "0")
os.environ.setdefault("KIASECUT_NODE_GL", "0")
from PySide6.QtCore import QSettings  # noqa: E402
QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, tempfile.mkdtemp())
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tempfile.mkdtemp())

from PySide6.QtCore import QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage  # noqa: E402
from PySide6.QtSvg import QSvgRenderer  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from kiasecut import fx, nodegraph as ng, shortcuts  # noqa: E402
from kiasecut.ui import node_export as nx  # noqa: E402
from kiasecut.ui.node_editor import NodeEditor  # noqa: E402
from kiasecut.ui.node_export_dialog import NodeExportDialog, parse_scale  # noqa: E402
from kiasecut.ui.node_style import CANVAS, WRONG  # noqa: E402

APP = QApplication.instance() or QApplication([])


def build(frame=True):
    e = fx.new_effect(fx.GRAPH, "e1")
    g = e["graph"]
    ids, prev = [], None
    for i in range(5):
        n = ng.add_node(g, {"type": ng.FILTER, "ref": "builtin:nodes/exposure"}, 320 * i, (i % 2) * 160, base="x")
        if prev:
            ng.connect(g, prev, n, "src")
        ids.append(n)
        prev = n
    if frame:
        ng.add_node(g, {"type": ng.FRAME, "w": 600, "h": 400, "label": "框", "text": "說明 wrap 文字 long long long"}, -300, -300)
    e["params"].update(ng.default_params(g))
    return e, ids


class NodeExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def editor(self, frame=True, thumbs=False):
        e, ids = build(frame)
        ed = NodeEditor()
        ed.resize(900, 500)
        ed.show()
        if thumbs:
            ed.show_thumbs = True
        ed.show_clip({"id": "c1", "type": "image", "effects": [e]})
        APP.processEvents()
        return ed, ids

    def png(self, ed, name="a.png", **opts):
        path = os.path.join(self.tmp, name)
        tile = opts.pop("tile", nx.TILE)
        strip = opts.pop("strip_bytes", nx.STRIP_BYTES)
        size = nx.write_png(ed, path, dict(nx.DEFAULTS, **dict({"format": "png", "selection": False}, **opts)), tile=tile, strip_bytes=strip)
        img = QImage(path)
        self.assertFalse(img.isNull())
        self.assertEqual((img.width(), img.height()), size)
        return img.convertToFormat(QImage.Format_ARGB32)

    def svg(self, ed, name="a.svg", **opts):
        path = os.path.join(self.tmp, name)
        tile = opts.pop("tile", nx.TILE)
        size = nx.write_svg(ed, path, dict(nx.DEFAULTS, **dict({"format": "svg", "selection": False}, **opts)), tile=tile)
        with open(path, encoding="utf-8") as f:
            return f.read(), size, path

    def count(self, img, colour):
        rgb = QColor(colour).rgb()
        return sum(1 for y in range(img.height()) for x in range(img.width()) if img.pixel(x, y) == rgb)

    def test_tiled_png_is_the_picture_drawn_in_one_go(self):
        ed, _ids = self.editor()
        for k in (1.0, 2.0, 1.5):
            for grid in (False, True):
                whole = self.png(ed, "whole.png", scale=k, grid=grid, tile=1 << 20)
                tiled = self.png(ed, "tiled.png", scale=k, grid=grid, tile=73, strip_bytes=73 * 4 * 900)    # (strips lower than a tile, too)
                self.assertEqual(whole.size(), tiled.size())
                self.assertTrue(whole == tiled, (k, grid))
        self.assertGreater(whole.width(), 73 * 10)                   # (it was many tiles)

    def test_a_far_zoom_still_exports_every_detail(self):
        ed, _ids = self.editor()
        near = self.png(ed, "near.png")
        ed.view.scale(0.05, 0.05)                                    # (on screen: only boxes)
        APP.processEvents()
        self.assertTrue(near == self.png(ed, "far.png"))

    def test_simplified(self):
        """簡化顯示: the boxes of the editor zoomed far out (no words, no sockets); not ticked: every detail at any scale."""
        ed, _ids = self.editor()
        full = self.png(ed, "full.png", frames=False)               # (a frame has no zoomed-out look: its label stays)
        simple = self.png(ed, "simple.png", simplify=True, frames=False)
        self.assertEqual(full.size(), simple.size())
        self.assertFalse(full == simple)
        white = QColor("white").rgb()
        words = lambda img: sum(1 for y in range(img.height()) for x in range(img.width()) if img.pixel(x, y) == white)  # noqa: E731
        self.assertGreater(words(full), 50)                          # (the heads' words)
        self.assertEqual(words(simple), 0)
        for k in (0.1, 0.25, 4):                                     # (any scale: every detail, as at 1×)
            ed.exporting = None
            with nx._Drawing(ed, dict(nx.DEFAULTS, scale=k)):
                self.assertEqual(ed.exporting["simplify"], False)
        small = self.png(ed, "small.png", scale=0.25)
        small_simple = self.png(ed, "small_simple.png", scale=0.25, simplify=True)
        self.assertFalse(small == small_simple)
        self.assertNotIn("<text", self.svg(ed, "s.svg", simplify=True, text_paths=False, frames=False)[0])
        self.assertIn("<text", self.svg(ed, "f.svg", text_paths=False)[0])

    def test_the_svg_reads_back_one_group_a_tile(self):
        ed, _ids = self.editor()
        text, size, path = self.svg(ed, tile=300)
        r = QSvgRenderer(path)
        self.assertTrue(r.isValid())
        self.assertEqual((r.viewBox().width(), r.viewBox().height()), size)
        self.assertGreater(text.count('-tile-'), 3)
        ids = [m for m in __import__("re").findall(r'\bid="([^"]+)"', text)]
        self.assertEqual(len(ids), len(set(ids)))                    # (each tile's gradients and clips its own)
        self.assertNotIn("<text", text)                              # (the words are outlines)
        kept, _size, path = self.svg(ed, "text.svg", text_paths=False)
        self.assertIn("<text", kept)
        self.assertTrue(QSvgRenderer(path).isValid())
        self.assertIn("linearGradient", text)                        # (a link's colours, not black)
        self.assertNotIn('stroke="#000000" stroke-opacity="1" stroke-width="4', text)

    def test_svg_and_png_draw_the_same_place(self):
        ed, _ids = self.editor()
        _text, size, path = self.svg(ed)
        self.assertEqual(size, (self.png(ed).width(), self.png(ed).height()))

    def test_only_the_selected_nodes_or_the_whole(self):
        ed, ids = self.editor()
        whole = nx.size_of(ed, dict(nx.DEFAULTS, selection=True))   # (nothing selected: the whole graph)
        self.assertEqual(whole, nx.size_of(ed, dict(nx.DEFAULTS, selection=False)))
        for i in ids[:2]:
            ed.view.items_by_id[i].setSelected(True)
        part = nx.size_of(ed, dict(nx.DEFAULTS, selection=True))
        self.assertLess(part[0], whole[0])
        self.assertEqual(whole, nx.size_of(ed, dict(nx.DEFAULTS, selection=False)))
        items, links = nx._chosen(ed, dict(nx.DEFAULTS, selection=True))
        self.assertEqual(set(items), set(ids[:2]))
        self.assertEqual(len(links), 1)                              # (only the link between the two)
        img = self.png(ed, "part.png", selection=True)
        self.assertEqual((img.width(), img.height()), part)

    def test_background_grid(self):
        ed, _ids = self.editor()
        self.assertEqual(self.png(ed).pixelColor(0, 0).alpha(), 0)   # (by default: transparent)
        self.assertEqual(self.png(ed, grid=True).pixelColor(0, 0).rgb(), QColor(CANVAS).rgb())

    def test_frames(self):
        ed, _ids = self.editor()
        bare, _ = self.editor(frame=False)
        self.assertNotEqual(nx.size_of(ed, dict(nx.DEFAULTS)), nx.size_of(bare, dict(nx.DEFAULTS)))
        self.assertEqual(nx.size_of(ed, dict(nx.DEFAULTS, frames=False)), nx.size_of(bare, dict(nx.DEFAULTS)))
        self.assertTrue(self.png(ed, frames=False) == self.png(bare))

    def test_selection_outline(self):
        ed, ids = self.editor()
        plain = self.png(ed, "plain.png")
        ed.view.items_by_id[ids[1]].setSelected(True)
        self.assertTrue(self.png(ed, "off.png") == plain)            # (not drawn by default)
        self.assertFalse(self.png(ed, "on.png", outline=True) == plain)
        self.assertTrue(ed.view.items_by_id[ids[1]].isSelected())    # (the editor's selection is left as it was)
        self.assertIsNone(ed.exporting)

    def test_errors(self):
        ed, ids = self.editor()
        before = self.count(self.png(ed), WRONG)
        ed.view.items_by_id[ids[2]].set_error("壞了")
        ed.view.link_items[0][0].wrong("連不起來")
        shown = self.png(ed, "on.png")
        self.assertGreater(self.count(shown, WRONG), before + 500)
        self.assertGreater(shown.height(), 0)
        hidden = self.png(ed, "off.png", errors=False)
        self.assertEqual(self.count(hidden, WRONG), before)

    def test_thumbnails_in_png_and_svg(self):
        ed, ids = self.editor(thumbs=True)
        red = QImage(32, 18, QImage.Format_ARGB32_Premultiplied)
        red.fill(QColor("#ff0000"))
        for nid, it in ed.view.items_by_id.items():
            for r in it.rows:
                if r["kind"] == "thumb":
                    ed.thumbs.setdefault(nid, {})[r["p"]] = red
        self.assertTrue(ed.thumbs)
        self.assertGreater(self.count(self.png(ed), "#ff0000"), 100)
        self.assertEqual(self.count(self.png(ed, "no.png", thumbs=False), "#ff0000"), 0)
        self.assertIn("<image", self.svg(ed)[0])                    # (embedded)
        self.assertNotIn("<image", self.svg(ed, "no.svg", thumbs=False)[0])

    def test_nothing_to_draw(self):
        ed, _ids = self.editor(frame=False)
        ed.view.items_by_id.clear()
        ed.view.link_items.clear()
        self.assertIsNone(nx.export(ed, os.path.join(self.tmp, "x.svg"), {}))

    def test_every_compression_is_the_same_picture(self):
        ed, _ids = self.editor(thumbs=True)
        for grid in (False, True):
            sizes = {}
            ref = self.png(ed, "ref.png", grid=grid)
            for c in nx.COMPRESS:
                img = self.png(ed, f"{c}.png", grid=grid, compress=c, strip_bytes=4 * 600 * 12 * 7)    # (several strips: rows above carry over)
                self.assertTrue(img == ref, (c, grid))
                sizes[c] = os.path.getsize(os.path.join(self.tmp, f"{c}.png"))
            self.assertGreater(sizes["none"], sizes["fast"])
            self.assertLessEqual(sizes["small"], sizes["normal"])
        self.assertFalse(QImage(os.path.join(self.tmp, "small.png")).hasAlphaChannel())     # (grid: RGB)

    def test_row_filters_undo(self):
        import numpy as np
        rng = np.random.default_rng(1)
        px = rng.integers(0, 256, (5, 12), dtype=np.uint8)
        above = rng.integers(0, 256, 12, dtype=np.uint8)
        for kind in (0, 1, 2, 3, 4, None):
            f = nx.filter_rows(px, above, 4, kind)
            prev, back = above.astype(int), []
            for row in f:                                          # (the PNG decoder's way, byte by byte)
                t, d, out = row[0], row[1:].astype(int), []
                for i, v in enumerate(d):
                    a = out[i - 4] if i >= 4 else 0
                    b, c = prev[i], prev[i - 4] if i >= 4 else 0
                    p = a + b - c
                    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                    pred = [0, a, b, (a + b) // 2, a if pa <= pb and pa <= pc else b if pb <= pc else c][t]
                    out.append((v + pred) % 256)
                back.append(out)
                prev = np.array(out)
            self.assertTrue((np.array(back) == px).all(), kind)

    def test_dialog(self):
        ed, ids = self.editor()
        self.assertEqual([parse_scale(t) for t in ("2×", "1.5", "3x", " 4 × ", "0", "abc", "")], [2, 1.5, 3, 4, None, None, None])
        dlg = NodeExportDialog(None, ed, os.path.join(self.tmp, "g"), {"format": "png", "scale": 2, "grid": True})
        self.assertEqual(dlg.range.currentData(), False)             # (nothing selected: the whole graph)
        self.assertTrue(dlg.path.text().endswith("g.png"))
        w, h = nx.size_of(ed, dict(nx.DEFAULTS, format="png", scale=2, selection=False))
        self.assertIn(f"{w} × {h}", dlg.size_label.text())
        dlg.scale.setCurrentText("4×")
        self.assertIn(f"{w * 2} × {h * 2}", dlg.size_label.text())
        dlg.scale.setCurrentText("nope")
        self.assertFalse(dlg.bb.button(dlg.bb.StandardButton.Ok).isEnabled())
        dlg.fmt.setCurrentIndex(dlg.fmt.findData("svg"))
        self.assertTrue(dlg.path.text().endswith("g.svg"))
        self.assertTrue(dlg.bb.button(dlg.bb.StandardButton.Ok).isEnabled())
        self.assertTrue(dlg.options()["grid"])
        self.assertEqual(dlg.options()["compress"], "normal")
        self.assertFalse(dlg.compress.isEnabled())                  # (SVG: no compression to choose)
        self.assertNotIn("path", dlg.remembered())
        ed.view.items_by_id[ids[0]].setSelected(True)
        dlg = NodeExportDialog(None, ed, os.path.join(self.tmp, "g"))
        self.assertEqual((dlg.range.currentData(), dlg.fmt.currentData()), (True, "svg"))     # (some selected: those)
        self.assertEqual({k: b.isChecked() for k, b in dlg.checks.items()},
                         {"grid": False, "thumbs": True, "errors": True, "frames": True, "outline": False, "text_paths": True,
                          "simplify": False})

    def test_the_canvas_menu_and_the_shortcut(self):
        ed, _ids = self.editor()
        self.assertEqual(shortcuts.BY_ID["file.export_nodes"].keys, ())
        menus = []
        ed.popup = lambda menu, _pos: menus.append(menu)
        ed.add_menu(QPointF(0, 0), ed.mapToGlobal(ed.rect().center()))       # (Shift+A: not there)
        ed.add_menu(QPointF(0, 0), ed.mapToGlobal(ed.rect().center()), canvas=True)
        texts = [[a.text() for a in m.actions()] for m in menus]
        self.assertNotIn("匯出節點圖…", texts[0])
        self.assertEqual(texts[1][-1], "匯出節點圖…")
        asked = []
        ed.exportRequested.connect(lambda: asked.append(1))
        menus[1].actions()[-1].trigger()
        self.assertEqual(asked, [1])


class MainWindowExportTests(unittest.TestCase):
    def test_the_file_menu_exports_and_says_where(self):
        from kiasecut.ui.main_window import MainWindow
        home = tempfile.mkdtemp()
        with mock.patch.object(MainWindow, "app_root", lambda self: home), \
                mock.patch.object(MainWindow, "default_library_root", lambda self: os.path.join(home, "Library")):
            win = MainWindow()
            try:
                found = []

                def walk(menu):
                    for a in menu.actions():
                        if a.menu():
                            walk(a.menu())
                        elif a.text() == "節點圖…":
                            found.append((menu.title(), a))
                for a in win.menuBar().actions():
                    if a.menu():
                        walk(a.menu())
                self.assertEqual([t for t, _a in found], ["匯出"])
                win.export_node_graph()                                  # (no graph open)
                self.assertEqual(win.statusBar().currentMessage(), "節點編輯器沒有打開的節點圖")
                e, _ids = build()
                win.nodes.show_clip({"id": "c1", "type": "image", "effects": [e]})
                out = os.path.join(home, "out.png")

                def run(dlg):
                    dlg.path.setText(out)
                    dlg.fmt.setCurrentIndex(dlg.fmt.findData("png"))
                    return QDialog.Accepted
                with mock.patch.object(NodeExportDialog, "exec", run):
                    found[0][1].trigger()
                self.assertFalse(QImage(out).isNull())
                self.assertIn(out, win.statusBar().currentMessage())
                self.assertEqual(json.loads(win.settings().value("node_export_spec"))["format"], "png")
            finally:
                win.close()
                shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
