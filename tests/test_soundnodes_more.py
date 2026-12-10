"""The sound nodes added after the first ones (design/audio-fx-expansion.md, 第 2 期): 分頻器, what they
are wired as and what they sound like in a graph."""
import unittest

import numpy as np

from kiasecut import dsp, lfo, soundedit, soundfx, soundmeter, soundnodes, soundnumbers
from tests.test_soundedit import make
from tests.test_soundgraph import REF, Base, rms


class GraphSound(Base):
    """(test_soundnodes.GraphSoundTests' helpers, without its tests)"""

    def graph(self, build):
        g = soundnodes.new_graph()
        build(g)
        return {"id": "g1", "effect": soundfx.GRAPH, "graph": g}

    def add(self, g, kind, **params):
        node = soundnodes.new_node(kind)
        node.setdefault("params", {}).update(params)
        return soundnodes.add(g, node)

    def run_track(self, entry, **mix):
        v = self.view([{"clips": [self.clip("a", self.low)], "sound_effects": [entry]},
                       {"clips": [self.clip("b", self.high)], "gain": 1.0}], **mix)
        v["tracks"][1]["pan"] = 1.0                          # the second one: the right side only
        return self.sound(v)[:, 0]                           # the left side: the graph's track alone


class CrossoverEditTests(unittest.TestCase):
    def test_one_in_three_out(self):
        g = soundnodes.new_graph()
        x = soundnodes.add(g, soundnodes.new_node("crossover"))
        node = g["nodes"][x]
        self.assertEqual([k for _, k in soundnodes.inputs(node)], ["stereo"])
        self.assertEqual([k for _, k in soundnodes.outputs(node)], ["stereo"] * 3)
        self.assertEqual(node["params"], {"x1": 200.0, "x2": 3000.0})
        soundnodes.connect(g, "in", 0, x, 0)
        soundnodes.connect(g, x, 2, "out", 0)
        self.assertFalse(soundnodes.can_link(g, x, 3, "out", 0))
        self.assertEqual([p["name"] for p in soundnodes.wire_specs(node)], ["x1", "x2"])
        v = soundnodes.add(g, soundnodes.new_node("value"))
        self.assertTrue(soundnodes.can_link(g, v, 0, x, soundnodes.PARAM + "x1"))
        self.assertEqual(soundfx.spec(node, "x2")["max"], 16000.0)
        soundnodes.remove(g, [x], keep_links=True)
        self.assertIn(["in", 0, "out", 0], g["links"])


@unittest.skipUnless(dsp.available(), f"no sound library: {dsp.error()}")
class CrossoverSoundTests(GraphSound):
    def through(self, out=None, **params):
        """The 100 Hz tone through a 分頻器: one of its outputs, or (out None) the three mixed again."""
        def build(g):
            x = self.add(g, "crossover", **params)
            soundnodes.connect(g, "in", 0, x, 0)
            if out is not None:
                soundnodes.connect(g, x, out, "out", 0)
                return
            m = self.add(g, "mix")
            for i in range(3):
                soundnodes.connect(g, x, i, m, i)
            soundnodes.connect(g, m, 0, "out", 0)
        return self.graph(build)

    def test_the_bands(self):
        self.assertAlmostEqual(rms(self.run_track(self.through(0, x1=500.0))), REF, delta=0.003)
        self.assertLess(rms(self.run_track(self.through(1, x1=500.0))), REF * 0.1)
        self.assertLess(rms(self.run_track(self.through(2, x1=500.0))), REF * 0.01)
        self.assertGreater(rms(self.run_track(self.through(1, x1=50.0))), REF * 0.9)

    def test_the_three_add_up_to_the_sound(self):
        self.assertAlmostEqual(rms(self.run_track(self.through(None, x1=100.0, x2=110.0))), REF, delta=0.003)

    def test_a_number_wired_into_where_it_cuts(self):
        entry = self.through(0, x1=500.0)
        g = entry["graph"]
        x = next(i for i, n in g["nodes"].items() if n["type"] == "crossover")
        v = self.add(g, "value", value=40.0)
        soundnodes.connect(g, v, 0, x, soundnodes.PARAM + "x1")
        self.assertLess(rms(self.run_track(entry)), REF * 0.2)                  # (held to its limit, 40 Hz)

    def test_muted_lets_the_sound_through_its_first(self):
        entry = self.through(0, x1=50.0)
        next(n for n in entry["graph"]["nodes"].values() if n["type"] == "crossover")["mute"] = True
        self.assertAlmostEqual(rms(self.run_track(entry)), REF, delta=0.003)
        entry = self.through(1)
        next(n for n in entry["graph"]["nodes"].values() if n["type"] == "crossover")["mute"] = True
        self.assertLess(rms(self.run_track(entry)), 1e-4)


@unittest.skipUnless(dsp.available(), f"no sound library: {dsp.error()}")
class CrossoverLibraryTests(unittest.TestCase):
    def test_adds_up_and_starts_again_the_same(self):
        x = (np.random.default_rng(5).standard_normal((dsp.RATE, 2)) * 0.2).astype(np.float32)
        xo = dsp.Crossover()
        low, mid, high = xo.process(x, 300.0, 4000.0)
        total = low + mid + high
        X, T = np.abs(np.fft.rfft(x[:, 0])), np.abs(np.fft.rfft(total[:, 0]))
        for part in np.array_split(np.arange(10, len(X)), 30):
            self.assertAlmostEqual(10 * np.log10(np.mean(T[part] ** 2) / np.mean(X[part] ** 2)), 0.0, delta=0.3)
        xo.reset()
        again = xo.process(x, 300.0, 4000.0)
        np.testing.assert_array_equal(again[0], low)
        self.assertTrue(all(np.isfinite(b).all() for b in xo.process(x * 1e6, 20000.0, 10.0)))



@unittest.skipUnless(dsp.available(), f"no sound library: {dsp.error()}")
class MidSideTests(GraphSound):
    def ms(self, wires, mute=None):
        """in -> M/S 分離 -> (wires: [(its output, M/S 合併's input)]) -> M/S 合併 -> out."""
        def build(g):
            a, b = self.add(g, "ms_split"), self.add(g, "ms_merge")
            soundnodes.connect(g, "in", 0, a, 0)
            for out, into in wires:
                soundnodes.connect(g, a, out, b, into)
            soundnodes.connect(g, b, 0, "out", 0)
            if mute:
                g["nodes"][a if mute == "split" else b]["mute"] = True
        return self.graph(build)

    def test_sockets(self):
        self.assertEqual(soundnodes.outputs({"type": "ms_split"}), [("M", "stereo"), ("S", "stereo")])
        self.assertEqual(soundnodes.inputs({"type": "ms_merge"}), [("M", "stereo"), ("S", "stereo")])

    def test_apart_and_together_again_is_the_sound(self):
        self.assertAlmostEqual(rms(self.run_track(self.ms([(0, 0), (1, 1)]))), REF, delta=0.003)

    def test_the_side_of_a_middle_sound_is_silent(self):
        self.assertLess(rms(self.run_track(self.ms([(1, 1)]))), 1e-4)           # (the tone is the same on both sides)
        self.assertAlmostEqual(rms(self.run_track(self.ms([(0, 0)]))), REF, delta=0.003)

    def test_a_middle_as_the_side_is_out_of_phase(self):
        y = self.sound(self.view([{"clips": [self.clip("a", self.low)], "sound_effects": [self.ms([(0, 1)])]}]))
        np.testing.assert_allclose(y[:, 0], -y[:, 1], atol=1e-6)
        self.assertAlmostEqual(rms(y[:, 0]), REF, delta=0.003)

    def test_muted(self):
        self.assertAlmostEqual(rms(self.run_track(self.ms([(0, 0)], mute="split"))), REF, delta=0.003)
        self.assertLess(rms(self.run_track(self.ms([(1, 0)], mute="split"))), 1e-4)
        self.assertAlmostEqual(rms(self.run_track(self.ms([(0, 0)], mute="merge"))), REF, delta=0.003)   # (its M input as it is)



class LfoNodeTests(unittest.TestCase):
    def graph_with_lfo(self, **spec):
        g = soundnodes.new_graph()
        n = soundnodes.add(g, soundnodes.new_node("lfo"))
        g["nodes"][n]["lfo"] = lfo.make(**spec)
        return g, n

    def test_follows_the_same_wave_as_the_picture_lfo(self):
        g, n = self.graph_with_lfo(wave="triangle", rate=2.0, amp=3.0, offset=1.0, phase=30.0)
        self.assertEqual(soundnodes.outputs(g["nodes"][n]), [("數值", "num")])
        for t in (0.0, 0.1, 0.37, 2.5):
            got = soundnodes.numbers(g, int(t * 1_000_000)).of(n)
            self.assertAlmostEqual(got, lfo.value(g["nodes"][n]["lfo"], t), places=9, msg=t)

    def test_time_wired_in(self):
        g, n = self.graph_with_lfo(wave="saw", rate=1.0)
        v = soundnodes.add(g, soundnodes.new_node("value"))
        g["nodes"][v]["params"]["value"] = 0.25
        soundnodes.connect(g, v, 0, n, soundnodes.PARAM + "time")
        self.assertAlmostEqual(soundnodes.numbers(g, 9_000_000).of(n), lfo.value(g["nodes"][n]["lfo"], 0.25))
        g["nodes"][n]["mute"] = True
        self.assertIsNone(soundnodes.numbers(g, 0).of(n))          # (what it feeds keeps its own number)

    def test_its_time_is_not_a_number_of_its_own(self):
        node = soundnodes.new_node("lfo")
        spec = soundnumbers.spec(node, "time")
        self.assertTrue(spec["clock"] and spec["fixed"])
        self.assertEqual(soundfx.clip_rows([{"id": "e", "effect": soundfx.GRAPH,
                                             "graph": {"nodes": {"n": node}, "links": []}}]), [])

    def test_the_wave_is_edited_and_checked(self):
        p = make()
        target = ("clip", "c1")
        e = soundedit.add_effect(p, target, soundfx.GRAPH)
        nid = soundedit.add_node(p, target, e, "lfo", 0.0, 0.0)
        soundedit.set_node(p, target, e, nid, {"lfo": dict(lfo.make(), wave="square", rate=4.0, junk=1)})
        node = soundedit.graph(p, target, e)["nodes"][nid]
        self.assertEqual((node["lfo"]["wave"], node["lfo"]["rate"]), ("square", 4.0))
        self.assertNotIn("junk", node["lfo"])
        from kiasecut import edit
        with self.assertRaises(edit.EditError):
            soundedit.set_node(p, target, e, nid, {"lfo": dict(lfo.make(), wave="nothing")})
        with self.assertRaises(edit.EditError):
            soundedit.set_node(p, target, e, "in", {"lfo": lfo.make()})


@unittest.skipUnless(dsp.available(), f"no sound library: {dsp.error()}")
class LfoSoundTests(GraphSound):
    def test_it_moves_a_gain(self):
        """A square LFO wired into a gain: loud and silent by turns, the same from wherever it starts."""
        def build(g):
            n = self.add(g, "lfo")
            g["nodes"][n]["lfo"] = lfo.make(wave="square", rate=2.0, amp=30.0, offset=-30.0)
            a = self.add(g, "gain")
            soundnodes.connect(g, "in", 0, a, 0)
            soundnodes.connect(g, a, 0, "out", 0)
            soundnodes.connect(g, n, 0, a, soundnodes.PARAM + "gain")
        y = self.run_track(self.graph(build))
        self.assertAlmostEqual(rms(y, 0.05, 0.2), REF, delta=0.01)             # (0 - 0.25 s: high, 0 dB)
        self.assertLess(rms(y, 0.3, 0.45), 1e-3)                                # (0.25 - 0.5 s: low, -60 dB)
        self.assertAlmostEqual(rms(y, 0.55, 0.7), REF, delta=0.01)



class EnvelopeTests(unittest.TestCase):
    def blocks(self, x, follower, rms=False, floor=-48.0, top=-6.0, attack=0.0, release=0.0):
        hop = soundmeter.HOP
        return [follower.feed(x[i:i + hop], rms, floor, top, attack, release) for i in range(0, len(x), hop)]

    def tone(self, amp, seconds=0.5):
        x = (amp * np.sin(2 * np.pi * 200 * np.arange(int(48000 * seconds)) / 48000)).astype(np.float32)
        return np.stack([x, x], axis=1)

    def test_peak_and_rms_between_its_two_levels(self):
        self.assertAlmostEqual(self.blocks(self.tone(0.5), soundmeter.Envelope())[-1], 1.0, places=2)    # -6 dB peak
        got = self.blocks(self.tone(0.5), soundmeter.Envelope(), rms=True)[-1]                         # -9 dB RMS
        self.assertAlmostEqual(got, (-9.03 + 48) / 42, delta=0.01)
        self.assertAlmostEqual(self.blocks(self.tone(0.0), soundmeter.Envelope())[-1], 0.0)
        self.assertAlmostEqual(self.blocks(self.tone(0.0001), soundmeter.Envelope())[-1], 0.0)          # (under 0's level)

    def test_attack_and_release(self):
        env = soundmeter.Envelope()
        up = self.blocks(self.tone(0.5, 0.3), env, floor=-90.0, top=0.0, attack=0.1, release=0.1)
        down = self.blocks(self.tone(0.0, 0.3), env, floor=-90.0, top=0.0, attack=0.1, release=0.1)
        level_at = lambda n: 10 ** ((n * 90.0 - 90.0) / 20)
        self.assertAlmostEqual(level_at(up[int(0.1 * 48000 / soundmeter.HOP) - 1]) / 0.5, 1 - np.exp(-1), delta=0.05)
        self.assertLess(down[-1], up[-1])
        self.assertAlmostEqual(level_at(down[int(0.1 * 48000 / soundmeter.HOP) - 1]) / 0.5, np.exp(-1), delta=0.05)

    def test_odd_sound(self):
        bad = np.full((512, 2), np.nan, np.float32)
        self.assertEqual(self.blocks(bad, soundmeter.Envelope()), [0.0])

    def test_a_sound_goes_in_a_number_out(self):
        node = soundnodes.new_node("envelope")
        self.assertEqual(soundnodes.inputs(node), [("輸入", "stereo")])
        self.assertEqual(soundnodes.outputs(node), [("數值", "num")])
        g = soundnodes.new_graph()
        n = soundnodes.add(g, node)
        a = soundnodes.add(g, soundnodes.new_node("gain"))
        soundnodes.connect(g, "in", 0, a, 0)
        soundnodes.connect(g, a, 0, n, 0)
        self.assertFalse(soundnodes.can_link(g, n, 0, a, soundnodes.PARAM + "gain"))     # (a loop)
        self.assertIsNone(soundnodes.numbers(g, 0).of(n))                                   # (not playing)


@unittest.skipUnless(dsp.available(), f"no sound library: {dsp.error()}")
class EnvelopeSoundTests(GraphSound):
    def test_ducks_a_sound_by_another(self):
        """The other track's loudness, followed, turns this one down: a side-chain built of nodes."""
        def build(g):
            e = self.add(g, "ext")
            g["nodes"][e]["channel"] = "t2"
            env = self.add(g, "envelope", attack=1.0, release=50.0)
            m = self.add(g, "math", op=2.0, b=-60.0)                     # (相乘)
            a = self.add(g, "gain")
            soundnodes.connect(g, e, 0, env, 0)
            soundnodes.connect(g, env, 0, m, soundnodes.PARAM + "a")
            soundnodes.connect(g, m, 0, a, soundnodes.PARAM + "gain")
            soundnodes.connect(g, "in", 0, a, 0)
            soundnodes.connect(g, a, 0, "out", 0)
        v = self.view([{"clips": [self.clip("a", self.low, sound_effects=[self.graph(build)])]},
                       {"clips": [self.clip("b", self.high, 0.5, 0.5)], "pan": 1.0}])
        y = self.sound(v)[:, 0]
        self.assertAlmostEqual(rms(y, 0.2, 0.45), REF, delta=0.005)          # the other one silent: as it is
        self.assertLess(rms(y, 0.6, 0.95), REF * 0.05)                        # it plays: turned down


if __name__ == "__main__":
    unittest.main()
