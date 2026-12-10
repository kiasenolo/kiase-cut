"""新專案 / 新增複合片段: the 自訂大小 row (its label too) shows only when 解析度 is 自訂…."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QFormLayout  # noqa: E402

from kiasecut.ui.project_dialogs import CompoundSizeDialog, NewProjectDialog  # noqa: E402

APP = QApplication.instance() or QApplication([])


def row_shown(dlg):
    form = dlg.custom.parentWidget().findChild(QFormLayout)
    label = form.labelForField(dlg.custom)
    return dlg.custom.isVisibleTo(dlg), label.isVisibleTo(dlg)


class CustomSizeRow(unittest.TestCase):
    def check(self, dlg):
        dlg.show()
        try:
            dlg.preset.setCurrentIndex(0)
            APP.processEvents()
            self.assertEqual(row_shown(dlg), (False, False))
            dlg.preset.setCurrentIndex(dlg.preset.count() - 1)          # 自訂…
            APP.processEvents()
            self.assertEqual(row_shown(dlg), (True, True))
            dlg.preset.setCurrentIndex(0)
            APP.processEvents()
            self.assertEqual(row_shown(dlg), (False, False))
        finally:
            dlg.close()

    def test_new_project(self):
        self.check(NewProjectDialog(None, tempfile.mkdtemp(), place=False))

    def test_new_compound(self):
        self.check(CompoundSizeDialog(None, "x", 1920, 1080))


if __name__ == "__main__":
    unittest.main()
