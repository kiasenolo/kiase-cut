"""Android's wheel events come without the keys held: ui/wheelkeys.py makes them again with the keys Android saw."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from kiasecut import androidkeys  # noqa: E402
from kiasecut.ui import wheelkeys  # noqa: E402

APP = QApplication.instance() or QApplication([])


class Seen(QWidget):
    def __init__(self):
        super().__init__()
        self.got = []

    def wheelEvent(self, e):
        self.got.append((e.modifiers(), e.angleDelta().y()))
        e.accept()


class WheelKeysTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        wheelkeys.install()

    def turn(self, meta):
        w = Seen()
        w.resize(200, 200)
        w.show()
        APP.processEvents()
        e = QWheelEvent(QPointF(50, 50), QPointF(w.mapToGlobal(QPoint(50, 50))), QPoint(), QPoint(0, 120), Qt.NoButton,
                        Qt.NoModifier, Qt.NoScrollPhase, False)
        with mock.patch.object(androidkeys, "meta_state", return_value=meta):
            QApplication.sendEvent(w.windowHandle(), e)
        w.close()
        return w.got

    def test_bits(self):
        self.assertEqual(wheelkeys.modifiers(0), Qt.NoModifier)
        self.assertEqual(wheelkeys.modifiers(0x3000), Qt.ControlModifier)          # (left Ctrl: its side's bit too)
        self.assertEqual(wheelkeys.modifiers(0x41 | 0x12), Qt.ShiftModifier | Qt.AltModifier)
        self.assertEqual(wheelkeys.modifiers(0x100000), Qt.NoModifier)             # (CapsLock is not a held key)

    def test_nothing_held(self):
        self.assertEqual(self.turn(0), [(Qt.NoModifier, 120)])

    def test_held_keys_reach_the_widget_once(self):
        self.assertEqual(self.turn(androidkeys.META_CTRL_ON), [(Qt.ControlModifier, 120)])
        self.assertEqual(self.turn(androidkeys.META_SHIFT_ON), [(Qt.ShiftModifier, 120)])


if __name__ == "__main__":
    unittest.main()
