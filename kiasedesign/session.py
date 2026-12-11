"""KiaseDesign's editing session: kiasecut.session.Session (the library's editing session layer) and what only a design
app has - pages, the artboard itself picked, the values being dragged, the frame time-varying effects are frozen at.

What comes from the library (it was MainWindow's, kiasecut/ui/main_window.py, and this file had a copy of it):
the document and its undo history (Session.proj / history / run / undo / redo), the open level (path_ids =
[OPEN_PREFIX + the artboard's compound id], container(), view(); a static level is flattened by run()) and the
selection (session.Selection, shared by the canvas, the layer list and the right panel). WALLS.md #2, #3.
"""
from PySide6.QtCore import Signal

from kiasecut import edit
from kiasecut.session import OPEN_PREFIX, Session


class DesignSession(Session):
    changed = Signal()                       # the document changed (an edit, an undo, a redo, another page)
    selectionChanged = Signal()              # the selection changed (ids, primary, the artboard picked)
    liveChanged = Signal()                   # a value is being dragged (not in the document yet)

    def __init__(self, root, kid):
        super().__init__(root, [OPEN_PREFIX + kid])
        self.selection.changed.connect(self.selectionChanged)
        self.artboard_selected = False       # the artboard itself picked (its label): the right panel shows its values
        self.live = None                     # (clip id, group, {key: value}) or ({clip id: {x, y}},) while dragging
        self.frame_us = 0                    # the frame time-varying effects are frozen at (KiaseDesign is static). Only 0 works
        #                                     today: a static compound's layers last one frame from 0 (WALLS.md #7)

    root = property(lambda self: self.proj)                                   # the document
    kid = property(lambda self: self.path_ids[0][len(OPEN_PREFIX):])          # the open page's artboard (a compound id)
    selected_ids = property(lambda self: self.selection.ids)
    primary = property(lambda self: self.selection.primary)

    # -- pages (KiaseCut has none: each page here is a static compound, root["pages"] lists them; WALLS.md #10) ---------
    def pages(self):
        """[(artboard compound id, page name)]."""
        comps = self.root.get("compounds", {})
        pages = self.root.setdefault("pages", [{"kid": self.kid, "name": "頁面 1"}])
        return [(p["kid"], p["name"]) for p in pages if p["kid"] in comps]

    def set_page(self, kid):
        if kid != self.kid and kid in self.root.get("compounds", {}):
            self.path_ids = [OPEN_PREFIX + kid]
            self.live, self.artboard_selected = None, False
            if not self.selection.clear():
                self.selectionChanged.emit()
            self.changed.emit()

    def add_page(self):
        """A new empty page (an artboard of the same size), opened."""
        lvl = self.level()

        def fn(root, _lvl):
            kid = edit.add_compound(root, static=True, size=(lvl["width"], lvl["height"]))
            root["compounds"][kid]["name"] = "畫板 1"
            root["pages"].append({"kid": kid, "name": "頁面 {n}".format(n=len(root["pages"]) + 1)})
            return kid
        kid = self.apply_root("新增頁面", fn)
        if kid:
            self.set_page(kid)
        return kid

    # -- the open level (Session.container / view) ---------------------------------------------------
    def level(self, root=None):
        """The artboard: the static compound being edited."""
        return self.container(root)

    def view(self):
        """Session.view() of the artboard, drawn on a clear background (the canvas puts the artboard's fill under it)."""
        return dict(super().view(), clear_under=True)

    def clip(self, cid):
        try:
            return edit.find(self.level(), cid)[1]
        except (edit.EditError, KeyError):
            return None

    # -- edits (Session.run: the history, a static level flattened) ---------------------------------
    def apply(self, label, fn, *args, merge=None):
        """fn(level, *args) as one undo step."""
        try:
            out = super().apply(label, fn, *args, merge=merge)
        except edit.EditError:
            return None
        self.live = None
        self.prune_selection()
        self.changed.emit()
        return out

    def apply_root(self, label, fn, *args):
        """fn(root, level, *args): an edit that needs the whole project (make_group looks compounds up in it)."""
        return self.apply(label, lambda lvl, *a: fn(self.root, lvl, *a), *args)

    def _page_gone(self):
        """An undo took the open page away: the first one."""
        if self.kid not in self.root.get("compounds", {}):
            self.path_ids = [OPEN_PREFIX + self.root["pages"][0]["kid"]]

    def undo(self):
        label = super().undo()
        self._page_gone()
        if label is not None:
            self.prune_selection()
            self.changed.emit()
        return label

    def redo(self):
        label = super().redo()
        self._page_gone()
        if label is not None:
            self.prune_selection()
            self.changed.emit()
        return label

    # -- selection (Session.selection; the artboard itself is KiaseDesign's own) -------------------------
    def select(self, ids, primary=None):
        was = self.artboard_selected
        self.artboard_selected = False
        if not self.selection.set(ids, primary) and was:
            self.selectionChanged.emit()

    def select_artboard(self):
        """The artboard itself (Lunacy: a click on its name above it)."""
        self.artboard_selected = True
        if not self.selection.clear():
            self.selectionChanged.emit()

    # -- values being dragged (KiaseCut: livesync.py's holds, owned by MainWindow.sync) ----------------
    def set_live(self, live):
        self.live = live
        self.liveChanged.emit()

    def shown_view(self):
        """view() with the values being dragged in place (a private copy then), for the renderer."""
        v = self.view()
        if not self.live:
            return v
        import copy
        lvl = copy.deepcopy(self.level())
        try:
            if len(self.live) == 1:
                for cid, vals in self.live[0].items():
                    for k, val in vals.items():
                        edit.set_param(lvl, cid, "transform", k, val, 0)
            else:
                cid, group, vals = self.live
                for g, gv in (vals.items() if group == "multi" else [(group, vals)]):
                    for k, val in gv.items():
                        edit.set_param(lvl, cid, g, k, val, 0)
        except (edit.EditError, KeyError, TypeError, ValueError):
            return v
        return dict(v, tracks=lvl["tracks"])
