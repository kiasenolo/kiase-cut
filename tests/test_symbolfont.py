"""Android's symbol font is loaded from a file that has the signs the interface writes (ui/symbolfont.py)."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut.ui import symbolfont  # noqa: E402

APP = QApplication.instance() or QApplication([])


class SymbolFontTests(unittest.TestCase):
    def test_no_such_font(self):
        folder = tempfile.mkdtemp()
        self.assertEqual(symbolfont.files(folder), [])
        self.assertEqual(symbolfont.install(folder), [])

    def test_a_file_that_is_no_font_is_left_out(self):
        folder = tempfile.mkdtemp()
        with open(os.path.join(folder, "NotoSansSymbols-Broken.ttf"), "wb") as f:
            f.write(b"not a font")
        self.assertEqual(symbolfont.files(folder), [])

    def test_the_family_gets_a_name_of_its_own(self):
        self.assertEqual(len(symbolfont.OWN_NAME), len(symbolfont.SYSTEM_NAME))       # (nothing in the file may move)
        data = b"head" + symbolfont.SYSTEM_NAME.encode("utf-16-be") + b"tail"
        self.assertEqual(symbolfont.renamed(data), b"head" + symbolfont.OWN_NAME.encode("utf-16-be") + b"tail")


if __name__ == "__main__":
    unittest.main()
