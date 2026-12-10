"""Every number box - Qt's own QSpinBox / QDoubleSpinBox in the dialogs too - changes by a drag up / down (ui/spindrag.py), by Ctrl +
the wheel, and by the wheel alone while it is being typed in (ui/ctrlwheel.py): the 自訂大小 boxes of 新增複合片段 / 解析度… and 新專案."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QEvent, QPoint, QPointF, QSettings, Qt  # noqa: E402
QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, tempfile.mkdtemp())
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tempfile.mkdtemp())
from PySide6.QtGui import QMouseEvent, QWheelEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QDoubleSpinBox, QVBoxLayout, QWidget  # noqa: E402

from kiasecut.ui import ctrlwheel, spindrag  # noqa: E402
from kiasecut.ui.inspector import SpinBox  # noqa: E402
from kiasecut.ui.project_dialogs import CompoundSizeDialog, NewProjectDialog  # noqa: E402

APP = QApplication.instance() or QApplication([])


def wheel_on(w, delta, mods=Qt.NoModifier):
    le = w.lineEdit()
    at = QPointF(le.width() / 2, le.height() / 2)
    QApplication.sendEvent(le, QWheelEvent(at, le.mapToGlobal(at), QPoint(0, 0), QPoint(0, delta), Qt.NoButton, mods,
                                           Qt.NoScrollPhase, False))


def mouse(le, kind, at, buttons, mods=Qt.NoModifier):
    button = Qt.NoButton if kind == QEvent.MouseMove else Qt.LeftButton
    QApplication.sendEvent(le, QMouseEvent(kind, at, le.mapToGlobal(at), button, buttons, mods))


def drag(w, dx, dy, mods=Qt.NoModifier):
    """Press on w's field, move (dx, dy) px in small moves (dy up positive), let go."""
    le = w.lineEdit()
    start = QPointF(le.width() / 2, le.height() / 2)
    mouse(le, QEvent.MouseButtonPress, start, Qt.LeftButton, mods)
    n = 10
    for i in range(1, n + 1):
        mouse(le, QEvent.MouseMove, start + QPointF(dx * i / n, -dy * i / n), Qt.LeftButton, mods)
    mouse(le, QEvent.MouseButtonRelease, start + QPointF(dx, -dy), Qt.NoButton, mods)
    APP.processEvents()


class SpinDragTests(unittest.TestCase):
    def setUp(self):
        ctrlwheel.install()
        spindrag.install()
        self.dlg = CompoundSizeDialog(None, "x", 1920, 1080, current=(1920, 1080))
        self.dlg.preset.setCurrentIndex(self.dlg.preset.count() - 1)          # 自訂…: the size boxes show
        self.dlg.show()
        APP.processEvents()
        self.w = self.dlg.cw

    def tearDown(self):
        self.dlg.close()
        self.dlg.deleteLater()
        APP.processEvents()

    def test_a_drag_up_or_down_changes_the_size(self):
        drag(self.w, 0, 20)                                  # a step per 2 px
        self.assertEqual(self.w.value(), 1930)
        drag(self.w, 0, -40)
        self.assertEqual(self.w.value(), 1910)
        drag(self.w, 0, 20, Qt.ControlModifier)              # Ctrl: ten steps
        self.assertEqual(self.w.value(), 2010)

    def test_a_sideways_drag_or_a_click_leaves_it(self):
        drag(self.w, 40, 2)
        drag(self.w, 0, 0)
        self.assertEqual(self.w.value(), 1920)

    def test_a_drag_reports_the_edit_as_finished(self):
        done = []
        self.w.editingFinished.connect(lambda: done.append(self.w.value()))
        drag(self.w, 0, 10)
        self.assertEqual(done[-1:], [1925])

    def test_ctrl_wheel_changes_it_without_the_focus(self):
        self.dlg.name.setFocus()
        APP.processEvents()
        wheel_on(self.w, 120, Qt.ControlModifier)
        self.assertEqual(self.w.value(), 1921)
        wheel_on(self.w, 120)                                # the wheel alone: not this box's
        self.assertEqual(self.w.value(), 1921)

    def test_the_wheel_alone_changes_it_while_it_is_typed_in(self):
        self.dlg.activateWindow()
        self.w.setFocus()
        APP.processEvents()
        if QApplication.focusWidget() not in (self.w, self.w.lineEdit()):
            self.skipTest("no focus on this platform")
        wheel_on(self.w, 240)
        self.assertEqual(self.w.value(), 1922)
        wheel_on(self.w, -120)
        self.assertEqual(self.w.value(), 1921)

    def test_the_new_project_boxes_step_by_their_own_step(self):
        dlg = NewProjectDialog(None, tempfile.mkdtemp(), place=False)
        dlg.preset.setCurrentIndex(dlg.preset.count() - 1)
        dlg.show()
        APP.processEvents()
        try:
            v = dlg.ch.value()
            drag(dlg.ch, 0, 10)                              # 5 steps of 2
            self.assertEqual(dlg.ch.value(), v + 10)
        finally:
            dlg.close()


class OtherBoxesTests(unittest.TestCase):
    def setUp(self):
        spindrag.install()
        self.host = QWidget()
        lay = QVBoxLayout(self.host)
        self.dbl, self.panel = QDoubleSpinBox(), SpinBox()
        for w in (self.dbl, self.panel):
            w.setRange(-100, 100)
            w.setSingleStep(0.5)
            lay.addWidget(w)
        self.host.show()
        APP.processEvents()

    def tearDown(self):
        self.host.close()

    def test_a_decimal_box_and_shift_for_tenths(self):
        drag(self.dbl, 0, 20)
        self.assertAlmostEqual(self.dbl.value(), 5.0)
        drag(self.dbl, 0, 20, Qt.ShiftModifier)
        self.assertAlmostEqual(self.dbl.value(), 5.5)

    def test_the_panels_spin_box_is_moved_once_not_twice(self):
        drag(self.panel, 0, 20)
        self.assertAlmostEqual(self.panel.value(), 5.0)

    def test_a_disabled_box_is_left(self):
        self.dbl.setEnabled(False)
        drag(self.dbl, 0, 20)
        self.assertEqual(self.dbl.value(), 0)


if __name__ == "__main__":
    unittest.main()
