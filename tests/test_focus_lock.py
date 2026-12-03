"""Focus follows the mouse, but not away from a field being typed in: Esc or a click outside leaves it."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QEnterEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (QApplication, QDockWidget, QGraphicsProxyWidget, QGraphicsScene, QGraphicsView,  # noqa: E402
                               QLabel, QLineEdit, QPlainTextEdit, QVBoxLayout, QWidget)

from kiasecut.ui import escapekey  # noqa: E402
from kiasecut.ui.main_window import MainWindow  # noqa: E402

APP = QApplication.instance() or QApplication([])
escapekey.install()


class FocusLockTest(unittest.TestCase):
    def setUp(self):
        self.win = MainWindow()
        self.addCleanup(self.win.close)
        self.win.resize(1400, 900)
        self.panel = QWidget()
        lay = QVBoxLayout(self.panel)
        self.line, self.label = QLineEdit("abc"), QLabel("empty space")
        lay.addWidget(self.line)
        lay.addWidget(self.label)
        self.dock = QDockWidget("t", self.win)
        self.dock.setWidget(self.panel)
        self.win.addDockWidget(Qt.RightDockWidgetArea, self.dock)
        self.win.show()
        self.win.activateWindow()
        QTest.qWait(200)
        self.line.setFocus()
        QTest.qWait(20)
        self.assertIs(QApplication.focusWidget(), self.line)

    def enter(self, w):
        p = QPointF(w.rect().center())
        QApplication.sendEvent(w, QEnterEvent(p, p, QPointF(w.mapToGlobal(w.rect().center()))))
        QTest.qWait(20)

    def test_the_mouse_over_another_panel_leaves_the_focus_in_the_field(self):
        self.enter(self.win.timeline)
        self.enter(self.win.preview)
        self.assertIs(QApplication.focusWidget(), self.line)
        QTest.keyClicks(QApplication.focusWidget(), " x")
        self.assertEqual(self.line.text(), "abc x")

    def test_esc_leaves_the_field_and_the_mouse_moves_the_focus_again(self):
        QTest.keyClick(self.line, Qt.Key_Escape)
        QTest.qWait(80)
        self.assertIsNot(QApplication.focusWidget(), self.line)
        self.enter(self.win.timeline)
        self.assertIs(QApplication.focusWidget(), self.win.timeline)

    def test_a_click_in_the_field_keeps_it(self):
        QTest.mouseClick(self.line, Qt.LeftButton)
        self.assertIs(QApplication.focusWidget(), self.line)

    def test_a_click_on_something_that_takes_no_focus_leaves_the_field(self):
        QTest.mouseClick(self.label, Qt.LeftButton)
        QTest.qWait(30)
        self.assertIsNot(QApplication.focusWidget(), self.line)

    def test_a_click_on_the_menu_bar_keeps_it(self):
        bar = self.win.menuBar()
        QTest.mouseClick(bar, Qt.LeftButton, pos=QPoint(bar.width() - 3, bar.height() // 2))      # (past the last title)
        QTest.qWait(30)
        self.assertIs(QApplication.focusWidget(), self.line)

    def test_words_in_a_graphics_view_count_as_typing(self):
        scene = QGraphicsScene()
        view = QGraphicsView(scene, self.panel)
        self.panel.layout().addWidget(view)
        words = QPlainTextEdit()
        proxy = QGraphicsProxyWidget()
        proxy.setWidget(words)
        scene.addItem(proxy)
        view.show()
        view.setFocus()
        proxy.setFocus()
        words.setFocus()
        QTest.qWait(40)
        self.assertIs(escapekey.typing(), view)
        self.enter(self.win.timeline)
        self.assertIs(QApplication.focusWidget(), view)


if __name__ == "__main__":
    unittest.main()
