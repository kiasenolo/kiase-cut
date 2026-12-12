"""壓力測試 - 極端數值: huge / zero / negative scales, a rotation of 1e6 degrees, NaN and infinity (as a hand-edited project file
has them), 0-wide shapes, a 16K canvas (and a 100000 px one no dialog allows), very long texts, empty and single-point
paths. Expected: no crash (the process lives on), no hang (each case has a watchdog), the frame comes back at the size asked
or a clear error is raised / noted in the renderer's errors, and the renderer still draws a normal project afterwards."""
import json
import math
import os
import random
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import assets, edit, pathops, project, render  # noqa: E402
import stresskit as sk  # noqa: E402

APP = QApplication.instance() or QApplication([])
W, H = 96, 54
NAN, INF = float("nan"), float("inf")
CASE_SECS = 60                     # one case (both renderers) past this: a hang - the watchdog shows where and ends the run

try:
    from kiasecut import glrender
    _probe = glrender.GLRenderer()
    _probe.render(sk.project_of([sk.shape("probe")]), 0, 8, 8)
    GL = _probe if not _probe.errors else None
except Exception:
    GL = None

TRANSFORMS = {
    "scale 1e6": dict(scale=1e6), "scale 0": dict(scale=0.0), "scale -1": dict(scale=-1.0), "scale -1e6": dict(scale=-1e6),
    "scale 1e-12": dict(scale=1e-12), "scale 1e300": dict(scale=1e300), "scale_y 0": dict(scale_y=0.0, scale_link=False),
    "rotation 1e6": dict(rotation=1e6), "rotation 1e300": dict(rotation=1e300), "x 1e9": dict(x=1e9, y=-1e9),
    "x NaN": dict(x=NAN), "rotation inf": dict(rotation=INF), "scale NaN": dict(scale=NAN), "scale -inf": dict(scale=-INF),
    "opacity NaN": dict(opacity=NAN), "opacity 1e9": dict(opacity=1e9), "opacity -1": dict(opacity=-1.0),
}


def kinds():
    rng = random.Random(7)
    return {"shape": lambda: sk.shape("a"), "text": lambda: sk.text_clip("a"),
            "path": lambda: sk.path_clip("a", sk.random_paths(rng, "star")),
            "ring": lambda: sk.shape("a", "shape.ring", w=300, h=300)}


def renderers():
    return [render.Renderer()] + ([GL] if GL else [])


class Extreme(unittest.TestCase):
    def draws(self, p, w=W, h=H, **kw):
        """Each renderer draws p (or raises an ordinary exception: noted, not a crash); then a plain project still draws.
        Returns [(renderer name, pixels or the exception)]."""
        out = []
        for r in renderers():
            r.errors.clear()
            with sk.watchdog(CASE_SECS):
                try:
                    img = r.render(p, 0, w, h, **kw)
                except Exception as exc:                  # (a clear error is allowed; a crash or a hang is not)
                    out.append((type(r).__name__, exc))
                else:
                    self.assertEqual((img.width(), img.height()), (w, h))
                    for e in r.errors:
                        self.assertIsInstance(e, str)
                    out.append((type(r).__name__, sk.pixels(img)))
                r.errors.clear()
                ok = sk.pixels(r.render(sk.project_of([sk.shape("ok", w=1920, h=1080)]), 0, 16, 16))
                self.assertEqual(r.errors, [], "the renderer is broken after the extreme case")
                self.assertTrue((ok[..., 1] > 200).all(), "the renderer draws wrong after the extreme case")
        return out

    def test_extreme_transforms(self):
        for label, t in TRANSFORMS.items():
            for kind, make in kinds().items():
                with self.subTest(transform=label, kind=kind):
                    c = make()
                    c["transform"].update(t)
                    for name, got in self.draws(sk.project_of([c])):
                        self.assertNotIsInstance(got, Exception, f"{name}: {got!r}")     # (a clip is drawn or noted, never raises)

    def test_extreme_transforms_in_a_boolean_group(self):
        for label, t in TRANSFORMS.items():
            with self.subTest(transform=label):
                p = sk.project_of([sk.shape("a"), sk.path_clip("b", sk.random_paths(random.Random(3), "holes"))])
                g = edit.make_group(p, p, ["a", "b"])
                edit.set_group_boolean(p, g["id"], "xor")
                g["transform"].update(t)
                edit.find(p, "a")[1]["transform"].update(t)
                for name, got in self.draws(p):
                    self.assertNotIsInstance(got, Exception, f"{name}: {got!r}")

    def test_zero_and_tiny_shapes(self):
        for w, h in ((0, 0), (0, 300), (300, 0), (1e-9, 1e-9), (16384, 1), (1, 16384)):
            for key in ("shape.rect", "shape.circle", "shape.star", "shape.ring", "shape.line", "shape.roundrect"):
                with self.subTest(w=w, h=h, key=key):
                    c = sk.shape("a", key, w=w, h=h)
                    for name, got in self.draws(sk.project_of([c])):
                        self.assertNotIsInstance(got, Exception, f"{name}: {got!r}")

    def test_set_param_takes_extreme_numbers(self):
        """What the inspector's fields can type: set_param stores something the renderers survive."""
        for group, key, val in (("transform", "scale", 1e9), ("transform", "scale", -1e9), ("transform", "rotation", 1e6),
                                ("asset", "w", 0), ("asset", "w", 1e9), ("asset", "h", -5), ("asset", "stroke", 1e6),
                                ("transform", "opacity", 1e9)):
            with self.subTest(group=group, key=key, val=val):
                p = sk.project_of([sk.shape("a")])
                try:
                    edit.set_param(p, "a", group, key, val)
                except edit.EditError:
                    continue
                for name, got in self.draws(p):
                    self.assertNotIsInstance(got, Exception, f"{name}: {got!r}")

    def test_canvas_16k_and_beyond(self):
        for w, h in ((15360, 8640), (16384, 16384), (100000, 100000), (1, 1), (7, 100000)):
            with self.subTest(canvas=(w, h)):
                p = sk.project_of([sk.shape("a"), sk.text_clip("b"), sk.path_clip("c", sk.random_paths(random.Random(1), "many"))],
                                  w, h)
                m0 = sk.rss_mb()
                for name, got in self.draws(p, 192, 108):
                    self.assertNotIsInstance(got, Exception, f"{name}: {got!r}")
                self.assertLess(sk.rss_mb() - m0, 1500, "a small preview of a huge canvas kept a lot of memory")

    def test_a_16k_frame_on_the_cpu(self):
        p = sk.project_of([sk.shape("a", w=1920, h=1080)], 15360, 8640)
        with sk.watchdog(CASE_SECS):
            img = render.Renderer().render(p, 0, 15360, 8640)
        self.assertEqual((img.width(), img.height()), (15360, 8640))
        c = img.pixelColor(7680, 4320)
        self.assertEqual((c.red(), c.green(), c.blue()), (0, 255, 0))
        del img

    def test_region_of_a_16k_canvas(self):
        p = sk.project_of([sk.shape("a", w=1920, h=1080)], 15360, 8640)
        for r in renderers():
            with self.subTest(renderer=type(r).__name__):
                img = r.render(p, 0, 15360, 8640, region=(0.45, 0.45, 0.55, 0.55))
                self.assertEqual(r.errors, [])
                self.assertGreater(img.width() * img.height(), 0)

    def test_long_texts(self):
        for label, content in (("20000 chars", "長" * 20000), ("2000 lines", "line 行 AVWg\n" * 2000), ("empty", ""),
                               ("only newlines", "\n" * 500), ("one huge word", "W" * 5000), ("emoji + combining", "é😀" * 500),
                               ("rtl + control", "‮abc​\u0000def" * 200)):
            with self.subTest(text=label):
                for name, got in self.draws(sk.project_of([sk.text_clip("a", content, size=12)])):
                    self.assertNotIsInstance(got, Exception, f"{name}: {got!r}")

    def test_empty_and_degenerate_paths(self):
        cases = {"no parts": [], "a part with no nodes": [{"nodes": [], "closed": True}],
                 "one node": [{"nodes": [[0.5, 0.5, 0, 0, 0, 0]], "closed": True}],
                 "two equal nodes": [{"nodes": [[0.5, 0.5, 0, 0, 0, 0]] * 2, "closed": True}],
                 "NaN node": [{"nodes": [[NAN, 0.5, 0, 0, 0, 0], [1, 1, 0, 0, 0, 0], [0, 1, 0, 0, 0, 0]], "closed": True}],
                 "inf handle": [{"nodes": [[0, 0, 0, 0, INF, 0], [1, 1, 0, 0, 0, 0], [0, 1, 0, 0, 0, 0]], "closed": True}],
                 "far away": [{"nodes": [[-1e9, -1e9, 0, 0, 0, 0], [1e9, 1e9, 0, 0, 0, 0], [0, 1e9, 0, 0, 0, 0]], "closed": True}]}
        for label, paths in cases.items():
            for boolean in (None, "subtract"):
                with self.subTest(path=label, boolean=boolean):
                    c = sk.path_clip("a", sk.random_paths(random.Random(1), "star"))
                    c["asset"]["paths"] = paths
                    p = sk.project_of([c, sk.shape("b")])
                    if boolean:
                        g = edit.make_group(p, p, ["a", "b"])
                        edit.set_group_boolean(p, g["id"], boolean)
                    for name, got in self.draws(p):
                        self.assertNotIsInstance(got, Exception, f"{name}: {got!r}")

    def test_self_intersecting_many_point_path_every_op(self):
        """A path crossing itself everywhere (each edge crosses most others) in a boolean group. Qt's path booleans grew
        far faster than the crossings: 200 points ~0.3 s, 400 ~4 s, 800 ~30 s, 1500 minutes (the program stood still);
        pathops (Clipper) takes 800 in well under a second (test_stress_boolean_paths.SelfCrossing times it)."""
        rng, seed = sk.seeded("self-crossing")
        for op in sk.OPS:
            with self.subTest(op=op, seed=seed):
                pts = [(960 + 400 * math.cos(a * 2.618), 540 + 400 * math.sin(a * 2.618)) for a in range(800 if pathops.available() else 150)]
                p = sk.project_of([sk.path_clip("a", [sk.polygon(pts)]), sk.shape("b", w=900, h=500)])
                g = edit.make_group(p, p, ["a", "b"])
                edit.set_group_boolean(p, g["id"], op)
                g["transform"].update(sk.random_transform(rng))
                with sk.Timer() as t:
                    got = self.draws(p)
                self.assertLess(t.secs, 30)
                for name, img in got:
                    self.assertNotIsInstance(img, Exception, f"{name}: {img!r}")


class HandEditedFile(unittest.TestCase):
    """Numbers a person typed into the project file (NaN, infinity, 0): loading gives a project or a clear ValueError, and
    the renderers (CPU and GPU) then draw it or raise - the process never dies."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def stored(self):
        p = sk.project_of([sk.shape("a"), sk.text_clip("b"), sk.path_clip("c", sk.random_paths(random.Random(2), "star"))])
        return project.stamp_version(json.loads(project.dumps(p)))

    def open_with(self, mutate):
        d = self.stored()
        mutate(d, d["compounds"][d["active_timeline"]]["tracks"])
        path = os.path.join(self.dir, "手改.kiasecut.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(d, fh)                                 # (Python writes NaN / Infinity as the bare words: json.load reads them)
        before = open(path, "rb").read()
        try:
            p = project.load(path)
        except ValueError:
            p = None
        self.assertEqual(open(path, "rb").read(), before, "loading wrote over the file")
        if p is None:
            return
        for r in renderers():
            r.errors.clear()
            with sk.watchdog(CASE_SECS):
                try:
                    r.render(p, 0, W, H)
                except Exception:                          # (the program lives on: the preview shows the error)
                    pass

    CASES = {
        "width NaN": lambda d, t: d.update(width=NAN), "width 0": lambda d, t: d.update(width=0, height=0),
        "width -5": lambda d, t: d.update(width=-5), "fps NaN": lambda d, t: d.update(fps=NAN),
        "fps 0": lambda d, t: d.update(fps=0), "fps inf": lambda d, t: d.update(fps=INF),
        "duration -1": lambda d, t: d.update(duration_us=-1),
        "clip start NaN": lambda d, t: t[0]["clips"][0].update(start_us=NAN),
        "clip duration inf": lambda d, t: t[0]["clips"][0].update(duration_us=INF),
        "clip duration negative": lambda d, t: t[0]["clips"][0].update(duration_us=-10 ** 6),
        "asset w NaN": lambda d, t: t[0]["clips"][0]["asset"].update(w=NAN),
        "stroke inf": lambda d, t: t[0]["clips"][0]["asset"].update(stroke=INF, stroke_on=True),
        "text size NaN": lambda d, t: t[1]["clips"][0]["text"].update(size=NAN),
        "text size 1e9": lambda d, t: t[1]["clips"][0]["text"].update(size=1e9),
        "path node NaN": lambda d, t: t[2]["clips"][0]["asset"]["paths"][0]["nodes"][0].__setitem__(0, NAN),
        "key time NaN": lambda d, t: t[0]["clips"][0]["transform"].update(x={"keys": [[0, NAN, 0, 0, 0, 0], [NAN, 1.0, 0, 0, 0, 0]]}),
        "strings for numbers": lambda d, t: t[0]["clips"][0]["transform"].update(x="abc", scale=None, rotation=[1]),
        "transform missing": lambda d, t: t[0]["clips"][0].pop("transform"),
    }

    def test_every_case(self):
        for label, mutate in self.CASES.items():
            with self.subTest(case=label):
                self.open_with(mutate)

    def test_bad_canvas_and_fps_are_refused_or_repaired(self):
        """A file with width 0 / fps 0 / fps NaN opened, and every frame then failed with a bare ZeroDivisionError /
        ValueError (found by these tests): load refuses it (a ValueError naming the field) or puts a sane value back."""
        for label in ("width 0", "fps 0", "fps NaN", "width NaN"):
            with self.subTest(case=label):
                d = self.stored()
                self.CASES[label](d, d["compounds"][d["active_timeline"]]["tracks"])
                path = os.path.join(self.dir, "x.kiasecut.json")
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump(d, fh)
                try:
                    p = project.load(path)
                except ValueError:
                    continue
                for k in ("width", "height", "fps"):
                    self.assertTrue(math.isfinite(p[k]) and p[k] > 0, f"{label}: {k} = {p[k]} was opened as it is")
                render.Renderer().render(p, 0, W, H)

    def test_the_repair_is_said_and_sane(self):
        """project.load puts fps 30 and 1920 x 1080 (or the bad side 16:9 of the good one) in place of what cannot be used,
        and says so in project.repaired (the main window shows it); a good file has nothing to say."""
        def opened(**kw):
            d = self.stored()
            d.update(kw)
            path = os.path.join(self.dir, "r.kiasecut.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(d, fh)
            p = project.load(path)
            return (p["width"], p["height"], p["fps"]), sorted(f for f, _, _ in project.repaired)
        self.assertEqual(opened(), ((1920, 1080, 30), []))
        self.assertEqual(opened(width=0, height=0, fps=NAN), ((1920, 1080, 30.0), ["fps", "height", "width"]))
        self.assertEqual(opened(width=1280, height=-720, fps=0), ((1280, 720, 30.0), ["fps", "height"]))
        self.assertEqual(opened(width="abc", height=720, fps=INF), ((1280, 720, 30.0), ["fps", "width"]))
        self.assertEqual(opened(fps=24), ((1920, 1080, 24), []))
        got = opened(width="1280", height="720", fps="25")        # (numbers typed with quotes: numbers, with nothing to say)
        self.assertEqual(got, ((1280, 720, 25.0), []))
        self.assertTrue(all(not isinstance(v, str) for v in got[0]))
        self.assertEqual(project.versions({"version": 1e999}), (project.VERSION, project.VERSION))     # (not an OverflowError)

    def test_set_param_refuses_non_finite_numbers(self):
        """set_param stored NaN / infinity (from an expression, a pasted value, a script) and the clip then vanished with
        'cannot convert float NaN to integer' (found by these tests): now refused with an EditError."""
        for key, val in (("scale", NAN), ("rotation", INF), ("x", NAN)):
            with self.subTest(key=key, val=val):
                p = sk.project_of([sk.shape("a")])
                try:
                    edit.set_param(p, "a", "transform", key, val)
                except (edit.EditError, ValueError):
                    continue
                self.assertTrue(math.isfinite(edit.find(p, "a")[1]["transform"][key]), f"{key} = {val} was stored")


class Pictures(unittest.TestCase):
    def test_path_params_of_nothing(self):
        """The pen gives path_params at least one part of two nodes; anything less is an error the caller sees (not a
        clip of NaN size)."""
        for paths in ([], [{"nodes": [], "closed": False}]):
            with self.subTest(paths=paths):
                try:
                    params, (cx, cy) = assets.path_params(paths)
                except ValueError:
                    continue
                self.assertTrue(all(math.isfinite(v) for v in (params["w"], params["h"], cx, cy)))

    def test_cpu_frame_is_finite_and_repeatable(self):
        rng, seed = sk.seeded("repeatable")
        clips = [sk.operand(rng, f"o{i}") for i in range(12)]
        for c in clips:
            c["transform"].update(sk.random_transform(rng))
        p = sk.project_of(clips)
        a = sk.pixels(render.Renderer().render(p, 0, 160, 90))
        b = sk.pixels(render.Renderer().render(p, 0, 160, 90))
        self.assertTrue(np.array_equal(a, b), f"seed {seed}")


if __name__ == "__main__":
    unittest.main()
