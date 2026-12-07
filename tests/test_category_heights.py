"""The VFX tab's categories (and 內建素材's lists) are as tall as their items, so nothing scrolls inside them: the page
(one scroll area) takes the wheel. Measured with the program's own style sheet, in grid and list mode."""
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("KIASECUT_NO_WIKI_DEMOS", "1")

from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QIcon, QPixmap, QWheelEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QListWidgetItem  # noqa: E402

from kiasecut.ui import look  # noqa: E402
from kiasecut.ui.assets_panel import AssetList  # noqa: E402
from kiasecut.ui.vfx_panel import VfxPanel  # noqa: E402

APP = QApplication.instance() or QApplication([])
look.apply(APP)


def wait(s=0.4):
    end = time.monotonic() + s
    while time.monotonic() < end:
        APP.processEvents()
        time.sleep(0.01)


class Heights(unittest.TestCase):
    @staticmethod
    def other_mode(lst):
        from PySide6.QtCore import QSize
        from PySide6.QtWidgets import QListView
        grid = lst.viewMode() == QListView.IconMode
        lst.setViewMode(QListView.ListMode if grid else QListView.IconMode)
        lst.setGridSize(QSize() if grid else QSize(114, 88))
        lst.doItemsLayout()
        lst.fit()                                           # (list_toggle does this)

    def check(self, lists):
        for lst in lists:
            if lst.isHidden():
                continue
            self.assertEqual(lst.verticalScrollBar().maximum(), 0, (lst.count(), lst.height(), lst.contentsSize()))
            self.assertLessEqual(lst.height(), lst.contentsSize().height() + 6)        # (and not roomier than that)

    def test_vfx_categories(self):
        p = VfxPanel()
        self.addCleanup(p.close)
        p.resize(420, 800)
        p.show()
        wait(1.0)
        lists = [lst for _h, lst in p.cats]
        self.assertGreater(len(lists), 3)
        self.check(lists)
        for lst in lists:                                   # the other mode
            self.other_mode(lst)
        wait(0.6)
        self.check(lists)
        p.resize(700, 800)
        wait(0.6)
        self.check(lists)
        p.search.setText("a")                               # fewer items shown
        wait(0.6)
        self.check(lists)

    def test_the_wheel_is_not_taken_by_a_category(self):
        p = VfxPanel()
        self.addCleanup(p.close)
        p.resize(420, 800)
        p.show()
        wait(0.6)
        lst = p.cats[-1][1]
        pos = QPointF(10, 10)
        e = QWheelEvent(pos, lst.viewport().mapToGlobal(pos.toPoint()).toPointF(), QPoint(0, 0), QPoint(0, -120),
                        Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
        e.accept()
        lst.wheelEvent(e)
        self.assertFalse(e.isAccepted())                    # (so it goes on to the page)

    def test_assets_list_grows_with_its_items(self):
        lst = AssetList(None)
        self.addCleanup(lst.close)
        lst.resize(400, 100)
        lst.show()
        pix = QIcon(QPixmap(96, 54))
        for i in range(14):
            lst.addItem(QListWidgetItem(pix, f"item {i}"))
        wait(0.6)
        self.check([lst])
        tall = lst.height()
        self.other_mode(lst)
        wait(0.6)
        self.check([lst])
        self.assertGreater(tall, 100)


if __name__ == "__main__":
    unittest.main()
