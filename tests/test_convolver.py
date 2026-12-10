"""捲積混響: the convolution itself, its impulse responses (built in, from a file), and the file as a project file
(kept relative when saved, found missing and relinked, copied in with the media)."""
import json
import os
import tempfile
import unittest

import numpy as np

from kiasecut import dsp, edit, impulse, library, project, relink, soundedit, soundfx, soundnodes
from tests.test_soundedit import make
from tests.test_soundgraph import Base, fx, rms, write_wav

SR = dsp.RATE


def decaying(frames=30000, seed=0):
    rng = np.random.default_rng(seed)
    return (rng.standard_normal((frames, 2)) * np.exp(-np.arange(frames) / 5000)[:, None]).astype(np.float32)


@unittest.skipUnless(dsp.available(), f"no sound library: {dsp.error()}")
class ConvolutionTests(unittest.TestCase):
    def made(self, **params):
        f = dsp.Processor("convolver")
        for k, v in params.items():
            f.set(k, v)
        return f

    def test_is_the_convolution_512_samples_late(self):
        h = decaying()
        f = self.made(wet=100.0, dry=0.0)
        self.assertTrue(f.load(h))
        self.assertEqual(f.latency, 512)
        self.assertAlmostEqual(f.tail, len(h) / SR + 512 / SR, places=6)
        x = (np.random.default_rng(1).standard_normal((SR, 2)) * 0.1).astype(np.float32)
        y = np.concatenate([f.process(x[i:i + 300], pos=i) for i in range(0, len(x), 300)])
        h = h / np.sqrt(max((h[:, 0] ** 2).sum(), (h[:, 1] ** 2).sum()))            # (its energy made 1)
        want = np.stack([np.convolve(x[:, c], h[:, c])[:len(x)] for c in range(2)], axis=1)
        np.testing.assert_allclose(y[512:], want[:-512], atol=2e-5)

    def test_dry_wet_and_nothing_loaded(self):
        x = (np.random.default_rng(2).standard_normal((SR // 2, 2)) * 0.1).astype(np.float32)
        f = self.made()
        np.testing.assert_allclose(f.process(x)[512:], x[:-512], atol=1e-6)        # no impulse: the dry sound
        f = self.made(wet=0.0, dry=50.0)
        f.load(decaying())
        np.testing.assert_allclose(f.process(x)[512:], x[:-512] * 0.5, atol=1e-6)
        self.assertFalse(dsp.Processor("gain").load(decaying()))                  # (only a convolver takes one)

    def test_pre_delay_and_the_wet_filters(self):
        click = np.zeros((SR, 2), np.float32)
        click[0] = 1.0
        h = np.zeros((100, 2), np.float32)
        h[0] = 1.0
        f = self.made(wet=100.0, dry=0.0, pre=100.0)
        f.load(h)
        y = f.process(click)
        self.assertEqual(int(np.argmax(np.abs(y[:, 0]))), 512 + 4800)
        tone = lambda hz: np.repeat((0.5 * np.sin(2 * np.pi * hz * np.arange(SR) / SR))[:, None], 2, axis=1).astype(np.float32)
        f = self.made(wet=100.0, dry=0.0, lp=1000.0)
        f.load(h)
        self.assertLess(rms(f.process(tone(8000))[:, 0]), 0.5 / np.sqrt(2) * 0.1)

    def test_odd_impulses(self):
        f = self.made(wet=100.0)
        self.assertTrue(f.load(np.full((1000, 2), np.nan, np.float32)))           # (nothing that counts: silent wet)
        x = (np.random.default_rng(3).standard_normal((SR // 4, 2)) * 0.1).astype(np.float32)
        self.assertTrue(np.isfinite(f.process(x)).all())
        self.assertTrue(f.load(np.zeros((0, 2), np.float32)))
        self.assertTrue(f.load(np.ones((int(SR * 12), 2), np.float32) * 0.01))    # (cut to 10 s)
        self.assertAlmostEqual(f.tail, 10.0 + 512 / SR, places=3)


class ImpulseTests(unittest.TestCase):
    @unittest.skipUnless(dsp.available(), f"no sound library: {dsp.error()}")
    def test_the_built_in_ones_die_away(self):
        for i in range(impulse.FILE_CHOICE):
            h = impulse.builtin(i)
            self.assertEqual(h.shape[1], 2)
            self.assertTrue(np.isfinite(h).all())
            self.assertGreater(float(np.abs(h[: SR // 10]).max()), 0.0)
            self.assertEqual(float(np.abs(h[-1]).max()), 0.0)
        self.assertLess(len(impulse.builtin(0)), len(impulse.builtin(2)))
        self.assertEqual(impulse.CHOICES, soundfx.EFFECTS["convolver"]["params"][0]["choices"])

    def test_a_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "room.wav")
            h = np.zeros((4800, 2), np.float32)
            h[0] = (0.5, -0.25)
            h[100] = (0.25, 0.125)
            write_wav(path, h)
            got = impulse.read_file(path)
            np.testing.assert_allclose(got[:4800], h, atol=1e-4)
            with self.assertRaises(impulse.IrError):
                impulse.read_file(os.path.join(d, "none.wav"))
            with open(os.path.join(d, "bad.wav"), "w") as fh:
                fh.write("not sound")
            with self.assertRaises(impulse.IrError):
                impulse.read_file(os.path.join(d, "bad.wav"))

    def test_what_is_chosen(self):
        self.assertEqual(impulse.chosen({}, 1.0), ("builtin", 1))
        self.assertIsNone(impulse.chosen({}, 3.0))
        self.assertEqual(impulse.chosen({"ir_file": "/a.wav"}, 3.0), ("file", "/a.wav"))
        e = soundfx.new_effect("convolver", "e1")
        self.assertIsNone(soundfx.file_shown(e))
        e["params"]["ir"] = 3.0
        self.assertEqual(soundfx.file_shown(e), "")
        e["ir_file"] = "/a.wav"
        self.assertEqual(soundfx.file_shown(e), "/a.wav")
        self.assertIsNone(soundfx.file_shown(soundfx.new_effect("gain", "e2")))


class EditTests(unittest.TestCase):
    def test_set_file(self):
        p = make()
        target = ("clip", "c1")
        e = soundedit.add_effect(p, target, "convolver")
        soundedit.set_file(p, target, e, "/irs/hall.wav")
        held = soundedit.effect(p, target, e)
        self.assertEqual((held["ir_file"], held["params"]["ir"]), ("/irs/hall.wav", 3.0))
        soundedit.set_file(p, target, e, "")
        self.assertNotIn("ir_file", held)
        g = soundedit.add_effect(p, target, soundfx.GRAPH)
        nid = soundedit.add_node(p, target, g, "convolver", 0.0, 0.0)
        soundedit.set_file(p, target, f"{g}/{nid}", "/irs/plate.wav")
        self.assertEqual(soundedit.graph(p, target, g)["nodes"][nid]["ir_file"], "/irs/plate.wav")
        with self.assertRaises(edit.EditError):
            soundedit.set_file(p, target, soundedit.add_effect(p, target, "gain"), "/a.wav")


class ProjectFileTests(unittest.TestCase):
    def project(self, d):
        p = make()
        e = soundedit.add_effect(p, ("clip", "c1"), "convolver")
        soundedit.set_file(p, ("clip", "c1"), e, os.path.join(d, "irs", "clip.wav"))
        bus = soundedit.add_bus(p)
        g = soundedit.add_effect(p, ("bus", bus), soundfx.GRAPH)
        nid = soundedit.add_node(p, ("bus", bus), g, "convolver", 0.0, 0.0)
        soundedit.set_file(p, ("bus", bus), f"{g}/{nid}", os.path.join(d, "irs", "bus.wav"))
        m = soundedit.add_effect(p, ("master", ""), "convolver")
        soundedit.set_file(p, ("master", ""), m, "/elsewhere/master.wav")
        return p

    def test_kept_relative_and_back(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.project(d)
            path = os.path.join(d, "a.kcut")
            project.save(p, path)
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            self.assertIn('"irs/clip.wav"', text)
            self.assertIn('"irs/bus.wav"', text)
            self.assertIn('"/elsewhere/master.wav"', text)
            back = project.load(path)
            found = []
            library.map_paths(back, lambda s, role, c: (found.append((role, c is None, s)), s)[1])
            sounds = sorted((c, os.path.basename(s)) for role, c, s in found if role == "sound")
            self.assertEqual(sounds, [(False, "clip.wav"), (True, "bus.wav"), (True, "master.wav")])
            self.assertTrue(all(project.is_abs(s) for role, _c, s in found if role == "sound"))

    def test_missing_relinked_and_copied_in(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.project(d)
            gone = relink.missing(p)
            self.assertIn("/elsewhere/master.wav", gone)
            entry = next(e for e in relink.entries(p, gone) if e["name"] == "master.wav")
            self.assertTrue(entry["mix"])
            self.assertEqual(entry["clips"], [])
            library.retarget(p, "/elsewhere/master.wav", "/found/master.wav")
            self.assertEqual(soundedit.chain(p, ("master", ""))[0]["ir_file"], "/found/master.wav")
            os.makedirs(os.path.join(d, "irs"))
            write_wav(os.path.join(d, "irs", "clip.wav"), np.zeros((10, 2), np.float32))
            root = os.path.join(d, "project")
            self.assertIn(library.slash(os.path.join(d, "irs", "clip.wav")), library.external_media(p, root))


@unittest.skipUnless(dsp.available(), f"no sound library: {dsp.error()}")
class EngineTests(Base):
    def test_on_a_clip_built_in_file_and_missing(self):
        with tempfile.TemporaryDirectory() as d:
            ir = os.path.join(d, "ir.wav")
            h = np.zeros((2400, 2), np.float32)
            h[1200] = 0.5                                        # (an echo 25 ms on)
            write_wav(ir, h)
            for params, extra, wet in (({"ir": 1.0}, {}, True), ({"ir": 3.0}, {"ir_file": ir}, True),
                                       ({"ir": 3.0}, {"ir_file": os.path.join(d, "none.wav")}, False)):
                e = fx("convolver", "e1", wet=100.0, dry=0.0, **params)
                e.update(extra)
                v = self.view([{"clips": [self.clip("a", self.low, sound_effects=[e])]}])
                y = self.sound(v)
                self.assertEqual(rms(y) > 0.01, wet, msg=(params, extra))

    def test_as_a_graphs_node(self):
        with tempfile.TemporaryDirectory() as d:
            ir = os.path.join(d, "ir.wav")
            h = np.zeros((100, 2), np.float32)
            h[0] = 1.0
            write_wav(ir, h)
            g = soundnodes.new_graph()
            node = soundnodes.new_node("convolver")
            node["params"].update(ir=3.0, wet=100.0, dry=0.0)
            node["ir_file"] = ir
            n = soundnodes.add(g, node)
            soundnodes.connect(g, "in", 0, n, 0)
            soundnodes.connect(g, n, 0, "out", 0)
            v = self.view([{"clips": [self.clip("a", self.low)],
                            "sound_effects": [{"id": "g1", "effect": soundfx.GRAPH, "graph": g}]}])
            self.assertAlmostEqual(rms(self.sound(v)), 0.25 / np.sqrt(2), delta=0.01)   # (a single click: the sound itself)


if __name__ == "__main__":
    unittest.main()
