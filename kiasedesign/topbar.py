"""The top bar, Lunacy v15's: the menu (檔案 編輯 圖層 文字 檢視 說明), the home button (recent files), the document tabs
(× closes, + a new document; Ctrl+Tab / Ctrl+Shift+Tab), then on the right the preview button, 更多選項 (rulers, grid, layout
grid, slices), the zoom % menu and the light / dark switch."""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QHBoxLayout, QMenu, QMenuBar, QTabBar, QToolButton, QWidget

from kiasecut.i18n import tr

from .cards import glyph_icon

ZOOMS = (50, 100, 200)


class TopBar(QWidget):
    tabChosen = Signal(int)
    tabClosed = Signal(int)
    newRequested = Signal()

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setObjectName("topbar")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 2, 6, 2)
        lay.setSpacing(4)
        self.menus = QMenuBar()
        self.menus.setNativeMenuBar(False)
        lay.addWidget(self.menus)
        self.home = QToolButton()
        self.home.setIcon(glyph_icon("⌂"))
        self.home.setAutoRaise(True)
        self.home.setToolTip(tr("首頁：最近的檔案"))
        self.home.setPopupMode(QToolButton.InstantPopup)
        recent = QMenu(self.home)
        recent.addAction(tr("（沒有最近的檔案：還沒有檔案格式）")).setEnabled(False)
        self.home.setMenu(recent)
        lay.addWidget(self.home)
        self.tabs = QTabBar()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        self.tabs.currentChanged.connect(self.tabChosen)
        self.tabs.tabCloseRequested.connect(self.tabClosed)
        lay.addWidget(self.tabs)
        plus = QToolButton()
        plus.setText("+")
        plus.setAutoRaise(True)
        plus.setToolTip(tr("新增文件（Ctrl+N）"))
        plus.clicked.connect(self.newRequested)
        self.plus = plus
        lay.addWidget(plus)
        lay.addStretch(1)
        self.preview_btn = QToolButton()
        self.preview_btn.setIcon(glyph_icon("▷"))
        self.preview_btn.setCheckable(True)
        self.preview_btn.setAutoRaise(True)
        self.preview_btn.setToolTip(tr("預覽：只看畫面（不顯示控制點、外框）"))
        self.preview_btn.toggled.connect(lambda on: win.preview.set_show_guides(not on))
        lay.addWidget(self.preview_btn)
        self.options = QToolButton()
        self.options.setIcon(glyph_icon("⋯"))
        self.options.setAutoRaise(True)
        self.options.setToolTip(tr("更多選項"))
        self.options.setPopupMode(QToolButton.InstantPopup)
        lay.addWidget(self.options)
        self.zoom = QToolButton()
        self.zoom.setText("100%")
        self.zoom.setAutoRaise(True)
        self.zoom.setPopupMode(QToolButton.InstantPopup)
        self.zoom.setMinimumWidth(64)
        lay.addWidget(self.zoom)
        self.theme_btn = QToolButton()
        self.theme_btn.setIcon(glyph_icon("◑"))
        self.theme_btn.setCheckable(True)
        self.theme_btn.setAutoRaise(True)
        self.theme_btn.setToolTip(tr("淺色 / 深色"))
        self.theme_btn.toggled.connect(win.set_light)
        lay.addWidget(self.theme_btn)
        self._build_menus()

    def act(self, menu, text, slot, keys=None, checkable=False, enabled=True):
        a = QAction(text, self.win)
        if keys:
            a.setShortcut(QKeySequence(keys))
            a.setShortcutContext(Qt.WindowShortcut)
        a.setCheckable(checkable)
        a.setEnabled(enabled)
        a.triggered.connect(slot)
        menu.addAction(a)
        self.win.addAction(a)                   # (its key works with the menu closed)
        return a

    def _build_menus(self):
        w = self.win
        m = self.menus.addMenu(tr("檔案"))
        self.act(m, tr("新增文件"), w.new_document, "Ctrl+N")
        self.act(m, tr("關閉分頁"), lambda: w.close_document(w.current), "Ctrl+W")
        m.addSeparator()
        self.act(m, tr("匯出畫板…"), lambda: w.design._export())
        m = self.menus.addMenu(tr("編輯"))
        self.act(m, tr("復原"), w.undo, QKeySequence.Undo)
        self.act(m, tr("重做"), w.redo, "Ctrl+Shift+Z")
        self.act(m, tr("刪除"), lambda: w.layer_action("delete"), "Delete")
        m = self.menus.addMenu(tr("圖層"))
        self.act(m, tr("群組"), lambda: w.layer_action("group"), "Ctrl+G")
        self.act(m, tr("上移一層"), lambda: w.layer_action("up"), "Ctrl+]")
        self.act(m, tr("下移一層"), lambda: w.layer_action("down"), "Ctrl+[")
        sub = m.addMenu(tr("布林運算"))
        from kiasecut.ui import pentool
        from .context import KEYS
        for name, op in pentool.OPS:
            self.act(sub, tr(name), lambda _=False, op=op, name=name: w.boolean(op, name), KEYS[op])
        m = self.menus.addMenu(tr("文字"))
        self.act(m, tr("加入文字"), w.add_text)
        m = self.menus.addMenu(tr("檢視"))
        self.zoom_menu(m)
        m = self.menus.addMenu(tr("說明"))
        self.act(m, tr("關於 KiaseDesign（實驗：見 WALLS.md）"), lambda: None, enabled=False)
        # 更多選項
        o = QMenu(self.options)
        self.rulers = self.act(o, tr("尺規"), lambda on: w.set_view("rulers", on), "Ctrl+R", checkable=True)
        self.grid = self.act(o, tr("格線"), lambda on: w.set_view("grid", on), "Ctrl+'", checkable=True)
        self.act(o, tr("版面格線（尚未實作）"), lambda: None, enabled=False)
        self.act(o, tr("切圖（尚未實作）"), lambda: None, enabled=False)
        self.options.setMenu(o)
        z = QMenu(self.zoom)
        self.zoom_menu(z, keys=False)
        self.zoom.setMenu(z)

    def zoom_menu(self, m, keys=True):
        """The zoom entries (the same actions in the 檢視 menu and the zoom % button's)."""
        if getattr(self, "zoom_actions", None) is None:
            w = self.win
            holder = QMenu(self)
            acts = []
            for p in ZOOMS:
                acts.append(self.act(holder, f"{p}%", lambda _=False, p=p: w.zoom_percent(p), "Ctrl+0" if p == 100 else None))
            acts.append(None)
            acts.append(self.act(holder, tr("放大"), lambda: w.zoom_by(1.25), "Ctrl+="))
            acts.append(self.act(holder, tr("縮小"), lambda: w.zoom_by(0.8), "Ctrl+-"))
            acts.append(None)
            acts.append(self.act(holder, tr("全部顯示"), w.fit_all, "Ctrl+1"))
            acts.append(self.act(holder, tr("顯示選取"), w.fit_selection, "Ctrl+2"))
            acts.append(self.act(holder, tr("符合寬度"), lambda: w.fit_side("w"), "Ctrl+3"))
            acts.append(self.act(holder, tr("符合高度"), lambda: w.fit_side("h"), "Ctrl+4"))
            acts.append(None)
            self.right_pan = self.act(holder, tr("右鍵平移"), lambda on: setattr(w.nav, "right_pan", on), checkable=True)
            self.right_pan.setChecked(w.nav.right_pan)
            self.wheel_zoom = self.act(holder, tr("滾輪縮放"), lambda on: setattr(w.nav, "wheel_zoom", on), checkable=True)
            self.wheel_zoom.setChecked(w.nav.wheel_zoom)
            acts += [self.right_pan, self.wheel_zoom]
            self.zoom_actions = acts
        for a in self.zoom_actions:
            m.addSeparator() if a is None else m.addAction(a)

    def sizeHint(self):
        return QSize(800, 34)
