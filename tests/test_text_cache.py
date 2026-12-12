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
        self.assertEqual(self.r.text_bytes, next(iter(self.r.texts.values()))[0].sizeInBytes())
        self.frame("KIASE")
        self.assertEqual(self.drawn, ["KIASE", "CUT", "OTHER", "KIASE"])


class TextPart(unittest.TestCase):
    """Renderer.text_part: only the drawn part of a text picture is kept, with where it lies in the whole."""

    def test_the_part_is_the_whole_pictures_drawn_part(self):
        from PySide6.QtCore import QPoint
        r = render.Renderer()
        r.begin({"tracks": []})
        s = dict(spec("KIASE"), italic_deg=14.0)
        whole = r.text(s, 3.0, 1080)
        part, size, (x, y) = r.text_part(s, 3.0, 1080)
        self.assertEqual(size, (whole.width(), whole.height()))
        self.assertLess(part.width() * part.height(), 0.6 * whole.width() * whole.height())     # (most of it was empty)
        self.assertEqual(part, whole.copy(x, y, part.width(), part.height()))
        back = whole.copy()
        back.fill(0)
        from PySide6.QtGui import QPainter
        p = QPainter(back)
        p.drawImage(QPoint(x, y), part)
        p.end()
        self.assertEqual(back, whole)                                    # (nothing drawn was left out)

    def test_the_rect_puts_the_part_where_it_was(self):
        r = render.Renderer()
        r.begin({"tracks": []})
        s = spec("KIASE")
        whole = r.text(s, 2.0, 1080)
        pic, bw, bh, rect = r.text_rects(s, 2.0, 1080, 1.5)
        self.assertAlmostEqual(bw, whole.width() / 2.0 * 1.5)
        self.assertAlmostEqual(bh, whole.height() / 2.0 * 1.5)
        _part, _size, (x, y) = r.text_part(s, 2.0, 1080)
        self.assertAlmostEqual(rect.left(), -bw / 2 + x * 0.75)
        self.assertAlmostEqual(rect.top(), -bh / 2 + y * 0.75)
        self.assertAlmostEqual(rect.width(), pic.width() * 0.75)

    def test_no_words_still_gives_a_picture(self):
        r = render.Renderer()
        r.begin({"tracks": []})
        pic, bw, bh, rect = r.text_rects(spec(""), 2.0, 1080, 1.0)
        self.assertFalse(pic.isNull())
        self.assertGreater(bw, 0)


class Slant(unittest.TestCase):
    """textlayout._sheared is PIL's bicubic affine transform for a slant, a row at a time."""

    def test_as_pil_does_it(self):
        import math

        import numpy as np
        from PIL import Image, ImageDraw
        im = Image.new("RGBA", (400, 120), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse((30, 20, 150, 100), fill=(255, 200, 40, 255))
        d.polygon([(200, 100), (260, 15), (330, 100)], fill=(20, 200, 240, 128))
        d.line((10, 110, 390, 12), fill=(255, 255, 255, 255), width=3)
        for deg in (14.0, -20.0, 3.0):
            shear = math.tan(math.radians(deg))
            ow, off = 470, -35.3 - (shear * 120 if shear > 0 else 0)
            want = im.transform((ow, 120), Image.AFFINE, (1, shear, off, 0, 1, 0), resample=Image.BICUBIC)
            got = textlayout._sheared(im, shear, ow, off)
            self.assertEqual(want.tobytes(), got.tobytes(), deg)          # (the very same picture)
            self.assertGreater(int(np.asarray(want)[..., 3].sum()), 100000)   # (something was there to compare)
        edge = im.crop((30, 20, 150, 100))                               # (drawn right up to its edges: PIL repeats the edge)
        shear = math.tan(math.radians(14.0))
        want = edge.transform((160, 80), Image.AFFINE, (1, shear, -25.5, 0, 1, 0), resample=Image.BICUBIC)
        self.assertEqual(want.tobytes(), textlayout._sheared(edge, shear, 160, -25.5).tobytes())


if __name__ == "__main__":
    unittest.main()
