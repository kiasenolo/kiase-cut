"""按鍵行為 in the views: with KiaseCut 預設 every view's middle-button drags and wheel, with any mix of Ctrl / Shift / Alt,
move it exactly as before the map (mouse_golden.json, made on the program before; mouse_golden.py says how); 側鍵 1 set
to be the middle button drags the timeline and the node editor; the other programs' sets do what they say."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mouse_golden as mg  # noqa: E402  (sets the offscreen platform)
from PySide6.QtCore import Qt  # noqa: E402

from kiasecut import mousemap  # noqa: E402
from kiasecut.mousemap import B  # noqa: E402
from kiasecut.ui import inertia, mousebind  # noqa: E402

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mouse_golden.json"), encoding="utf-8") as _fh:
    GOLDEN = json.load(_fh)
NONE = Qt.KeyboardModifier.NoModifier


class AsBefore(unittest.TestCase):
    """KiaseCut 預設: the very same as before, view by view."""
    maxDiff = None

    def setUp(self):
        mousebind.install()
        mousemap.state.set(mousemap.BUILTIN, mousemap.default())
        self.addCleanup(inertia.state.update, dict(inertia.state))

    def same(self, view):
        got = mg.run([view])[view]
        wrong = {k: (got[k], GOLDEN[view][k]) for k in GOLDEN[view] if got.get(k) != GOLDEN[view][k]}
        self.assertEqual(wrong, {}, f"view sizes here: {mg.geometry()[view]}")

    def test_timeline(self):
        self.same("timeline")

    def test_preview(self):
        self.same("preview")

    def test_view3d(self):
        self.same("view3d")

    def test_node_editor(self):
        self.same("node")

    def test_sound_node_editor(self):
        self.same("sound_node")

    def test_curve_editor(self):
        self.same("curve")

    def test_keyframe_panel(self):
        self.same("keysheet")


class OtherSets(unittest.TestCase):
    def setUp(self):
        mousebind.install()
        self.addCleanup(mousemap.state.set, mousemap.BUILTIN, mousemap.default())
        self.addCleanup(inertia.state.update, dict(inertia.state))
        inertia.state.update(separate=False, all=0)

    def use(self, rows):
        mousemap.state.set("user:test", rows)

    def test_side_button_1_as_the_middle_one_pans_the_timeline(self):
        self.use(mousemap.default() + [B("all", "back", "", "drag", "remap:middle")])
        w, state = mg.timeline()
        mg.drag(w, Qt.BackButton, NONE, *mg.SPOTS["timeline"])
        self.assertEqual(state(), GOLDEN["timeline"]["middle "])
        self.assertNotEqual(state(), GOLDEN["timeline"]["start"])
        w, state = mg.timeline()                       # (with Ctrl: as Ctrl + the middle button, a zoom)
        mg.drag(w, Qt.BackButton, Qt.ControlModifier, *mg.SPOTS["timeline"])
        self.assertEqual(state(), GOLDEN["timeline"]["middle ctrl"])

    def test_side_button_1_as_the_middle_one_pans_the_node_editor(self):
        self.use(mousemap.default() + [B("all", "back", "", "drag", "remap:middle")])
        for mods, key in ((NONE, "middle "), (Qt.AltModifier, "middle alt")):
            w, state = mg.node()
            mg.drag(w, Qt.BackButton, mods, *mg.SPOTS["node"])
            self.assertEqual(state(), GOLDEN["node"][key], key)
            w.window().close()

    def test_lunacy_ctrl_wheel_zooms_the_preview_and_the_wheel_scrolls(self):
        self.use(mousemap.preset_rows("preset:lunacy"))
        w, state = mg.preview()
        mg.turn(w, Qt.ControlModifier, mg.SPOTS["preview"][0], 1)
        self.assertEqual(state(), GOLDEN["preview"]["wheel1 ctrl"])         # (zoomed, as before)
        w, state = mg.preview()
        mg.turn(w, NONE, mg.SPOTS["preview"][0], 1)
        got = state()
        self.assertEqual((got["zoom"], got["x"]), (1.0, 0.0))
        self.assertGreater(got["y"], 0)                                     # (up: the picture comes down)
        w, state = mg.preview()
        mg.turn(w, Qt.ShiftModifier, mg.SPOTS["preview"][0], 1)
        got = state()
        self.assertEqual((got["zoom"], got["y"]), (1.0, 0.0))
        self.assertGreater(got["x"], 0)

    def test_blender_wheel_zooms_the_timeline_and_ctrl_middle_zooms_the_node_editor(self):
        self.use(mousemap.preset_rows("preset:blender"))
        w, state = mg.timeline()
        mg.turn(w, NONE, mg.SPOTS["timeline"][0], 1)
        self.assertEqual(state(), GOLDEN["timeline"]["wheel1 ctrl"])        # (KiaseCut's Ctrl + wheel)
        w, state = mg.timeline()
        mg.turn(w, Qt.ControlModifier, mg.SPOTS["timeline"][0], 1)
        self.assertEqual(state(), GOLDEN["timeline"]["wheel1 shift"])       # (sideways)
        w, state = mg.node()
        mg.drag(w, Qt.MiddleButton, Qt.ControlModifier, *mg.SPOTS["node"])
        self.assertNotEqual(state()["k"], 1.0)
        w.window().close()
        w, state = mg.node()
        mg.turn(w, Qt.ControlModifier, mg.SPOTS["node"][0], 1)
        self.assertEqual(state(), GOLDEN["node"]["wheel1 shift"])           # (Ctrl + wheel: sideways)
        w.window().close()

    def test_premiere_alt_wheel_zooms_the_timeline_and_the_wheel_goes_along_time(self):
        self.use(mousemap.preset_rows("preset:premiere"))
        w, state = mg.timeline()
        mg.turn(w, Qt.AltModifier, mg.SPOTS["timeline"][0], 1)
        self.assertEqual(state(), GOLDEN["timeline"]["wheel1 ctrl"])
        w, state = mg.timeline()
        mg.turn(w, NONE, mg.SPOTS["timeline"][0], 1)
        self.assertEqual(state(), GOLDEN["timeline"]["wheel1 shift"])
        w, state = mg.timeline()
        mg.turn(w, Qt.ShiftModifier, mg.SPOTS["timeline"][0], -2)
        self.assertEqual(state(), GOLDEN["timeline"]["wheel-2 "])            # (up and down the tracks)

    def test_a_binding_removed_does_nothing(self):
        self.use([b for b in mousemap.default() if b.area != "timeline"])
        w, state = mg.timeline()
        mg.drag(w, Qt.MiddleButton, NONE, *mg.SPOTS["timeline"])
        mg.turn(w, Qt.ControlModifier, mg.SPOTS["timeline"][0], 1)
        self.assertEqual(state(), GOLDEN["timeline"]["start"])


if __name__ == "__main__":
    unittest.main()
