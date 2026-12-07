"""A Library folder that cannot be made (a drive not plugged in): the window asks; 重試 looks again, 選擇其他目錄… takes the
folder chosen (and keeps it as the Library), and letting it be leaves the Library as it was (apply_library_root says False)."""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("KIASECUT_NO_WIKI_DEMOS", "1")

from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import library  # noqa: E402
from kiasecut.ui import missing_folder as mf  # noqa: E402

APP = QApplication.instance() or QApplication([])


class MissingLibrary(unittest.TestCase):
    def setUp(self):
        from kiasecut.ui.main_window import MainWindow
        self.tmp = library.norm(tempfile.mkdtemp(prefix="misslib-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        open(self.tmp + "/file", "w").close()               # a file where a folder is wanted: makedirs fails
        self.win = MainWindow()
        self.addCleanup(self.win.close)
        self.old = self.win.ulib.root

    def test_ignore_keeps_the_library(self):
        with mock.patch.object(mf, "ask_missing_folder", return_value=(mf.IGNORE, "")) as ask:
            self.assertFalse(self.win.apply_library_root(self.tmp + "/file/Library"))
        self.assertEqual(ask.call_count, 1)
        self.assertEqual(self.win.ulib.root, self.old)

    def test_other_becomes_the_library(self):
        new = self.tmp + "/elsewhere"
        with mock.patch.object(mf, "ask_missing_folder", return_value=(mf.OTHER, new)):
            self.assertTrue(self.win.apply_library_root(self.tmp + "/file/Library"))
        self.assertEqual(self.win.ulib.root, new)
        self.assertEqual(library.norm(str(self.win.settings().value("library_dir"))), new)

    def test_retry_after_the_folder_appears(self):
        bad = self.tmp + "/gone/sub"
        os.makedirs(self.tmp + "/gone")
        shutil.rmtree(self.tmp + "/gone")
        open(self.tmp + "/gone", "w").close()

        def ask(*a):
            os.remove(self.tmp + "/gone")                  # "plugged in" while the question is up
            return mf.RETRY, ""
        with mock.patch.object(mf, "ask_missing_folder", side_effect=ask) as asked:
            self.assertTrue(self.win.apply_library_root(bad))
        self.assertEqual(asked.call_count, 1)
        self.assertEqual(self.win.ulib.root, bad)


if __name__ == "__main__":
    unittest.main()
