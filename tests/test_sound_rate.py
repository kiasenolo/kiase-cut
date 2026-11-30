"""The sound displays move at the screen's rate while playing: they read the sound heard now (the playing clock
runs on between pictures), and what falls in them falls by the time passed, however often they are fed."""
import os
import sys
import tempfile
import time
import unittest
import wave
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PySide6.QtCore import QEventLoop, QSettings, QTimer  # noqa: E402
QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, tempfile.mkdtemp())
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tempfile.mkdtemp())
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from kiasecut import dsp, edit, gpu, project, soundgraph  # noqa: E402
from kiasecut.ui import player, screentick, sound_visuals, sounddialog  # noqa: E402
from kiasecut.ui.main_window import MainWindow  # noqa: E402
from kiasecut.ui.node_editor import NodeEditor  # noqa: E402
from test_player_clock import Draining  # noqa: E402
from test_player_output import Device  # noqa: E402

APP = QApplication.instance() or QApplication([])
HOME = tempfile.mkdtemp()                       # (never the user's own Library and root folder)
MainWindow.app_root = lambda self: HOME
MainWindow.default_library_root = lambda self: os.path.join(HOME, "Library")
S = 1_000_000


def run_for(seconds):
    loop = QEventLoop()
    QTimer.singleShot(round(seconds * 1000), loop.quit)
    loop.exec()


class Screen:
    def __init__(self, hz):
        self.hz = hz

    def refreshRate(self):
        return self.hz


class ScreenTimerTests(unittest.TestCase):
    def timer(self, hz):
        widget = QWidget()
        widget.screen = lambda: Screen(hz)
        self.addCleanup(widget.deleteLater)
        return screentick.ScreenTimer(widget)

    def test_live_goes_at_the_screens_rate_and_idle_slowly(self):
        for hz, want in ((60.0, 60.0), (144.0, 144.0), (0.0, 60.0), (1000.0, 240.0)):
            t = self.timer(hz)
            self.assertAlmostEqual(t.period(), 0.033)
            t.set_live(True)
            self.assertAlmostEqual(t.period(), 1 / want)

    def test_whole_millisecond_timers_still_add_up_to_the_rate(self):
        t = self.timer(60.0)
        t.set_live(True)
        ticks = []
        t.tick.connect(lambda: ticks.append(time.monotonic()))
        t.start()
        run_for(1.0)
        t.stop()
        n = len(ticks)
        rate = (n - 1) / (ticks[-1] - ticks[0])
        self.assertTrue(56 <= rate <= 62, rate)             # (16 ms every time: 62.5; 17 ms: 58.8)
        run_for(0.1)
        self.assertEqual(len(ticks), n)


class ClockTests(unittest.TestCase):
    def worker(self, clock, loop=None):
        w = player.Worker()
        w.playing, w.heard, w.loop = True, clock, loop
        return w

    def test_it_runs_on_between_two_pictures(self):
        w = self.worker((100.0, 60, 30.0, 0.4))
        self.assertEqual(w.heard_frame(100.0), 60)
        self.assertAlmostEqual(w.heard_frame(100.02), 60.6)
        self.assertEqual(w.heard_frame(99.9), 60)                   # (not due yet: never before its picture)
        self.assertAlmostEqual(w.heard_frame(103.0), 72.0)          # (a picture that hangs: never past the sound made)

    def test_it_goes_round_the_time_selection(self):
        w = self.worker((100.0, 59, 30.0, 0.4), loop=(30, 59))
        self.assertAlmostEqual(w.heard_frame(100.1), 32.0)

    def test_nothing_while_stopped_or_before_the_first_picture(self):
        self.assertIsNone(self.worker(None).heard_frame(1.0))
        w = self.worker((100.0, 60, 30.0, 0.4))
        w.playing = False
        self.assertIsNone(w.heard_frame(100.0))


class FallTests(unittest.TestCase):
    def fall(self, feeds, seconds, make, feed, read):
        """What read(widget) gives after one loud piece and then `seconds` of silence in `feeds` pieces."""
        now = [10.0]
        with mock.patch.object(sound_visuals.time, "monotonic", lambda: now[0]):
            thing = make()
            loud = (0.5 * np.sin(2 * np.pi * 1000 * np.arange(4096) / 48000)).astype(np.float32)
            feed(thing, loud)
            for _ in range(feeds):
                now[0] += seconds / feeds
                feed(thing, np.zeros(4096, np.float32))
        return read(thing)

    def test_a_spectrum_falls_by_time_not_by_how_often_it_is_fed(self):
        got = [self.fall(n, 0.4, sound_visuals.Analysis, lambda a, x: a.feed(x), lambda a: float(a.levels.max()))
               for n in (12, 24, 58)]
        self.assertAlmostEqual(got[0], got[1], places=6)
        self.assertAlmostEqual(got[0], got[2], places=6)

    def test_so_does_the_line_of_the_most(self):
        got = [self.fall(n, 0.4, sounddialog.BoxSpectrum, lambda w, x: w.feed(x), lambda w: float(w.most.max()))
               for n in (12, 58)]
        self.assertAlmostEqual(got[0], got[1], places=6)

    def test_a_dynamics_view_shows_five_seconds_at_any_rate(self):
        for rate in (30, 60, 144):
            now = [10.0]
            with mock.patch.object(sound_visuals.time, "monotonic", lambda: now[0]):
                view = sound_visuals.Dynamics("compressor")
                for _ in range(rate * 8):
                    view.feed_meters((0.5, 0.25, 3.0))
                    now[0] += 1 / rate
            self.assertAlmostEqual(view.history[-1][3] - view.history[0][3], view.SPAN_S, delta=0.05)


class NodeEditorTests(unittest.TestCase):
    def test_the_sound_nodes_show_the_heard_time_while_playing(self):
        editor = NodeEditor()
        self.addCleanup(editor.deleteLater)
        editor.sound_start, editor.t = 2 * S, S
        self.assertEqual(editor.sound_time(), 3 * S)
        editor.hear_at(1.5 * S)
        self.assertEqual(editor.sound_time(), 3.5 * S)
        self.assertEqual(editor.t, S)                       # (the fields stay at the playhead's time)
        editor.hear_at(None)
        self.assertEqual(editor.sound_time(), 3 * S)


@unittest.skipIf(dsp.error(), "the sound effects library is not here")
class PlayingTests(unittest.TestCase):
    """The 聲音 page while a 24 fps project plays into an output that drains in real time."""

    def test_the_meters_get_new_values_more_often_than_pictures_come(self):
        devices = mock.Mock()
        devices.defaultAudioOutput = lambda: Device("speakers")
        for patch in (mock.patch.object(player, "QAudioSink", Draining),
                      mock.patch.object(player, "QMediaDevices", devices), mock.patch.object(gpu, "enabled", False)):
            patch.start()
            self.addCleanup(patch.stop)
        path = os.path.join(tempfile.mkdtemp(), "a.wav")
        t = np.arange(48000 * 8) / 48000
        x = (0.4 * 32767 * np.sin(2 * np.pi * 220 * t) * np.abs(np.sin(2 * np.pi * 1.3 * t))).astype(np.int16)
        with wave.open(path, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(48000)
            w.writeframes(np.repeat(x[:, None], 2, 1).tobytes())
        p = project.new(320, 180, 24.0)
        p["duration_us"] = 8 * S
        p["tracks"][:] = [{"id": "t0", "kind": "audio", "name": "A1", "clips": [
            {"id": "c0", "type": "audio", "name": "a", "start_us": 0, "duration_us": 8 * S, "source_start_us": 0,
             "media": {"path": path, "duration_us": 8 * S}}]}]
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.resize(1400, 900)
        win.show()
        win.set_project(project.link(p))
        win.set_audio_page(True)
        run_for(1.5)
        asked = []
        real = soundgraph.Engine.level_at

        def level_at(engine, channel, sample, *a):
            if channel == "t0":
                asked.append((sample, real(engine, channel, sample, *a)))
            return real(engine, channel, sample, *a)
        with mock.patch.object(soundgraph.Engine, "level_at", level_at):
            win.toggle_play()
            self.addCleanup(win.player.worker.set_playing, False)
            run_for(1.0)
            del asked[:]
            began = time.monotonic()
            run_for(2.0)
            took = time.monotonic() - began
        win.toggle_play()
        run_for(0.3)
        places = {s for s, _ in asked}
        values = {v for _, v in asked}
        self.assertGreater(len(places) / took, 36)           # (24 pictures a second; the screen: 60)
        self.assertGreater(len(values) / took, 30)
        self.assertEqual(win.heard_us(), win.playhead_us())  # (stopped: the playhead's again)


if __name__ == "__main__":
    unittest.main()
