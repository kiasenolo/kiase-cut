"""The canvas interaction layer: the canvas geometry without widgets (kiasecut/canvasgeo.py), the Preview's public view
calls, and ui/canvas.py - FrameSource / StaticFrameSource, Tools, Navigation, SessionCanvas - driving a Preview with an
editing session (kiasecut/session.py) and no KiaseCut window."""
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import canvasgeo, edit, project  # noqa: E402
from kiasecut.session import OPEN_PREFIX, Session  # noqa: E402
from kiasecut.ui import canvas, preview  # noqa: E402

APP = QApplication.instance() or QApplication([])
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def settle(n=5):
    for _ in range(n):
        APP.processEvents()


def doc():
    """A static compound (an artboard 640×360) with one text in it, opened by itself."""
    p = project.new()
    kid = edit.add_compound(p, static=True, size=(640, 360))
    s = Session(p, [OPEN_PREFIX + kid])
    c = s.apply("文字", lambda lvl: edit.add_text(lvl, 0, "hi"))
    return s, c


class GeometryTests(unittest.TestCase):
    def test_preview_uses_the_core_geometry(self):
        for name in ("Box", "GroupBox", "LayerFrame", "CanvasFrame", "MaskGeo", "lift", "unlift", "inner_xf", "group_xf",
                     "snap_angle", "gap_snaps", "snap_others", "base_size", "text_frame"):
            self.assertIs(getattr(preview, name), getattr(canvasgeo, name), name)

    def test_no_widgets(self):
        code = ("import sys; import kiasecut.canvasgeo; "
                "bad = [m for m in sys.modules if m.startswith('kiasecut.ui') or m.endswith('Widgets')]; "
                "print(bad); sys.exit(1 if bad else 0)")
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen"), timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_box_through_a_group(self):
        """lift(): a box seen through its group's transform (moved by half the canvas: x 0.5)."""
        c = {"id": "a", "type": "image", "start_us": 0, "duration_us": 1, "source_start_us": 0,
             "media": {"path": "x.png", "width": 200, "height": 100},
             "transform": {"x": 0.0, "y": 0.0, "scale": 1.0, "rotation": 0.0, "opacity": 1.0}}
        b = canvasgeo.Box(c, 1000, 500, 0)
        cx, cy = b.cmap(QPointF(0, 0)).x(), b.cmap(QPointF(0, 0)).y()
        from PySide6.QtGui import QTransform
        lifted = canvasgeo.lift(canvasgeo.Box(c, 1000, 500, 0), QTransform().translate(250, 0))
        lx = lifted.cmap(QPointF(0, 0)).x()
        self.assertAlmostEqual(lx - cx, 250, places=3)
        self.assertAlmostEqual(canvasgeo.unlift(lifted).cmap(QPointF(0, 0)).x(), cx, places=3)


class PreviewViewTests(unittest.TestCase):
    def setUp(self):
        self.pv = preview.Preview(interactive=True)
        self.pv.resize(800, 500)
        self.pv.show()
        self.pv.W, self.pv.H = 640, 360
        settle()
        self.addCleanup(self.pv.deleteLater)

    def test_zoom_percent_round_trip(self):
        pv = self.pv
        pv.set_zoom_percent(100)
        self.assertAlmostEqual(pv.zoom_percent(), 100, places=3)
        self.assertAlmostEqual(pv.canvas_rect().width(), 640, places=3)
        self.assertAlmostEqual(pv.canvas_rect().center().x(), 400, places=3)       # (centred)
        pv.set_zoom_percent(50, QRectF(0, 0, 400, 500))                              # (in the left half: what cards leave)
        self.assertAlmostEqual(pv.canvas_rect().center().x(), 200, places=3)

    def test_fit_and_centre(self):
        pv = self.pv
        pv.fit_canvas_rect(0, 320, 0, 180, margin=1.0)                                 # (the top left quarter fills it)
        r = pv.canvas_rect()
        self.assertAlmostEqual(r.width(), 640 * min(800 / 320, 500 / 180), places=2)
        x, y = pv.to_canvas(QPointF(400, 250))
        self.assertAlmostEqual(x, 160, places=2)
        self.assertAlmostEqual(y, 90, places=2)
        pv.centre_on(0, 0, QPointF(10, 20))
        self.assertAlmostEqual(pv.canvas_rect().x(), 10, places=3)

    def test_an_app_paints_under_and_over_the_canvas_and_chooses_its_look(self):
        """(a page of several canvases round the one edited: KiaseDesign's artboards) paint_under / paint_over, canvas_fill,
        canvas_edge, dim_outside, zoom_range; left alone, the Preview is KiaseCut's: a black canvas, its hair line."""
        pv = self.pv
        pv.surround = "#203040"
        pv.set_zoom_percent(50)
        r = pv.canvas_rect()
        mid, out = r.center().toPoint(), QPointF(r.right() + 30, r.center().y()).toPoint()
        self.assertEqual(((pv.paint_under, pv.paint_over), pv.canvas_fill, pv.canvas_edge, pv.dim_outside), ((None, None), "black", True, True))
        img = pv.grab().toImage()
        self.assertEqual((QColor(img.pixel(mid)).name(), QColor(img.pixel(out)).name()), ("#000000", "#203040"))
        calls = []
        pv.paint_under = lambda p: calls.append("under") or p.fillRect(QRectF(r.right() + 10, r.top(), 60, r.height()), QColor("#ff0000"))
        pv.paint_over = lambda p: calls.append("over") or p.fillRect(QRectF(r.left(), r.top(), 20, 20), QColor("#00ff00"))
        pv.canvas_fill = None
        img = pv.grab().toImage()
        self.assertEqual(calls, ["under", "over"])
        self.assertEqual(QColor(img.pixel(out)).name(), "#ff0000")              # (drawn under: beside the canvas)
        self.assertEqual(QColor(img.pixel(mid)).name(), "#203040")              # (no fill: the surround shows through)
        self.assertEqual(QColor(img.pixel(r.topLeft().toPoint() + QPoint(8, 8))).name(), "#00ff00")
        pv.zoom_range = (0.5, 2.0)
        pv.zoom_to(100.0)
        self.assertEqual(pv.zoom, 2.0)
        pv.zoom_to(0.001)
        self.assertEqual(pv.zoom, 0.5)

    def test_surround_is_each_canvas_own(self):
        pv, other = self.pv, preview.Preview(interactive=True)
        self.addCleanup(other.deleteLater)
        pv.surround = "#ff0000"
        self.assertIsNone(other.surround)
        img = pv.grab().toImage()
        self.assertEqual(QColor(img.pixel(2, 2)).name(), "#ff0000")


class SessionCanvasTests(unittest.TestCase):
    def setUp(self):
        self.s, self.c = doc()
        self.pv = preview.Preview(interactive=True)
        self.pv.resize(800, 500)
        self.under = []
        self.src = canvas.StaticFrameSource(self.s.shown_view, under=lambda p, r: self.under.append(QRectF(r)))
        self.sc = canvas.SessionCanvas(self.s, self.pv, self.src)
        self.pv.show()
        settle(10)
        self.addCleanup(self.pv.deleteLater)

    def test_the_source_draws_the_level(self):
        self.src.draw()
        img = self.pv.img
        self.assertIsNotNone(img)
        self.assertEqual(float(img.text("margin")), canvas.MARGIN)
        board = self.under[-1]                       # (the canvas itself, inside the margin)
        self.assertAlmostEqual(board.width() / img.width(), 1 / (1 + 2 * canvas.MARGIN), places=2)

    def test_picks_select_in_the_session(self):
        self.pv.clipPicked.emit(self.c)
        self.assertEqual((self.s.selection.ids, self.s.selection.primary), ({self.c["id"]}, self.c["id"]))
        self.assertEqual(self.pv.selected_ids, {self.c["id"]})          # (and the preview shows it)
        self.pv.clipPicked.emit(None)
        self.assertEqual(self.s.selection.ids, set())

    def test_a_drag_is_live_then_one_edit(self):
        cid = self.c["id"]
        self.pv.movesLive.emit({cid: {"x": 0.5, "y": 0.0}})
        shown = next(project.walk_clips(self.s.shown_view()["tracks"]))
        self.assertEqual(shown["transform"]["x"], 0.5)
        self.assertEqual(edit.find(self.s.container(), cid)[1]["transform"]["x"], 0.0)     # (not in the project yet)
        self.pv.movesCommitted.emit({cid: {"x": 0.5, "y": 0.0}})
        self.assertIsNone(self.s.live)
        self.assertEqual(edit.find(self.s.container(), cid)[1]["transform"]["x"], 0.5)
        self.s.undo()
        self.assertEqual(edit.find(self.s.container(), cid)[1]["transform"]["x"], 0.0)

    def test_words_typed_on_the_canvas(self):
        self.pv.textEdited.emit(self.c["id"], "hello")
        self.assertEqual(edit.find(self.s.container(), self.c["id"])[1]["text"]["content"], "hello")


class ToolsTests(unittest.TestCase):
    def setUp(self):
        self.pv = preview.Preview(interactive=True)
        self.pv.resize(800, 500)
        self.s, _ = doc()
        self.pv.set_scene(self.s.view(), 0, None, set())          # (the pen draws only on a scene)
        self.pv.show()
        settle()
        self.addCleanup(self.pv.deleteLater)
        self.tools = canvas.Tools(lambda: self.pv, {"rect": "shape.rect", "ellipse": "shape.circle"},
                                  [["select", "zoom", "hand"], ["rect", "ellipse"], ["pen", "pencil"]],
                                  works=lambda t: t != "pencil")
        self.tools.watch(self.pv)
        self.seen = []
        self.tools.changed.connect(self.seen.append)

    def test_a_shape_tool_then_back_to_select(self):
        self.assertTrue(self.tools.set("rect"))
        self.assertEqual(self.pv.shape_tool["key"], "shape.rect")
        self.pv.shape_end()                                   # (the shape was drawn)
        self.assertEqual(self.tools.tool, "select")
        self.assertEqual(self.seen, ["rect", "select"])

    def test_switching_tools_does_not_fall_back(self):
        self.tools.set("rect")
        self.tools.set("ellipse")                            # (the rect tool ends on the way: not back to select)
        self.assertEqual((self.tools.tool, self.pv.shape_tool["key"]), ("ellipse", "shape.circle"))
        self.tools.set("pen")
        self.assertIsNotNone(self.pv.pen)
        self.assertIsNone(self.pv.shape_tool)

    def test_key_again_goes_round_its_group(self):
        self.tools.key("rect")
        self.tools.key("rect")
        self.assertEqual(self.tools.tool, "ellipse")
        self.tools.key("pen")
        self.tools.key("pen")                                # (the pencil does not work yet: stays the pen)
        self.assertEqual(self.tools.tool, "pen")
        self.assertFalse(self.tools.set("pencil"))

    def test_navigation(self):
        nav = canvas.Navigation(self.tools)
        nav.watch(self.pv)
        self.tools.set("zoom")
        z = self.pv.zoom
        QTest.mouseClick(self.pv, Qt.LeftButton, pos=self.pv.rect().center())
        self.assertAlmostEqual(self.pv.zoom, z * 1.25, places=4)
        at = []
        nav.textAt.connect(lambda x, y: at.append((x, y)))
        self.tools.set("text")
        QTest.mouseClick(self.pv, Qt.LeftButton, pos=self.pv.rect().center())
        self.assertEqual(len(at), 1)
        self.tools.set("hand")
        r0 = self.pv.canvas_rect()
        QTest.mousePress(self.pv, Qt.LeftButton, pos=self.pv.rect().center())
        QTest.mouseMove(self.pv, self.pv.rect().center() + QPointF(30, 0).toPoint())
        QTest.mouseRelease(self.pv, Qt.LeftButton, pos=self.pv.rect().center() + QPointF(30, 0).toPoint())
        self.assertAlmostEqual(self.pv.canvas_rect().x() - r0.x(), 30, places=1)


if __name__ == "__main__":
    unittest.main()
