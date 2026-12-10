"""Qt's own texts (standard buttons with no text set by the program) follow the interface's
language: qtlang.install puts Qt's qtbase_zh_TW.qm on for 繁體中文, nothing for English."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QDialogButtonBox, QMessageBox  # noqa: E402

from kiasecut.ui import qtlang  # noqa: E402

APP = QApplication.instance() or QApplication([])


def texts():
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    mb = QMessageBox()
    mb.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
    return (bb.button(QDialogButtonBox.Ok).text(), bb.button(QDialogButtonBox.Cancel).text(),
            mb.button(QMessageBox.Yes).text().replace("&", ""), mb.button(QMessageBox.No).text().replace("&", ""))


class QtLanguage(unittest.TestCase):
    def tearDown(self):
        qtlang.install(APP, "en")

    def test_chinese_buttons(self):
        if not qtlang.install(APP, "zh_TW"):
            self.skipTest("no qtbase_zh_TW.qm with this Qt")
        ok, cancel, yes, no = texts()
        self.assertEqual((ok, cancel), ("確定", "取消"))
        self.assertTrue(yes.startswith("是") and no.startswith("否"), (yes, no))

    def test_english_stays_english_and_switching_back_removes_it(self):
        qtlang.install(APP, "zh_TW")
        self.assertFalse(qtlang.install(APP, "en"))
        self.assertEqual(texts()[:2], ("OK", "Cancel"))

    def test_a_text_set_by_the_program_wins(self):
        qtlang.install(APP, "zh_TW")
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("匯出")
        self.assertEqual(bb.button(QDialogButtonBox.Ok).text(), "匯出")

    def test_the_file_is_found_inside_pyside6_too(self):
        # (Windows and Android builds: QLibraryInfo may not point at the package's own folder)
        import PySide6
        base = os.path.dirname(os.path.abspath(PySide6.__file__))
        self.assertIn(os.path.join(base, "Qt", "translations"), qtlang.folders())
        self.assertIn(os.path.join(base, "translations"), qtlang.folders())


if __name__ == "__main__":
    unittest.main()
