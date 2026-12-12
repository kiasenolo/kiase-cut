"""轉場 drawn (transitions.shown): inside an overlap the track shows the transition compound with A = the outgoing clip's
picture and B = the incoming one's, each at its own time, on the CPU renderer, the GPU renderer and in an export; the
clips' spare material and held frames; the RAM preview's keys and the still stretches; and a project without transitions
draws without touching any of it."""
import copy
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage  # noqa: E402

from kiasecut import assets, edit, framecache, glrender, gpu, project, render, renderexport, stillspans, transitions  # noqa: E402
from kiasecut.build import find_ffmpeg  # noqa: E402

APP = QGuiApplication.instance() or QGuiApplication([])
S = 1_000_000
W, H, FPS = 160, 90, 10
RED, BLUE, GREEN = (200, 40, 40), (40, 60, 220), (30, 180, 60)
KEY = transitions.KEY

try:
    glrender.GL().ctx.release()
    HAVE_GL = True
except Exception:                                    # no OpenGL 3.3 / moderngl here
    HAVE_GL = False


def pixels(img):
    im = img.convertToFormat(QImage.Format_RGBA8888)
    return np.frombuffer(bytes(im.constBits()), np.uint8).reshape(im.height(), im.width(), 4)[..., :3].astype(int)


def tf(**kw):
    t = {"x": 0.0, "y": 0.0, "scale": 1.0, "rotation": 0.0, "opacity": 1.0}
    t.update(kw)
    return t


def solid(cid, start, dur, rgb, **kw):
    c = {"id": cid, "type": "image", "name": cid, "start_us": start, "duration_us": dur, "source_start_us": 0,
         "media": {"path": "", "width": W, "height": H}, "transform": tf(),
         "asset": assets.make(assets.get("solid.custom"), "#%02x%02x%02x" % rgb, "#000000", W, H)}
    c.update(kw)
    return c


def video(cid, start, dur, src, length, **kw):
    c = {"id": cid, "type": "video", "name": cid, "start_us": start, "duration_us": dur, "source_start_us": src,
         "media": {"path": cid, "width": W, "height": H, "duration_us": length}, "transform": tf(), "volume": 1.0}
    c.update(kw)
    return c


def frame_of(path, us, w, h):
    """A made-up video: every frame one grey, 20 levels per second of source (10 s: 200), so a picture says which source
    time was asked for; the two files differ in blue."""
    img = QImage(max(1, w), max(1, h), QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor(int(round(us / S * 20)), 0, 255 if path == "v2" else 0))
    return img


def key(t, v):
    return [t, v, 0, 0, 0, 0]


def crossfade(comp):
    """A blank transition made a cross-fade: A fades out as B is added in (what the built-in one is)."""
    sl = transitions.slots(comp)
    sl["a"]["transform"]["opacity"] = {"keys": [key(0, 1.0), key(transitions.UNIT_US, 0.0)]}
    sl["b"]["transform"]["opacity"] = {"keys": [key(0, 0.0), key(transitions.UNIT_US, 1.0)]}
    sl["b"]["blend"] = "add"


def only(comp, which):
    """A transition that shows one of the two clips alone all through (to look at that clip's picture in the overlap)."""
    transitions.slots(comp)["b" if which == "a" else "a"]["transform"]["opacity"] = 0.0


def proj(clips, make=crossfade, length=S, align="center", cid=None):
    p = project.new(W, H, FPS)
    p["tracks"] = [{"id": "t0", "kind": "video", "name": "v", "clips": clips}]
    project.refresh_duration(p)
    project.link(p)
    h = edit.History(p)
    if make is not None:
        kid = h.do("新增轉場", edit.new_transition)
        make(p["compounds"][kid])
        h.do("轉場", edit.add_transition, cid or clips[1]["id"], kid, length, align)
    return p


def two_solids(**kw):
    return proj([solid("a", 0, 2 * S, RED), solid("b", 2 * S, 2 * S, BLUE)], **kw)


def mix(a, b, f):
    return tuple(a[i] * (1 - f) + b[i] * f for i in range(3))


class Drawn:
    """The tests, run by each renderer (self.r)."""

    def frame(self, p, n, w=W, h=H):
        img = self.r.render(p, n, w, h)
        self.assertEqual(self.r.errors, [])
        return pixels(img)

    def colour(self, p, n):
        px = self.frame(p, n)
        self.assertLessEqual(int(np.ptp(px.reshape(-1, 3), axis=0).max()), 1, "one colour all over")
        return tuple(int(v) for v in px[H // 2, W // 2])

    def near(self, got, want, tol=2):
        self.assertTrue(all(abs(g - w) <= tol for g, w in zip(got, want)), f"{got} is not {tuple(round(w) for w in want)}")

    def test_cross_fade_is_the_mix_of_the_two_clips(self):
        p = two_solids()                                     # the overlap: 1.5 s - 2.5 s, frames 15 - 24
        self.near(self.colour(p, 14), RED, 0)                # before it: A alone
        self.near(self.colour(p, 15), RED)                   # 0 %
        self.near(self.colour(p, 20), mix(RED, BLUE, 0.5))   # 50 %
        self.near(self.colour(p, 24), mix(RED, BLUE, 0.9))   # its last frame
        self.near(self.colour(p, 25), BLUE, 0)               # 100 %: B alone
        for n in range(15, 25):
            self.near(self.colour(p, n), mix(RED, BLUE, (n - 15) / 10))

    def test_bright_pictures_do_not_dip_and_nothing_under_shows_through(self):
        white = (255, 255, 255)
        p = proj([solid("a", 0, 2 * S, white), solid("b", 2 * S, 2 * S, white)])
        p["tracks"].insert(0, {"id": "tu", "kind": "video", "name": "u", "clips": [solid("u", 0, 4 * S, GREEN)]})
        for n in range(14, 26):
            self.near(self.colour(p, n), white, 2)

    def test_the_mix_is_of_the_pictures_the_clips_draw_by_themselves(self):
        """Not just flat colours: each clip with its own place, size and opacity, compared with the two clips drawn alone."""
        a = solid("a", 0, 2 * S, RED, transform=tf(x=-0.4, scale=0.6))
        b = solid("b", 2 * S, 2 * S, BLUE, transform=tf(x=0.3, y=0.2, scale=0.5, rotation=20, opacity=0.8))
        p = proj([a, b])
        alone_a = self.frame(proj([copy.deepcopy(a)], make=None), 10).astype(float)
        alone_b = self.frame(proj([copy.deepcopy(b)], make=None), 30).astype(float)
        for n, f in ((15, 0.0), (20, 0.5), (24, 0.9)):
            d = np.abs(self.frame(p, n) - (alone_a * (1 - f) + alone_b * f))
            self.assertLessEqual(float(d.mean()), 1.0, f"frame {n}")
            self.assertLessEqual(float((d > 24).mean()), 0.01, f"frame {n}")

    def test_the_transition_stretches_to_the_overlap(self):
        for length in (400_000, 2 * S, 3 * S):
            p = two_solids(length=length)
            lo, n = round((2 * S - length // 2) * FPS / S), round(length * FPS / S)
            for k in sorted({0, n // 4, n // 2, n - 1}):
                self.near(self.colour(p, lo + k), mix(RED, BLUE, k / n))
            self.near(self.colour(p, lo - 1), RED, 0)
            self.near(self.colour(p, lo + n), BLUE, 0)

    def test_alignment(self):
        p = two_solids(align="end")                          # 1 s - 2 s
        self.near(self.colour(p, 15), mix(RED, BLUE, 0.5))
        self.near(self.colour(p, 20), BLUE, 0)
        p = two_solids(align="start")                        # 2 s - 3 s
        self.near(self.colour(p, 19), RED, 0)
        self.near(self.colour(p, 25), mix(RED, BLUE, 0.5))

    def test_a_blank_transition_is_a_cut_at_the_start_of_the_overlap(self):
        p = two_solids(make=lambda comp: None)
        self.near(self.colour(p, 14), RED, 0)
        self.near(self.colour(p, 15), BLUE, 0)

    def test_parameter_values_reach_the_transition(self):
        def dip(comp):                                      # a colour layer over both, with a parameter for its colour
            c = solid("dip", 0, transitions.UNIT_US, (0, 0, 0))
            c["asset"].update(w=transitions.WIDTH, h=transitions.HEIGHT)
            comp["tracks"].append({"id": "txc", "kind": "video", "name": "c", "clips": [c]})
            comp["params"].append({"id": "p1", "name": "顏色", "kind": "color", "binds": [["dip", "color"]]})
        p = two_solids(make=dip)
        self.near(self.colour(p, 20), (0, 0, 0), 0)
        h = edit.History(p)
        h.do("轉場參數", edit.set_transition_param, "b", "p1", "#1eb43c")
        self.near(self.colour(p, 20), GREEN, 1)
        self.near(self.colour(p, 30), BLUE, 0)

    def test_layers_are_stretched_to_the_level_s_canvas(self):
        """The transition is laid out on 1920 x 1080; the project here is 160 x 90, and an upright one too."""
        p = two_solids()
        p["width"], p["height"] = 90, 160
        for c in p["tracks"][0]["clips"]:
            c["asset"].update(w=90, h=160)
        project.link(p)
        px = self.frame(p, 20, 90, 160)
        self.assertLessEqual(int(np.ptp(px.reshape(-1, 3), axis=0).max()), 1)
        self.near(tuple(px[80, 45]), mix(RED, BLUE, 0.5))

    # -- the clips' own times ------------------------------------------------------------------------
    def grey(self, p, n):
        return self.colour(p, n)[0] / 20                     # the source second the picture is of

    def test_each_clip_plays_at_its_own_time_through_the_overlap(self):
        # v1: source 1 s - 3 s on 0 - 2 s (of 10 s); v2: source 4 s - 6 s on 2 s - 4 s. Overlap 1 s - 3 s.
        clips = lambda: [video("v1", 0, 2 * S, 1 * S, 10 * S), video("v2", 2 * S, 2 * S, 4 * S, 10 * S)]
        a = proj(clips(), make=lambda c: only(c, "a"), length=2 * S)
        b = proj(clips(), make=lambda c: only(c, "b"), length=2 * S)
        for n in range(10, 30):
            self.assertAlmostEqual(self.grey(a, n), 1 + n / 10, delta=0.06, msg=f"A at frame {n}")     # A plays on past its end
            self.assertAlmostEqual(self.grey(b, n), 4 + (n - 20) / 10, delta=0.06, msg=f"B at frame {n}")   # B is already playing
        self.assertAlmostEqual(self.grey(a, 9), 1.9, delta=0.06)
        self.assertAlmostEqual(self.grey(b, 30), 5.0, delta=0.06)

    def test_frames_are_held_where_a_clip_has_no_more_material(self):
        # v1 uses its source to the very end; v2 from the very start: the overlap (1 s - 3 s) holds their last / first frame
        clips = [video("v1", 0, 2 * S, 0, 2 * S), video("v2", 2 * S, 2 * S, 0, 10 * S)]
        a = proj(copy.deepcopy(clips), make=lambda c: only(c, "a"), length=2 * S)
        b = proj(copy.deepcopy(clips), make=lambda c: only(c, "b"), length=2 * S)
        j = transitions.join_of(a["tracks"][0], a["tracks"][0]["clips"][1])
        self.assertEqual(transitions.held(j), (S, S))
        for n in range(20, 30):
            self.assertAlmostEqual(self.grey(a, n), 1.9, delta=0.06, msg=f"A at frame {n}")          # its last frame
        for n in range(10, 20):
            self.assertAlmostEqual(self.grey(b, n), 0.0, delta=0.06, msg=f"B at frame {n}")          # its first frame
        self.assertAlmostEqual(self.grey(a, 15), 1.5, delta=0.06)
        self.assertAlmostEqual(self.grey(b, 25), 0.5, delta=0.06)

    def test_half_of_the_material_then_held(self):
        clips = [video("v1", 0, 2 * S, 0, 2_500_000), video("v2", 2 * S, 2 * S, 500_000, 10 * S)]
        a = proj(copy.deepcopy(clips), make=lambda c: only(c, "a"), length=2 * S)
        b = proj(copy.deepcopy(clips), make=lambda c: only(c, "b"), length=2 * S)
        self.assertEqual([round(self.grey(a, n), 1) for n in (20, 22, 24, 25, 29)], [2.0, 2.2, 2.4, 2.4, 2.4])
        self.assertEqual([round(self.grey(b, n), 1) for n in (10, 14, 15, 17, 19)], [0.0, 0.0, 0.0, 0.2, 0.4])

    def test_speed(self):
        clips = [video("v1", 0, 2 * S, 0, 10 * S, speed=2.0), video("v2", 2 * S, 2 * S, 4 * S, 10 * S, speed=0.5)]
        a = proj(copy.deepcopy(clips), make=lambda c: only(c, "a"), length=2 * S)
        b = proj(copy.deepcopy(clips), make=lambda c: only(c, "b"), length=2 * S)
        self.assertAlmostEqual(self.grey(a, 25), 5.0, delta=0.11)       # 2.5 s into it at double speed
        self.assertAlmostEqual(self.grey(b, 10), 3.5, delta=0.06)       # 1 s before its start at half speed

    def test_keyframes_do_not_run_on_past_the_clips_edges(self):
        """Past its end A is as on its last frame, before its start B as on its first (their source alone goes on)."""
        a = solid("a", 0, 2 * S, RED)
        a["transform"]["opacity"] = {"keys": [key(0, 1.0), key(2 * S, 0.5)]}
        b = solid("b", 2 * S, 2 * S, BLUE)
        b["transform"]["opacity"] = {"keys": [key(0, 0.5), key(2 * S, 1.0)]}
        pa = proj([a, copy.deepcopy(b)], make=lambda c: only(c, "a"), length=2 * S)
        pb = proj([copy.deepcopy(a), b], make=lambda c: only(c, "b"), length=2 * S)
        last = self.colour(pa, 19)
        for n in range(20, 30):
            self.near(self.colour(pa, n), last, 1)
        first = self.colour(pb, 20)
        for n in range(10, 20):
            self.near(self.colour(pb, n), first, 1)

    def test_compound_clips_on_both_sides(self):
        p = two_solids(make=None)
        h = edit.History(p)
        ca = h.do("複合片段", lambda root: edit.make_compound(root, root, ["a"]))
        cb = h.do("複合片段", lambda root: edit.make_compound(root, root, ["b"]))
        kid = h.do("新增轉場", edit.new_transition)
        crossfade(p["compounds"][kid])
        h.do("轉場", edit.add_transition, cb["id"], kid)
        self.assertEqual(transitions.held(transitions.join_of(*edit.find(p, cb["id"]))), (S // 2, S // 2))
        # (a compound's content ends with it: its last / first frame is held, which for these is the same colour)
        self.near(self.colour(p, 20), mix(RED, BLUE, 0.5))

    def test_a_transition_inside_a_compound_and_inside_a_group(self):
        for make in (edit.make_compound, edit.make_group):
            p = two_solids()
            h = edit.History(p)
            h.do("包起來", lambda root: make(root, root, ["a", "b"]))
            self.near(self.colour(p, 20), mix(RED, BLUE, 0.5))
            self.near(self.colour(p, 14), RED, 0)
            self.near(self.colour(p, 25), BLUE, 0)

    def test_other_tracks_are_drawn_as_ever_under_and_over_it(self):
        p = two_solids()
        under = solid("u", 0, 4 * S, GREEN)
        over = solid("o", 0, 4 * S, (255, 255, 255), transform=tf(opacity=0.5))
        p["tracks"].insert(0, {"id": "tu", "kind": "video", "name": "u", "clips": [under]})
        p["tracks"].append({"id": "to", "kind": "video", "name": "o", "clips": [over]})
        want = mix(mix(RED, BLUE, 0.5), (255, 255, 255), 0.5)
        self.near(self.colour(p, 20), want)

    def test_a_clip_being_dragged_off_its_junction_is_drawn_as_a_cut(self):
        p = two_solids()
        view = dict(p, tracks=copy.deepcopy(project.detached(p)["compounds"][p["active_timeline"]]["tracks"]))
        view["tracks"][0]["clips"][1]["start_us"] += S           # (the track still says it has a transition)
        self.near(self.colour(view, 20), (0, 0, 0), 0)
        self.near(self.colour(view, 19), RED, 0)
        self.near(self.colour(view, 30), BLUE, 0)

    # -- a project without transitions ---------------------------------------------------------------
    def plain(self):
        a = solid("a", 0, 2 * S, RED, transform=tf(x=-0.2, scale=0.7))
        b = video("v2", 2 * S, 2 * S, 4 * S, 10 * S)
        p = proj([a, b], make=None)
        p["tracks"].append({"id": "t1", "kind": "video", "name": "o", "clips": [solid("o", S, 2 * S, GREEN, transform=tf(scale=0.3))]})
        project.link(p)
        return p

    def test_a_project_without_transitions_never_reaches_the_new_code(self):
        p = self.plain()
        want = [self.frame(p, n) for n in (5, 19, 20, 25)]

        def never(*a, **k):
            raise AssertionError("transitions.py was called for a project without transitions")
        names = [n for n in dir(transitions) if callable(getattr(transitions, n)) and not n.startswith("__") and n != "Join"]
        with mock.patch.multiple(transitions, **{n: never for n in names}):
            got = [self.frame(p, n) for n in (5, 19, 20, 25)]
            self.assertEqual(self.r.errors, [])
            framecache.signatures(p)
            stillspans.frame_spans(p, 40)
        for a, b in zip(want, got):
            self.assertTrue(np.array_equal(a, b))

    def test_tracks_and_times_outside_an_overlap_draw_the_same_pixels_as_without_the_transition(self):
        p = self.plain()
        q = copy.deepcopy(project.detached(p))
        q = project.link(q)
        h = edit.History(q)
        kid = h.do("新增轉場", edit.new_transition)
        crossfade(q["compounds"][kid])
        h.do("轉場", edit.add_transition, "v2", kid, 400_000)        # 1.8 s - 2.2 s: frames 18 - 21
        for n in (0, 5, 17, 22, 30, 39):
            self.assertTrue(np.array_equal(self.frame(p, n), self.frame(q, n)), f"frame {n}")
        self.assertFalse(np.array_equal(self.frame(p, 19), self.frame(q, 19)))


class CpuDrawn(Drawn, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = render.Renderer(video_frame=frame_of)


@unittest.skipUnless(HAVE_GL, "needs OpenGL 3.3")
class GpuDrawn(Drawn, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = glrender.GLRenderer(video_frame=frame_of)

    def test_the_gpu_draws_what_the_cpu_draws(self):
        a = solid("a", 0, 2 * S, RED, transform=tf(x=-0.4, scale=0.6, rotation=-15))
        b = solid("b", 2 * S, 2 * S, BLUE, transform=tf(x=0.3, y=0.2, scale=0.5, opacity=0.8))
        p = proj([a, b])
        cpu = render.Renderer(video_frame=frame_of)
        for n in (15, 18, 20, 24):
            d = np.abs(pixels(cpu.render(p, n, W, H)) - self.frame(p, n))
            self.assertLessEqual(float(d.mean()), 2.0, f"frame {n}")
            self.assertLessEqual(float((d > 48).mean()), 0.01, f"frame {n}")


class Kept(unittest.TestCase):
    """The RAM preview and the still stretches."""

    def test_an_overlap_is_an_entry_of_its_own_in_the_frame_cache(self):
        p = two_solids()
        _whole, clips, _order, _on = framecache.signatures(p)
        self.assertEqual((clips["a"][:2], clips["b"][:2], clips[("transition", "b")][:2]), ((0, 20), (20, 40), (15, 25)))
        plain = two_solids(make=None)
        _whole, clips, _order, _on = framecache.signatures(plain)
        self.assertEqual((clips["a"][:2], clips["b"][:2]), ((0, 20), (20, 40)))

    def test_an_edit_drops_the_frames_of_the_overlap(self):
        p = proj([video("a", 0, 2 * S, 0, 10 * S), video("b", 2 * S, 2 * S, 4 * S, 10 * S)])      # (videos: no still stretches)
        h = edit.History(p)
        cache = framecache.FrameCache(1 << 30)
        img = QImage(8, 8, QImage.Format_RGBA8888)
        img.fill(0)

        def fill():
            cache.set_view(p)
            for n in range(40):
                cache.put(n, "g", img)
            self.assertEqual(sorted(cache.positions("g")), list(range(40)))

        def kept():
            cache.set_view(p)
            return sorted(cache.positions("g"))
        fill()
        h.do("不透明度", lambda lvl: edit.find(lvl, "a")[1]["transform"].update(opacity=0.5))      # A changes: up to the overlap's end
        self.assertEqual(kept(), list(range(26, 40)))
        fill()
        h.do("轉場長度", edit.set_transition_duration, "b", 2 * S)       # the overlap grows to 1 s - 3 s: only its frames
        self.assertEqual(kept(), list(range(0, 9)) + list(range(31, 40)))
        fill()
        h.do("移除轉場", edit.remove_transition, "b")
        self.assertEqual(kept(), list(range(0, 9)) + list(range(31, 40)))
        fill()
        kid = next(k for k, c in p["compounds"].items() if transitions.is_transition(c))
        h.do("轉場", edit.add_transition, "b", kid, S)
        self.assertEqual(kept(), list(range(0, 14)) + list(range(26, 40)))
        fill()
        h.do("改轉場", lambda root: transitions.slots(root["compounds"][kid])["a"]["transform"].update(scale=0.5))
        self.assertEqual(kept(), list(range(0, 14)) + list(range(26, 40)))      # (the transition itself changed)
        fill()
        h.do("不透明度", lambda lvl: edit.find(lvl, "b")[1]["transform"].update(opacity=0.5))      # B changes: from the overlap's start
        self.assertEqual(kept(), list(range(0, 14)))

    def test_an_overlap_is_not_a_still_stretch(self):
        plain = two_solids(make=None)
        self.assertEqual(stillspans.frame_spans(plain, 40), [(0, 20), (20, 40)])
        p = two_solids()
        self.assertEqual(stillspans.frame_spans(p, 40), [(0, 15), (25, 40)])

    def test_pictures_counts_the_overlap_twice(self):
        p = two_solids()
        self.assertEqual([transitions.pictures(p["tracks"], n * S / FPS, FPS) for n in (14, 15, 24, 25)], [0, 1, 1, 0])


@unittest.skipUnless(find_ffmpeg(), "no ffmpeg")
class Exported(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(dir="/mnt/data" if os.path.isdir("/mnt/data") else None)
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.gpu = gpu.enabled
        gpu.enabled = False
        self.addCleanup(setattr, gpu, "enabled", self.gpu)

    def test_a_project_with_a_transition_is_exported_by_the_renderer(self):
        self.assertTrue(renderexport.needs_renderer(two_solids()))
        self.assertFalse(renderexport.needs_renderer(proj([video("v1", 0, 2 * S, 0, 4 * S), video("v2", 2 * S, 2 * S, 0, 4 * S)], make=None)))

    def test_the_exported_frames_are_the_mix(self):
        p = two_solids()
        out = os.path.join(self.dir, "seq.png")
        r = renderexport.export(p, out, (W, H), FPS, 0, 39, {"crf": 20, "preset": "fast"},
                                cache_dir=os.path.join(self.dir, "cache"), spec={"format": "png_seq", "audio": False})
        self.assertEqual(r["errors"], [])
        files = sorted(os.listdir(r["done"]))
        self.assertEqual(len(files), 40)
        for n, want in ((14, RED), (15, RED), (20, mix(RED, BLUE, 0.5)), (24, mix(RED, BLUE, 0.9)), (25, BLUE)):
            c = QImage(os.path.join(r["done"], files[n])).pixelColor(W // 2, H // 2)
            self.assertTrue(all(abs(g - w) <= 2 for g, w in zip((c.red(), c.green(), c.blue()), want)), (n, c.getRgb(), want))


if __name__ == "__main__":
    unittest.main()
