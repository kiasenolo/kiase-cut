"""The look is the program's own on every platform: started under another style and light
colours (as on Windows), an effect's box still has no white border."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor, QPalette  # noqa: E402
from PySide6.QtWidgets import (QApplication, QFrame, QLabel, QScrollArea, QStyle,  # noqa: E402
                               QVBoxLayout, QWidget)

from kiasecut.ui import look  # noqa: E402

APP = QApplication.instance() or QApplication([])


class LookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        APP.setStyle("windows")
        APP.setPalette(APP.style().standardPalette())    # light, like Windows'
        look.apply(APP)

    def test_fixed_hints_are_the_same_for_every_widget(self):
        from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDockWidget, QLineEdit, QListWidget, QMainWindow, QMenu,
                                       QPushButton, QScrollBar, QSpinBox, QStyleFactory, QTabBar, QTextEdit, QToolButton, QTreeWidget)
        fusion = QStyleFactory.create("Fusion")
        widgets = [QWidget(), QLabel("x"), QFrame(), QScrollArea(), QPushButton("x"), QToolButton(), QLineEdit(), QSpinBox(),
                   QComboBox(), QListWidget(), QTreeWidget(), QTextEdit(), QTabBar(), QMenu(), QScrollBar(), QMainWindow(),
                   QDockWidget("d")]
        for hint in look.FIXED_HINTS:
            for w in widgets:
                self.assertEqual(fusion.styleHint(hint, None, w), fusion.styleHint(hint), (hint, type(w).__name__))
        st = look.Style()
        for hint in look.FIXED_HINTS:
            self.assertEqual(st.styleHint(hint, None, QWidget()), fusion.styleHint(hint))
        # wheel.Style's answers, done by look.Style itself now
        self.assertEqual(st.styleHint(QStyle.SH_ItemView_ScrollMode), QAbstractItemView.ScrollPerPixel.value)
        self.assertEqual(st.styleHint(QStyle.SH_RubberBand_Mask), 0)
        self.assertEqual(st.styleHint(QStyle.SH_Widget_Animation_Duration, None, QDockWidget("d")), 0)
        self.assertEqual(st.styleHint(QStyle.SH_Widget_Animation_Duration, None, QPushButton("x")),
                         fusion.styleHint(QStyle.SH_Widget_Animation_Duration, None, QPushButton("x")))
        self.assertEqual(st.styleHint(QStyle.SH_UnderlineShortcut), 0)
        self.assertEqual(st.pixelMetric(QStyle.PM_HeaderMargin), 6)
        self.assertEqual(st.pixelMetric(QStyle.PM_DefaultFrameWidth, None, QScrollArea()), 2)
        self.assertEqual(st.pixelMetric(QStyle.PM_DefaultFrameWidth, None, QFrame()), 0)
        self.assertEqual(st.pixelMetric(QStyle.PM_DefaultFrameWidth, None, QPushButton("x")),
                         fusion.pixelMetric(QStyle.PM_DefaultFrameWidth, None, QPushButton("x")))
        main = QMainWindow()
        self.assertEqual((st.pixelMetric(QStyle.PM_LayoutLeftMargin, None, main), st.pixelMetric(QStyle.PM_LayoutTopMargin)), (10, 6))
        tabs = QTabBar()
        tabs.setObjectName("pages")
        self.assertEqual((st.pixelMetric(QStyle.PM_TabBarTabHSpace, None, tabs), st.pixelMetric(QStyle.PM_TabBarTabVSpace, None, tabs)),
                         (32, 14))
        self.assertEqual(st.pixelMetric(QStyle.PM_IndicatorWidth), look.motion.BOX)
        self.assertEqual(st.pixelMetric(QStyle.PM_ScrollBarExtent), fusion.pixelMetric(QStyle.PM_ScrollBarExtent))

    def test_breeze_sizes_and_dark_colours(self):
        self.assertEqual(APP.style().pixelMetric(QStyle.PM_LayoutLeftMargin), 6)   # Breeze's, not Windows'
        self.assertEqual(APP.palette().color(QPalette.Window).name(), look.COLOURS["Window"])

    def test_effect_box_has_no_border(self):
        root = QWidget()
        lay = QVBoxLayout(root)
        box = QFrame()
        box.setFrameShape(QFrame.StyledPanel)
        QVBoxLayout(box).addWidget(QLabel("模糊"))
        lay.addWidget(box)
        scroll = QScrollArea()
        lay.addWidget(scroll)
        root.resize(200, 200)
        root.show()
        APP.processEvents()
        self.assertEqual(box.frameWidth(), 0)
        self.assertEqual(scroll.frameWidth(), 2)
        img = root.grab().toImage()
        g = box.geometry()
        for x, y in ((g.left(), g.center().y()), (g.right(), g.center().y()), (g.center().x(), g.top())):
            self.assertEqual(img.pixelColor(x, y).name(), "#111111")
        edge = img.pixelColor(scroll.geometry().left(), scroll.geometry().center().y())
        self.assertEqual(edge.name(), QColor(look.FRAME).name())
        root.close()

    def test_the_accent_is_the_systems(self):
        p = APP.palette()
        p.setColor(QPalette.Accent, QColor("#0078d4"))          # as Windows' platform gives it
        APP.setPalette(p)
        look.apply(APP)
        self.assertEqual(APP.palette().color(QPalette.Highlight).name(), "#0078d4")
        self.assertNotIn("#0078d4", APP.styleSheet())           # (the style is grey: the accent is for the palette's selections only)
        self.assertEqual(APP.palette().color(QPalette.Window).name(), look.COLOURS["Window"])

    def test_standard_icons_are_breeze(self):
        for sp in (QStyle.SP_DialogOkButton, QStyle.SP_MessageBoxWarning, QStyle.SP_DirIcon):
            self.assertFalse(APP.style().standardIcon(sp).pixmap(16).isNull())


if __name__ == "__main__":
    unittest.main()
