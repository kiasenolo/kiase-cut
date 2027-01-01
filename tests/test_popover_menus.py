"""A menu opened from inside a small panel (ui/inplace.py: Overlay - 播放設定, the colour picker) reaches out of it: a press or the wheel there is the
menu's. Taken for a click outside the panel, it closed the panel and what was pressed was not chosen."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tests  # noqa: E402,F401
from PySide6.QtCore import QPoint, QPointF, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton, QVBoxLayout, QWidget  # noqa: E402

from kiasecut.ui import bigcombo, popover, winmenu  # noqa: E402

APP = QApplication.instance() or QApplication([])


class PopoverMenuTests(unittest.TestCase):
    def setUp(self):
        self.win = QWidget()
        self.win.resize(500, 600)
        self.button = QPushButton("播放設定", self.win)
        self.button.move(20, 20)
        self.win.show()
        self.addCleanup(self.win.deleteLater)
        self.panel = QWidget()
        self.box = winmenu.Combo()
        QVBoxLayout(self.panel).addWidget(self.box)

    def opened(self, items, then):
        """The popover with the combo box's list open, and then(popover) done to it."""
        self.box.addItems(items)
        self.pop = pop = popover.Popover(self.button, content=self.panel)
        pop.place(self.button, self.button.rect())
        said = []

        def go():
            try:
                QTest.qWait(350)                                  # (it has come up)
                then(pop)
            except BaseException as exc:
                said.append(exc)
            finally:
                pop.finish(False)
        QTimer.singleShot(0, go)
        pop.run(self.box)
        if said:
            raise said[0]

    def outside(self, widget, p):
        """p of widget, on the screen: outside the popover."""
        g = widget.mapToGlobal(p)
        self.assertFalse(self.pop.rect().contains(self.pop.mapFromGlobal(g)))
        return g

    def test_an_item_outside_the_panel_is_chosen(self):
        def then(pop):
            winmenu.open_combo(self.box)
            QTest.qWait(350)
            menu = winmenu._session.panels[0]
            at = QPoint(40, menu.rows[7].y + menu.rows[7].h // 2)
            self.outside(menu, at)
            QTest.mouseClick(menu, Qt.LeftButton, Qt.NoModifier, at)
            QTest.qWait(150)
            self.assertEqual(self.box.currentText(), "4×")
            self.assertFalse(pop._done)                            # (the panel stays, as after an item inside it)
            QTest.mouseClick(self.win, Qt.LeftButton, Qt.NoModifier, QPoint(480, 590))
            self.assertTrue(pop._done)                             # (a click outside both closes it as ever)
        self.opened(["0.25×", "0.5×", "0.75×", "1×", "1.25×", "1.5×", "2×", "4×"], then)

    def test_a_click_outside_the_menu_closes_the_menu_first(self):
        def then(pop):
            winmenu.open_combo(self.box)
            QTest.qWait(350)
            QTest.mouseClick(self.win, Qt.LeftButton, Qt.NoModifier, QPoint(480, 590))
            self.assertEqual((winmenu._session, pop._done, self.box.currentIndex()), (None, False, 0))
        self.opened([str(i) for i in range(8)], then)

    def test_the_long_list(self):
        """One with a search box (the fonts): a row outside the panel, and the wheel there."""
        def then(pop):
            lst = bigcombo.Popup(self.box)
            QTest.qWait(350)
            view = lst.list.viewport()
            at = lst.list.visualItemRect(lst.list.item(9)).center()
            g = self.outside(view, at)
            QApplication.sendEvent(view, QWheelEvent(QPointF(at), QPointF(g), QPoint(), QPoint(0, -120), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))
            self.assertFalse(pop._done)
            row = lst.list.indexAt(at).row()
            QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, at)
            QTest.qWait(150)
            self.assertEqual((self.box.currentIndex(), pop._done), (row, False))
        self.opened([f"字體 {i}" for i in range(60)], then)


if __name__ == "__main__":
    unittest.main()
