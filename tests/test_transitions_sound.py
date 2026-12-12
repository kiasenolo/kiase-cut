"""轉場的聲音: the two clips of a junction cross-fade over its overlap (equal power by default), in the plain mixer
(audiomix), in the processing engine (soundgraph) and in an exported file; a project without transitions is mixed without
any of it."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from kiasecut import audiomix, edit, gpu, project, renderexport, soundgraph, transitions  # noqa: E402
from kiasecut.build import find_ffmpeg  # noqa: E402

APP = QGuiApplication.instance() or QGuiApplication([])
S = 1_000_000
RATE = audiomix.RATE
FULL = 10000.0                    # the level of the made-up sounds (int16)
FFMPEG = find_ffmpeg()


def video(cid, start, dur, src, length, **kw):
    c = {"id": cid, "type": "video", "name": cid, "start_us": start, "duration_us": dur, "source_start_us": src,
         "media": {"path": cid + ".mp4", "width": 160, "height": 90, "duration_us": length}, "volume": 1.0,
         "transform": {"x": 0.0, "y": 0.0, "scale": 1.0, "rotation": 0.0, "opacity": 1.0}}
    c.update(kw)
    return c


def proj(clips, length=2 * S, align="center", fade=None, cid=None):
    p = project.new(160, 90, 10)
    p["tracks"] = [{"id": "t0", "kind": "video", "name": "v", "clips": clips}]
    project.refresh_duration(p)
    project.link(p)
    h = edit.History(p)
    if length:
        kid = h.do("新增轉場", edit.new_transition)
        h.do("轉場", edit.add_transition, cid or clips[1]["id"], kid, length, align)
        if fade:
            h.do("轉場聲音", edit.set_transition_sound, cid or clips[1]["id"], fade)
    return p


def pair(**kw):
    """v1 on 0 - 2 s and v2 on 2 s - 4 s, each with plenty of source on both sides; the overlap is 1 s - 3 s."""
    return proj([video("v1", 0, 2 * S, 2 * S, 10 * S), video("v2", 2 * S, 2 * S, 3 * S, 10 * S)], **kw)


def steady(srcs):
    """Every source a steady full level over all it would decode, so what comes out is the gain alone."""
    for s in srcs:
        s.pcm = np.full((round(s.key()[2] / S * RATE) + RATE, 2), FULL, np.int16)
    return srcs


def level(srcs, t_us, only=None):
    """The level (0 - 1 of FULL) at t_us of the mix, or of the source of clip `only` alone."""
    got = audiomix.mix_window([s for s in srcs if only is None or s.clip["id"] == only], 8, t_us)
    return float(got[0, 0]) / FULL


class Mixed(unittest.TestCase):
    def test_equal_power_cross_fade_over_the_overlap(self):
        srcs = steady(audiomix.sources(pair()["tracks"]))
        self.assertEqual(sorted(s.clip["id"] for s in srcs), ["v1", "v2"])
        for t, u in ((1_000_000, 0.0), (1_500_000, 0.25), (2_000_000, 0.5), (2_500_000, 0.75), (2_999_000, 0.9995)):
            a, b = level(srcs, t, "v1"), level(srcs, t, "v2")
            self.assertAlmostEqual(a, np.cos(u * np.pi / 2), places=3, msg=f"A at {t}")
            self.assertAlmostEqual(b, np.sin(u * np.pi / 2), places=3, msg=f"B at {t}")
            self.assertAlmostEqual(a * a + b * b, 1.0, places=3)             # the power stays what it was
        self.assertAlmostEqual(level(srcs, 2_000_000), 2 ** 0.5, places=3)   # (two steady sounds: +3 dB in the middle)
        # outside the overlap each clip sounds alone at its own level
        self.assertEqual((level(srcs, 500_000, "v1"), level(srcs, 500_000, "v2")), (1.0, 0.0))
        self.assertEqual((level(srcs, 3_500_000, "v1"), level(srcs, 3_500_000, "v2")), (0.0, 1.0))
        self.assertEqual((level(srcs, 999_000, "v2"), level(srcs, 3_001_000, "v1")), (0.0, 0.0))

    def test_the_gain_moves_inside_a_block_not_in_steps(self):
        srcs = steady(audiomix.sources(pair()["tracks"]))
        got = audiomix.mix_window([s for s in srcs if s.clip["id"] == "v2"], RATE // 10, 2_000_000)[:, 0] / FULL
        self.assertTrue(np.all(np.diff(got) > 0))
        self.assertAlmostEqual(float(got[0]), np.sin(0.5 * np.pi / 2), places=3)
        self.assertAlmostEqual(float(got[-1]), np.sin(0.55 * np.pi / 2), places=3)

    def test_each_clip_plays_the_right_part_of_its_source(self):
        srcs = audiomix.sources(pair()["tracks"])
        a, b = (next(s for s in srcs if s.clip["id"] == k) for k in ("v1", "v2"))
        # A: its source from 2 s for 2 s + 1 s more; B: from 1 s before its 3 s, for 1 s + 2 s
        self.assertEqual(a.key()[1:3], (2 * S, 3 * S))
        self.assertEqual(b.key()[1:3], (2 * S, 3 * S))
        self.assertEqual((a.start_us, a.win), (0, (0, 3 * S)))
        self.assertEqual((b.start_us, b.win), (1 * S, (1 * S, 4 * S)))
        for s in srcs:                                               # a ramp of its own sample numbers: which sample sounds when
            s.pcm = np.repeat((np.arange(4 * RATE) % 29999).astype(np.int16)[:, None], 2, axis=1)
        plain = lambda s, t: float(audiomix.mix_window([s], 4, t, plain=True)[0, 0])
        self.assertEqual(plain(a, 2_500_000), (2.5 * RATE) % 29999)           # 2.5 s into A: half a second past its end
        self.assertEqual(plain(b, 1_500_000), (0.5 * RATE) % 29999)           # half a second into B's lead
        self.assertEqual(plain(b, 2_000_000), (1.0 * RATE) % 29999)           # B's own first sample: source 3 s

    def test_linear_and_off(self):
        srcs = steady(audiomix.sources(pair(fade="linear")["tracks"]))
        for t, u in ((1_500_000, 0.25), (2_000_000, 0.5), (2_500_000, 0.75)):
            self.assertAlmostEqual(level(srcs, t, "v1"), 1 - u, places=3)
            self.assertAlmostEqual(level(srcs, t, "v2"), u, places=3)
        p = pair(fade="off")
        srcs = steady(audiomix.sources(p["tracks"]))
        self.assertTrue(all(s.xfade is None for s in srcs))
        self.assertEqual([(s.start_us, s.win) for s in srcs], [(0, (0, 2 * S)), (2 * S, (2 * S, 4 * S))])
        self.assertEqual((level(srcs, 1_900_000, "v1"), level(srcs, 1_900_000, "v2"), level(srcs, 2_100_000, "v1"), level(srcs, 2_100_000, "v2")),
                         (1.0, 0.0, 0.0, 1.0))

    def test_alignment(self):
        srcs = steady(audiomix.sources(pair(align="end")["tracks"]))        # 0 - 2 s: all before the junction
        self.assertAlmostEqual(level(srcs, 1_000_000, "v1"), np.cos(np.pi / 4), places=3)
        self.assertAlmostEqual(level(srcs, 1_000_000, "v2"), np.sin(np.pi / 4), places=3)
        self.assertEqual((level(srcs, 2_100_000, "v1"), level(srcs, 2_100_000, "v2")), (0.0, 1.0))
        srcs = steady(audiomix.sources(pair(align="start")["tracks"]))      # 2 s - 4 s
        self.assertEqual((level(srcs, 1_900_000, "v1"), level(srcs, 1_900_000, "v2")), (1.0, 0.0))
        self.assertAlmostEqual(level(srcs, 3_000_000, "v1"), np.cos(np.pi / 4), places=3)

    def test_no_spare_material_is_silence_under_the_same_fade(self):
        # v1 uses its source to the end, v2 from its start: nothing to play in the other half of the overlap (1 s - 3 s)
        p = proj([video("v1", 0, 2 * S, 0, 2 * S), video("v2", 2 * S, 2 * S, 0, 10 * S)])
        srcs = steady(audiomix.sources(p["tracks"]))
        self.assertEqual([(s.start_us, s.win) for s in srcs], [(0, (0, 2 * S)), (2 * S, (2 * S, 4 * S))])
        self.assertAlmostEqual(level(srcs, 1_500_000, "v1"), np.cos(0.25 * np.pi / 2), places=3)    # the fade is the overlap's all the same
        self.assertEqual(level(srcs, 1_500_000, "v2"), 0.0)
        self.assertEqual(level(srcs, 2_500_000, "v1"), 0.0)
        self.assertAlmostEqual(level(srcs, 2_500_000, "v2"), np.sin(0.75 * np.pi / 2), places=3)

    def test_volume_keys_and_the_clip_s_own_fades(self):
        b = video("v2", 2 * S, 2 * S, 3 * S, 10 * S, fade_in_us=S)
        b["volume"] = {"keys": [[0, 0.5, 0, 0, 0, 0], [2 * S, 1.0, 0, 0, 0, 0]]}
        a = video("v1", 0, 2 * S, 2 * S, 10 * S, fade_out_us=S, fade_in_us=500_000)
        srcs = steady(audiomix.sources(proj([a, b])["tracks"]))
        for s in srcs:
            s.xfade = None                                           # (the clips' own levels, without the cross-fade)
        self.assertAlmostEqual(level(srcs, 1_500_000, "v2"), 0.5, places=3)      # before its start: its first key's value, no fade in
        self.assertAlmostEqual(level(srcs, 3_000_000, "v2"), 0.75, places=3)     # its keys where they were
        self.assertAlmostEqual(level(srcs, 1_500_000, "v1"), 1.0, places=3)      # A's fade out gives way to the cross-fade
        self.assertAlmostEqual(level(srcs, 250_000, "v1"), 0.5, places=3)        # its fade in at the far end is its own

    def test_a_clip_between_two_transitions_fades_in_and_out(self):
        clips = [video("v1", 0, 2 * S, 2 * S, 10 * S), video("v2", 2 * S, 2 * S, 3 * S, 10 * S), video("v3", 4 * S, 2 * S, 3 * S, 10 * S)]
        p = proj(clips, length=S)
        edit.History(p).do("轉場", edit.add_transition, "v3", next(k for k, c in p["compounds"].items() if transitions.is_transition(c)), S)
        srcs = steady(audiomix.sources(p["tracks"]))
        mid = next(s for s in srcs if s.clip["id"] == "v2")
        self.assertEqual((mid.start_us, mid.win), (1_500_000, (1_500_000, 4_500_000)))
        self.assertAlmostEqual(level(srcs, 2_000_000, "v2"), np.sin(np.pi / 4), places=3)
        self.assertEqual(level(srcs, 3_000_000, "v2"), 1.0)
        self.assertAlmostEqual(level(srcs, 4_000_000, "v2"), np.cos(np.pi / 4), places=3)

    def test_compound_clips_fade_with_what_is_inside_them(self):
        p = pair(length=0)
        h = edit.History(p)
        ca = h.do("複合片段", lambda root: edit.make_compound(root, root, ["v1"]))
        cb = h.do("複合片段", lambda root: edit.make_compound(root, root, ["v2"]))
        kid = h.do("新增轉場", edit.new_transition)
        h.do("轉場", edit.add_transition, cb["id"], kid, 2 * S)
        srcs = steady(audiomix.sources(p["tracks"]))
        # (a compound has nothing past its ends: each sounds to the junction, under its half of the fade)
        self.assertAlmostEqual(level(srcs, 1_500_000, "v1"), np.cos(0.25 * np.pi / 2), places=3)
        self.assertAlmostEqual(level(srcs, 2_500_000, "v2"), np.sin(0.75 * np.pi / 2), places=3)
        self.assertEqual((level(srcs, 2_500_000, "v1"), level(srcs, 1_500_000, "v2")), (0.0, 0.0))
        self.assertIsNotNone(ca)

    def test_a_transition_inside_a_compound(self):
        p = pair()
        h = edit.History(p)
        h.do("複合片段", lambda root: edit.make_compound(root, root, ["v1", "v2"]))
        srcs = steady(audiomix.sources(p["tracks"]))
        self.assertAlmostEqual(level(srcs, 2_000_000, "v1"), np.cos(np.pi / 4), places=3)
        self.assertAlmostEqual(level(srcs, 2_000_000, "v2"), np.sin(np.pi / 4), places=3)

    def test_the_processing_engine_cross_fades_the_same(self):
        p = pair()
        eng = soundgraph.Engine(audiomix.Source_of)
        eng.set_view(p)
        steady(eng.sources())
        at = lambda t: float(eng.render(round(t / S * RATE), round(t / S * RATE) + 8)[0, 0]) * 32768 / FULL
        for t, u in ((1_500_000, 0.25), (2_000_000, 0.5), (2_500_000, 0.75)):
            self.assertAlmostEqual(at(t), np.cos(u * np.pi / 2) + np.sin(u * np.pi / 2), places=2)
        self.assertAlmostEqual(at(500_000), 1.0, places=2)
        self.assertAlmostEqual(at(3_500_000), 1.0, places=2)
        # and a compound clip's sound in it (a sub-level)
        q = pair(length=0)
        h = edit.History(q)
        h.do("複合片段", lambda root: edit.make_compound(root, root, ["v1"]))
        cb = h.do("複合片段", lambda root: edit.make_compound(root, root, ["v2"]))
        h.do("轉場", edit.add_transition, cb["id"], h.do("新增轉場", edit.new_transition), 2 * S)
        eng = soundgraph.Engine(audiomix.Source_of)
        eng.set_view(q)
        steady(eng.sources())
        at = lambda t: float(eng.render(round(t / S * RATE), round(t / S * RATE) + 8)[0, 0]) * 32768 / FULL
        self.assertAlmostEqual(at(1_500_000), np.cos(0.25 * np.pi / 2), places=2)
        self.assertAlmostEqual(at(2_500_000), np.sin(0.75 * np.pi / 2), places=2)


class Plain(unittest.TestCase):
    def test_a_project_without_transitions_is_mixed_without_the_new_code(self):
        p = pair(length=0)
        want = audiomix.mix_window(steady(audiomix.sources(p["tracks"])), 4800, 1_900_000)

        def never(*a, **k):
            raise AssertionError("transitions.py was called for a project without transitions")
        names = [n for n in dir(transitions) if callable(getattr(transitions, n)) and not n.startswith("__") and n != "Join"]
        with mock.patch.multiple(transitions, **{n: never for n in names}):
            srcs = steady(audiomix.sources(p["tracks"]))
            got = audiomix.mix_window(srcs, 4800, 1_900_000)
            eng = soundgraph.Engine(audiomix.Source_of)
            eng.set_view(p)
            steady(eng.sources())
            eng.render(RATE, RATE + 4800)
        self.assertTrue(np.array_equal(want, got))
        self.assertTrue(all(s.xfade is None for s in srcs))
        self.assertEqual([(s.start_us, s.win, s.key()[1:3]) for s in srcs],
                         [(0, (0, 2 * S), (2 * S, 2 * S)), (2 * S, (2 * S, 4 * S), (3 * S, 2 * S))])


@unittest.skipUnless(FFMPEG, "no ffmpeg")
class Exported(unittest.TestCase):
    """Real files: two tones, decoded by the mixer, cross-faded in an exported WAV."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(dir="/mnt/data" if os.path.isdir("/mnt/data") else None)
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.gpu = gpu.enabled
        gpu.enabled = False
        self.addCleanup(setattr, gpu, "enabled", self.gpu)
        self.tones = []
        for hz in (440, 1320):
            path = os.path.join(self.dir, f"tone{hz}.wav")
            subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency={hz}:duration=6:sample_rate={RATE}",
                            "-ac", "2", path], check=True)
            self.tones.append(path)

    def test_the_exported_sound_cross_fades(self):
        a = video("v1", 0, 2 * S, 1 * S, 6 * S)
        b = video("v2", 2 * S, 2 * S, 2 * S, 6 * S)
        a["media"]["path"], b["media"]["path"] = self.tones
        for c in (a, b):                                             # (sound only matters here: a picture clip that draws nothing)
            c["transform"]["opacity"] = 0.0
        p = proj([a, b])
        out = os.path.join(self.dir, "out.wav")
        mix = audiomix.Mixer(os.path.join(self.dir, "cache"))
        renderexport._sound(mix, dict(p, fps=10.0), out, 10, 0, 39, lambda: False)
        with wave.open(out, "rb") as wf:
            pcm = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).reshape(-1, 2)[:, 0].astype(np.float64)

        def tone(t_s, hz):
            """How much of a tone there is around t_s (its amplitude)."""
            n = RATE // 10
            x = pcm[round(t_s * RATE) - n // 2:round(t_s * RATE) + n // 2]
            k = np.arange(len(x)) / RATE
            return 2 * abs(np.sum(x * np.exp(-2j * np.pi * hz * k))) / len(x)
        full = tone(0.5, 440)
        self.assertGreater(full, 1000)
        self.assertAlmostEqual(tone(3.5, 1320) / full, 1.0, delta=0.03)
        self.assertLess(tone(0.5, 1320) / full, 0.01)
        self.assertLess(tone(3.5, 440) / full, 0.01)
        for t, u in ((1.5, 0.25), (2.0, 0.5), (2.5, 0.75)):
            self.assertAlmostEqual(tone(t, 440) / full, np.cos(u * np.pi / 2), delta=0.03, msg=f"A at {t}")
            self.assertAlmostEqual(tone(t, 1320) / full, np.sin(u * np.pi / 2), delta=0.03, msg=f"B at {t}")


if __name__ == "__main__":
    unittest.main()
