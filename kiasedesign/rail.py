"""The far-left icon rail (圖層 Alt+1, 元件 Alt+2, 樣式／變數 Alt+3) and the side panel it opens beside it: one panel at a
time, a click on the icon in use closes it; closed when the window opens. The panel's width is dragged by its right edge.

The 圖層 page is KiaseCut's LayerPanel (ui/layers.py) with a page dropdown and a search field above it. What Lunacy's list has
and LayerPanel has not - a filter, the operation icon of a boolean group's children - is put on its rows after it has
filled them, and its own buttons (文字 / 形狀 / 上移 ..., 轉為元件, 參數) are hidden by looking for them (WALLS.md #12)."""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QStackedWidget, QToolButton, QVBoxLayout, QWidget)

from kiasecut import edit, project
from kiasecut.i18n import N_, tr
from kiasecut.ui.flowlayout import FlowLayout
from kiasecut.ui.layers import PARENT, ROLE, LayerPanel

from .cards import Card, Grip, glyph_icon

PAGES = (("layers", N_("圖層"), "☰", "Alt+1"), ("components", N_("元件"), "❖", "Alt+2"), ("styles", N_("樣式／變數"), "◐", "Alt+3"))
OP_GLYPHS = {"union": "∪", "subtract": "−", "intersect": "∩", "xor": "⊻"}


class IconRail(Card):
    toggled = Signal(str)                       # a page's icon clicked

    def __init__(self, parent=None):
        super().__init__("rail", parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 8, 4, 8)
        lay.setSpacing(4)
        self.buttons = {}
        for key, name, g, keys in PAGES:
            b = QToolButton()
            b.setObjectName("tool")
            b.setAutoRaise(True)
            b.setCheckable(True)
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setIcon(glyph_icon(g))
            b.setIconSize(QSize(20, 20))
            b.setText(tr(name).split("／")[0])
            b.setToolTip(f"{tr(name)}  {keys}")
            b.setFixedWidth(56)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _=False, k=key: self.toggled.emit(k))
            lay.addWidget(b)
            self.buttons[key] = b
        lay.addStretch(1)

    def sizeHint(self):
        return QSize(64, 200)

    def sync(self, page):
        for k, b in self.buttons.items():
            b.setChecked(k == page)


class LayersPage(QWidget):
    pageChosen = Signal(str)                    # compound id of a page
    pageAdded = Signal()

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        row = QHBoxLayout()
        self.pages = QComboBox()
        self.pages.activated.connect(lambda i: self.pageChosen.emit(self.pages.itemData(i)))
        row.addWidget(self.pages, 1)
        add = QToolButton()
        add.setText("+")
        add.setToolTip(tr("新增頁面"))
        add.clicked.connect(self.pageAdded)
        self.add_page = add
        row.addWidget(add)
        lay.addLayout(row)
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("搜尋圖層"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _t: self.apply_filter())
        lay.addWidget(self.search)
        self.panel = LayerPanel()
        self._strip(self.panel)
        lay.addWidget(self.panel, 1)
        self.level = None

    @staticmethod
    def _strip(lp):
        """LayerPanel's own title, buttons, 轉為元件 and parameter list away: Lunacy's list is only the list."""
        for w in lp.findChildren(QWidget):
            if isinstance(w.layout(), FlowLayout):
                w.hide()
        for lab in lp.findChildren(QLabel, "title"):
            lab.hide()
        lp.to_component.hide()
        lp.params_box.hide()

    def set_pages(self, pages, current):
        self.pages.blockSignals(True)
        self.pages.clear()
        for kid, name in pages:
            self.pages.addItem(name, kid)
        self.pages.setCurrentIndex(max(0, self.pages.findData(current)))
        self.pages.blockSignals(False)

    def set_layers(self, level, selected, primary):
        self.level = level
        if self.search.text().strip():                     # (a search looks inside every group)
            self.panel.opened |= {c["id"] for c in project.walk_clips(level["tracks"]) if project.is_group(c)}
        self.panel.set_layers(level, selected, primary)
        self.panel.to_component.hide()                      # (set_layers shows them again)
        self.panel.params_box.hide()
        self._op_icons()
        self.apply_filter()

    def _op_icons(self):
        """A boolean group's children: its operation's icon before their name (LayerRow has no place for one)."""
        lst = self.panel.list
        for i in range(lst.count()):
            it = lst.item(i)
            parent = it.data(PARENT)
            if not parent:
                continue
            g = edit.find(self.level, parent)[1]
            op = (g.get("matte") or {}).get("boolean")
            row = lst.itemWidget(it)
            if op and row is not None and not getattr(row, "op_icon", None):
                lab = QLabel(OP_GLYPHS.get(op, "?"))
                lab.setToolTip(tr("路徑運算的運算元"))
                lab.setFixedWidth(12)
                row.layout().insertWidget(row.layout().indexOf(row.name), lab)
                row.op_icon = lab

    def apply_filter(self):
        """Rows whose name has the words typed (and the groups they are in); the others hidden."""
        words = self.search.text().strip().lower()
        lst = self.panel.list
        keep = set()
        if words and self.level is not None:
            for i in range(lst.count()):
                it = lst.item(i)
                row = lst.itemWidget(it)
                if row is not None and words in row.name.text().lower():
                    keep.add(it.data(ROLE))
                    p = it.data(PARENT)
                    while p:
                        keep.add(p)
                        p = edit.layer_parent(self.level, p)
        for i in range(lst.count()):
            it = lst.item(i)
            it.setHidden(bool(words) and it.data(ROLE) not in keep)


class Placeholder(QWidget):
    def __init__(self, text):
        super().__init__()
        lay = QVBoxLayout(self)
        lab = QLabel(text)
        lab.setWordWrap(True)
        lab.setObjectName("viewer")
        lay.addWidget(lab)
        lay.addStretch(1)


class SidePanel(Card):
    """The panel the rail opens: its pages in a stack, a title, the grip on its right edge."""
    widthDragged = Signal(int)

    def __init__(self, parent=None):
        super().__init__("side", parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 12, 10)
        self.title = QLabel()
        self.title.setObjectName("title")
        lay.addWidget(self.title)
        self.stack = QStackedWidget()
        lay.addWidget(self.stack, 1)
        self.layers = LayersPage()
        self.pages = {"layers": self.layers,
                      "components": Placeholder(tr("元件：KiaseCut 的元件（靜態元件）是一個複合片段加參數；這裡還沒有元件庫。")),
                      "styles": Placeholder(tr("樣式／變數：KiaseCut 的模型裡沒有共用樣式；全局參數架最接近變數。"))}
        for w in self.pages.values():
            self.stack.addWidget(w)
        self.grip = Grip(self)
        self.grip.moved.connect(self.widthDragged)

    def show_page(self, key):
        self.stack.setCurrentWidget(self.pages[key])
        self.title.setText(tr(dict((k, n) for k, n, *_ in PAGES)[key]))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.grip.setGeometry(self.width() - 6, 10, 6, self.height() - 20)
