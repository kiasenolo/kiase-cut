"""The 主題 page of the settings: the colours of the whole program (theme.py). A theme (the built-in 預設, or one of
the user's own) at the top, the colour roles by area with a swatch each, and for the role picked 選色…, 還原為預設
(and, for the accent, 用系統的). The built-in theme cannot be changed: the first change asks for the name of a
theme of one's own to make from it.

A change is shown at once (the program takes the colours as they are picked); 取消 of the settings puts back what
was in use (`revert`). Nothing is written until the settings' OK (`commit`)."""
import os

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPixmap
from PySide6.QtWidgets import (QApplication, QColorDialog, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QMenu, QMessageBox,
                               QPushButton, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from .. import theme
from ..i18n import tr


def swatch(value):
    pm = QPixmap(34, 16)
    pm.fill(Qt.transparent)
    from PySide6.QtGui import QPainter
    p = QPainter(pm)
    for i in range(0, 34, 8):                                   # (a chequer shows the alpha)
        for j in range(0, 16, 8):
            p.fillRect(i, j, 8, 8, QColor("#888" if (i + j) // 8 % 2 else "#555"))
    p.fillRect(0, 0, 34, 16, theme.qcolor(value))
    p.setPen(QColor(128, 128, 128))
    p.drawRect(0, 0, 33, 15)
    p.end()
    return QIcon(pm)


def hexof(c):
    """'#rrggbb', or '#rrggbbaa' when the colour is not opaque."""
    return "#%02x%02x%02x" % c.getRgb()[:3] + ("%02x" % c.alpha() if c.alpha() < 255 else "")


class ThemeEditor(QWidget):
    def __init__(self, root_dir, store):
        super().__init__()
        self.where = theme.folder_in(root_dir) if root_dir else ""
        self.store = store
        self.sets = {}                              # name -> {role: colour}: the user's themes, as edited
        self.on_disk = set(theme.list_user(self.where)) if self.where else set()
        self.broken = {}
        for name in self.on_disk:
            try:
                self.sets[name], _ = theme.read(self.where, name)
            except (ValueError, OSError) as exc:
                self.broken[name] = str(exc)
        self.on_disk -= set(self.broken)
        key = str(store.value(theme.SETTING, theme.BUILTIN) or theme.BUILTIN)
        self.active = key if key == theme.BUILTIN or key[5:] in self.sets else theme.BUILTIN
        self.original = (theme.current(), theme.current_name())     # (what is in use as the page opens)
        self.items = {}

        self.set_box = QPushButton()
        self.set_box.setMenu(QMenu(self.set_box))
        self.set_box.menu().aboutToShow.connect(self._fill_sets)
        more = QToolButton()
        more.setText("⋯")
        more.setPopupMode(QToolButton.InstantPopup)
        more.setMenu(QMenu(more))
        self.more_menu = more.menu()
        for entry in ((tr("另存為新主題…"), self.save_as), (tr("複製"), self.duplicate), (tr("重新命名…"), self.rename),
                      (tr("刪除"), self.delete), None, (tr("匯入…"), self.import_file), (tr("匯出…"), self.export_file)):
            if entry is None:
                self.more_menu.addSeparator()
            else:
                self.more_menu.addAction(entry[0]).triggered.connect(lambda _=False, fn=entry[1]: fn())
        self.more_menu.aboutToShow.connect(self._enable_set_actions)
        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels([tr("顏色"), "", ""])
        self.tree.setUniformRowHeights(True)
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0, self.tree.header().ResizeMode.Stretch)
        self.tree.header().setSectionResizeMode(1, self.tree.header().ResizeMode.ResizeToContents)
        self.tree.header().setSectionResizeMode(2, self.tree.header().ResizeMode.ResizeToContents)
        self.tree.setMinimumHeight(240)
        self.tree.currentItemChanged.connect(self._enable_buttons)
        self.tree.itemDoubleClicked.connect(lambda item, _c: item.data(0, Qt.UserRole) and self.pick())
        self.pick_btn = QPushButton(tr("選色…"))
        self.pick_btn.clicked.connect(lambda: self.pick())
        self.reset_btn = QPushButton(tr("還原為預設"))
        self.reset_btn.clicked.connect(self.reset_role)
        self.auto_btn = QPushButton(tr("用系統的"))
        self.auto_btn.clicked.connect(self.use_system)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setStyleSheet(f"color: {theme.hex('text_muted')};")

        top = QHBoxLayout()
        top.addWidget(self.set_box, 1)
        top.addWidget(more)
        bottom = QHBoxLayout()
        bottom.addWidget(self.pick_btn)
        bottom.addWidget(self.reset_btn)
        bottom.addWidget(self.auto_btn)
        bottom.addStretch(1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addLayout(top)
        lay.addWidget(self.tree, 1)
        lay.addLayout(bottom)
        lay.addWidget(self.status)
        self._build()
        self._show_set(apply=False)
        self._enable_buttons()

    # --- the themes -------------------------------------------------------------------------------
    def changes(self):
        return self.sets[self.active[5:]] if self.active != theme.BUILTIN else {}

    def colors(self):
        """The colour of every role in the theme shown ('auto' of the accent as it is)."""
        out = dict(theme.DEFAULT)
        out.update(self.changes())
        return out

    def set_names(self):
        return sorted(self.sets, key=str.casefold)

    def _fill_sets(self):
        menu = self.set_box.menu()
        menu.clear()
        for key in [theme.BUILTIN] + [theme.user_key(n) for n in self.set_names()]:
            act = menu.addAction(theme.title(key))
            act.setCheckable(True)
            act.setChecked(key == self.active)
            act.triggered.connect(lambda _=False, key=key: self.use(key))

    def _enable_set_actions(self):
        user = self.active != theme.BUILTIN
        for act in self.more_menu.actions():
            if act.text() in (tr("複製"), tr("重新命名…"), tr("刪除")):
                act.setEnabled(user)

    def use(self, key):
        self.active = key
        self._show_set()

    def _show_set(self, apply=True):
        self.set_box.setText(theme.title(self.active))
        self._refresh()
        self.status.setText("")
        if apply:
            self._apply()

    def _apply(self):
        """Show the theme in the program now."""
        if (dict(self.changes()), self.active) == (theme.current(), theme.current_name()):
            return
        theme.use(self.changes(), self.active)        # (the painters at once, the style sheet when the changes stop: it takes seconds)
        self._later().start()

    def _later(self):
        if getattr(self, "_restyle_timer", None) is None:
            self._restyle_timer = QTimer(self)
            self._restyle_timer.setSingleShot(True)
            self._restyle_timer.setInterval(250)
            self._restyle_timer.timeout.connect(self.restyle_now)
        return self._restyle_timer

    def restyle_now(self):
        """The style sheet and palette of the theme in use, now (what a pending change waits for)."""
        if getattr(self, "_restyle_timer", None) is not None:
            self._restyle_timer.stop()
        app = QApplication.instance()
        if app is not None:
            from . import look
            look.restyle(app)

    def _ask_name(self, title_, default):
        """The name of a new theme (the user's, or None). A hook for the tests."""
        while True:
            name, ok = QInputDialog.getText(self, title_, tr("主題的名稱"), text=default)
            if not ok:
                return None
            try:
                name = theme.clean_name(name)
            except ValueError as exc:
                QMessageBox.warning(self, title_, str(exc))
                continue
            if name in self.sets:
                QMessageBox.warning(self, title_, tr("已經有叫「{new}」的主題").format(new=name))
                default = self._free(name)
                continue
            return name

    def _new_set(self, name, changes):
        self.sets[name] = dict(changes)
        self.active = theme.user_key(name)
        self._show_set()

    def save_as(self):
        name = self._ask_name(tr("另存為新主題"), self._free(self.title_now()))
        if name:
            self._new_set(name, self.changes())

    def duplicate(self):
        name = self._ask_name(tr("複製"), self._free(self.title_now()))
        if name:
            self._new_set(name, self.changes())

    def rename_current(self):
        """F2: rename the set in use (a set of one's own); False for a built-in one."""
        if not self.active.startswith("user:"):
            return False
        self.rename()
        return True

    def rename(self):
        old = self.active[5:]
        name = self._ask_name(tr("重新命名"), old)
        if name:
            self.sets[name] = self.sets.pop(old)
            self.active = theme.user_key(name)
            self._show_set()

    def delete(self):
        name = self.active[5:]
        if not self._confirm_delete(name):
            return
        del self.sets[name]
        self.active = theme.BUILTIN
        self._show_set()

    def _confirm_delete(self, name):
        return QMessageBox.question(self, tr("刪除"), tr("刪除「{name}」？").format(name=name)) == QMessageBox.Yes

    def title_now(self):
        return theme.title(self.active)

    def _free(self, base):
        name, i = base, 1
        while name in self.sets or name in (theme.BUILTIN_NAME, tr(theme.BUILTIN_NAME)):
            i += 1
            name = f"{base} {i}"
        return name

    def import_file(self, path=None):
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, tr("匯入主題檔"), "", "KiaseCut theme (*.json)")
        if not path:
            return
        try:
            data = theme._load(path)
            colors, notes = theme.parse(data)
            name = self._free(theme.clean_name(str(data.get("name") or os.path.splitext(os.path.basename(path))[0])))
        except ValueError as exc:
            QMessageBox.warning(self, tr("匯入主題檔"), str(exc))
            return
        self._new_set(name, colors)
        if notes:
            self.status.setText("\n".join(notes))

    def export_file(self, path=None):
        if path is None:
            path, _ = QFileDialog.getSaveFileName(self, tr("匯出主題檔"), self.title_now() + theme.EXT, "KiaseCut theme (*.json)")
        if not path:
            return
        try:
            theme.export_to(path, self.title_now(), theme.differences(self.colors()))
        except OSError as exc:
            QMessageBox.warning(self, tr("匯出主題檔"), str(exc))

    # --- the list ---------------------------------------------------------------------------------
    def _build(self):
        for group, rows in theme.GROUPS:
            top = QTreeWidgetItem([tr(group)])
            font = top.font(0)
            font.setBold(True)
            top.setFont(0, font)
            self.tree.addTopLevelItem(top)
            top.setExpanded(True)
            for role, zh, _en, _default in rows:
                item = QTreeWidgetItem(top, [tr(zh), "", ""])
                item.setData(0, Qt.UserRole, role)
                self.items[role] = item

    def shown(self, role):
        """The colour of the role in the theme shown, as it is drawn ('auto': the system's accent)."""
        v = self.colors()[role]
        return theme.SYSTEM_ACCENT if v == theme.AUTO else v

    def _refresh(self):
        for role, item in self.items.items():
            item.setIcon(1, swatch(self.shown(role)))
            v = self.colors()[role]
            item.setText(1, tr("系統的") if v == theme.AUTO else v)
            changed = v != theme.DEFAULT[role]
            item.setText(2, "●" if changed else "")
            item.setToolTip(2, tr("和預設不同") if changed else "")
            font = QFont(item.font(0))
            font.setItalic(changed)
            item.setFont(1, font)
        self._enable_buttons()

    def current_role(self):
        item = self.tree.currentItem()
        return item.data(0, Qt.UserRole) if item else None

    def select(self, role):
        self.tree.setCurrentItem(self.items[role])

    def _enable_buttons(self, *_):
        role = self.current_role()
        self.pick_btn.setEnabled(bool(role))
        self.reset_btn.setEnabled(bool(role) and self.colors()[role] != theme.DEFAULT[role])
        self.auto_btn.setVisible(role == "accent")
        self.auto_btn.setEnabled(role == "accent" and self.colors()["accent"] != theme.AUTO)

    # --- changing colours -------------------------------------------------------------------------
    def _writable(self):
        """Whether the colours can be changed: not in the built-in theme, which makes its own first."""
        if self.active != theme.BUILTIN:
            return True
        name = self._ask_name(tr("另存為新主題"), self._free(tr("我的主題")))
        if not name:
            return False
        self._new_set(name, {})
        return True

    def _ask_color(self, start):
        """A colour (QColor) picked, or None. A hook for the tests."""
        c = QColorDialog.getColor(theme.qcolor(start), self, tr("選色"), QColorDialog.ShowAlphaChannel)
        return c if c.isValid() else None

    def pick(self):
        role = self.current_role()
        if not role:
            return
        c = self._ask_color(self.shown(role))
        if c is not None:
            self.assign(role, hexof(c))

    def assign(self, role, value):
        """Set the role's colour ('#rrggbb[aa]'): whether it was set."""
        value = theme.norm(value)
        if value == theme.AUTO and role != "accent":
            return False
        if value == self.colors()[role] or not self._writable():
            return False
        ch = self.changes()
        if value == theme.DEFAULT[role]:
            ch.pop(role, None)
        else:
            ch[role] = value
        self._refresh()
        self._apply()
        return True

    def reset_role(self):
        role = self.current_role()
        if role and self._writable():
            self.changes().pop(role, None)
            self._refresh()
            self._apply()

    def use_system(self):
        self.assign("accent", theme.AUTO)

    # --- OK / Cancel ------------------------------------------------------------------------------
    def revert(self):
        """Cancel: the colours in use as the page opened."""
        colors, name = self.original
        if (theme.current(), theme.current_name()) != (colors, name):
            theme.use(colors, name)
        self.restyle_now()

    def commit(self):
        """Write the themes, remember the one in use, and use it."""
        if self.where:
            try:
                for name in self.on_disk - set(self.sets):
                    theme.remove(self.where, name)
                for name, ch in self.sets.items():
                    theme.write(self.where, name, ch)
                self.on_disk = set(self.sets)            # (a second 套用 removes only what is on disk then)
            except OSError as exc:
                QMessageBox.warning(self, tr("主題"), str(exc))
        self.store.setValue(theme.SETTING, self.active)
        self._apply()
        self.restyle_now()
        self.original = (theme.current(), theme.current_name())     # (取消 after 套用 keeps what was applied)
