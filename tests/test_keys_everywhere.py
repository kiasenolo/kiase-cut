"""Every keyframe a clip has is seen: in the 關鍵幀 panel's rows and in the timeline's key times, whatever kind of parameter
it is (a number, a switch, a choice, a colour; text, mask, camera, light, solid, filters ...)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import edit, fx  # noqa: E402
from kiasecut.ui.curve_editor import param_rows  # noqa: E402
from kiasecut.ui.keysheet import KeySheet  # noqa: E402

APP = QApplication.instance() or QApplication([])
S = 1_000_000


def keys(a, b):
    return {"keys": [[S, a, 0, 0, 0, 0], [2 * S, b, 0, 0, 0, 0]]}


def text_clip():
    return {"id": "t", "type": "text", "start_us": 0, "duration_us": 4 * S,
            "transform": {"x": 0.0}, "text": {"content": "hi"}, "mask": {"cx": 0.0}}


class Everywhere(unittest.TestCase):
    def rows_of(self, c):
        ks = KeySheet()
        ks.resize(900, 500)
        ks.set_clip(c, 0, 30.0)
        return {(r["g"], r["k"]): r for r in ks.sheet.rows}

    def test_the_choices_of_a_text_animator_have_rows(self):      # the 範圍選擇器's units, shape and random order
        c = text_clip()
        for k, v in (("an1_based", "words"), ("an1_shape", "ramp_up"), ("an1_random", True), ("an2_on", True)):
            c["text"][k] = keys(v, v)
        rows = self.rows_of(c)
        for k in ("an1_based", "an1_shape", "an1_random", "an2_on"):
            self.assertEqual(len(rows["text", k]["keys"]), 2, k)

    def test_other_switches_and_choices_of_a_text_and_mask(self):
        c = text_clip()
        c["text"].update(align=keys("left", "right"), stroke_on=keys(False, True), stroke_color=keys([0, 0, 0], [1, 1, 1]),
                         font_path=keys("a.ttf", "b.ttf"))
        c["mask"].update(kind=keys("circle", "line"), invert=keys(False, True))
        c["blend"] = keys("normal", "multiply")
        rows = self.rows_of(c)
        for g, k in (("text", "align"), ("text", "stroke_on"), ("text", "stroke_color"), ("text", "font_path"),
                     ("mask", "kind"), ("mask", "invert"), ("clip", "blend")):
            self.assertIn((g, k), rows)
            self.assertEqual(len(rows[g, k]["keys"]), 2, (g, k))

    def test_a_camera_light_and_solid_have_number_rows(self):
        c = {"id": "g", "type": "group", "start_us": 0, "duration_us": 4 * S, "transform": {"x": 0.0},
             "camera": {"on": True, "fov": keys(30.0, 60.0)}, "light": {"power": keys(1.0, 2.0)},
             "solid": {"on": True, "depth": keys(10.0, 20.0)}}
        rows = self.rows_of(c)
        for g, k in (("camera", "fov"), ("light", "power"), ("solid", "depth")):
            self.assertEqual(len(rows[g, k]["keys"]), 2, (g, k))

    def test_a_filters_switch_and_choice_have_rows(self):
        ref = next(r for r in fx.builtin_refs() if any(p.type == "bool" for p in fx.get(r).params))
        d = fx.def_of({"filter": ref})
        p = next(p for p in d.params if p.type == "bool")
        c = text_clip()
        c["effects"] = [{"id": "e1", "filter": ref, "params": {p.name: keys(False, True)}}]
        self.assertIn(("fx:e1", p.name), self.rows_of(c))

    def test_whatever_has_keys_is_listed_even_if_nobody_thought_of_it(self):
        c = text_clip()
        c["text"]["some_future_switch"] = keys(False, True)
        c["solid"] = {"on": True, "odd": keys(1.0, 2.0)}
        rows = self.rows_of(c)
        self.assertIn(("text", "some_future_switch"), rows)
        self.assertIn(("solid", "odd"), rows)

    def test_the_timelines_diamonds_count_all_of_them(self):
        c = text_clip()
        c["text"]["an1_shape"] = {"keys": [[S // 2, "square", 0, 0, 0, 0]]}
        c["camera"] = {"on": True, "fov": {"keys": [[3 * S, 40.0, 0, 0, 0, 0]]}}
        c["light"] = {"power": {"keys": [[S // 4, 1.0, 0, 0, 0, 0]]}}
        self.assertEqual(edit.key_times(c), [S // 4, S // 2, 3 * S])

    def test_the_curve_editors_numbers_do_not_include_choices(self):      # (its canvas draws numbers)
        c = text_clip()
        c["text"]["an1_shape"] = keys("square", "ramp_up")
        self.assertNotIn(("text", "an1_shape"), [r[:2] for r in param_rows(c)])

    def test_every_diamond_button_of_the_inspector_works_and_has_a_row(self):        # (the clip's 陰影 had ◆ that did nothing)
        from test_edit import proj
        from kiasecut.ui.inspector import Inspector
        p = proj()
        edit.add_text(p, 0, "hi")
        edit.set_mask(p, "c1", "circle")
        ins = Inspector()
        for c in (next(c for t in p["tracks"] for c in t["clips"] if c["type"] == "text"), edit.find(p, "c1")[1]):
            ins.show_clips([c], 0, 30)
            rows = {r[:2] for r in param_rows(c, choices=True)}
            for k in ins.widgets:
                if isinstance(k, tuple) and k and k[0] == "key" and k[2] != "scale_y":      # (Y follows X until it has a curve)
                    self.assertTrue(edit.has_param(c, k[1], k[2]), k)
                    self.assertIn(k[1:], rows, k)

    def test_the_clips_shadow_keyframes(self):
        from test_edit import proj
        p = proj()
        for k in ("shadow_on", "shadow_color", "shadow_blur"):
            edit.toggle_key(p, "c1", "transform", k, 0)
        edit.set_param(p, "c1", "transform", "shadow_on", True, S // 2)
        tf = edit.find(p, "c1")[1]["transform"]
        self.assertEqual([k[1] for k in tf["shadow_on"]["keys"]], [False, True])
        self.assertEqual(tf["shadow_color"]["keys"][0][1], [0.0, 0.0, 0.0, 1.0])
        self.assertEqual(tf["shadow_blur"]["keys"][0][1], 8.0)

    def test_the_curve_tab_shows_choices_as_keys_on_a_line_and_they_cannot_be_dragged_in_value(self):
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        from kiasecut.ui.curve_editor import CurveEditor
        c = text_clip()
        c["text"].update(an1_shape=keys("square", "ramp_up"), an1_random=keys(False, True), stroke_color=keys([0, 0, 0], [1, 0, 0]),
                         size=keys(5.0, 9.0))
        ed = CurveEditor()
        ed.resize(900, 500)
        ed.show()
        ed.set_clip(c, 0, 30.0)
        for name in ("an1_shape", "an1_random", "stroke_color", "size"):
            ed.select_param("text", name)
        cv = ed.canvas
        holds = {x["label"]: x["hold"] for x in cv.curves}
        self.assertEqual(sorted(holds.values()), [False, False, True, True])        # (the colour is drawn by its channels)
        cv.grab()
        for lanes in (False, True):
            ed.lanes.setChecked(lanes) if hasattr(ed, "lanes") else None
            cv.grab()
        ci = next(i for i, x in enumerate(cv.curves) if x["hold"] and x["keys"][0][1] == "square")
        cv.sel = {(ci, 0)}
        got = []
        cv.keysCommitted.connect(got.append)
        cv._move_keys({"orig": {ci: [list(k) for k in cv.curves[ci]["keys"]]}}, 0, 0.4)
        self.assertEqual(cv.curves[ci]["keys"][0][1], "square")


if __name__ == "__main__":
    unittest.main()
