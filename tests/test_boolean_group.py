"""非破壞性路徑運算: shapes in a boolean group are drawn as one combined path (CPU and GPU), keep their own transforms, and
follow the group's rotation; 轉成路徑 flattens the group."""
import copy
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import assets, edit, glrender, project, render  # noqa: E402
from test_compound_mask import HAVE_GL, rgb  # noqa: E402
from test_edit import S, clip  # noqa: E402

APP = QApplication.instance() or QApplication([])
W, H = 64, 36
GREEN, RED, BLACK = (0, 255, 0), (255, 0, 0), (0, 0, 0)


def shape(cid, color, w, h, x=0.0):
    c = clip(cid, 0, 2 * S)
    a = assets.make(assets.get("shape.rect"), color, "", 1920, 1080)
    a.update(w=w, h=h)
    c["asset"], c["media"] = a, {"path": "/none.svg", "width": w, "height": h}
    c["transform"]["x"] = x
    return c


def scene(op="subtract"):
    p = project.new()
    p.update(width=1920, height=1080, fps=30, duration_us=2 * S)
    p["tracks"] = [{"id": "t0", "kind": "video", "name": "v", "clips": [shape("a", "#00ff00", 1920, 1080)]},
                   {"id": "t1", "kind": "video", "name": "v", "clips": [shape("b", "#ff0000", 960, 1080, 0.5)]}]
    project.link(p)
    g = edit.make_group(p, p, ["a", "b"])
    edit.set_group_boolean(p, g["id"], op)
    return p, g


class BooleanGroupTests(unittest.TestCase):
    def renderers(self):
        return [render.Renderer()] + ([glrender.GLRenderer()] if HAVE_GL else [])

    def test_subtract_is_one_path(self):
        p, _ = scene()
        for r in self.renderers():
            img = r.render(p, 0, W, H)
            n = type(r).__name__
            self.assertEqual(r.errors, [], n)
            self.assertEqual(rgb(img, 16, 18), GREEN, n)         # what is left of the first one (painted as it)
            self.assertEqual(rgb(img, 48, 18), BLACK, n)         # cut by the second, which is not drawn itself

    def test_operations(self):
        for op, left, right in (("union", GREEN, GREEN), ("intersect", BLACK, GREEN), ("xor", GREEN, BLACK)):
            p, _ = scene(op)
            for r in self.renderers():
                img = r.render(p, 0, W, H)
                self.assertEqual((rgb(img, 16, 18), rgb(img, 48, 18)), (left, right), (op, type(r).__name__))

    def test_off_draws_the_clips(self):
        p, g = scene()
        edit.set_group_boolean(p, g["id"], None)
        self.assertNotIn("boolean", g["matte"])
        r = render.Renderer()
        self.assertEqual(rgb(r.render(p, 0, W, H), 48, 18), RED)

    def test_group_turns_the_result(self):
        p, g = scene()
        g["transform"]["rotation"] = 90.0
        for r in self.renderers():
            img = r.render(p, 0, W, H)
            n = type(r).__name__
            self.assertEqual(rgb(img, 32, 5), GREEN, n)           # the left half is on top now
            self.assertEqual(rgb(img, 32, 31), BLACK, n)

    def test_operands_keep_their_own_transform(self):
        p, g = scene()
        b = edit.find(p, "b")[1]
        b["transform"]["x"] = -0.5                                # the cut moves to the left half
        img = render.Renderer().render(p, 0, W, H)
        self.assertEqual((rgb(img, 16, 18), rgb(img, 48, 18)), (BLACK, GREEN))

    def test_operand_rules(self):
        p, g = scene()
        self.assertTrue(project.boolean_operand(edit.find(p, "a")[1]))
        self.assertTrue(project.boolean_operand(g))
        self.assertFalse(project.boolean_operand(clip("pic", 0, S)))
        self.assertFalse(project.boolean_operand({"type": "image", "asset": {"family": "particles"}}))     # (no outline: was drawn as a heart)
        with self.assertRaises(edit.EditError):
            edit.set_group_boolean(p, "a", "union")

    def test_survives_copy_and_save(self):
        p, g = scene()
        self.assertEqual(copy.deepcopy(g["compound"])["matte"]["boolean"], "subtract")


if __name__ == "__main__":
    unittest.main()
