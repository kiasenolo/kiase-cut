"""工具 (the tool bar of the 製圖 layout): a narrow column of tool buttons beside the picture, as the retouching programs have - 選取,
鋼筆, 文字, 形狀, 編輯遮罩, and the preview's 外框 / 畫布外 switches. The buttons are the window's own tools (the pen is the pen button of
the preview, shown in both places and kept alike), so a key or a click anywhere does the same."""
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QBoxLayout, QFrame, QMenu, QPushButton, QWidget

from .. import assets
from ..i18n import tr
from . import icons


class ToolStrip(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setObjectName("toolstrip")
        lay = self.lay = QBoxLayout(QBoxLayout.TopToBottom, self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(4)
        self.buttons = {}

        def add(key, icon, tip, fn, checkable=False):
            b = QPushButton()
            b.setObjectName("tool")
            b.setIcon(icons.icon(icon))
            b.setIconSize(QSize(20, 20))
            b.setFixedSize(36, 36)
            b.setToolTip(tip)
            b.setCheckable(checkable)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(fn)
            lay.addWidget(b)
            self.buttons[key] = b
            return b

        add("select", "select", tr("選取（V）：在預覽上選取、移動、縮放、旋轉片段；結束鋼筆和遮罩編輯"), self.select, True)
        add("pen", "pen", win.pen_btn.toolTip(), self.pen, True)
        add("text", "text", tr("文字：在最上面加一個文字圖層"), win.do_text)
        shape = add("shape", "shape", tr("形狀：在最上面加一個形狀（顏色用「內建素材」分頁的兩個顏色）"), lambda: None)
        menu = QMenu(shape)
        for a in assets.ASSETS:
            if a.cat == "shape":
                menu.addAction(tr(a.name, "asset"), lambda k=a.key: win.layers.shapeRequested.emit(k))
        shape.setMenu(menu)
        add("mask", "mask", tr("編輯遮罩（Shift+M）：在預覽上改選取片段的遮罩"), win.toggle_mask_edit)
        self.rule = QFrame()
        lay.addWidget(self.rule)
        self.set_lying(False)
        add("guides", "guides", win.guides_btn.toolTip(), self.guides, True)
        add("outside", "outside", win.overflow_btn.toolTip(), self.outside, True)
        lay.addStretch(1)
        win.pen_btn.toggled.connect(self.sync)
        win.guides_btn.toggled.connect(self.sync)
        win.overflow_btn.toggled.connect(self.sync)
        self.sync()

    def set_lying(self, lying):
        """Lie along the picture's top or bottom (docks.GroupWidget.fit_bar says so), or stand beside it: the buttons in a row or a column."""
        self.lying = lying
        self.lay.setDirection(QBoxLayout.LeftToRight if lying else QBoxLayout.TopToBottom)
        self.rule.setFrameShape(QFrame.VLine if lying else QFrame.HLine)

    def sync(self, *_):
        """The buttons that mirror the window's own show what it shows."""
        w = self.win
        for key, b in (("pen", w.pen_btn), ("guides", w.guides_btn), ("outside", w.overflow_btn)):
            self.buttons[key].setChecked(b.isChecked())
        self.buttons["select"].setChecked(not w.pen_btn.isChecked())

    def select(self):
        if self.win.pen_btn.isChecked():
            self.win.pen_btn.setChecked(False)
            self.win.toggle_pen()
        if self.win.mask_panel.mask_edit:
            self.win.mask_panel.set_mask_edit(False)
        self.sync()

    def pen(self):
        self.win.pen_btn.setChecked(self.buttons["pen"].isChecked())
        self.win.toggle_pen()
        self.sync()

    def guides(self):
        self.win.guides_btn.setChecked(self.buttons["guides"].isChecked())
        self.win.toggle_guides()

    def outside(self):
        self.win.overflow_btn.setChecked(self.buttons["outside"].isChecked())
        self.win.toggle_overflow()
