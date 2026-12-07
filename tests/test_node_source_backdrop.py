"""The frame of a shape / picture node (編輯位置) is on the node editor's backdrop too, and dragging it there edits the node's place."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QImage, QMouseEvent  # noqa: E402

import test_bake_vector as B  # noqa: E402
from kiasecut import project  # noqa: E402
from kiasecut.ui.main_window import MainWindow  # noqa: E402
from kiasecut.ui.preview import MaskGeo  # noqa: E402
from test_compound_mask import HAVE_GL, Scene  # noqa: E402


@unittest.skipUnless(HAVE_GL, "needs moderngl")
class SourceBackdropTests(unittest.TestCase):
    def test_drag_on_the_backdrop_moves_the_shape_node(self):
        view, eff, _node = B.build(Scene(tempfile.mkdtemp()))
        a = next(n for n, d in eff["graph"]["nodes"].items() if d.get("kind") == "shape")
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda p: True
        win.resize(1500, 950)
        win.show()
        p = project.new()
        p["width"], p["height"] = 1920, 1080
        p["tracks"], p["compounds"] = view["tracks"], view["compounds"]
        win.set_project(project.link(p))
        B.run_for(0.4)
        top = lambda: next(c for c in project.walk_clips(win.container()["tracks"]) if c["id"] == "top")
        win.timeline.select(top())
        eid = top()["effects"][0]["id"]
        win.open_node_editor(eid)
        B.run_for(0.3)
        win.on_node_selected(eid, a)
        B.run_for(0.3)
        v = win.nodes.view
        img = QImage(480, 270, QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        v.set_backdrop(img)
        v.backdrop_visible = True
        B.run_for(0.2)
        preview, box = v._source_frame()
        at = v._canvas_to_view(box).map(MaskGeo(box, preview.mask_of(box.clip)).centre())
        ev = lambda kind, pos, button=Qt.LeftButton, buttons=Qt.LeftButton: QMouseEvent(
            kind, pos, v.viewport().mapToGlobal(pos.toPoint()), button, buttons, Qt.NoModifier)
        before = top()["effects"][0]["sources"][a]["cx"]
        self.assertTrue(v._source_press(ev(QEvent.MouseButtonPress, at)))
        v.mouseMoveEvent(ev(QEvent.MouseMove, at + QPointF(40, 0)))
        v.mouseReleaseEvent(ev(QEvent.MouseButtonRelease, at + QPointF(40, 0), Qt.LeftButton, Qt.NoButton))
        B.run_for(0.3)
        self.assertGreater(top()["effects"][0]["sources"][a]["cx"], before + 0.1)


if __name__ == "__main__":
    unittest.main()
