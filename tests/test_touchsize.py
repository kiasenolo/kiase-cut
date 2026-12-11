"""On Android (touch sizes on) what a finger presses is at least touchsize.MIN px; on the desktop sizes stay as they were
(ui/touchsize.py)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, QRectF, QSize  # noqa: E402
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QPushButton, QSpinBox, QTabBar, QToolButton,  # noqa: E402
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

APP = QApplication.instance() or QApplication([])

from kiasecut.ui import look, touchsize  # noqa: E402

look.apply(APP)


def built():
    """A window with the kinds of widget a finger presses, shown (so polished and laid out)."""
    w = QWidget()
    lay = QVBoxLayout(w)
    small = QPushButton()
    small.setObjectName("tool")
    small.setFixedSize(18, 18)
    keep = QPushButton()
    keep.setFixedSize(18, 18)
    keep.setProperty("touchKeep", True)             # (a panel's 浮動 / close: docks.TitleBar)
    words = QPushButton("匯入素材")
    spin = QSpinBox()
    tool = QToolButton()
    tool.setText("↺")
    box = QCheckBox("勾選")
    combo = QComboBox()
    combo.addItems(["一", "二"])
    tabs = QTabBar()
    tabs.addTab("屬性")
    tabs.addTab("效果")
    tree = QTreeWidget()
    top = QTreeWidgetItem(tree, ["上層"])
    QTreeWidgetItem(top, ["下層"])
    for x in (small, keep, words, spin, tool, box, combo, tabs, tree):
        lay.addWidget(x)
    w.resize(400, 600)
    w.show()
    APP.processEvents()
    return w, dict(small=small, keep=keep, words=words, spin=spin, tool=tool, box=box, combo=combo, tabs=tabs, tree=tree, top=top)


class TouchSizeTests(unittest.TestCase):
    def tearDown(self):
        touchsize.set_on(False)
        look.apply(APP)

    def test_desktop_sizes_are_left_alone(self):
        touchsize.set_on(False)
        w, x = built()
        self.assertEqual(x["small"].size(), QSize(18, 18))
        self.assertLess(x["tool"].height(), touchsize.MIN)
        self.assertEqual(touchsize.sheet(), "")
        self.assertNotIn("QSpinBox::up-button, QSpinBox::down-button { width: 26px", look.style_sheet())
        w.close()

    def test_on_android_every_pressed_thing_is_big_enough(self):
        touchsize.set_on(True)
        look.apply(APP)
        w, x = built()
        m = touchsize.MIN
        self.assertGreaterEqual(x["small"].width(), m)
        self.assertGreaterEqual(x["small"].height(), m)
        self.assertGreaterEqual(x["tool"].width(), m)
        self.assertGreaterEqual(x["tool"].height(), m)
        self.assertGreaterEqual(x["box"].height(), m)
        self.assertGreaterEqual(x["combo"].height(), m)
        self.assertGreaterEqual(x["spin"].height(), m)               # (as tall as a combo box beside it)
        self.assertEqual(x["keep"].size(), QSize(18, 18))            # (the user's marks: these stay the desktop's)
        self.assertLess(x["words"].height(), m)                     # (a button with words, a tab: not grown)
        self.assertLessEqual(x["tabs"].tabRect(0).height(), m)
        tree = x["tree"]
        self.assertGreaterEqual(tree.indentation(), touchsize.INDENT)
        self.assertGreaterEqual(tree.visualItemRect(x["top"]).height(), touchsize.ROW)
        self.assertIn("width: 26px", look.style_sheet())
        w.close()

    def test_a_panels_title_bar_stays_the_desktops(self):
        from kiasecut.ui.docks import TitleBar
        touchsize.set_on(True)
        self.assertEqual(TitleBar._tall(), 22)

    def test_touch_big_widgets_keep_the_first_size(self):
        touchsize.set_on(True)
        look.apply(APP)
        w = QWidget()
        lay = QVBoxLayout(w)
        b = QPushButton()
        b.setProperty("touchBig", True)
        tabs = QTabBar()
        tabs.setProperty("touchBig", True)
        tabs.addTab("時間線 1")
        lay.addWidget(b)
        lay.addWidget(tabs)
        w.show()
        APP.processEvents()
        self.assertGreaterEqual(b.height(), touchsize.BIG)
        self.assertGreaterEqual(tabs.tabRect(0).height(), touchsize.BIG)
        w.close()

    def test_words_are_bigger_on_android(self):
        touchsize.set_on(False)
        self.assertEqual(touchsize.fonts("a { font-size: 12px; }"), "a { font-size: 12px; }")
        touchsize.set_on(True)
        self.assertEqual(touchsize.fonts("a { font-size: 12px; } b { font-size:14px }"), "a { font-size: 14px; } b { font-size: 16px }")
        self.assertIn("font-size: 14px", look.style_sheet())

    def test_a_drawn_button_is_hit_near_it_by_a_finger(self):
        rects = [QRectF(100, 10, 18, 18), QRectF(121, 10, 18, 18)]
        touchsize.set_on(False)
        self.assertEqual(touchsize.hit(rects, QPointF(105, 15)), 0)
        self.assertIsNone(touchsize.hit(rects, QPointF(105, 33)))           # (below it: the mouse misses)
        touchsize.set_on(True)
        self.assertEqual(touchsize.hit(rects, QPointF(105, 33)), 0)          # (a finger hits it)
        self.assertEqual(touchsize.hit(rects, QPointF(119.5, 20)), 0)        # (between the two: the nearer)
        self.assertEqual(touchsize.hit(rects, QPointF(121, 40), span=(0, 44)), 1)
        self.assertIsNone(touchsize.hit(rects, QPointF(30, 15)))             # (far off: none)


if __name__ == "__main__":
    unittest.main()
