"""Clips inside groups worked on the canvas as in Figma / Lunacy: moved, scaled and turned there whatever their groups'
transforms (nested groups too: the drag goes back through the chain of group transforms, so the clip follows the mouse
on the screen); click / double-click / a click inside the entered group / Ctrl+click / Esc pick as Figma does; Shift
adds clips of one group and they are dragged together; snapping and align / space work on the canvas."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import edit, project  # noqa: E402
from kiasecut.ui.preview import Preview  # noqa: E402
from test_edit import S, clip  # noqa: E402

APP = QApplication.instance() or QApplication([])
CTRL = Qt.ControlModifier


def mouse(pv, kind, pt, mods=Qt.NoModifier):
    """A mouse event at canvas point pt (QPointF), straight to the preview's handler."""
    r = pv._rect()
    w = QPointF(r.x() + pt.x() / pv.W * r.width(), r.y() + pt.y() / pv.H * r.height())
    t = {"press": QEvent.MouseButtonPress, "move": QEvent.MouseMove, "release": QEvent.MouseButtonRelease,
         "double": QEvent.MouseButtonDblClick}[kind]
    buttons = Qt.NoButton if kind == "release" else Qt.LeftButton
    e = QMouseEvent(t, w, w, Qt.NoButton if kind == "move" else Qt.LeftButton, buttons, mods)
    {"press": pv.mousePressEvent, "move": pv.mouseMoveEvent, "release": pv.mouseReleaseEvent,
     "double": pv.mouseDoubleClickEvent}[kind](e)


def click(pv, pt, mods=Qt.NoModifier):
    mouse(pv, "press", pt, mods)
    mouse(pv, "release", pt, mods)


def double_click(pv, pt):
    for kind in ("press", "release", "double", "release"):
        mouse(pv, kind, pt)


def drag(pv, a, b, mods=CTRL, steps=6):
    """Press at a, move to b in steps (Ctrl held while moving: no snapping), let go there."""
    mouse(pv, "press", a)
    for i in range(1, steps + 1):
        mouse(pv, "move", a + (b - a) * (i / steps), mods)
    mouse(pv, "release", b, mods)


def near(test, p, q, tol=1.0):
    test.assertLess(math.hypot(p.x() - q.x(), p.y() - q.y()), tol, f"{p} is not at {q}")


class Scene(unittest.TestCase):
    """a, b, c (192 x 108 px each); inner = group(b, c), turned and scaled; outer = group(inner, a): moved, turned and
    scaled unevenly (so it also shears what is turned in it)."""

    def setUp(self):
        p = project.new()
        places = {"a": (-0.45, 0.25), "b": (0.0, -0.2), "c": (0.35, -0.25)}
        p["tracks"] = []
        for i, (cid, (x, y)) in enumerate(places.items()):
            c = clip(cid, 0, 2 * S)
            c["transform"].update(scale=0.1, x=x, y=y, rotation=10.0 * i)
            p["tracks"].append({"id": f"t{i}", "kind": "video", "name": "v", "clips": [c]})
        project.refresh_duration(p)
        self.p = p = project.link(p)
        self.inner = edit.make_group(p, p, ["b", "c"])
        self.outer = edit.make_group(p, p, [self.inner["id"], "a"])
        self.inner["transform"].update(rotation=20.0, scale=1.3)
        self.outer["transform"].update(x=0.08, y=-0.05, rotation=30.0, scale=0.8, scale_y=1.1, scale_link=False)
        self.pv = Preview()
        self.pv.resize(960, 540)
        self.got = []
        self.pv.paramsCommitted.connect(lambda cid, g, vals: self.got.append((cid, g, dict(vals))))
        self.pv.movesCommitted.connect(lambda moves: self.got.append(("moves", moves)))
        self.show(None)

    def show(self, sel, ids=None):
        self.pv.set_scene(self.p, 0, sel, ids)

    def apply(self):
        """The last edit made into the project, as the main window does."""
        last = self.got[-1]
        if last[0] == "moves":
            for cid, vals in last[1].items():
                for k, v in vals.items():
                    edit.set_param(self.p, cid, "transform", k, v)
        else:
            cid, g, vals = last
            for k, v in vals.items():
                edit.set_param(self.p, cid, g, k, v)

    def lifted(self, cid):
        """The box of clip cid (selected) on the preview's canvas."""
        self.show(cid)
        b = self.pv.selected_box()
        self.assertIsNotNone(b)
        return b

    def centre(self, cid):
        b = self.lifted(cid)
        return b.cmap(QPointF(b.cx, b.cy))

    def spot(self, cid):
        """A point on clip cid where no other clip is (its centre; it selects cid)."""
        return self.centre(cid)


class DragInGroups(Scene):
    def move_follows(self, cid):
        b = self.lifted(cid)
        self.assertIsNotNone(b.pxf)                       # (inside transformed groups)
        c0 = b.cmap(QPointF(b.cx, b.cy))
        to = c0 + QPointF(137.0, -64.0)
        drag(self.pv, c0, to)
        self.assertEqual(self.got[-1][0], cid)
        self.assertEqual(set(self.got[-1][2]), {"x", "y"})
        self.apply()
        near(self, self.centre(cid), to)

    def test_move_a_clip_of_a_moved_scaled_turned_group(self):
        self.move_follows("a")

    def test_move_a_clip_of_a_nested_group(self):
        self.move_follows("b")
        self.move_follows("c")

    def test_move_is_one_edit(self):
        c0 = self.centre("b")
        drag(self.pv, c0, c0 + QPointF(50.0, 50.0))
        self.assertEqual(len(self.got), 1)                 # (one undo step)

    def test_rotate_follows_the_mouse(self):
        for cid in ("a", "c"):
            b = self.lifted(cid)
            k = self.pv._k()
            from kiasecut.ui.preview import unlift
            lb = unlift(b)
            rh = b.cmap(lb.rot_handle(b.local_k(k)))
            pv0 = b.cmap(lb.pivot_pt())
            ang = math.atan2(rh.y() - pv0.y(), rh.x() - pv0.x()) + math.radians(47)
            to = pv0 + QPointF(math.cos(ang), math.sin(ang)) * 300
            drag(self.pv, rh, to, mods=Qt.NoModifier)
            self.assertEqual((self.got[-1][0], self.got[-1][1]), (cid, "transform"))
            self.assertEqual(set(self.got[-1][2]), {"rotation"})
            self.apply()
            b = self.lifted(cid)
            lb = unlift(b)
            rh, pv1 = b.cmap(lb.rot_handle(b.local_k(k))), b.cmap(lb.pivot_pt())
            near(self, pv1, pv0)                           # (it turns about its pivot)
            a1 = math.degrees(math.atan2(rh.y() - pv1.y(), rh.x() - pv1.x()))
            self.assertAlmostEqual(a1, math.degrees(math.atan2(to.y() - pv1.y(), to.x() - pv1.x())), delta=0.2)

    def test_scale_corner_goes_where_the_mouse_went(self):
        for cid in ("a", "b"):
            b = self.lifted(cid)
            pts = b.corners()                              # (on the canvas: the same corners as the handles')
            corner, opposite = pts[2], pts[0]
            to = opposite + (corner - opposite) * 1.4       # (along the diagonal: X / Y scale stay linked)
            drag(self.pv, corner, to)
            self.assertEqual(self.got[-1][:2], (cid, "transform"))
            self.apply()
            pts = self.lifted(cid).corners()
            near(self, pts[2], to)
            near(self, pts[0], opposite)                   # (the opposite corner stays put)

    def test_edge_handle_drawn_on_the_clip(self):
        """The handles are where the clip shows: an edge middle half way along its edge on the canvas."""
        from kiasecut.ui.preview import unlift
        b = self.lifted("c")
        pts = b.corners()
        handles = {(sx, sy): b.cmap(pt) for sx, sy, pt in unlift(b).handles()}
        near(self, handles[(1, 0)], (pts[1] + pts[2]) / 2, 0.01)
        near(self, handles[(-1, -1)], pts[0], 0.01)

    def test_snaps_on_the_canvas(self):
        """A clip of a turned group snaps to the canvas's centre line where it shows."""
        b = self.lifted("a")
        c0 = b.cmap(QPointF(b.cx, b.cy))
        to = QPointF(self.pv.W / 2 + 3, c0.y() + 40)        # (its centre a few px off the middle)
        mouse(self.pv, "press", c0)
        for i in range(1, 7):
            mouse(self.pv, "move", c0 + (to - c0) * (i / 6))
        mouse(self.pv, "release", to)
        self.apply()
        self.assertAlmostEqual(self.centre("a").x(), self.pv.W / 2, delta=0.5)

    def test_space_in_a_turned_group(self):
        """Even spacing of clips inside a turned group: worked out on the canvas, both x and y set to get there."""
        self.show("b", {"b", "c", "a"})
        moves = self.pv.space_moves(40.0)
        self.assertTrue(moves)
        self.got.append(("moves", moves))
        self.apply()
        self.show("b", {"b", "c", "a"})
        axis, gaps = self.pv.spacing()
        for g in gaps:
            self.assertAlmostEqual(g, 40.0, delta=0.5)


class Selection(Scene):
    def test_click_picks_the_outer_group(self):
        at = self.spot("b")
        self.show(None)
        click(self.pv, at)
        self.assertEqual(self.pv.selected_id, self.outer["id"])

    def test_double_click_goes_in_one_level_at_a_time(self):
        at = self.spot("b")
        self.show(None)
        double_click(self.pv, at)
        self.assertEqual(self.pv.selected_id, self.inner["id"])
        double_click(self.pv, at)
        self.assertEqual(self.pv.selected_id, "b")

    def test_click_inside_the_entered_group(self):
        c, a = self.spot("c"), self.spot("a")
        self.show("b")
        click(self.pv, c)                                  # (a clip of the same group: picked at once)
        self.assertEqual(self.pv.selected_id, "c")
        click(self.pv, a)                                  # (of the group around it: picked too)
        self.assertEqual(self.pv.selected_id, "a")
        click(self.pv, QPointF(30, 30))                    # (outside the groups: out of them)
        self.assertIsNone(self.pv.selected_id)
        click(self.pv, c)
        self.assertEqual(self.pv.selected_id, self.outer["id"])

    def test_ctrl_click_picks_the_deepest(self):
        at = self.spot("c")
        self.show(None)
        click(self.pv, at, CTRL)
        self.assertEqual(self.pv.selected_ids, {"c"})

    def test_ctrl_click_on_a_clip_of_no_group_still_adds(self):
        p = self.p
        d = clip("d", 0, 2 * S)
        d["transform"].update(scale=0.1, x=-0.8, y=-0.8)
        p["tracks"].append({"id": "td", "kind": "video", "name": "v", "clips": [d]})
        at = self.spot("d")
        self.show(self.outer["id"])
        click(self.pv, at, CTRL)
        self.assertEqual(self.pv.selected_ids, {self.outer["id"], "d"})

    def test_esc_goes_up_a_level(self):
        self.show("b")
        self.assertTrue(self.pv.select_parent())
        self.assertEqual(self.pv.selected_id, self.inner["id"])
        self.assertTrue(self.pv.select_parent())
        self.assertEqual(self.pv.selected_id, self.outer["id"])
        self.assertFalse(self.pv.select_parent())

    def test_esc_key_is_the_previews(self):
        from PySide6.QtGui import QKeyEvent
        self.show("c")
        self.pv.underMouse = lambda: True
        self.pv.isVisible = lambda: True
        act = self.pv._view_key(QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
        self.assertIsNotNone(act)
        act()
        self.assertEqual(self.pv.selected_id, self.inner["id"])

    def test_shift_adds_a_sibling_and_both_are_dragged(self):
        b0, c0 = self.centre("b"), self.centre("c")
        self.show("b")
        click(self.pv, c0, Qt.ShiftModifier)
        self.assertEqual(self.pv.selected_ids, {"b", "c"})
        drag(self.pv, b0, b0 + QPointF(-80.0, 45.0))
        self.assertEqual(self.got[-1][0], "moves")
        self.assertEqual(set(self.got[-1][1]), {"b", "c"})
        self.apply()
        near(self, self.centre("b"), b0 + QPointF(-80.0, 45.0))
        near(self, self.centre("c"), c0 + QPointF(-80.0, 45.0))

    def test_a_clicked_child_is_dragged_at_once(self):
        """In the entered group, a press on another of its clips picks it and drags it (one edit)."""
        c0 = self.centre("c")
        self.show("b")
        drag(self.pv, c0, c0 + QPointF(60.0, 20.0))
        self.assertEqual(self.pv.selected_id, "c")
        self.assertEqual(self.got[-1][0], "c")
        self.apply()
        near(self, self.centre("c"), c0 + QPointF(60.0, 20.0))

    def test_a_group_scaled_to_nothing_gives_its_clip_no_box(self):
        """A group at scale 0 (the first frame of a scale-in) shows nothing of its clips: a selected one of them has no
        handles, and a press anywhere does not start a drag of it (every handle counted as near, and a press on empty
        canvas scaled the clip nobody sees)."""
        self.outer["transform"].update(scale=0.0, scale_y=0.0)
        self.show("a")
        self.assertIsNone(self.pv.selected_box())
        mouse(self.pv, "press", QPointF(100.0, 900.0))
        self.assertIsNone(self.pv.drag and self.pv.drag.get("kind") in ("scale", "rotate", "anchor", "pivot") or None)
        mouse(self.pv, "move", QPointF(180.0, 960.0))
        mouse(self.pv, "release", QPointF(180.0, 960.0))
        self.assertEqual(self.got, [])


if __name__ == "__main__":
    unittest.main()
