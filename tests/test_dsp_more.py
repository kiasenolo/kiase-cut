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
    "deesser": {"thr": -50.0, "mode": 0.0},
    "transient": {"attack": 80.0, "sustain": -60.0, "out": -3.0},
    "pingpong": {"ms": 120.0, "fb": 80.0, "width": 30.0, "lp": 2000.0},
    "dyneq": {"thr": -50.0, "range": 12.0, "freq": 150.0, "q": 4.0},
    "pitch": {"semi": 7.0, "mix": 70.0},
    "denoise": {"amount": 40.0, "sens": 100.0, "smooth": 0.0},
    "convolver": {"wet": 100.0, "dry": 20.0, "pre": 40.0, "hp": 200.0, "lp": 3000.0},     # (no impulse loaded here)
    "multiband": {"x1": 100.0, "x2": 1000.0, "thr2": -40.0, "ratio2": 10.0, "gain3": 6.0, "byp1": 1.0},
}

MEMORY = {"denoise": 2.5}       # seconds what it heard stays in it, past its tail (the noise floor it finds)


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
            np.testing.assert_allclose(run(fx, x, size=333), first, atol=1e-4, err_msg=f"{kind} {params} (other blocks)")

    def test_from_the_middle_as_from_the_start(self):
        """After its memory of the start has run out, playing from the middle sounds the same."""
        for kind, params in self.kinds():
            settle = int(SR * min(8.0, max(MEMORY.get(kind, 1.0), 1.5 * made(kind, **params).tail)))
            x = noise(2.5 + settle / SR, 0.2) + sine(150, 2.5 + settle / SR, 0.3)
            whole = run(made(kind, **params), x)
            middle = run(made(kind, **params), x[SR:], start=SR)
            np.testing.assert_allclose(middle[settle:], whole[SR + settle:], atol=1e-4, err_msg=f"{kind} {params}")

    def test_latency_is_what_it_says(self):
        """A quiet click starts coming out latency samples later (where it rises past a tenth of its peak:
        an all-pass, as the multiband's crossover, spreads it over a few samples, with no delay)."""
        x = np.zeros((SR, 2), np.float32)
        x[SR // 4] = 0.01
        for kind, params in self.kinds():
            if kind == "pitch" and params:          # (shifted, its taps read at moving delays: PitchShift's own tests)
                continue
            fx = made(kind, **params)
            y = run(fx, x)
            a = np.abs(y[:, 0])
            self.assertEqual(int(np.argmax(a > 0.1 * a.max())), SR // 4 + fx.latency, msg=(kind, params))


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



@unittest.skipUnless(dsp.available(), f"no sound library: {dsp.error()}")
class DeEsser(unittest.TestCase):
    def test_turns_down_the_hiss_and_lets_the_voice_be(self):
        x = sine(300, 1.0, 0.3) + sine(7000, 1.0, 0.3)
        fx = made("deesser", thr=-30.0, red=12.0, freq=7000.0)
        y = fx.process(x)
        self.assertAlmostEqual(tone_db(y, 300), tone_db(x, 300), delta=0.3)          # 分頻: the low part as it was
        self.assertLess(tone_db(y, 7000), tone_db(x, 7000) - 8.0)
        self.assertGreater(float(fx.meters()[0]), 8.0)
        y = made("deesser", thr=-30.0, red=12.0, freq=7000.0, mode=0).process(x)    # 寬頻: all of it
        self.assertLess(tone_db(y, 300), tone_db(x, 300) - 8.0)

    def test_no_further_than_its_most(self):
        x = sine(6000, 1.0, 0.9)
        y = made("deesser", thr=-60.0, red=6.0, mode=0).process(x)
        self.assertAlmostEqual(tone_db(y, 6000), tone_db(x, 6000) - 6.0, delta=0.2)

    def test_quiet_and_low_are_left_alone(self):
        x = sine(6000, 1.0, 0.005) + sine(200, 1.0, 0.5)
        np.testing.assert_allclose(made("deesser").process(x), x, atol=1e-5)

    def test_side_chain_and_listen(self):
        x = sine(300, 1.0, 0.3)
        y = made("deesser", mode=0).process(x, side=sine(6000, 1.0, 0.8))
        self.assertLess(tone_db(y, 300), tone_db(x, 300) - 8.0)
        y = made("deesser", listen=1).process(sine(300, 1.0, 0.3) + sine(6000, 1.0, 0.3))
        self.assertLess(tone_db(y, 300), -40.0)
        self.assertAlmostEqual(tone_db(y, 6000), tone_db(sine(6000, 1.0, 0.3), 6000), delta=0.5)



@unittest.skipUnless(dsp.available(), f"no sound library: {dsp.error()}")
class TransientShaper(unittest.TestCase):
    def hits(self, amp=0.5):
        """A drum: a 200 Hz tone that starts four times a second and dies away."""
        t = np.arange(SR * 2) / SR
        since = t % 0.25
        x = (amp * np.sin(2 * np.pi * 200 * t) * np.exp(-since / 0.06)).astype(np.float32)
        return np.stack([x, x], axis=1)

    def start_and_end(self, y):
        """The level (dB) of the first 5 ms and of 100-200 ms after each hit, past the first one."""
        q = SR // 4
        heads = np.concatenate([y[k * q:k * q + SR // 200, 0] for k in range(1, 8)])
        tails = np.concatenate([y[k * q + SR // 10:k * q + SR // 5, 0] for k in range(1, 8)])
        return rms_db(heads), rms_db(tails)

    def test_at_rest_it_changes_nothing(self):
        x = self.hits()
        np.testing.assert_allclose(made("transient").process(x), x, atol=1e-6)
        np.testing.assert_allclose(made("transient", out=-6.0206).process(x), x * 0.5, atol=1e-6)

    def test_attack_and_sustain_shape_the_hits(self):
        x = self.hits()
        head, tail = self.start_and_end(x)
        h, t = self.start_and_end(made("transient", attack=100.0).process(x))
        self.assertGreater(h - head, 3.0)
        self.assertLess(abs(t - tail), 1.5)
        h, t = self.start_and_end(made("transient", attack=-100.0).process(x))
        self.assertLess(h - head, -3.0)
        h, t = self.start_and_end(made("transient", sustain=100.0).process(x))
        self.assertGreater(t - tail, 3.0)
        h, t = self.start_and_end(made("transient", sustain=-100.0).process(x))
        self.assertLess(t - tail, -3.0)

    def test_does_not_hang_on_how_loud(self):
        loud = made("transient", attack=70.0, sustain=40.0).process(self.hits(0.5))
        quiet = made("transient", attack=70.0, sustain=40.0).process(self.hits(0.05))
        np.testing.assert_allclose(quiet[SR // 4:] * 10, loud[SR // 4:], atol=2e-3)     # (out of silence: its floor)



@unittest.skipUnless(dsp.available(), f"no sound library: {dsp.error()}")
class PingPong(unittest.TestCase):
    def test_the_echoes_bounce(self):
        x = np.zeros((SR, 2), np.float32)
        x[0] = (1.0, 1.0)
        y = made("pingpong", ms=100.0, fb=50.0, mix=50.0, lp=20000.0).process(x)
        hop = SR // 10
        part = lambda k, ch: float(y[k * hop:k * hop + 200, ch].sum())          # (the low pass spreads it: its sum stays)
        self.assertAlmostEqual(float(y[0, 0]), 0.5, places=6)
        for k, left, right in ((1, 0.5, 0.0), (2, 0.0, 0.25), (3, 0.125, 0.0), (4, 0.0, 0.0625)):
            self.assertAlmostEqual(part(k, 0), left, delta=0.01, msg=k)
            self.assertAlmostEqual(part(k, 1), right, delta=0.01, msg=k)
        self.assertGreater(made("pingpong").tail, 2.0)

    def test_no_width_is_an_echo_in_the_middle(self):
        x = np.zeros((SR // 2, 2), np.float32)
        x[0] = (1.0, 0.0)
        y = made("pingpong", ms=50.0, width=0.0, mix=100.0).process(x)
        np.testing.assert_allclose(y[:, 0], y[:, 1], atol=1e-7)
        self.assertAlmostEqual(float(y[2400:2600, 0].sum()), 0.25, delta=0.01)

    def test_darker_each_time(self):
        x = sine(6000, 0.05, 0.5)
        x = np.concatenate([x, np.zeros((SR, 2), np.float32)])
        y = made("pingpong", ms=200.0, fb=90.0, mix=100.0, lp=2000.0, width=0.0).process(x)
        hop = int(SR * 0.2)
        first, third = rms_db(y[hop:hop + 2400]), rms_db(y[3 * hop:3 * hop + 2400])
        self.assertLess(third, first - 15.0)



@unittest.skipUnless(dsp.available(), f"no sound library: {dsp.error()}")
class DynamicEq(unittest.TestCase):
    def test_quiet_passes_as_it_is(self):
        x = sine(1000, 1.0, 0.02) + sine(200, 1.0, 0.02)
        np.testing.assert_allclose(made("dyneq").process(x), x, atol=1e-5)

    def test_cuts_its_band_when_loud(self):
        x = sine(1000, 1.0, 0.5) + sine(100, 1.0, 0.5)
        fx = made("dyneq", thr=-30.0, ratio=4.0, range=-24.0)
        y = fx.process(x)
        # over by about 24 dB (a sine's peak through a 0 dB band-pass), 3/4 of it taken: about -18 dB at the centre
        self.assertAlmostEqual(tone_db(y, 1000) - tone_db(x, 1000), -18.0, delta=1.5)
        self.assertAlmostEqual(tone_db(y, 100), tone_db(x, 100), delta=0.5)
        self.assertAlmostEqual(float(fx.meters()[0]), -18.0, delta=1.5)

    def test_no_further_than_its_range_and_up_too(self):
        x = sine(1000, 1.0, 0.5)
        down = made("dyneq", thr=-60.0, ratio=20.0, range=-6.0).process(x)
        self.assertAlmostEqual(tone_db(down, 1000) - tone_db(x, 1000), -6.0, delta=0.2)
        up = made("dyneq", thr=-60.0, ratio=20.0, range=6.0).process(x)
        self.assertAlmostEqual(tone_db(up, 1000) - tone_db(x, 1000), 6.0, delta=0.2)

    def test_side_chain(self):
        x = sine(1000, 1.0, 0.02)
        y = made("dyneq", thr=-30.0, range=-12.0, ratio=20.0).process(x, side=sine(1000, 1.0, 0.5))
        self.assertAlmostEqual(tone_db(y, 1000) - tone_db(x, 1000), -12.0, delta=0.3)

    def test_its_curve_is_the_most_it_does(self):
        fx = made("dyneq", freq=2000.0, range=-9.0)
        at, far = fx.response([2000.0, 50.0])
        self.assertAlmostEqual(at, -9.0, delta=0.01)
        self.assertAlmostEqual(far, 0.0, delta=0.1)



@unittest.skipUnless(dsp.available(), f"no sound library: {dsp.error()}")
class Multiband(unittest.TestCase):
    ALL_OFF = {"byp1": 1.0, "byp2": 1.0, "byp3": 1.0}

    def test_all_bypassed_is_flat(self):
        """The three bands add up to the sound in level at every frequency (only the phase turns)."""
        for f in (30, 120, 200, 450, 1000, 3000, 6000, 15000):
            x = sine(f, 1.0, 0.3)
            y = made("multiband", **self.ALL_OFF).process(x)
            self.assertAlmostEqual(tone_db(y, f), tone_db(x, f), delta=0.05, msg=f)
        x = noise(2.0, 0.2)
        y = made("multiband", **self.ALL_OFF).process(x)
        fx, fy = np.abs(np.fft.rfft(x[SR:, 0])), np.abs(np.fft.rfft(y[SR:, 0]))
        bands = np.array_split(np.arange(20, len(fx)), 40)                 # its spectrum, smoothed: the same
        for b in bands:
            self.assertAlmostEqual(rms_db(fy[b]), rms_db(fx[b]), delta=0.3)

    def test_each_band_on_its_own(self):
        x = sine(60, 1.0, 0.5) + sine(1000, 1.0, 0.5) + sine(8000, 1.0, 0.5)
        fx = made("multiband", thr1=0.0, thr3=0.0, thr2=-30.0, ratio2=4.0)
        y = fx.process(x)
        self.assertAlmostEqual(tone_db(y, 60), tone_db(x, 60), delta=0.5)
        self.assertAlmostEqual(tone_db(y, 8000), tone_db(x, 8000), delta=0.5)
        self.assertLess(tone_db(y, 1000), tone_db(x, 1000) - 10.0)
        m = fx.meters()
        self.assertGreater(float(m[1]), 10.0)
        self.assertLess(float(m[0]), 1.0)

    def test_make_up_solo_and_bypass(self):
        x = sine(60, 1.0, 0.1) + sine(1000, 1.0, 0.1)
        y = made("multiband", **{**self.ALL_OFF, "byp1": 0.0, "thr1": 0.0, "gain1": 6.0}).process(x)
        self.assertAlmostEqual(tone_db(y, 60) - tone_db(x, 60), 6.0, delta=0.3)
        y = made("multiband", **self.ALL_OFF, solo2=1.0).process(x)
        self.assertAlmostEqual(tone_db(y, 1000), tone_db(x, 1000), delta=0.3)
        self.assertLess(tone_db(y, 60), tone_db(x, 60) - 40.0)

    def test_a_solo_does_not_click(self):
        fx = made("multiband")
        x = sine(300, 0.1, 0.5)
        a = fx.process(x[:512])
        fx.set("solo3", 1.0)
        b = fx.process(x[512:1024], pos=512)
        self.assertLess(np.abs(np.diff(np.concatenate([a, b])[:, 0])).max(), 0.05)



@unittest.skipUnless(dsp.available(), f"no sound library: {dsp.error()}")
class PitchShift(unittest.TestCase):
    def strongest(self, y):
        part = y[SR // 2:, 0].astype(float) * np.hanning(len(y) - SR // 2)
        spectrum = np.abs(np.fft.rfft(part))
        return np.argmax(spectrum) * SR / len(part)

    def test_at_rest_it_is_only_late(self):
        fx = made("pitch")
        self.assertEqual(fx.latency, 1200)
        x = noise(0.5)
        np.testing.assert_allclose(fx.process(x)[1200:], x[:-1200], atol=1e-6)
        np.testing.assert_allclose(made("pitch", semi=5.0, mix=0.0).process(x)[1200:], x[:-1200], atol=1e-6)

    def test_up_and_down(self):
        for semi, want in ((12.0, 880.0), (-12.0, 220.0), (7.0, 440.0 * 2 ** (7 / 12)), (-5.0, 440.0 * 2 ** (-5 / 12))):
            y = made("pitch", semi=semi).process(sine(440, 2.0, 0.5))
            self.assertAlmostEqual(self.strongest(y), want, delta=2.0, msg=semi)
            self.assertLess(tone_db(y, 440), tone_db(y, want) - 15.0, msg=semi)
        y = made("pitch", semi=0.0, cents=100.0).process(sine(440, 2.0, 0.5))
        self.assertAlmostEqual(self.strongest(y), 440.0 * 2 ** (1 / 12), delta=2.0)

    def test_keeps_about_its_level(self):
        """Halfway through a crossfade the two taps are half a window apart: some frequencies partly cancel there
        (a delay-line shifter's own limit), up to about 3 dB on average, never more."""
        for x in (noise(2.0, 0.2), sine(300, 2.0, 0.5), sine(1000, 2.0, 0.5)):
            for semi in (-7.0, 4.0, 12.0):
                y = made("pitch", semi=semi).process(x)
                self.assertLess(abs(rms_db(y[SR:]) - rms_db(x[SR:])), 3.5, msg=semi)

    def test_a_pitch_that_moves_does_not_click(self):
        fx = made("pitch", semi=2.0)
        x = sine(300, 1.0, 0.5)
        parts = []
        for i in range(0, len(x), 512):
            fx.set("semi", 2.0 + 3.0 * i / len(x))
            parts.append(fx.process(x[i:i + 512], pos=i))
        y = np.concatenate(parts)
        self.assertLess(np.abs(np.diff(y[2400:, 0])).max(), 0.1)



@unittest.skipUnless(dsp.available(), f"no sound library: {dsp.error()}")
class Denoise(unittest.TestCase):
    def test_turns_the_hiss_down_and_keeps_a_voice(self):
        """A tone that comes and goes (as a voice does: one held longer than the ~1.5 s the noise floor is looked
        for over would be taken for noise) is kept; the hiss around it goes down."""
        t = np.arange(6 * SR) / SR
        on = ((t % 0.8) < 0.4).astype(np.float32)
        tone = sine(1000, 6.0, 0.3) * on[:, None]
        hiss = noise(6.0, 0.02, seed=7)
        fx = made("denoise", amount=20.0)
        self.assertEqual(fx.latency, 2048)
        y = fx.process(tone + hiss)[2048:]
        for start in (3.25, 4.05, 4.85):                            # (the noise floor found by then; inside a note)
            a, b = int(start * SR), int((start + 0.2) * SR)
            self.assertAlmostEqual(tone_db(y[a:b], 1000, 0), tone_db(tone[a:b], 1000, 0), delta=1.0, msg=start)
        a, b = int(3.65 * SR), int(3.95 * SR)                       # between two notes: the hiss alone
        self.assertLess(rms_db(y[a:b]), rms_db(hiss[a:b]) - 12.0)

    def test_noise_alone_goes_down_by_its_amount(self):
        hiss = noise(6.0, 0.05, seed=8)
        for amount in (6.0, 18.0):
            y = made("denoise", amount=amount, sens=100.0).process(hiss)[2048:]
            self.assertAlmostEqual(rms_db(y[4 * SR:]) - rms_db(hiss[4 * SR:]), -amount, delta=3.0, msg=amount)

    def test_nothing_taken_is_only_late(self):
        x = noise(2.0, 0.2)
        y = made("denoise", amount=0.0).process(x)
        np.testing.assert_allclose(y[2048 + 4096:], x[4096:-2048], atol=1e-5)


if __name__ == "__main__":
    unittest.main()
