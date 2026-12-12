"""轉成路徑 of a text uses the very font file the text is drawn with: two files of one family (a regular and a bold, or an
older copy of a font) gave the outline of whichever one Qt picked by the family's name (the user saw the thin weight on
Windows after converting bold text)."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import textlayout, vector  # noqa: E402

APP = QApplication.instance() or QApplication([])

PAIRS = [("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
         ("/usr/share/fonts/TTF/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"),
         ("/usr/share/fonts/noto/NotoSans-Regular.ttf", "/usr/share/fonts/noto/NotoSans-Bold.ttf")]
PAIR = next((p for p in PAIRS if all(os.path.exists(f) for f in p)), None)


def area(path):
    """The filled area of a path, counted on a grid (enough to tell a bold outline from a regular one)."""
    from PySide6.QtCore import QPointF
    r = path.boundingRect()
    n, hit = 0, 0
    for i in range(80):
        for j in range(40):
            n += 1
            hit += path.contains(QPointF(r.left() + (i + 0.5) * r.width() / 80, r.top() + (j + 0.5) * r.height() / 40))
    return hit / n * r.width() * r.height()


@unittest.skipUnless(PAIR, "no regular + bold pair of one family installed")
class TextToPathFont(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.regular, self.bold = (shutil.copy(f, os.path.join(self.dir, os.path.basename(f))) for f in PAIR)
        textlayout.forget()
        vector.forget_fonts()

    def spec(self, path):
        return {"content": "Hello", "font_path": path, "size": 80.0}

    def test_the_bold_file_gives_bold_outlines_after_the_regular_was_used(self):
        thin = vector.text_layers(self.spec(self.regular))[0].path          # (the family's regular file seen first)
        bold = vector.text_layers(self.spec(self.bold))[0].path
        self.assertGreater(area(bold), area(thin) * 1.15)

    def test_the_outline_covers_the_drawn_picture(self):
        p = vector.text_layers(self.spec(self.bold))[0].path.boundingRect()
        box = textlayout.render(self.spec(self.bold), 1.0).getbbox()
        self.assertAlmostEqual(p.width(), box[2] - box[0], delta=4)
        self.assertAlmostEqual(p.height(), box[3] - box[1], delta=4)


if __name__ == "__main__":
    unittest.main()
