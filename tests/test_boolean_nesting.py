"""路徑運算 of boolean groups (a boolean of booleans): a boolean group goes into a new boolean group with a shape or with
another boolean group, combined as the one path it draws - three levels deep drawn right (CPU and GPU); in the main window
(路徑運算 of the selection): a boolean group + a shape, two boolean groups, an operand picked with its own group (the group
counts), one boolean group alone still changes its operation, and each is one undo step."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("KIASECUT_PREVIEW_GL", "0")

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import edit, glrender, project, render  # noqa: E402
from test_boolean_group import shape  # noqa: E402
from test_compound_mask import HAVE_GL, rgb  # noqa: E402

APP = QApplication.instance() or QApplication([])
W, H = 64, 36
GREEN, BLACK = (0, 255, 0), (0, 0, 0)
QUARTERS = (8, 24, 40, 56)            # (x of each quarter's middle in the picture)


def scene():
    """a: the whole canvas, green; b: its right half; c: the first quarter; d: the last quarter - each on a track of
    its own, bottom to top."""
    p = project.new()
    p.update(width=1920, height=1080, fps=30, duration_us=2_000_000)
    p["tracks"] = [{"id": f"t{i}", "kind": "video", "name": "v", "clips": [c]} for i, c in enumerate((
        shape("a", "#00ff00", 1920, 1080), shape("b", "#ff0000", 960, 1080, 0.5),
        shape("c", "#0000ff", 480, 1080, -0.75), shape("d", "#ff00ff", 480, 1080, 0.75)))]
    project.refresh_duration(p)
    return project.link(p)


def boolean(p, ids, op):
    g = edit.make_group(p, p, ids)
    edit.set_group_boolean(p, g["id"], op)
    return g


def quarters(img):
    return tuple(rgb(img, x, H // 2) for x in QUARTERS)


def depth(c):
    """How many boolean groups deep clip c's tree goes (a shape: 0)."""
    if not project.is_group(c):
        return 0
    return 1 + max((depth(k) for k in project.walk_clips(c["tracks"])), default=0)


class Nested(unittest.TestCase):
    def renderers(self):
        return [render.Renderer()] + ([glrender.GLRenderer()] if HAVE_GL else [])

    def test_three_levels_deep(self):
        """((a − b) − c) ∪ d: green in the second quarter (a less its right half less the first quarter) and in the last."""
        p = scene()
        one = boolean(p, ["a", "b"], "subtract")
        two = boolean(p, [one["id"], "c"], "subtract")
        three = boolean(p, [two["id"], "d"], "union")
        self.assertTrue(project.boolean_operand(one) and project.boolean_operand(two))
        self.assertEqual(depth(edit.find(p, three["id"])[1]), 3)
        for r in self.renderers():
            img = r.render(p, 0, W, H)
            n = type(r).__name__
            self.assertEqual(r.errors, [], n)
            self.assertEqual(quarters(img), (BLACK, GREEN, BLACK, GREEN), n)

    def test_two_boolean_groups(self):
        """(a − b) ∪ (c ∪ d): the left half and the last quarter."""
        p = scene()
        left = boolean(p, ["a", "b"], "subtract")
        ends = boolean(p, ["c", "d"], "union")
        both = boolean(p, [left["id"], ends["id"]], "union")
        self.assertEqual(depth(edit.find(p, both["id"])[1]), 2)
        for r in self.renderers():
            self.assertEqual(quarters(r.render(p, 0, W, H)), (GREEN, GREEN, BLACK, GREEN), type(r).__name__)

    def test_intersect_of_two_boolean_groups(self):
        p = scene()
        left = boolean(p, ["a", "b"], "subtract")                   # (the left half)
        ends = boolean(p, ["c", "d"], "union")                      # (the first and the last quarter)
        boolean(p, [left["id"], ends["id"]], "intersect")
        for r in self.renderers():
            self.assertEqual(quarters(r.render(p, 0, W, H)), (GREEN, BLACK, BLACK, BLACK), type(r).__name__)


def run_for(seconds):
    loop = QEventLoop()
    QTimer.singleShot(round(seconds * 1000), loop.quit)
    loop.exec()


class InTheWindow(unittest.TestCase):
    """路徑運算 of the selection, as the 編輯 menu, the preview's and the layers' right-click menus do it."""

    @classmethod
    def setUpClass(cls):
        from kiasecut.ui import missing_folder
        from kiasecut.ui.main_window import MainWindow
        was = missing_folder.settle
        missing_folder.settle = lambda parent, what, path, attempt: path      # (the Library may be on a drive not here)
        try:
            cls.win = MainWindow()
        finally:
            missing_folder.settle = was
        cls.win.relink = lambda pr: True
        cls.win.resize(1400, 900)
        cls.win.show()

    @classmethod
    def tearDownClass(cls):
        cls.win.dirty = False
        cls.win.close()

    def setUp(self):
        p = scene()
        self.one = boolean(p, ["a", "b"], "subtract")
        self.win.set_project(p)
        run_for(0.1)

    def level(self):
        return self.win.container()

    def run_op(self, ids, op="union", name="聯集"):
        self.win.timeline.set_selection(set(ids), next(iter(ids)))
        self.win.path_boolean(op, name)
        run_for(0.05)

    def op_of(self, cid):
        return edit.find(self.level(), cid)[1]["matte"]["boolean"]

    def holder(self, cid):
        """The boolean group clip cid is right in (None: the open level)."""
        level = self.level()
        for g in project.walk_clips(level["tracks"]):
            if project.is_group(g) and any(k["id"] == cid for t in g["tracks"] for k in t["clips"]):
                return g
        return None

    def test_a_boolean_group_and_a_shape(self):
        self.run_op([self.one["id"], "c"], "subtract", "差集")
        g = self.holder(self.one["id"])
        self.assertIsNotNone(g)
        self.assertEqual(g["matte"]["boolean"], "subtract")
        self.assertIs(self.holder("c"), g)
        self.assertEqual(self.op_of(self.one["id"]), "subtract")        # (the inner one as it was)
        img = render.Renderer().render(self.win.proj, 0, W, H)
        self.assertEqual(quarters(img), (BLACK, GREEN, BLACK, (255, 0, 255)))     # (d is not in it: drawn itself)
        self.win.do_undo()                                              # (one step back: as before)
        run_for(0.05)
        self.assertIsNone(self.holder(self.one["id"]))
        self.assertIsNone(self.holder("c"))

    def test_three_levels_from_the_selection(self):
        self.run_op([self.one["id"], "c"], "subtract", "差集")
        two = self.holder(self.one["id"])
        self.run_op([two["id"], "d"], "union", "聯集")
        three = self.holder(two["id"])
        self.assertIsNotNone(three)
        self.assertEqual(depth(three), 3)
        self.assertEqual(quarters(render.Renderer().render(self.win.proj, 0, W, H)), (BLACK, GREEN, BLACK, GREEN))

    def test_two_boolean_groups_make_a_new_one(self):
        lvl = self.level()
        ends = boolean(lvl, ["c", "d"], "union")
        self.win.set_project(self.win.proj)
        self.run_op([self.one["id"], ends["id"]], "union", "聯集")
        g = self.holder(self.one["id"])
        self.assertIsNotNone(g)                                          # (not: both changed to 聯集)
        self.assertIs(self.holder(ends["id"]), g)
        self.assertEqual((self.op_of(self.one["id"]), self.op_of(ends["id"])), ("subtract", "union"))

    def test_an_operand_picked_with_its_group_counts_as_the_group(self):
        self.run_op([self.one["id"], "a", "c"], "union", "聯集")
        g = self.holder(self.one["id"])
        self.assertIsNotNone(g)
        self.assertIs(self.holder("c"), g)
        self.assertEqual(self.holder("a")["id"], self.one["id"])         # (a stays in its own group)

    def test_one_boolean_group_alone_changes_its_operation(self):
        self.run_op([self.one["id"]], "intersect", "交集")
        self.assertEqual(self.op_of(self.one["id"]), "intersect")
        self.assertIsNone(self.holder(self.one["id"]))


if __name__ == "__main__":
    unittest.main()
