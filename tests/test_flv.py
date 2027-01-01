"""An FLV from its beginning (OBS records them): sent to 0 in one (-ss 0) ffmpeg goes to its second key frame, so a clip from the beginning stood on
a later picture all the way, and its sound was missing up to there - in the preview, the export and a preview proxy, without a word."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tests  # noqa: E402,F401
import numpy as np  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from kiasecut import build, gpu, project, proxies, renderexport, videoreader  # noqa: E402
from kiasecut.build import find_ffmpeg  # noqa: E402

APP = QGuiApplication.instance() or QGuiApplication([])
S = 1_000_000
W, H, FPS = 64, 36, 30


@unittest.skipUnless(find_ffmpeg(), "no ffmpeg")
class FlvTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.addClassCleanup(shutil.rmtree, cls.dir, ignore_errors=True)
        source = ["-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:r={FPS}:d=3,geq=lum='16+2*N':cb=128:cr=128", "-f", "lavfi", "-i", "sine=440:d=3"]
        kinds = {"h264.flv": ["-c:v", "libx264", "-preset", "veryfast", "-bf", "2", "-g", "60", "-crf", "8", "-pix_fmt", "yuv420p", "-c:a", "aac"],
                 "flv1.flv": ["-c:v", "flv1", "-g", "30", "-q:v", "2", "-c:a", "libmp3lame", "-ar", "44100"]}
        for name, args in kinds.items():
            subprocess.run([find_ffmpeg(), "-v", "error", "-y", *source, *args, os.path.join(cls.dir, name)], check=True, timeout=60)
        cls.names = list(kinds)
        patch = mock.patch.object(gpu, "enabled", False)
        patch.start()
        cls.addClassCleanup(patch.stop)

    def near(self, grey, frame, name):
        """grey is that of the picture the file shows at `frame` (30 a second): its sound may begin a little before its first picture."""
        late = round(videoreader.info(os.path.join(self.dir, name))["late"] * FPS / S)
        self.assertLessEqual(abs(grey - 2 * max(0, frame - late) * 255 / 219), 2.2, (name, frame))

    def test_the_pictures(self):
        for name in self.names:
            for frame in (0, 1, 2, 5, 29, 31, 59, 61, 80):
                readers = videoreader.Readers()
                try:
                    img = readers.get(os.path.join(self.dir, name), round(frame * S / FPS), W, H)
                    self.assertIsNotNone(img, (name, frame))
                    self.near(img.pixelColor(W // 2, H // 2).red(), frame, name)
                finally:
                    readers.close()

    def test_the_sound(self):
        for name in self.names:
            path = os.path.join(self.dir, name)
            r = subprocess.run([find_ffmpeg(), "-v", "error", *build.sound_input(path, 0, 0.0, 1.0), "-ac", "1", "-ar", "48000", "-f", "s16le", "-"],
                               capture_output=True, check=True, timeout=60)
            pcm = np.frombuffer(r.stdout, np.int16).astype(float)
            self.assertAlmostEqual(len(pcm), 48000, delta=100, msg=name)
            loud = [np.abs(pcm[a:a + 4800]).max() for a in range(4800, 48000 - 4800, 4800)]
            self.assertGreater(min(loud), 1000, name)

    def test_an_export(self):
        for name in self.names:
            path = os.path.join(self.dir, name).replace("\\", "/")
            p = project.new(W, H, FPS)
            p["tracks"] = [{"id": "t", "kind": "video", "name": "v", "clips": [
                {"id": "c", "type": "video", "name": "c", "start_us": 0, "duration_us": 2 * S, "source_start_us": 0, "volume": 1.0,
                 "media": {"path": path, "width": W, "height": H, "duration_us": 3 * S, "has_audio": True},
                 "transform": {"x": 0.0, "y": 0.0, "scale": 1.0, "rotation": 0.0, "opacity": 1.0}}]}]
            project.refresh_duration(p)
            out = os.path.join(self.dir, "out.mp4")
            r = renderexport.export(project.link(p), out, (W, H), FPS, 0, 59, {"crf": 4, "preset": "ultrafast"}, cache_dir=self.dir)
            self.assertFalse(r.get("errors"), name)
            raw = subprocess.run([find_ffmpeg(), "-v", "error", "-i", out, "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
            pics = np.frombuffer(raw, np.uint8).reshape(-1, H, W)
            self.assertEqual(len(pics), 60, name)
            for frame in (0, 1, 15, 30, 59):
                self.near(float(pics[frame, H // 2, W // 2]), frame, name)

    def test_a_preview_proxy(self):
        """Its first part."""
        path = os.path.join(self.dir, "h264.flv")
        out = os.path.join(self.dir, "proxy.mp4")
        inf = videoreader.info(path)
        subprocess.run(proxies.command(path, out, inf["fps"], H, inf["matrix"], 0.0, 30, container=inf["container"]), check=True, timeout=60)
        raw = subprocess.run([find_ffmpeg(), "-v", "error", "-i", out, "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
        pics = np.frombuffer(raw, np.uint8).reshape(-1, H, W)
        for frame in (0, 1, 15, 29):
            self.near(float(pics[frame, H // 2, W // 2]), frame, "h264.flv")


if __name__ == "__main__":
    unittest.main()
