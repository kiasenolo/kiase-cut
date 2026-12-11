"""branchdrag.py's filter sees every press of the program: one on a QWindow (not a widget) is let through without an error."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QMouseEvent, QWindow  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut.ui import branchdrag  # noqa: E402

APP = QApplication.instance() or QApplication([])


class PressOnAWindow(unittest.TestCase):
    def test_a_window_is_not_a_tree(self):
        e = QMouseEvent(QEvent.MouseButtonPress, QPointF(1, 1), QPointF(1, 1), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        self.assertFalse(branchdrag._event(QWindow(), e))
        self.assertIsNone(branchdrag.tree_of(QWindow()))


if __name__ == "__main__":
    unittest.main()
