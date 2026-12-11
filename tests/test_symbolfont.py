"""The program's symbol font has every sign the interface writes; it and Android's spare are loaded (ui/symbolfont.py)."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from PySide6.QtGui import QRawFont  # noqa: E402

from kiasecut.ui import symbolfont  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import make_symbol_font  # noqa: E402

APP = QApplication.instance() or QApplication([])


class SymbolFontTests(unittest.TestCase):
    def test_no_such_font(self):
        folder = tempfile.mkdtemp()
        self.assertEqual(symbolfont.files(folder), [])
        self.assertEqual(symbolfont.install(folder, bundled=None), [])

    def test_the_programs_font_is_loaded_under_its_own_name(self):
        self.assertTrue(os.path.isfile(symbolfont.BUNDLED))
        self.assertIn(symbolfont.FAMILY, symbolfont.install(tempfile.mkdtemp()))

    def test_every_sign_the_interface_writes_is_in_the_font(self):
        """A sign added to a string and not in the font: run tools/make_symbol_font.py again."""
        font = QRawFont(symbolfont.BUNDLED, 16)
        self.assertTrue(font.isValid())
        signs = make_symbol_font.ui_signs()
        self.assertIn("▸", signs)                                              # (編輯 ▸ 波紋刪除: a box on Android)
        missing = {ch: where for ch, where in signs.items() if not font.supportsCharacter(ord(ch))}
        self.assertEqual(missing, {})

    def test_a_line_with_a_sign_is_no_taller(self):
        font = QRawFont(symbolfont.BUNDLED, 100)                  # (Noto Sans' 1.069 / 0.293 em, not Symbols' 1.48)
        self.assertLessEqual(font.ascent(), 107.5)
        self.assertLessEqual(font.descent(), 30)

    def test_ordinary_text_and_emoji_are_left_to_the_systems_fonts(self):
        for ch in "a>é×—…中，。🎬":
            self.assertTrue(make_symbol_font.is_text(ch), ch)
        for ch in "▸✎✕⌫↺⧉":
            self.assertFalse(make_symbol_font.is_text(ch), ch)

    def test_android_names_the_symbol_font_in_the_style_sheets_font_list(self):
        from kiasecut.ui import look
        sheet = look.STYLE
        self.assertIn("'Noto Sans CJK TC', sans-serif", sheet)
        self.assertEqual(symbolfont.with_symbols(sheet, android=False), sheet)                 # (the desktop: as it was)
        self.assertIn(f"'Noto Sans CJK TC', '{symbolfont.FAMILY}', ", symbolfont.with_symbols(sheet, android=True))
        self.assertNotIn(symbolfont.FAMILY, look.style_sheet())                              # (here: not Android)

    def test_the_spare_gets_a_name_other_than_the_programs_font(self):
        self.assertNotEqual(symbolfont.OWN_NAME, symbolfont.FAMILY)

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
