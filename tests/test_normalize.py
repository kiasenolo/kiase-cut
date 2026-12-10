"""標準化 (normalize): a clip's sound to a peak level - or a loudness (LUFS, ITU-R BS.1770-4) - over the part it
plays, on top of 音量, in the preview's mix and the export's volume filter."""
import os
import subprocess
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from kiasecut import audiomix, build, edit, normalize, project  # noqa: E402
from test_edit import S  # noqa: E402

FFMPEG = build.find_ffmpeg()


@unittest.skipUnless(FFMPEG, "needs ffmpeg")
class NormalizeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.path = os.path.join(cls.dir, "quiet_loud.wav")             # 1 s at a quarter, then 1 s at a half
        subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i",
                        "aevalsrc='if(lt(t,1),0.25,0.5)*sin(2*PI*440*t)|if(lt(t,1),0.25,0.5)*sin(2*PI*440*t)'"
                        ":s=48000:d=2",
                        "-c:a", "pcm_s16le", cls.path], check=True)

    def proj(self, **kw):
        c = {"id": "s", "type": "audio", "name": "x", "start_us": 0, "duration_us": S, "source_start_us": 0,
             "media": {"path": self.path, "duration_us": 2 * S}, "volume": 1.0}
        c.update(kw)
        return project.link(dict(project.new(), tracks=[{"id": "a", "kind": "audio", "name": "a", "clips": [c]}]))

    def mixed_peak(self, p):
        mix = audiomix.Mixer(self.dir)
        mix.set_view(p)
        mix.thread.join()
        pcm = np.frombuffer(b"".join(mix.mix(f, 30) for f in range(3, 27)), np.int16)
        return np.abs(pcm.astype(np.int32)).max() / 32768

    def test_set_and_clear(self):
        p = self.proj()
        edit.set_normalize(p, "s", -3)
        self.assertEqual(edit.find(p, "s")[1]["normalize"], -3.0)
        edit.set_normalize(p, "s", None)
        self.assertNotIn("normalize", edit.find(p, "s")[1])

    def test_only_the_part_it_plays(self):
        quiet = self.proj(normalize=-1.0)
        self.assertAlmostEqual(normalize.gain(edit.find(quiet, "s")[1], self.dir), 10 ** (-1 / 20) / 0.25, delta=0.05)
        loud = self.proj(normalize=-1.0, source_start_us=S)
        self.assertAlmostEqual(normalize.gain(edit.find(loud, "s")[1], self.dir), 10 ** (-1 / 20) / 0.5, delta=0.02)

    def test_mix_reaches_the_peak_and_keeps_the_volume(self):
        self.assertAlmostEqual(self.mixed_peak(self.proj(normalize=-6.0)), 10 ** (-6 / 20), delta=0.01)
        self.assertAlmostEqual(self.mixed_peak(self.proj(normalize=-6.0, volume=0.5)), 0.5 * 10 ** (-6 / 20), delta=0.01)
        self.assertAlmostEqual(self.mixed_peak(self.proj()), 0.25, delta=0.01)        # off: as it was

    def test_export_volume_filter(self):
        p = self.proj(normalize=-1.0)
        project.refresh_duration(p)
        xml = build.Builder(p, self.dir).document()
        want = 20 * np.log10(10 ** (-1 / 20) / 0.25)
        self.assertIn(f"{want:.1f}", xml)


    def test_by_loudness(self):
        p = self.proj(normalize=-14.0, normalize_mode="lufs")
        c = edit.find(p, "s")[1]
        # the first second: a 440 Hz sine at a quarter in both channels, -12.04 dBFS; K-weighted (440 Hz counts about
        # 0.7 dB less than 1 kHz) about -12.7 LUFS; its true peak 0.25
        lufs, tp = normalize.measured(audiomix.key_of(c), audiomix.decode(self.dir, audiomix.key_of(c))[0])
        self.assertAlmostEqual(lufs, 20 * np.log10(0.25) - 0.68, delta=0.1)
        self.assertAlmostEqual(tp, 0.25, delta=0.005)
        self.assertAlmostEqual(20 * np.log10(normalize.gain(c, self.dir)), -14.0 - lufs, delta=0.01)
        self.assertAlmostEqual(self.mixed_peak(p), 0.25 * 10 ** ((-14.0 - lufs) / 20), delta=0.01)
        c["normalize"] = -0.5                                       # (that much louder would pass -1 dBTP: held there)
        self.assertAlmostEqual(normalize.gain(c, self.dir), 10 ** (-1 / 20) / tp, delta=0.01)

    def test_set_the_way(self):
        p = self.proj()
        edit.set_normalize(p, "s", -16, "lufs")
        c = edit.find(p, "s")[1]
        self.assertEqual((c["normalize"], normalize.mode(c)), (-16.0, "lufs"))
        edit.set_normalize(p, "s", -18)                             # (the way as it was)
        self.assertEqual((c["normalize"], normalize.mode(c)), (-18.0, "lufs"))
        edit.set_normalize(p, "s", -1, "peak")
        self.assertNotIn("normalize_mode", c)
        with self.assertRaises(edit.EditError):
            edit.set_normalize(p, "s", -1, "rms")


class LoudnessTests(unittest.TestCase):
    """The measure against what BS.1770 says of simple sounds (its K-weighting adds nothing at 1 kHz, so a sine of
    peak A in both channels reads 20 log A LUFS, in one channel 3 dB less)."""
    RATE = 48000

    def sine(self, hz, amp, seconds, both=True, phase=0.0):
        t = np.arange(int(self.RATE * seconds)) / self.RATE
        x = (amp * np.sin(2 * np.pi * hz * t + phase)).astype(np.float32)
        return np.stack([x, x if both else np.zeros_like(x)], axis=1)

    def test_a_sine(self):
        self.assertAlmostEqual(normalize.loudness(self.sine(997, 10 ** (-23 / 20), 5.0)), -23.0, delta=0.05)
        self.assertAlmostEqual(normalize.loudness(self.sine(997, 0.1, 5.0, both=False)), -23.01, delta=0.05)
        self.assertGreater(normalize.loudness(self.sine(3000, 0.1, 5.0)), -20.0 + 2.0)          # (the shelf: +4 dB high)
        self.assertLess(normalize.loudness(self.sine(30, 0.1, 5.0)), -20.0 - 2.0)               # (the high pass)

    def test_the_gates(self):
        loud = self.sine(997, 0.1, 3.0)
        silence = np.zeros((self.RATE * 3, 2), np.float32)
        # (the blocks across a join are partly loud: they pass the gates and pull the result down a little)
        self.assertAlmostEqual(normalize.loudness(np.concatenate([loud, silence])), -20.0, delta=0.3)    # absolute
        self.assertAlmostEqual(normalize.loudness(np.concatenate([loud, silence])),
                               normalize.loudness(np.concatenate([loud, silence, silence])), delta=0.001)
        quiet = self.sine(997, 0.1 * 10 ** (-25 / 20), 3.0)
        self.assertAlmostEqual(normalize.loudness(np.concatenate([loud, quiet])), -20.0, delta=0.3)      # relative
        self.assertLess(normalize.loudness(np.concatenate([loud, quiet])), -20.0)
        self.assertIsNone(normalize.loudness(silence))
        self.assertIsNone(normalize.loudness(np.zeros((10, 2), np.float32)))

    def test_true_peak_between_samples(self):
        x = self.sine(12000, 1.0, 1.0, phase=np.pi / 4)               # (a quarter of the rate: samples at ±0.707)
        self.assertAlmostEqual(float(np.abs(x).max()), 0.7071, delta=0.001)
        self.assertAlmostEqual(normalize.true_peak(x), 1.0, delta=0.03)
        self.assertEqual(normalize.true_peak(np.zeros((0, 2), np.float32)), 0.0)

    def test_the_gain(self):
        c = {"normalize": -14.0, "normalize_mode": "lufs"}
        self.assertAlmostEqual(normalize.gain_of_loudness(c, -20.0, 0.1), 10 ** (6 / 20))
        self.assertAlmostEqual(normalize.gain_of_loudness(c, -20.0, 0.8), 10 ** (-1 / 20) / 0.8)
        self.assertEqual(normalize.gain_of_loudness(c, None, 0.0), 1.0)
        self.assertEqual(normalize.gain_of_loudness({}, -20.0, 0.1), 1.0)


if __name__ == "__main__":
    unittest.main()
