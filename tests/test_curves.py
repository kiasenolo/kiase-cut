import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kiasecut import curves, edit, project  # noqa: E402

S = 1_000_000


def css(x1, y1, x2, y2, x):
    """Reference CSS cubic-bezier easing: progress at time fraction x."""
    lo, hi = 0.0, 1.0
    for _ in range(60):
        s = (lo + hi) / 2
        bx = 3 * (1 - s) ** 2 * s * x1 + 3 * (1 - s) * s * s * x2 + s ** 3
        lo, hi = (s, hi) if bx < x else (lo, s)
    s = (lo + hi) / 2
    return 3 * (1 - s) ** 2 * s * y1 + 3 * (1 - s) * s * s * y2 + s ** 3


class CurveTests(unittest.TestCase):
    def test_bezier_matches_css(self):
        for spec in ((0.42, 0, 0.58, 1), (0.25, 0.1, 0.25, 1), (0.68, -0.55, 0.27, 1.55)):
            a, b = [0, 10.0, 0, 0, 0, 0], [2 * S, 30.0, 0, 0, 0, 0]
            curves.apply_bezier(a, b, *spec)
            p = {"keys": [a, b]}
            for x in (0.1, 0.3, 0.5, 0.8):
                self.assertAlmostEqual(curves.value(p, x * 2 * S), 10 + 20 * css(*spec, x), places=6)
            back = curves.segment_bezier(a, b)
            for u, v in zip(back, spec):
                self.assertAlmostEqual(u, v, places=9)

    def test_parse(self):
        self.assertEqual(curves.parse_bezier("cubic-bezier(0.42, 0, .58, 1)"), (0.42, 0.0, 0.58, 1.0))
        self.assertEqual(curves.parse_bezier("0.1 0.2 0.3 0.4"), (0.1, 0.2, 0.3, 0.4))
        with self.assertRaises(ValueError):
            curves.parse_bezier("0.1, 0.2")

    def test_set_keys_sanitises(self):
        p = project.new()
        p["tracks"] = [{"id": "t0", "kind": "video", "name": "v", "clips": [
            {"id": "c1", "type": "image", "start_us": 0, "duration_us": 2 * S, "source_start_us": 0,
             "media": {"path": "x", "width": 10, "height": 10}, "transform": {"x": 0.0}}]}]
        edit.set_keys(p, "c1", "transform", "x", [[3 * S, 1, 0, 0, 0, 0], [-5, 0, -9, 0, 9 * S, 0]])
        keys = p["tracks"][0]["clips"][0]["transform"]["x"]["keys"]
        self.assertEqual([k[0] for k in keys], [0, 2 * S])        # clamped into the clip
        self.assertEqual(keys[0][4], 2 * S)                         # handle stops at the next key
        self.assertEqual(keys[0][2], 0.0)
        with self.assertRaises(edit.EditError):
            edit.set_keys(p, "c1", "transform", "x", [[0, 0, 0, 0, 0, 0], [3000, 1, 0, 0, 0, 0]])



class ExtrapolationTests(unittest.TestCase):
    KEYS = [[S, 10.0, 0, 0, 0, 0], [3 * S, 30.0, 0, 0, 0, 0]]

    def p(self, mode):
        return {"keys": [list(k) for k in self.KEYS], "extrap": mode} if mode else {"keys": [list(k) for k in self.KEYS]}

    def test_hold_is_as_ever(self):
        self.assertEqual(curves.value(self.p(None), 5 * S), 30.0)
        self.assertEqual(curves.value(self.p("nonsense"), 5 * S), 30.0)

    def test_loop_goes_round_both_ways(self):
        p = self.p("loop")
        self.assertAlmostEqual(curves.value(p, 4 * S), 20.0)          # 1 s into the second round
        self.assertAlmostEqual(curves.value(p, 0), 20.0)              # 1 s before the first key = 1 s before the end
        self.assertAlmostEqual(curves.value(p, 3 * S), 30.0)

    def test_pingpong_turns_at_the_ends(self):
        p = self.p("pingpong")
        self.assertAlmostEqual(curves.value(p, 4 * S), 30.0 - 10.0)   # 1 s past the end = 1 s back from it
        self.assertAlmostEqual(curves.value(p, 5 * S), 10.0)          # all the way back

    def test_linear_goes_on_along_the_ends_slope(self):
        p = self.p("linear")
        self.assertAlmostEqual(curves.value(p, 5 * S), 50.0)          # 10 units a second
        self.assertAlmostEqual(curves.value(p, 0), 0.0)

    def test_a_choice_or_one_key_only_holds(self):
        self.assertEqual(curves.value({"keys": [[0, "a", 0, 0, 0, 0], [S, "b", 0, 0, 0, 0]], "extrap": "linear"}, 3 * S), "b")
        self.assertEqual(curves.value({"keys": [[S, 4.0, 0, 0, 0, 0]], "extrap": "loop"}, 5 * S), 4.0)
        for mode in ("loop", "pingpong", "linear"):                            # (two keys on one frame: was a ZeroDivisionError)
            self.assertEqual(curves.value({"keys": [[S, 1.0, 0, 0, 0, 0], [S, 2.0, 0, 0, 0, 0]], "extrap": mode}, 5 * S), 2.0)

    def test_the_extrapolation_is_set_cleared_and_kept_by_edits(self):
        p = project.new()
        p["tracks"] = [{"id": "t0", "kind": "video", "name": "v", "clips": [
            {"id": "c1", "type": "image", "start_us": 0, "duration_us": 4 * S, "source_start_us": 0,
             "media": {"path": "x", "width": 10, "height": 10}, "transform": {"x": 0.0}}]}]
        with self.assertRaises(edit.EditError):
            edit.set_extrap(p, "c1", "transform", "x", "loop")              # (no keys yet)
        edit.set_keys(p, "c1", "transform", "x", [[0, 0, 0, 0, 0, 0], [S, 10, 0, 0, 0, 0]])
        edit.set_extrap(p, "c1", "transform", "x", "pingpong")
        edit.set_keys(p, "c1", "transform", "x", [[0, 0, 0, 0, 0, 0], [2 * S, 10, 0, 0, 0, 0]])
        x = p["tracks"][0]["clips"][0]["transform"]["x"]
        self.assertEqual(x["extrap"], "pingpong")
        self.assertAlmostEqual(curves.value(x, 3 * S), 5.0)
        edit.set_extrap(p, "c1", "transform", "x", None)
        self.assertNotIn("extrap", x)

    def clip_with_expr(self, text):
        p = project.new()
        p["tracks"] = [{"id": "t0", "kind": "video", "name": "v", "clips": [
            {"id": "c1", "type": "image", "start_us": 0, "duration_us": 2 * S, "source_start_us": 0,
             "media": {"path": "x", "width": 10, "height": 10}, "transform": {"x": 0.0}}]}]
        edit.set_prop_expr(p, "c1", "transform.x", text)
        return p, p["tracks"][0]["clips"][0]

    def test_baking_an_expression_writes_its_values_as_keys_and_takes_it_off(self):
        p, c = self.clip_with_expr("time * 10")
        edit.bake_prop_expr(p, "c1", "transform.x", 30)
        self.assertNotIn("expr", c)
        keys = c["transform"]["x"]["keys"]
        self.assertEqual([k[0] for k in keys], [0, 2 * S])                # (a straight line: two keys do)
        self.assertAlmostEqual(keys[1][1], 20.0, places=3)

    def test_baking_an_lfo_keeps_its_swing(self):
        from kiasecut import lfo
        p, c = self.clip_with_expr(lfo.make(wave="sine", unit="hz", rate=1.0, amp=10.0))
        edit.bake_prop_expr(p, "c1", "transform.x", 30)
        keys = c["transform"]["x"]["keys"]
        self.assertGreater(len(keys), 6)
        self.assertGreater(max(k[1] for k in keys), 8.0)
        self.assertLess(min(k[1] for k in keys), -8.0)

    def test_nothing_to_bake_is_an_error(self):
        p, c = self.clip_with_expr("time")
        edit.set_prop_expr(p, "c1", "transform.x", "")
        with self.assertRaises(edit.EditError):
            edit.bake_prop_expr(p, "c1", "transform.x", 30)


if __name__ == "__main__":
    unittest.main()
