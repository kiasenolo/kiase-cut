"""Audio Visualizer: pictures drawn from the sound (viz.py), by both renderers."""
import os
import subprocess
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import build, edit, project, render, renderexport, viz  # noqa: E402

APP = QApplication.instance() or QApplication([])
FFMPEG = build.find_ffmpeg()
S = 1_000_000
W, H = 320, 180


def alpha_sum(img):
    return int(np.frombuffer(bytes(img.constBits()), np.uint8).reshape(img.height(), img.width(), 4)[..., 3].astype(int).sum())


def columns(img):
    """The alpha of each pixel column, summed."""
    a = np.frombuffer(bytes(img.constBits()), np.uint8).reshape(img.height(), img.width(), 4)[..., 3].astype(int)
    return a.sum(axis=0)


@unittest.skipUnless(FFMPEG, "needs ffmpeg")
class VizTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.both = os.path.join(cls.dir, "both.wav")                    # 1 kHz in both ears for 1 s, then nothing for 1 s
        subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i",
                        "aevalsrc='if(lt(t,1),0.5*sin(2*PI*1000*t),0)|if(lt(t,1),0.5*sin(2*PI*1000*t),0)':s=48000:d=2",
                        "-c:a", "pcm_s16le", cls.both], check=True)
        cls.left = os.path.join(cls.dir, "left.wav")                    # 1 kHz in the left ear only
        subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i",
                        "aevalsrc='0.5*sin(2*PI*1000*t)|0':s=48000:d=2", "-c:a", "pcm_s16le", cls.left], check=True)

    def clip(self, path, **kw):
        v = viz.make("bars", {"type": "file", "path": path}, W, H)
        v.update(w=W, h=H)
        v.update(kw)
        c = {"id": "v1", "type": "image", "name": "v", "start_us": 0, "duration_us": 2 * S, "source_start_us": 0,
             "media": {"path": "x.png", "width": W, "height": H}, "transform": {}, "viz": v}
        return c

    def paint(self, c, t_us, probe=None, w=W, h=H):
        probe = probe or viz.Probe(self.dir)
        return viz.paint(c["viz"], probe, c, t_us, w, h, H)

    def test_a_tone_lights_its_own_bar(self):
        c = self.clip(self.both, bar_w=4.0, gap=2.0, smooth=0.0, attack=0.0, decay=0.0)
        cols = columns(self.paint(c, S // 2))
        peak = int(np.argmax(cols))
        n = int((W + 2 * 1.0) / (4 * 1.0 + 2 * 1.0))
        bar = int(np.argmax(viz.band_levels(viz.spectrum(np.sin(2 * np.pi * 1000 * np.arange(viz.NFFT) / viz.RATE)),
                                            n, 30.0, 16000.0, True)))
        x0 = (W - (n * 4 + (n - 1) * 2)) / 2
        self.assertLess(abs(peak - (x0 + bar * 6 + 2)), 4)
        self.assertGreater(cols.max(), 2 * np.median(cols))

    def test_silence_draws_nothing_and_after_the_sound_it_falls(self):
        c = self.clip(self.both, attack=0.0, decay=0.0, smooth=0.0)
        self.assertGreater(alpha_sum(self.paint(c, S // 2)), 5000)
        self.assertEqual(alpha_sum(self.paint(c, int(1.5 * S))), 0)
        c = self.clip(self.both, attack=0.0, decay=0.5, smooth=0.0)
        probe = viz.Probe(self.dir)
        soon = alpha_sum(self.paint(c, int(1.1 * S), probe))
        later = alpha_sum(self.paint(c, int(1.8 * S), probe))
        self.assertGreater(soon, later)
        self.assertGreater(soon, 0)

    def test_channels(self):
        left = self.clip(self.left, channel="L", smooth=0.0, attack=0.0, decay=0.0)
        right = self.clip(self.left, channel="R", smooth=0.0, attack=0.0, decay=0.0)
        mid = self.clip(self.left, channel="M", smooth=0.0, attack=0.0, decay=0.0)
        side = self.clip(self.left, channel="S", smooth=0.0, attack=0.0, decay=0.0)
        a = {k: alpha_sum(self.paint(c, S // 2)) for k, c in (("L", left), ("R", right), ("M", mid), ("S", side))}
        self.assertEqual(a["R"], 0)
        self.assertGreater(a["L"], 0)
        self.assertGreater(a["M"], 0)
        self.assertGreater(a["S"], 0)
        self.assertGreater(a["L"], a["M"])                                  # (half the level in the middle)

    def test_every_kind_and_option_draws(self):
        for kind in viz.KINDS:
            for extra in ({}, {"mirror": True}, {"radial": True}, {"radial": True, "mirror": True},
                          {"gradient": True, "log": 0.0}):
                c = self.clip(self.both)
                c["viz"] = viz.make(kind, {"type": "file", "path": self.both}, W, H)
                c["viz"].update(w=W, h=H)
                c["viz"].update(extra)
                img = self.paint(c, S // 2)
                self.assertEqual((img.width(), img.height()), (W, H))
                self.assertGreater(alpha_sum(img), 0, (kind, extra))

    def test_a_spectrogram_puts_a_tone_on_its_row_and_stops_after_the_sound(self):
        c = self.clip(self.both)
        c["viz"] = viz.make("spectrogram", {"type": "file", "path": self.both}, W, H)
        c["viz"].update(w=W, h=H, span_s=1.0, f_lo=100.0, f_hi=8000.0, log=1.0)

        def a(t):
            shot = self.paint(c, t)             # (held in a name: constBits() does not keep its QImage alive)
            return np.frombuffer(bytes(shot.constBits()), np.uint8).reshape(H, W, 4)

        img = a(S // 2)                                            # (the tone has played for half a second)
        rows = img[..., :3].astype(int).sum(axis=(1, 2))
        want = H * (1.0 - np.log(1000 / 100) / np.log(8000 / 100))   # (the row of 1 kHz, from the top)
        self.assertLess(abs(int(np.argmax(rows)) - want), 6)
        self.assertGreater(img[..., :3].sum(), 0)
        late = a(int(1.9 * S))[:, W // 2:, :3].astype(int).sum()     # (the last half second: silent)
        early = a(S - 100_000)[:, W // 2:, :3].astype(int).sum()
        self.assertGreater(early, late)

    def test_palette_presets_overwrite_custom_and_editing_makes_custom(self):
        v = viz.make("spectrogram", {"type": "file", "path": ""}, W, H)
        self.assertEqual(v["palette"], "銳利")
        custom = [[0.0, [0, 0, 1, 1]], [1.0, [1, 0, 0, 1]]]
        new = viz.clean(viz.with_palette(dict(v, stops=custom), {"stops": custom}))
        self.assertEqual((new["palette"], new["stops"][1][1][0]), ("custom", 1.0))
        new = viz.clean(viz.with_palette(dict(new), {"palette": "Viridis"}))     # a preset replaces the custom stops
        self.assertEqual(new["palette"], "Viridis")
        self.assertEqual(new["stops"], viz.PALETTES["Viridis"])
        self.assertEqual(viz.clean({"kind": "spectrogram", "palette": "nope", "stops": "x"})["palette"], "custom")

    def test_the_vectorscope_shows_mono_as_a_vertical_line_and_side_as_a_horizontal_one(self):
        c = self.clip(self.both)
        c["viz"] = viz.make("vector", {"type": "file", "path": self.both}, W, H)
        c["viz"].update(w=W, h=H, grid=False, decay=0.0)
        img = self.paint(c, S // 2)
        a = np.frombuffer(bytes(img.constBits()), np.uint8).reshape(H, W, 4)[..., 3]
        ys, xs = np.nonzero(a)
        self.assertGreater(ys.max() - ys.min(), 6 * (xs.max() - xs.min()))       # (same in both ears: straight up)
        c["viz"]["decay"] = 0.0
        side = os.path.join(self.dir, "side.wav")                                  # opposite in the ears: side only
        subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "aevalsrc='0.5*sin(2*PI*1000*t)|-0.5*sin(2*PI*1000*t)':s=48000:d=2",
                        "-c:a", "pcm_s16le", side], check=True)
        c["viz"]["source"] = {"type": "file", "path": side}
        img = self.paint(c, S // 2)
        a = np.frombuffer(bytes(img.constBits()), np.uint8).reshape(H, W, 4)[..., 3]
        ys, xs = np.nonzero(a)
        self.assertGreater(xs.max() - xs.min(), 6 * (ys.max() - ys.min()))

    def test_sources_track_and_compound(self):
        audio = {"id": "a1", "type": "audio", "name": "a", "start_us": 0, "duration_us": 2 * S, "source_start_us": 0,
                 "media": {"path": self.both, "duration_us": 2 * S}, "volume": 1.0}
        other = dict(audio, id="a2", media={"path": self.left, "duration_us": 2 * S})
        p = project.link(dict(project.new(), tracks=[{"id": "ta", "kind": "audio", "name": "a", "clips": [audio]},
                                                     {"id": "tb", "kind": "audio", "name": "b", "clips": [other]}]))
        c = self.clip(self.both)
        c["viz"]["source"] = {"type": "track", "id": "ta"}
        c["viz"].update(attack=0.0, decay=0.0, channel="R")
        probe = viz.Probe(self.dir)
        loud = viz.paint(c["viz"], probe, c, S // 2, W, H, H, {}, p["tracks"])
        self.assertGreater(alpha_sum(loud), 0)                           # (track a is both ears)
        c["viz"]["source"] = {"type": "track", "id": "tb"}
        self.assertEqual(alpha_sum(viz.paint(c["viz"], probe, c, S // 2, W, H, H, {}, p["tracks"])), 0)   # (b has nothing in the right)
        c["viz"]["source"] = {"type": "track", "id": "nope"}
        self.assertEqual(alpha_sum(viz.paint(c["viz"], probe, c, S // 2, W, H, H, {}, p["tracks"])), 0)

    def test_another_volume_is_drawn(self):
        """... by the same renderer at the same moment, though it keeps the numbers of the sound: the clip's volume, or a parameter it follows."""
        def track(**more):
            return [{"id": "ta", "kind": "audio", "name": "a", "clips": [{"id": "a1", "type": "audio", "name": "a", "start_us": 0, "duration_us": 2 * S,
                     "source_start_us": 0, "media": {"path": self.both, "duration_us": 2 * S}, "volume": 1.0, **more}]}]
        c, probe = self.clip(self.both), viz.Probe(self.dir)
        c["viz"]["source"] = {"type": "track", "id": "ta"}
        c["viz"].update(attack=0.0, decay=0.0)
        drawn = lambda tracks, names=None: alpha_sum(viz.paint(c["viz"], probe, c, S // 2, W, H, H, {}, tracks, names))
        loud, quiet, follows = track(), track(volume=0.02), track(expr={"clip.volume": "free * 100"})
        full = drawn(loud)
        self.assertLess(drawn(quiet), full)
        self.assertEqual([drawn(follows, {"free": v, "other": o}) == full for v, o in ((1.0, 0), (1.0, 5), (0.02, 5), (1.0, 7))], [True, True, False, True])

    def test_white_and_square_by_default(self):
        for kind in viz.KINDS:
            self.assertEqual(viz.make(kind, {"type": "track", "id": ""})["color"], [1.0, 1.0, 1.0, 1.0], kind)
        v = viz.make("bars", {"type": "track", "id": ""}, 1920, 1080)
        self.assertEqual(v["radius"], 0.0)
        c = self.clip(self.both, attack=0.0, decay=0.0, smooth=0.0, bar_w=20.0, gap=4.0)
        img = self.paint(c, S // 2)
        a = np.frombuffer(bytes(img.constBits()), np.uint8).reshape(H, W, 4)
        col = int(np.argmax(columns(img)))
        ys = np.nonzero(a[:, col, 3] > 200)[0]
        top = a[ys.min() + 2]                                   # the bar's top rows: square ends fill it to the corners
        xs = np.nonzero(top[:, 3] > 200)[0]
        self.assertGreaterEqual(len(xs), 19)                    # (20 px wide, drawn as is)
        self.assertEqual(tuple(top[xs[0], :3]), (255, 255, 255))
        c["viz"]["radius"] = 10.0
        img = self.paint(c, S // 2)
        a = np.frombuffer(bytes(img.constBits()), np.uint8).reshape(H, W, 4)
        col = int(np.argmax(columns(img)))
        ys = np.nonzero(a[:, col, 3] > 200)[0]
        self.assertLess(len(np.nonzero(a[ys.min() + 2][:, 3] > 200)[0]), 17)     # (rounded: the top is narrower)

    def test_it_has_a_size_like_a_shape(self):
        p = project.link(dict(project.new(), width=W, height=H, tracks=[]))
        c = edit.add_visualizer(p, "bars", {"type": "file", "path": self.both}, "x.png", 0, 2 * S, W, H)
        self.assertEqual((c["viz"]["w"], c["viz"]["h"]), (float(W), 420.0 * H / 1080))
        edit.set_viz(p, c["id"], w=100.0, h=50.0, attack=0.0, decay=0.0, smooth=0.0)
        self.assertEqual(project.picture_size(c, W, H), (100.0, 50.0))                  # (not fitted into the canvas)
        self.assertEqual((c["media"]["width"], c["media"]["height"]), (100, 50))
        c["viz"]["source"] = {"type": "file", "path": self.both}
        r = render.Renderer()
        r.cache_dir = self.dir
        im = r.render(p, int(0.5 * p["fps"]), W, H, alpha=True)
        a = np.frombuffer(bytes(im.constBits()), np.uint8).reshape(H, W, 4)[..., 3]
        ys, xs = np.nonzero(a > 100)
        self.assertGreaterEqual(ys.min(), (H - 50) // 2 - 1)                           # inside its own 100 x 50 rectangle
        self.assertLessEqual(ys.max(), (H + 50) // 2 + 1)
        self.assertGreaterEqual(xs.min(), (W - 100) // 2 - 1)
        self.assertLessEqual(xs.max(), (W + 100) // 2 + 1)
        self.assertGreater(ys.max() - ys.min(), 40)                                    # the tallest bar fills the object's height

    def test_older_visualizers_get_their_size(self):
        old = {"id": "v", "type": "image", "start_us": 0, "duration_us": S, "media": {"path": "x.png", "width": 1920, "height": 1080},
               "viz": dict(viz.make("bars", {"type": "track", "id": "t"}), max_h=300.0)}
        for k in ("w", "h"):
            old["viz"].pop(k)
        viz.migrate(old)
        self.assertEqual((old["viz"]["w"], old["viz"]["h"], "max_h" in old["viz"]), (1920.0, 300.0, False))
        self.assertEqual((old["media"]["width"], old["media"]["height"]), (1920, 300))

    def test_edit_and_export(self):
        p = project.link(dict(project.new(), tracks=[]))
        c = edit.add_visualizer(p, "wave", {"type": "file", "path": self.both}, "x.png", S, 3 * S, 1920, 1080)
        self.assertEqual(c["viz"]["kind"], "wave")
        self.assertEqual(len(p["tracks"]), 1)
        edit.set_viz(p, c["id"], kind="scope", channel="L", bar_w=9999, color=[2, 0, 0, 1])
        self.assertEqual((c["viz"]["kind"], c["viz"]["channel"], c["viz"]["bar_w"], c["viz"]["color"][0]),
                         ("scope", "L", 400.0, 1.0))
        with self.assertRaises(edit.EditError):
            edit.set_viz(p, c["id"], source={"type": "ftp"})
        with self.assertRaises(edit.EditError):
            edit.set_viz(p, c["id"], nonsense=1)
        self.assertTrue(renderexport.needs_renderer(p))

    def test_rendered_in_the_cpu_renderer(self):
        c = self.clip(self.both, attack=0.0, decay=0.0)
        p = project.link(dict(project.new(), width=W, height=H, tracks=[{"id": "v", "kind": "video", "name": "v", "clips": [c]}]))
        r = render.Renderer()
        r.cache_dir = self.dir
        loud = r.render(p, int(0.5 * p["fps"]), W, H, alpha=True)
        quiet = r.render(p, int(1.5 * p["fps"]), W, H, alpha=True)
        self.assertGreater(alpha_sum(loud), 1000)
        self.assertEqual(alpha_sum(quiet), 0)

    def test_rendered_in_the_gpu_renderer(self):
        from kiasecut import glrender
        try:
            gl = glrender.GLRenderer()
        except Exception:
            self.skipTest("no OpenGL 3.3 here")
        c = self.clip(self.both, attack=0.0, decay=0.0)
        p = project.link(dict(project.new(), width=W, height=H, tracks=[{"id": "v", "kind": "video", "name": "v", "clips": [c]}]))
        gl.cache_dir = self.dir
        loud = gl.render(p, int(0.5 * p["fps"]), W, H, alpha=True)
        self.assertGreater(alpha_sum(loud), 1000)


class ScopeTests(unittest.TestCase):
    """自動頻率: the oscilloscope shows a set number of periods of the pitch it finds."""

    @staticmethod
    def tone(hz, n=viz.SCOPE_N, phase=0.3):
        return np.sin(2 * np.pi * hz * np.arange(n) / viz.RATE + phase)

    def spec(self, **kw):
        s = viz.clean(viz.make("scope", {"type": "track", "id": ""}))
        s.update(kw)
        return s

    def test_the_period_is_found(self):
        for hz in (55.0, 220.0, 440.0, 1000.0):
            self.assertAlmostEqual(viz.period_of(self.tone(hz)), viz.RATE / hz, delta=viz.RATE / hz * 0.02, msg=hz)
        rng = np.random.default_rng(1)
        self.assertIsNone(viz.period_of(rng.standard_normal(8192)))              # (noise has no pitch)
        self.assertIsNone(viz.period_of(np.zeros(8192)))
        # a chord of a note and its fifth: the note's period, not the octave below
        both = self.tone(220.0) + 0.8 * self.tone(330.0)
        self.assertAlmostEqual(viz.period_of(both), viz.RATE / 110.0, delta=6.0)    # (they repeat together every 110 Hz)

    def test_cycles_or_milliseconds(self):
        x = self.tone(220.0)
        seg = viz.scope_segment(x, self.spec(auto_freq=True, cycles=2.0))
        self.assertAlmostEqual(len(seg), 2 * viz.RATE / 220.0, delta=8)
        self.assertLess(abs(seg[0]), 0.1)                                          # (starts at a zero crossing, going up)
        self.assertGreater(seg[5], seg[0])
        self.assertEqual(len(viz.scope_segment(x, self.spec(auto_freq=False, time_ms=10.0))), 480)
        rng = np.random.default_rng(2)
        self.assertEqual(len(viz.scope_segment(rng.standard_normal(viz.SCOPE_N), self.spec(auto_freq=True, time_ms=5.0))), 240)

    def test_it_stands_still_while_the_note_holds(self):
        a = viz.scope_segment(self.tone(330.0, phase=0.0), self.spec(cycles=3.0))
        b = viz.scope_segment(self.tone(330.0, phase=2.0), self.spec(cycles=3.0))    # (the same note, a moment later)
        m = min(len(a), len(b), 400)
        self.assertLess(float(np.abs(a[:m] - b[:m]).max()), 0.1)


class OscilloscopeTests(unittest.TestCase):
    def paint(self, **kw):
        spec = viz.make("oscilloscope", {"type": "track", "id": ""}, 1920, 1080)
        spec.update(kw)
        c = {"start_us": 0, "duration_us": S}
        return viz.paint(spec, None, c, 0, 420, 315, 315)

    def test_it_draws_a_screen_with_a_graticule(self):
        img = self.paint()
        self.assertEqual(img.pixelColor(210, 157).alpha() > 200, True)               # (the dark screen is opaque)
        self.assertEqual((img.pixelColor(0, 0).alpha(), img.pixelColor(210, 157).alpha() > 0), (0, True))   # (rounded corner)
        self.assertNotEqual(img.pixelColor(210, 100).rgba(), self.paint(grid=False).pixelColor(210, 100).rgba())

    def test_xy_mode_paints(self):
        self.assertNotEqual(self.paint(xy=True).pixelColor(210, 157).rgba(), self.paint().pixelColor(210, 157).rgba())

    def test_it_is_a_kind_and_the_old_scope_is_called_wave(self):
        self.assertEqual((viz.KINDS["oscilloscope"], viz.KINDS["scope"]), ("Oscilloscope", "Wave"))
        self.assertTrue(viz.clean({"kind": "oscilloscope", "xy": 1})["xy"])


class VizInspectorTests(unittest.TestCase):
    def test_rows_follow_the_kind_and_report_edits(self):
        from kiasecut.ui.inspector import Inspector
        p = project.link(dict(project.new(), tracks=[{"id": "ta", "kind": "audio", "name": "歌", "clips": []}]))
        c = edit.add_visualizer(p, "bars", {"type": "track", "id": "ta"}, "x.png", 0, S, 1920, 1080)
        ins = Inspector()
        ins.sound_tracks = [("ta", "歌")]
        got = []
        ins.vizEdited.connect(lambda ids, fields: got.append(fields))
        ins.show_clips([c], 0, 60)
        self.assertEqual(ins.widgets[("viz", "source_pick")].currentText(), "歌")
        self.assertEqual(ins.widgets[("viz", "bar_w")].value(), c["viz"]["bar_w"])
        self.assertNotIn(("viz", "grid"), ins.widgets)
        self.assertEqual((ins.widgets[("viz", "w")].value(), ins.widgets[("viz", "h")].value()), (c["viz"]["w"], c["viz"]["h"]))
        self.assertNotIn(("viz", "max_h"), ins.widgets)
        ins.widgets[("viz", "bar_w")].edited.emit(20.0)
        ins.widgets[("viz", "mirror")].click()
        ins.widgets[("viz", "channel")].activated.emit(1)
        self.assertEqual(got, [{"bar_w": 20.0}, {"mirror": True}, {"channel": "L"}])
        self.assertTrue(ins.widgets[("viz", "inner")].isHidden())                  # (only for a circle)
        self.assertTrue(ins.widgets[("viz", "color2")].isHidden())                 # (only with 漸層)
        edit.set_viz(p, c["id"], radial=True, gradient=True)
        ins.show_clips([c], 0, 60)
        self.assertFalse(ins.widgets[("viz", "inner")].isHidden())
        self.assertFalse(ins.widgets[("viz", "color2")].isHidden())
        edit.set_viz(p, c["id"], kind="scope")
        ins.show_clips([c], 0, 60)
        self.assertFalse(ins.widgets[("viz", "cycles")].isHidden())                 # (自動頻率 is on: how many periods)
        self.assertTrue(ins.widgets[("viz", "time_ms")].isHidden())
        edit.set_viz(p, c["id"], auto_freq=False)
        ins.show_clips([c], 0, 60)
        self.assertTrue(ins.widgets[("viz", "cycles")].isHidden())
        self.assertFalse(ins.widgets[("viz", "time_ms")].isHidden())
        self.assertNotIn(("viz", "color2"), ins.widgets)                            # (an oscilloscope has one colour)
        self.assertNotIn(("viz", "gradient"), ins.widgets)
        edit.set_viz(p, c["id"], kind="vector")
        ins.show_clips([c], 0, 60)                                           # (another kind, another set of rows)
        self.assertIn(("viz", "grid"), ins.widgets)
        self.assertNotIn(("viz", "bar_w"), ins.widgets)


if __name__ == "__main__":
    unittest.main()
