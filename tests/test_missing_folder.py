import os
import tempfile
import unittest
from unittest import mock

from PySide6.QtWidgets import QApplication

from kiasecut.ui import missing_folder as mf

app = QApplication.instance() or QApplication([])


def failing_until(good, calls):
    def attempt(p):
        calls.append(p)
        if p not in good:
            raise OSError(3, "gone")
    return attempt


class MissingFolderTest(unittest.TestCase):
    def test_works_first_time_asks_nothing(self):
        with mock.patch.object(mf, "ask_missing_folder", side_effect=AssertionError):
            self.assertEqual(mf.settle(None, "x", "/a", lambda p: None), "/a")

    def test_ignore_gives_none(self):
        with mock.patch.object(mf, "ask_missing_folder", return_value=(mf.IGNORE, "")) as ask:
            self.assertIsNone(mf.settle(None, "x", "/a", failing_until(set(), [])))
        self.assertEqual(ask.call_count, 1)

    def test_retry_loops_until_the_folder_is_back(self):
        calls = []

        def attempt(p):
            calls.append(p)
            if len(calls) < 3:
                raise OSError(3, "gone")
        with mock.patch.object(mf, "ask_missing_folder", return_value=(mf.RETRY, "")) as asked:
            self.assertEqual(mf.settle(None, "x", "/a", attempt), "/a")
        self.assertEqual(asked.call_count, 2)
        self.assertEqual(calls, ["/a", "/a", "/a"])

    def test_other_uses_the_chosen_folder(self):
        calls = []
        with mock.patch.object(mf, "ask_missing_folder", return_value=(mf.OTHER, "/b")):
            self.assertEqual(mf.settle(None, "x", "/a", failing_until({"/b"}, calls)), "/b")
        self.assertEqual(calls, ["/a", "/b"])

    def test_hanging_check_times_out(self):
        import threading
        ev = threading.Event()
        with mock.patch.object(mf, "QUICK", 0.1), \
                mock.patch.object(mf, "ask_missing_folder", return_value=(mf.IGNORE, "")):
            self.assertIsNone(mf.settle(None, "x", "/a", lambda p: ev.wait(5)))
        ev.set()

    def click(self, text):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QMessageBox

        def go():
            box = app.activeModalWidget()
            self.assertIsInstance(box, QMessageBox)
            self.assertIn("SSH", box.text())
            [b for b in box.buttons() if b.text() == text][0].click()
        QTimer.singleShot(200, go)

    def test_dialog_buttons(self):
        from kiasecut.i18n import tr
        self.click(tr("重試"))
        self.assertEqual(mf.ask_missing_folder(None, "x", "/a", "e"), (mf.RETRY, ""))
        self.click(tr("略過"))
        self.assertEqual(mf.ask_missing_folder(None, "x", "/a", "e"), (mf.IGNORE, ""))
        self.click(tr("選擇其他目錄…"))
        with mock.patch.object(mf.QFileDialog, "getExistingDirectory", return_value="/z"):
            self.assertEqual(mf.ask_missing_folder(None, "x", "/a", "e"), (mf.OTHER, "/z"))
        self.click(tr("選擇其他目錄…"))
        with mock.patch.object(mf.QFileDialog, "getExistingDirectory", return_value=""):
            self.assertEqual(mf.ask_missing_folder(None, "x", "/a", "e"), (mf.IGNORE, ""))


if __name__ == "__main__":
    unittest.main()
