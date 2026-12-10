"""The sound effects added after the first 27 (design/audio-fx-expansion.md): each does what it says,
and every one of them keeps the rules all effects keep (silence stays silence, no NaN, the same after
a reset, playing from the middle sounds as playing from the start, its latency is what it says)."""
import unittest

import numpy as np

from kiasecut import dsp

SR = dsp.RATE
# kind -> parameters to try it with besides its defaults (made to do something)
NEW = {
    "dcblock": {"f": 20.0},
}


def sine(f, seconds=1.0, amp=0.5, phase=0.0):
    x = (amp * np.sin(2 * np.pi * f * np.arange(int(SR * seconds)) / SR + phase)).astype(np.float32)
    return np.stack([x, x], axis=1)


def noise(seconds=1.0, amp=0.3, seed=1):
    return (np.random.default_rng(seed).standard_normal((int(SR * seconds), 2)) * amp).astype(np.float32)


def made(kind, **params):
    fx = dsp.Processor(kind)
    for k, v in params.items():
        fx.set(k, v)
    return fx


def run(fx, x, size=512, start=0, side=None):
    return np.concatenate([fx.process(x[i:i + size], pos=start + i, side=None if side is None else side[i:i + size])
                           for i in range(0, len(x), size)])


def rms_db(a):
    return 10 * np.log10(max(1e-20, float(np.mean(np.asarray(a, np.float64) ** 2))))


def tone_db(y, f, skip=0.5):
    """The level of frequency f in the part of y past skip (a fraction), in dB of a full scale sine."""
    part = y[int(len(y) * skip):, 0].astype(float)
    part = part * np.hanning(len(part))
    k = np.exp(-2j * np.pi * f * np.arange(len(part)) / SR)
    return 20 * np.log10(abs(np.dot(part, k)) * 4 / len(part) + 1e-12)


@unittest.skipUnless(dsp.available(), f"no sound library: {dsp.error()}")
class EveryNewEffect(unittest.TestCase):
    def kinds(self):
        for kind, extra in NEW.items():
            yield kind, {}
            if extra:
                yield kind, extra

    def test_they_are_there(self):
        from kiasecut import soundfx
        listed = {k for _c, ks in soundfx.CATEGORIES for k in ks}
        for kind in NEW:
            self.assertIn(kind, dsp.kinds())
            self.assertIn(kind, soundfx.EFFECTS)
            self.assertIn(kind, listed)

    def test_silence_stays_silence(self):
        x = np.zeros((SR // 2, 2), np.float32)
        for kind, params in self.kinds():
            y = run(made(kind, **params), x, side=x if kind in ("deesser", "dyneq") else None)
            self.assertEqual(float(np.abs(y).max()), 0.0, msg=(kind, params))

    def test_no_nan_from_loud_or_odd_sound(self):
        loud = noise(0.5, 4.0)
        loud[100] = (1e6, -1e6)
        steps = np.ones((SR // 2, 2), np.float32)
        for kind, params in self.kinds():
            for x in (loud, steps, noise(0.5, 1e-30)):
                y = run(made(kind, **params), x)
                self.assertTrue(np.isfinite(y).all(), msg=(kind, params))

    def test_the_same_after_a_reset(self):
        x = noise(0.5) + sine(220, 0.5)
        for kind, params in self.kinds():
            fx = made(kind, **params)
            first = run(fx, x)
            fx.reset()
            np.testing.assert_array_equal(run(fx, x), first, err_msg=f"{kind} {params}")
            fx.reset()
            np.testing.assert_array_equal(run(fx, x, size=333), first, err_msg=f"{kind} {params} (other blocks)")

    def test_from_the_middle_as_from_the_start(self):
        """After its memory of the start has run out, playing from the middle sounds the same."""
        x = noise(4.0, 0.2) + sine(150, 4.0, 0.3)
        for kind, params in self.kinds():
            whole = run(made(kind, **params), x)
            middle = run(made(kind, **params), x[SR:], start=SR)
            np.testing.assert_allclose(middle[2 * SR:], whole[3 * SR:], atol=1e-4, err_msg=f"{kind} {params}")

    def test_latency_is_what_it_says(self):
        """A quiet click comes out (its biggest part) latency samples later."""
        x = np.zeros((SR, 2), np.float32)
        x[SR // 4] = 0.01
        for kind, params in self.kinds():
            fx = made(kind, **params)
            y = run(fx, x)
            self.assertEqual(int(np.argmax(np.abs(y[:, 0]))), SR // 4 + fx.latency, msg=(kind, params))


@unittest.skipUnless(dsp.available(), f"no sound library: {dsp.error()}")
class DcBlock(unittest.TestCase):
    def test_takes_the_offset_away_and_keeps_the_sound(self):
        x = sine(200, 2.0) + 0.3
        y = made("dcblock").process(x)
        self.assertLess(abs(float(y[SR:, 0].mean())), 1e-3)
        self.assertAlmostEqual(tone_db(y, 200), tone_db(x, 200), delta=0.05)

    def test_its_curve(self):
        fx = made("dcblock", f=10.0)
        at, above, below = fx.response([10.0, 200.0, 1.0])
        self.assertAlmostEqual(at, -3.0, delta=0.1)
        self.assertAlmostEqual(above, 0.0, delta=0.02)
        self.assertLess(below, -19.0)
        self.assertGreater(fx.tail, 0.0)


if __name__ == "__main__":
    unittest.main()
