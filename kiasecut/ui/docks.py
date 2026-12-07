"""The main window's panels as dock widgets: each can be dragged elsewhere in the window,
put in tabs with others, split beside them or floated as a window of its own (dragged by
its title bar, or by its tab while it is in tabs; a floating window with several panels
can hold tabs too). Panels in tabs are one region: dragging the empty part of their tab bar
moves them all together (GroupGrip), dragging a tab takes that one panel out. Those that left
the tabs for the selection go along (Panels.gather): a panel whose tab mates have all left
looks like one on its own, and dragging it by its title bar still takes them with it.
Tabs floated together are a window of Qt's own (QDockWidgetGroupWindow) with no frame of its
system's (as every floating panel under Wayland): their title bar is shown there as its frame,
to drag the window by (onto the main window: back into it, all of them).

Panels arranges them (the built-in layouts, see layouts.py), keeps which side panel was
used last (`active`: the one whose tab was switched to, that was clicked in or the pointer came into; an
effect's 編輯位置 / 編輯遮罩 in the 效果 panel works while it is the one in use). Every panel's tab stays where it is whatever is selected
(set_usable): one the selection has no use for says so (its NOTES) instead of going away.
A panel closed on purpose (its X, or the 視窗 menu) stays closed.
"""
import sys

import shiboken6
from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QDockWidget, QHBoxLayout, QLabel, QMainWindow, QPushButton,
                               QStackedWidget, QTabBar, QTabWidget, QWidget)

from ..i18n import N_, tr
from . import appevents, escapekey, icons
from .menukeys import Menu

STATE_VERSION = 1
LEFT = ("library", "assets", "vfx", "compounds")    # the browsers by kind (browsers.py): 本專案 / 我的 Library / 內建 in each
SIDE = ("inspector", "effects", "mask", "beats", "subtitles", "curves", "rack")
WITH_TIMELINE = ("nodes", "keysheet")                  # side panels that sit with the timeline: they want room
TITLES = {"library": N_("素材"), "assets": N_("基礎物件"), "vfx": "VFX", "compounds": N_("複合片段"),
          "preview": N_("預覽"), "inspector": N_("屬性"), "effects": N_("效果"), "mask": N_("遮罩"), "beats": N_("節拍"),
          "subtitles": N_("字幕"), "curves": N_("關鍵幀曲線"), "rack": N_("全局參數架"), "nodes": N_("節點"), "keysheet": N_("關鍵幀"), "timeline": N_("時間線")}
ORDER = LEFT + ("preview",) + SIDE + WITH_TIMELINE + ("timeline",)
USED = SIDE + WITH_TIMELINE                  # the panels the one in use (Panels.active) can be
NOTES = {"compounds": N_("這個專案沒有複合片段"),
         "effects": N_("選取的片段沒有效果可用"), "mask": N_("選取的片段不能加遮罩"), "beats": N_("選取一個有聲音的片段"),
         "subtitles": N_("選取文字片段"), "curves": N_("選取一個片段"), "nodes": N_("選取有節點效果的片段"), "keysheet": N_("選取一個片段")}


class DockTitle(QWidget):
    """A slim title bar: the name, float / dock back, close."""

    def __init__(self, dock):
        super().__init__(dock)
        self.setObjectName("docktitle")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda p: dock.menu_requested.emit(dock, self.mapToGlobal(p)))
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 1, 2, 1)
        lay.setSpacing(0)
        lab = QLabel(dock.windowTitle())
        lab.setObjectName("title")
        lay.addWidget(lab)
        lay.addStretch()
        self.buttons = {}
        for name, tip, fn in (("float", N_("浮動視窗 / 放回主視窗（也可以雙擊標題）"), lambda: dock.setFloating(not dock.isFloating())),
                              ("close", N_("關閉（視窗選單可以再打開）"), dock.close)):
            b = self.buttons[name] = QPushButton()
            b.setObjectName("tool")
            b.setIcon(icons.icon(name))
            b.setIconSize(QSize(12, 12))
            b.setFixedSize(18, 18)
            b.setToolTip(tr(tip))
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(fn)
            lay.addWidget(b)

    def mouseDoubleClickEvent(self, e):
        d = self.parent()
        if not d.in_floating_tabs():                  # (there: it would only take this one out)
            d.setFloating(not d.isFloating())

    def sizeHint(self):
        return QSize(80, 20)

    def minimumSizeHint(self):
        return QSize(40, 20)


class TabButtons(QWidget):
    """The float / close buttons at the right end of a tab bar (a title bar's own, for panels in tabs):
    they act on the panel of the tab in front. Hidden when the tabs fill the bar's width."""

    def __init__(self, bar, grip):
        super().__init__(bar)
        self.bar, self.grip = bar, grip
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 2, 0)
        lay.setSpacing(0)
        self.buttons = {}
        for name, tip, fn in (("float", N_("浮動視窗 / 放回主視窗（也可以雙擊標題）"), lambda d: d.setFloating(True)),
                              ("close", N_("關閉（視窗選單可以再打開）"), lambda d: d.close())):
            b = self.buttons[name] = QPushButton()
            b.setObjectName("tool")
            b.setIcon(icons.icon(name))
            b.setIconSize(QSize(12, 12))
            b.setFixedSize(18, 18)
            b.setToolTip(tr(tip))
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _c=False, fn=fn: self.act(fn))
            lay.addWidget(b)
        self.adjustSize()
        self.place()

    def act(self, fn):
        dock = self.grip.front(self.bar)
        if dock is not None:
            fn(dock)

    def place(self):
        bar = self.bar
        last = bar.tabRect(bar.count() - 1) if bar.count() else None
        room = last is not None and last.right() + 6 < bar.width() - self.width()
        self.setVisible(bool(room))
        self.move(bar.width() - self.width(), max(0, (bar.height() - self.height()) // 2))
        self.raise_()


class DropOverlay(QWidget):
    """Over the main window while a panel is dragged (as Premiere's and Kdenlive's drop targets): a cross of five buttons in
    the panel under the pointer (above, left, right, below, into its tabs) and one at each edge of the window. The pointer
    on one lights the place the panel goes; dropped there, it goes there (Panels.place)."""
    SIZE, GAP = 36, 4
    SIDES = ("top", "left", "right", "bottom")

    def __init__(self, win):
        super().__init__(win)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setGeometry(win.rect())
        self.rects = {}
        self.target = None                    # the panel under the pointer
        self.docks = []                       # the panels that can be dropped on
        self.bound = QRect()                  # all of them together
        self.hover = None                     # (zone, dock) the pointer is on; zone: top left center right bottom, or "edge-" + side
        self.hide()

    def rect_of(self, dock):
        return self.rects[dock]

    def setup(self, docks):
        self.setGeometry(self.parentWidget().rect())
        self.docks = list(docks)
        self.refresh()
        self.target = self.hover = None

    def refresh(self):
        """Where the panels are now (Qt closes up the room of the one dragged while it goes on)."""
        win = self.parentWidget()
        self.rects = {}
        for d in self.docks:
            if d.isVisible() and not d.isFloating():
                r = QRect(d.mapTo(win, QPoint(0, 0)), d.size())
                if win.rect().contains(r.center()):       # (the other tabs of a group sit away, out of sight)
                    self.rects[d] = r
        self.bound = QRect()
        for r in self.rects.values():
            self.bound = self.bound.united(r)

    def cross(self, r):
        """(zone, rect) of the five buttons centred in r."""
        n = self.SIZE + self.GAP
        c = r.center()
        out = {}
        for zone, dx, dy in (("center", 0, 0), ("left", -n, 0), ("right", n, 0), ("top", 0, -n), ("bottom", 0, n)):
            out[zone] = QRect(c.x() - self.SIZE // 2 + dx, c.y() - self.SIZE // 2 + dy, self.SIZE, self.SIZE)
        return out

    def edges(self):
        """{side: rect} of the buttons at the window's edges."""
        b, s, m = self.bound, self.SIZE, 6
        if b.isEmpty():
            return {}
        return {"top": QRect(b.center().x() - s // 2, b.top() + m, s, s), "bottom": QRect(b.center().x() - s // 2, b.bottom() - s - m, s, s),
                "left": QRect(b.left() + m, b.center().y() - s // 2, s, s), "right": QRect(b.right() - s - m, b.center().y() - s // 2, s, s)}

    def dock_at(self, p):
        return next((d for d, r in self.rects.items() if r.contains(p)), None)

    def edge_dock(self, side):
        """The panel at the middle of that edge of the window."""
        b = self.bound
        at = {"top": QPoint(b.center().x(), b.top() + 2), "bottom": QPoint(b.center().x(), b.bottom() - 2),
              "left": QPoint(b.left() + 2, b.center().y()), "right": QPoint(b.right() - 2, b.center().y())}[side]
        return self.dock_at(at)

    def update_pointer(self, p):
        """The pointer (in the window) moved to p: the target panel and the button it is on."""
        self.refresh()
        self.target = self.dock_at(p)
        self.hover = None
        for side, r in self.edges().items():
            if r.contains(p):
                self.hover = ("edge-" + side, self.edge_dock(side))
        if self.target is not None and self.hover is None:
            for zone, r in self.cross(self.rect_of(self.target)).items():
                if r.contains(p):
                    self.hover = (zone, self.target)
        self.update()

    def lit(self):
        """The rectangle the hovered button stands for."""
        if self.hover is None or self.hover[1] is None:
            return None
        zone, d = self.hover
        if zone.startswith("edge-"):
            b, side = self.bound, zone[5:]
            return {"left": QRect(b.left(), b.top(), b.width() // 4, b.height()), "right": QRect(b.right() - b.width() // 4, b.top(), b.width() // 4 + 1, b.height()),
                    "top": QRect(b.left(), b.top(), b.width(), b.height() // 4), "bottom": QRect(b.left(), b.bottom() - b.height() // 4, b.width(), b.height() // 4 + 1)}[side]
        r = self.rect_of(d)
        return {"center": r, "left": QRect(r.left(), r.top(), r.width() // 2, r.height()), "right": QRect(r.center().x(), r.top(), r.width() // 2 + 1, r.height()),
                "top": QRect(r.left(), r.top(), r.width(), r.height() // 2), "bottom": QRect(r.left(), r.center().y(), r.width(), r.height() // 2 + 1)}[zone]

    def paintEvent(self, _e):
        p = QPainter(self)
        accent = QGuiApplication.palette().highlight().color()
        lit = self.lit()
        if lit is not None:
            fill = QColor(accent)
            fill.setAlpha(90)
            p.setPen(QPen(accent, 2))
            p.setBrush(fill)
            p.drawRect(lit.adjusted(1, 1, -1, -1))
        buttons = [("edge-" + s, r) for s, r in self.edges().items()]
        if self.target is not None:
            buttons += list(self.cross(self.rect_of(self.target)).items())
        for zone, r in buttons:
            on = self.hover is not None and self.hover[0] == zone and (zone.startswith("edge-") or self.hover[1] is self.target)
            p.setPen(QPen(QColor(120, 120, 120), 1))
            p.setBrush(QColor(235, 235, 235, 240) if on else QColor(205, 205, 205, 225))
            p.drawRoundedRect(r, 3, 3)
            icon = r.adjusted(7, 8, -7, -8)
            p.setPen(QPen(QColor(110, 110, 130), 1))
            p.setBrush(QColor(255, 255, 255))
            p.drawRect(icon)
            side = zone.replace("edge-", "")
            half = {"left": QRect(icon.left(), icon.top(), icon.width() // 2, icon.height()),
                    "right": QRect(icon.center().x(), icon.top(), icon.width() // 2, icon.height()),
                    "top": QRect(icon.left(), icon.top(), icon.width(), icon.height() // 2),
                    "bottom": QRect(icon.left(), icon.center().y(), icon.width(), icon.height() // 2)}.get(side, icon)
            p.setBrush(accent)
            p.setPen(Qt.NoPen)
            p.drawRect(half.adjusted(1, 1, 0, 0))


class Blank(QWidget):
    """The title bar while in tabs: a line, only there for GroupGrip to start the drag of the
    tabs from (Qt drags a dock's tabs with it only from its title bar)."""

    def sizeHint(self):
        return QSize(0, 1)


class GroupGrip(QObject):
    """The tab bars of the main window's panels. Dragging a tab takes that panel out, dragging the empty part beside the
    tabs takes them all (Panels.begin_drag: the panels are dragged inside the window, as a ghost with the drop targets
    up; Qt's own drag of a window is a system move under Wayland, which sends the program nothing while it goes on).
    A tab moved along its own bar still changes its place there."""
    TIP = N_("拖分頁：只拿出這一頁；拖分頁旁的空白：整組一起移動")

    def __init__(self, panels):
        super().__init__(panels)
        self.panels = panels
        self.press = None                     # (tab bar, where, the dock of the tab or None) of a press
        self.active = None                    # the tab bar a drag started from

    def dock_of(self, bar, i):
        if i < 0:
            return None
        ptr = bar.tabData(i)                  # (Qt keeps each tab's dock widget there)
        return next((d for d in self.panels.docks.values() if shiboken6.getCppPointer(d)[0] == ptr), None)

    def front(self, bar):
        """The panel of the tab bar's current tab."""
        return self.dock_of(bar, bar.currentIndex())

    def eventFilter(self, bar, e):
        t = e.type()
        if t in (QEvent.Resize, QEvent.Show, QEvent.LayoutRequest) and bar.property("tabbuttons"):
            QTimer.singleShot(0, bar.property("tabbuttons").place)
        if t == QEvent.ContextMenu:
            dock = self.dock_of(bar, bar.tabAt(e.pos()))
            if dock is not None:
                dock.menu_requested.emit(dock, e.globalPos())
                return True
            return False
        if self.active is bar and t in (QEvent.MouseMove, QEvent.MouseButtonRelease):
            if t == QEvent.MouseButtonRelease:
                self.active = None
            self.panels.drag_event(bar, e)
            return True
        if t == QEvent.MouseButtonPress and e.button() == Qt.LeftButton:
            pos = e.position().toPoint()
            self.press = (bar, pos, self.dock_of(bar, bar.tabAt(pos)))
            if self.press[2] is None:                 # (the empty part: nothing of Qt's to do)
                return True
        elif t == QEvent.MouseMove and self.press and self.press[0] is bar and e.buttons() & Qt.LeftButton:
            _bar, at, dock = self.press
            pos = e.position().toPoint()
            if dock is None:
                if (pos - at).manhattanLength() > QApplication.startDragDistance():
                    self.press = None
                    front = self.front(bar)
                    if front is not None:
                        group = [front] + [o for o in self.panels.win.tabifiedDockWidgets(front) if not o.user_closed]
                        self.start(bar, group, e)
                return True
            if not bar.rect().adjusted(-4, -4, 4, 4).contains(pos):     # (out of its bar: no longer a tab moved there)
                self.press = None
                self.start(bar, [dock], e, True)
                return True
        elif t == QEvent.MouseButtonRelease and self.press and self.press[0] is bar:
            had = self.press[2]
            self.press = None
            if had is None:
                return True
        return False

    def start(self, bar, group, e, reset=False):
        if reset:                                 # (a tab's press went to the bar: let it go, or it goes on dragging the tab)
            QApplication.sendEvent(bar, QMouseEvent(QEvent.MouseButtonRelease, e.position(), e.globalPosition(),
                                                    Qt.LeftButton, Qt.NoButton, e.modifiers()))
        if self.panels.begin_drag(group, bar, e):
            self.active = bar


class Dock(QDockWidget):
    closedByUser = Signal(str)
    dragging = Signal(object)                 # dragged by its title bar: about to leave its place
    menu_requested = Signal(object, object)   # (dock, global position): right-clicked on its title bar or tab

    def __init__(self, key, widget, parent=None):
        super().__init__(tr(TITLES[key], "tab"), parent)       # (its tab's words: seven share the side; 視窗's menu says them whole)
        self.key = key
        self.setObjectName("dock_" + key)
        self.user_closed = False             # closed on purpose: set_usable leaves it closed
        self.auto_hidden = False             # out of its tabs only because the selection cannot use it
        self.press = None                     # where its title bar was pressed
        self.custom = False                   # being dragged inside the window (Panels.begin_drag)
        self.start_drag = self.drag_event = None
        self.stack = QStackedWidget()
        self.stack.addWidget(widget)
        note = QLabel(tr(NOTES.get(key, "")))
        note.setAlignment(Qt.AlignCenter)
        note.setObjectName("viewer")
        self.stack.addWidget(note)
        self.setWidget(self.stack)
        self.title = DockTitle(self)
        self.blank = Blank(self)              # no title bar while in tabs: the tab is its handle
        self.blank.hide()
        self.setTitleBarWidget(self.title)
        self.setFeatures(QDockWidget.DockWidgetClosable | QDockWidget.DockWidgetMovable
                         | QDockWidget.DockWidgetFloatable)

    def event(self, e):
        t = e.type()
        if self.custom and t in (QEvent.MouseMove, QEvent.MouseButtonRelease):
            if t == QEvent.MouseButtonRelease:
                self.custom = False
            self.drag_event(self, e)
            return True
        if t == QEvent.MouseButtonPress:
            bar = self.titleBarWidget()
            hit = e.button() == Qt.LeftButton and bar is not None and bar.geometry().contains(e.position().toPoint())
            self.press = e.position().toPoint() if hit else None
        elif t == QEvent.MouseMove and self.press is not None and e.buttons() & Qt.LeftButton:
            if (e.position().toPoint() - self.press).manhattanLength() > QApplication.startDragDistance():
                self.press = None
                if not self.isFloating() and self.start_drag is not None:       # (a panel in the window: dragged inside it)
                    self.custom = self.start_drag(self, e)
                    if self.custom:
                        return True
                self.dragging.emit(self)          # (before Qt starts the drag, in the call below)
        elif t == QEvent.MouseButtonRelease:
            self.press = None
        return super().event(e)

    def closeEvent(self, e):
        self.user_closed = True
        self.auto_hidden = False
        super().closeEvent(e)
        self.closedByUser.emit(self.key)

    def in_floating_tabs(self):
        """Whether it is in tabs floated together (a window of them)."""
        p = self.parentWidget()
        return p is not None and p.metaObject().className() == "QDockWidgetGroupWindow"

    def show_titlebar(self, on):
        want = self.title if on else self.blank
        if self.titleBarWidget() is not want:
            self.setTitleBarWidget(want)
            (self.blank if on else self.title).hide()
            want.show()


def dock_like(w):
    return isinstance(w, QDockWidget) or w.metaObject().className() == "QDockWidgetGroupWindow"


def stale_grab(obj, e):
    """Under Wayland a panel dragged out (or floated, or put back) by the system's own move can be left holding the mouse grab Qt took
    for the drag: every press then goes to the panel, whatever is under the pointer, while the wheel, the keys and the pointer's
    shape still work - clicks, buttons and the middle button of the whole program were dead. A grab held by a panel with no
    button down, or a press outside it, is stale: it is let go (and the press goes where it was meant)."""
    g = QWidget.mouseGrabber()
    if g is None or obj is not g or not dock_like(g):
        return False
    if e.type() == QEvent.MouseMove:
        if not e.buttons():
            g.releaseMouse()
        return False
    at = e.globalPosition().toPoint()
    if g.rect().contains(g.mapFromGlobal(at)):
        return False
    g.releaseMouse()
    target = QApplication.widgetAt(at)
    if target is not None and target is not g:
        QApplication.sendEvent(target, QMouseEvent(QEvent.MouseButtonPress, QPointF(target.mapFromGlobal(at)), e.globalPosition(),
                                                   e.button(), e.buttons(), e.modifiers()))
        return True
    return False


class Panels(QObject):
    """The dock widgets of a QMainWindow (see the module notes)."""
    activeChanged = Signal(str)               # the side panel used last
    changed = Signal()                        # a panel shown, hidden, moved, floated
    maximizedChanged = Signal(str, bool)      # a dock temporarily shown full screen

    def __init__(self, win: QMainWindow, widgets):
        super().__init__(win)
        self.win = win
        self.restoring = False
        self._maximized = None
        self.active = "inspector"
        win.setDockOptions(QMainWindow.AllowNestedDocks | QMainWindow.AllowTabbedDocks
                           | QMainWindow.GroupedDragging)       # (not animated: see wheel.Style)
        win.setTabPosition(Qt.AllDockWidgetAreas, QTabWidget.North)
        self.title_timer = QTimer(self, singleShot=True, interval=0)
        self.title_timer.timeout.connect(self.refresh_titles)
        self.grip = GroupGrip(self)
        self.lent = []                        # panels back in their tabs only for a drag (gather)
        self.settle_timer = QTimer(self, singleShot=True, interval=50)
        self.settle_timer.timeout.connect(self.settle)
        self.settle_waits = 0
        self.docks = {}
        self.slot = QDockWidget(win)          # (place(): takes a panel's place for a moment)
        self.slot.setObjectName("dock_slot")
        self.slot.hide()
        self.drag = None                      # (group, overlay, ghost, source) while panels are dragged
        self.drag_timer = QTimer(self, interval=150)
        self.drag_timer.timeout.connect(self._drag_alive)
        for key in ORDER:
            d = Dock(key, widgets[key], win)
            d.visibilityChanged.connect(lambda on, k=key: self._visibility(k, on))
            d.dockLocationChanged.connect(lambda _a: self._later())
            d.topLevelChanged.connect(lambda _f: self._later())
            d.closedByUser.connect(lambda _k: self._later())
            d.dragging.connect(self.gather)
            d.start_drag = lambda dock, e: self.begin_drag([dock] + [o for o in self.win.tabifiedDockWidgets(dock) if not o.user_closed], dock, e)
            d.drag_event = self.drag_event
            d.menu_requested.connect(self.show_menu)
            self.docks[key] = d
            win.addDockWidget(Qt.TopDockWidgetArea, d)
        # (the pointer coming into a panel: not on Android, where a finger is no pointer - a touch drag is mouse events sent by touch.py)
        appevents.watch(self, (QEvent.MouseButtonPress,) if sys.platform == "android" else (QEvent.MouseButtonPress, QEvent.Enter), self.eventFilter)
        appevents.watch(self, (QEvent.MouseButtonPress, QEvent.MouseMove), stale_grab)

    def __getitem__(self, key):
        return self.docks[key]

    # -- which side panel is in use -------------------------------------------------------------
    def _visibility(self, key, on):
        self._later()
        if self.restoring:
            return
        d = self.docks[key]
        if on and self._maximized is not None and key != self._maximized[0]:     # (a panel the selection brought back: not over the full screen one)
            QTimer.singleShot(0, lambda: self._maximized is not None and key != self._maximized[0] and d.hide())
            return
        # a tab switched to (side by side ones become the one in use by a click in them)
        if on and key in USED and self.tabbed(d):
            self.set_active(key)
        elif key in USED:
            self.activeChanged.emit(self.active)       # (it may have gone away)

    def set_active(self, key):
        if key != self.active:
            self.active = key
        self.activeChanged.emit(key)

    def is_active(self, key):
        return self.active == key and self.docks[key].isVisible()

    def eventFilter(self, obj, e):
        # a click in a panel, or the pointer coming into it (as Blender: the area under the pointer is the one in use)
        if e.type() in (QEvent.MouseButtonPress, QEvent.Enter) and isinstance(obj, QWidget):
            if e.type() == QEvent.Enter and (QApplication.mouseButtons() != Qt.NoButton or QApplication.activePopupWidget() is not None
                                             or QApplication.activeModalWidget() is not None or escapekey.typing() is not None):
                return False                       # (a drag, a menu, a dialog or typing going on)
            w = obj
            while w is not None and not isinstance(w, Dock):
                w = w.parentWidget()
            if w is not None and w.key in USED and w.key != self.active and w in self.docks.values():
                self.set_active(w.key)
        return False

    # -- showing ----------------------------------------------------------------------------------
    def tabbed(self, d):
        return not d.isFloating() and any(o.isVisible() or o.auto_hidden for o in self.win.tabifiedDockWidgets(d)
                                          if o is not d and not o.user_closed)

    def show(self, key, raise_=True):
        """Open the panel (closed or not) and bring it to the front."""
        d = self.docks[key]
        d.user_closed = d.auto_hidden = False
        d.show()
        if raise_:
            d.raise_()
        if key in USED:
            self.set_active(key)

    def close(self, key):
        self.docks[key].close()

    def begin_drag(self, group, src, e):
        """Panels (the first is the front one) are dragged by the mouse from widget src: a ghost of the front one follows the
        pointer over the window, with the drop targets up; the drop is place(). False when it cannot start."""
        if self.drag is not None or self._maximized is not None or not group:
            return False
        front = group[0]
        ov = DropOverlay(self.win)
        ov.setup([d for d in self.docks.values() if d not in group])
        ghost = QLabel(self.win)
        ghost.setAttribute(Qt.WA_TransparentForMouseEvents)
        pix = front.grab().scaledToWidth(min(260, max(80, front.width())), Qt.SmoothTransformation)
        ghost.setPixmap(pix)
        ghost.setFixedSize(pix.size())
        ghost.setWindowOpacity(0.6)
        ghost.setStyleSheet("border: 1px solid #888; background: #222;")
        ov.show()
        ov.raise_()
        ghost.show()
        ghost.raise_()
        self.drag = (group, ov, ghost, src)
        self.drag_event(src, e)
        self.drag_timer.start()
        return True

    def drag_event(self, src, e):
        if self.drag is None:
            return
        group, ov, ghost, _src = self.drag
        p = src.mapTo(self.win, e.position().toPoint())
        ov.update_pointer(p)
        ghost.move(p - QPoint(ghost.width() // 2, 10))
        ghost.raise_()
        if e.type() == QEvent.MouseButtonRelease:
            hover = ov.hover
            self.end_drag()
            if hover is not None and hover[1] is not None:
                zone, target = hover
                self.place(group, target, zone.replace("edge-", ""))
            elif not self.win.rect().contains(p):
                self.pop_out(group)

    def end_drag(self, *_a):
        if self.drag is None:
            return
        _group, ov, ghost, _src = self.drag
        self.drag = None
        self.drag_timer.stop()
        for w in (ov, ghost):
            w.hide()
            w.deleteLater()

    def _drag_alive(self):
        if self.drag is not None and QApplication.mouseButtons() == Qt.NoButton:
            self.end_drag()                   # (the release went elsewhere)

    def place(self, group, target, zone):
        """The panels of group (the front one first) go to the place zone (top left center right bottom) of the panel target: into its
        tabs, or beside it. Qt's splitDockWidget puts a panel after another one only, and into the tabs when that one is in tabs (or
        was, and the row is the way the split goes); so a dock of no use (self.slot) takes the target's place, the panels are put
        around it as new ones, and it goes."""
        w, front = self.win, group[0]
        mates = [o for o in w.tabifiedDockWidgets(target) if o not in group]
        shown = {d: not d.isHidden() for d in (*group, *mates)}
        on_top = next((d for d in (target, *mates) if d.isVisible() and not d.visibleRegion().isEmpty()), target)
        size, was, row = target.size(), QSize(0, 0), False
        if front.isVisible() and not front.isFloating():          # (the room it leaves goes to the target when they are side by side / above each other)
            a, b = QRect(front.mapTo(w, QPoint(0, 0)), front.size()), QRect(target.mapTo(w, QPoint(0, 0)), target.size())
            if min(a.bottom(), b.bottom()) - max(a.top(), b.top()) > b.height() // 2:
                was = QSize(a.width(), 0)
                row = True
            elif min(a.right(), b.right()) - max(a.left(), b.left()) > b.width() // 2:
                was = QSize(0, a.height())
        others = {d: d.size() for d in self.docks.values() if d.isVisible() and not d.isFloating() and d not in (*group, *mates, target)
                  and self.win.rect().contains(d.mapTo(self.win, d.rect().center()))}
        self.restoring = True
        try:
            for d in group:
                if d.isFloating():
                    d.setFloating(False)
                w.removeDockWidget(d)
            if zone == "center":
                for d in group:
                    w.tabifyDockWidget(target, d)
            else:
                how = Qt.Horizontal if zone in ("left", "right") else Qt.Vertical
                slot = self.slot
                w.splitDockWidget(target, slot, Qt.Vertical if how == Qt.Horizontal else Qt.Horizontal)
                slot.show()
                for m in mates:
                    w.removeDockWidget(m)
                w.removeDockWidget(target)
                w.splitDockWidget(slot, front, how)
                if zone in ("right", "bottom"):
                    w.splitDockWidget(slot, target, how)
                else:
                    w.splitDockWidget(front, target, how)
                w.removeDockWidget(slot)
                for m in mates:
                    w.tabifyDockWidget(target, m)
                for d in group[1:]:
                    w.tabifyDockWidget(front, d)
                half = ((size.width() + was.width()) if how == Qt.Horizontal else (size.height() + was.height())) // 2
                for d in (target, front, *mates, *group[1:]):
                    d.show()
                if how == Qt.Horizontal or row:
                    for d, sz in others.items():              # (the others keep their room)
                        w.resizeDocks([d], [sz.width()], Qt.Horizontal)
                if how == Qt.Vertical and row:                # (it was beside the target: the column has both their widths now)
                    w.resizeDocks([target], [size.width() + was.width()], Qt.Horizontal)
                w.resizeDocks([target, front], [half, half], how)
            for d, on in shown.items():
                d.setVisible(on or d is front)
            target.show()
            on_top.raise_()
            front.raise_()
        finally:
            self.restoring = False
        self.active = front.key if front.key in USED else self.active
        self.refresh_titles()
        self._later()
        self.activeChanged.emit(self.active)

    def pop_out(self, group):
        """Dropped outside the window: the front panel floats (Qt can hold several together in a window of theirs only when the
        mouse drags them there, which under Wayland it does not; the others stay in their tabs)."""
        group[0].setFloating(True)
        group[0].show()
        self.refresh_titles()
        self._later()

    def dock_under(self, pos=None):
        """The panel at the pointer (or the one holding the keyboard focus), or None."""
        w = QApplication.widgetAt(pos or QCursor.pos())
        if w is None:
            w = QApplication.focusWidget()
        while w is not None and not isinstance(w, Dock):
            w = w.parentWidget()
        return w if w in self.docks.values() else None

    def toggle_maximized(self, dock=None):
        """Premiere's ` : the panel under the pointer fills the window, again: back as it was."""
        if self._maximized is not None:
            self.restore_fullscreen()
            return
        dock = dock or self.dock_under()
        if dock is not None:
            self.toggle_fullscreen(dock.key)

    def show_menu(self, dock, pos):
        """The panel's menu (right-click on its title bar or tab): float, maximize, close."""
        m = Menu(self.win)
        full = self._maximized is not None
        a = m.addAction(tr("放回主視窗") if dock.isFloating() else tr("浮動面板"), lambda: dock.setFloating(not dock.isFloating()))
        a.setEnabled(not full and not dock.in_floating_tabs())
        m.addAction(tr("還原面板大小") if full else tr("最大化面板"), lambda: self.toggle_maximized(dock))
        m.addSeparator()
        m.addAction(tr("關閉面板"), dock.close).setEnabled(not full)
        mates = [o for o in self.win.tabifiedDockWidgets(dock) if o.isVisible()] if not dock.isFloating() else []
        if mates:
            a = m.addAction(tr("關閉其他分頁"), lambda: [o.close() for o in mates])
            a.setEnabled(not full)
        m.exec(pos)

    def toggle_fullscreen(self, key):
        """Temporarily let one dock fill the whole window (the others hidden), keeping its entire dock layout to restore."""
        if self._maximized is not None:
            if self._maximized[0] == key:
                self.restore_fullscreen()
                return
            self.restore_fullscreen()

        snapshot = {
            "state": self.state(),
            "closed": self.closed(),
            "visible": {k: d.isVisible() for k, d in self.docks.items()},
            "auto_hidden": {k: d.auto_hidden for k, d in self.docks.items()},
        }
        self._maximized = (key, snapshot)
        dock = self.docks[key]
        self.restoring = True
        try:
            dock.user_closed = dock.auto_hidden = False
            if dock.isFloating():
                dock.setFloating(False)           # (in the window, as Blender's Ctrl + Space: the other panels go, this one fills the room)
            dock.show()
            for other_key, other in self.docks.items():
                if other_key != key:
                    other.hide()
        finally:
            self.restoring = False
        self.refresh_titles()
        self.maximizedChanged.emit(key, True)

    def restore_fullscreen(self):
        """Return from a temporary full-screen dock to the exact previous panel arrangement."""
        if self._maximized is None:
            return
        key, snapshot = self._maximized
        self._maximized = None
        self.restore(snapshot["state"], snapshot["closed"])
        self.restoring = True
        try:
            for name, panel in self.docks.items():
                panel.auto_hidden = snapshot["auto_hidden"][name]
                panel.setVisible(snapshot["visible"][name])
        finally:
            self.restoring = False
        self.refresh_titles()
        self.changed.emit()
        self.maximizedChanged.emit(key, False)

    def set_usable(self, key, on):
        """Whether the selection has use for the panel: if not, it shows its note. Its tab stays (a panel
        that an older layout saved as away for the selection comes back)."""
        d = self.docks[key]
        d.stack.setCurrentIndex(0 if on else 1)
        if d.user_closed:
            return
        if d.auto_hidden:
            d.auto_hidden = False
            d.show()

    def gather(self, dock):
        """dock is about to be dragged by its title bar: the panels of its tabs that left them
        for the selection come back for the drag, so Qt takes them along; settle() sends them
        away again once it is dropped."""
        if dock.isFloating():
            return
        away = [d for d in self.docks.values() if d.auto_hidden and d is not dock]
        if not away:
            return
        self.restoring = True                 # (no panel in use, no title bars changed for this)
        try:
            for d in away:
                d.show()
            self.win.layout().activate()      # (the tab bars as they are now)
            mates = self.win.tabifiedDockWidgets(dock)
            for d in away:
                if d in mates:
                    self.lent.append(d)
                else:
                    d.hide()
            dock.raise_()                     # (the front one stays in front)
        finally:
            self.restoring = False
        if self.lent:
            self.settle_timer.start()

    def settle(self):
        """After a drag gather() lent panels for: those the selection still has no use for
        leave their tabs again (wherever the tabs went)."""
        if QApplication.mouseButtons() != Qt.NoButton and self.settle_waits < 100:   # (still dragging; 5 s at most)
            self.settle_waits += 1
            self.settle_timer.start()
            return
        self.settle_waits = 0
        lent, self.lent = self.lent, []
        for d in lent:
            if d.stack.currentIndex() == 1 and not d.user_closed and not d.isHidden() and self.tabbed(d):
                d.auto_hidden = True
                d.hide()
            else:
                d.auto_hidden = False
        self._later()

    def _later(self):
        if not self.restoring:
            self.title_timer.start()
        self.changed.emit()

    def refresh_titles(self):
        """Title bars only on panels that are not in tabs (the tabs carry the names there), and
        on those in tabs floated together (the window's frame)."""
        if QApplication.mouseButtons() != Qt.NoButton:        # not in the middle of a drag
            self.title_timer.start(150)
            return
        for d in self.docks.values():
            group = d.in_floating_tabs()
            d.show_titlebar(group or not self.tabbed(d))
            d.title.buttons["float"].setVisible(not group)
            d.title.setToolTip(tr("拖這裡移動整組（拖進主視窗：整組放回去）") if group else "")
        for bar in self.win.findChildren(QTabBar):          # (Qt makes them as panels go into tabs)
            if bar.metaObject().className() == "QMainWindowTabBar":
                bar.installEventFilter(self.grip)          # (again on the same one: still once)
                if bar.property("tabbuttons") is None:
                    bar.setProperty("tabbuttons", TabButtons(bar, self.grip))
                bar.property("tabbuttons").place()
                bar.setToolTip(tr(GroupGrip.TIP))

    # -- layouts -----------------------------------------------------------------------------------
    def closed(self):
        return [k for k, d in self.docks.items() if d.user_closed]

    def state(self):
        return bytes(self.win.saveState(STATE_VERSION))

    def arrange(self, ident):
        """Put the panels as the built-in layout ident (layouts.BUILTIN) has them."""
        self.restoring = True
        try:
            w, D = self.win, self.docks
            for d in D.values():
                d.setFloating(False)
                w.removeDockWidget(d)
                d.user_closed = d.auto_hidden = False
            closed = ()
            if ident == "design":                     # as in a drawing program: a big canvas
                w.addDockWidget(Qt.TopDockWidgetArea, D["assets"])
                w.splitDockWidget(D["assets"], D["preview"], Qt.Horizontal)
                w.splitDockWidget(D["preview"], D["inspector"], Qt.Horizontal)
                w.splitDockWidget(D["assets"], D["compounds"], Qt.Vertical)
                for k in ("library", "vfx"):
                    w.tabifyDockWidget(D["assets"], D[k])
                for k in ("effects", "mask", "curves", "beats", "subtitles", "rack"):
                    w.tabifyDockWidget(D["inspector"], D[k])
                w.addDockWidget(Qt.BottomDockWidgetArea, D["timeline"])
                for k in WITH_TIMELINE:
                    w.tabifyDockWidget(D["timeline"], D[k])
                closed = ("curves", "beats", "subtitles")
                sizes = ((("assets", "preview", "inspector"), (290, 1000, 360), Qt.Horizontal),
                         (("assets", "compounds"), (430, 260), Qt.Vertical),
                         (("preview", "timeline"), (720, 220), Qt.Vertical))
                front = ("assets", "inspector")
            else:                                     # 一般剪片: the panels around the preview, the timeline below
                w.addDockWidget(Qt.TopDockWidgetArea, D["library"])
                w.splitDockWidget(D["library"], D["preview"], Qt.Horizontal)
                w.splitDockWidget(D["preview"], D["inspector"], Qt.Horizontal)
                for k in LEFT[1:]:
                    w.tabifyDockWidget(D["library"], D[k])
                for k in SIDE[1:]:
                    w.tabifyDockWidget(D["inspector"], D[k])
                w.addDockWidget(Qt.BottomDockWidgetArea, D["timeline"])
                for k in WITH_TIMELINE:
                    w.tabifyDockWidget(D["timeline"], D[k])
                sizes = ((("library", "preview", "inspector"), (360, 840, 420), Qt.Horizontal),
                         (("preview", "timeline"), (560, 360), Qt.Vertical))
                front = ("library", "inspector")
            for d in D.values():
                d.show()
            for k in closed:
                D[k].hide()
                D[k].user_closed = True
            for keys, px, how in sizes:
                w.resizeDocks([D[k] for k in keys], list(px), how)
            for k in front:
                D[k].raise_()
        finally:
            self.restoring = False
        self.active = "inspector"
        self.refresh_titles()
        self.activeChanged.emit(self.active)

    def restore(self, state, closed):
        """A saved layout (state(), closed()); False when the state could not be used (the
        panels stay as they were)."""
        self.restoring = True
        try:
            ok = self.win.restoreState(state, STATE_VERSION)
            if ok:
                for k in USED:                          # a panel the layout was saved without goes in the 屬性 tabs (or the timeline's), last
                    if k != "inspector" and ("dock_" + k).encode("utf-16-be") not in bytes(state):
                        mate = "timeline" if k in WITH_TIMELINE else "inspector"
                        self.win.removeDockWidget(self.docks[k])
                        self.win.addDockWidget(Qt.BottomDockWidgetArea if mate == "timeline" else Qt.TopDockWidgetArea, self.docks[k])
                        self.win.tabifyDockWidget(self.docks[mate], self.docks[k])
                for k, d in self.docks.items():
                    d.user_closed = k in closed
                    d.auto_hidden = False
                    if not d.user_closed and d.isHidden():    # hidden only for the selection then
                        d.show()
                    elif d.user_closed and not d.isHidden():
                        d.hide()
        finally:
            self.restoring = False
        self.active = "inspector"
        self.refresh_titles()
        self.activeChanged.emit(self.active)
        return ok
