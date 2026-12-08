"""The text pictures a frame uses stay in the renderer's cache even when together they are over TEXT_CACHE_BYTES:
two big titles took turns pushing each other out and both were drawn again every frame."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import render, textlayout  # noqa: E402

app = QApplication.instance() or QApplication([])


def spec(words):
    return {"content": words, "size": 10.0, "color": [1, 1, 1]}


class TextCache(unittest.TestCase):
    def setUp(self):
        self.r = render.Renderer()
        self.drawn = []
        draw = textlayout.render

        def counted(s, *a, **k):
            self.drawn.append(s["content"])
            return draw(s, *a, **k)

        patches = [mock.patch.object(textlayout, "render", counted),
                   mock.patch.object(render, "TEXT_CACHE_BYTES", 1000)]      # (less than any one picture)
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def frame(self, *words):
        self.r.begin({"tracks": []})
        for w in words:
            self.r.text(spec(w), 2.0, 1080)

    def test_the_frames_texts_are_kept_over_the_limit(self):
        self.frame("KIASE", "CUT")
        self.frame("KIASE", "CUT")
        self.frame("KIASE", "CUT")
        self.assertEqual(self.drawn, ["KIASE", "CUT"])
        self.assertEqual(len(self.r.texts), 2)

    def test_what_an_earlier_frame_used_still_goes(self):
        self.frame("KIASE", "CUT")
        self.frame("OTHER")
        self.assertEqual(len(self.r.texts), 1)
        self.assertEqual(self.r.text_bytes, next(iter(self.r.texts.values())).sizeInBytes())
        self.frame("KIASE")
        self.assertEqual(self.drawn, ["KIASE", "CUT", "OTHER", "KIASE"])


if __name__ == "__main__":
    unittest.main()
