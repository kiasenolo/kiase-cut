"""The editing session: the document, its undo history and the selection - the minimum KiaseDesign needs.

In KiaseCut all of this lives in MainWindow (kiasecut/ui/main_window.py): `self.proj`, `self.history`, `self.path_ids` /
`container()` (the open level), `apply()` / `_do()` / `after_edit()` (an edit through the undo history, then every view
refreshed) and the selection, which is the Timeline widget's own state (`timeline.selected_id` / `selected_ids`). None of
that can be reused without the window, so this file re-implements the part KiaseDesign needs (WALLS.md #2 and #3).
What IS reused: edit.History (core), edit.* (core), edit.flatten_static (core).
"""
from PySide6.QtCore import QObject, Signal

from kiasecut import edit, project


class DesignSession(QObject):
    changed = Signal()                       # the document changed (an edit, an undo, a redo)
    selectionChanged = Signal()              # the selection changed (ids, primary)
    liveChanged = Signal()                   # a value is being dragged (not in the document yet)

    def __init__(self, root, kid):
        super().__init__()
        self.root, self.kid = root, kid
        self.history = edit.History(root)    # (core: reused as it is)
        self.selected_ids = set()
        self.primary = None
        self.artboard_selected = False       # the artboard itself picked (its label): the right panel shows its values
        self.live = None                     # (clip id, group, {key: value}) or ({clip id: {x, y}},) while dragging
        self.frame_us = 0                    # the frame time-varying effects are frozen at (KiaseDesign is static). Only 0 works
        #                                     today: a static compound's layers last one frame from 0 (WALLS.md #7)

    # -- pages (KiaseCut has none: each page here is a static compound, root["pages"] lists them; WALLS.md #10) ---------
    def pages(self):
        """[(artboard compound id, page name)]."""
        comps = self.root.get("compounds", {})
        pages = self.root.setdefault("pages", [{"kid": self.kid, "name": "頁面 1"}])
        return [(p["kid"], p["name"]) for p in pages if p["kid"] in comps]

    def set_page(self, kid):
        if kid != self.kid and kid in self.root.get("compounds", {}):
            self.kid = kid
            self.selected_ids, self.primary, self.live = set(), None, None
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

    # -- the open level --------------------------------------------------------------------------
    def level(self, root=None):
        """The artboard: the static compound being edited (MainWindow.container(), for one fixed path)."""
        return (root or self.root)["compounds"][self.kid]

    def view(self):
        """Project-like dict of the artboard for the preview and the renderer (a copy of MainWindow.view() for a level
        that is a compound: width / height / fps / tracks / compounds / guides ...)."""
        lvl = self.level()
        return {"width": lvl["width"], "height": lvl["height"], "fps": self.root["fps"],
                "master_gain": 1.0, "duration_us": max(project.end_us(lvl["tracks"]), lvl.get("duration_us") or 0, 1),
                "tracks": lvl["tracks"], "compounds": self.root.get("compounds", {}), "buses": [], "master": {},
                "markers": [], "guides": lvl.get("guides"), "rack": self.root.get("rack") or [],
                "open_component": None, "camera": None, "clear_under": True}

    def clip(self, cid):
        try:
            return edit.find(self.level(), cid)[1]
        except (edit.EditError, KeyError):
            return None

    def selected_clips(self):
        lvl = self.level()
        out = [c for c in project.walk_clips(lvl["tracks"]) if c["id"] in self.selected_ids]
        out.sort(key=lambda c: c["id"] != self.primary)          # (the primary one first, as the inspector wants)
        return out

    # -- edits -----------------------------------------------------------------------------------
    def apply(self, label, fn, *args, merge=None):
        """fn(level, *args) as one undo step (MainWindow.apply + _do + after_edit, the part that applies here)."""
        def run(root, *a):
            lvl = self.level(root)
            out = fn(lvl, *a)
            edit.flatten_static(lvl, root["fps"])          # (a static compound is one frame: MainWindow._do does the same)
            return out
        try:
            out = self.history.do(label, run, *args, merge=merge)
        except edit.EditError:
            return None
        self.live = None
        self._prune()
        self.changed.emit()
        return out

    def apply_root(self, label, fn, *args):
        """fn(root, level, *args): an edit that needs the whole project (make_group looks compounds up in it)."""
        return self.apply(label, lambda lvl, *a: fn(self.root, lvl, *a), *args)

    def _page_gone(self):
        """An undo took the open page away: the first one."""
        if self.kid not in self.root.get("compounds", {}):
            self.kid = self.root["pages"][0]["kid"]

    def undo(self):
        label = self.history.undo()
        self._page_gone()
        if label is not None:
            self._prune()
            self.changed.emit()
        return label

    def redo(self):
        label = self.history.redo()
        self._page_gone()
        if label is not None:
            self._prune()
            self.changed.emit()
        return label

    def _prune(self):
        """Clips that went away (undo of an add, a delete) leave the selection (MainWindow.after_edit's job)."""
        there = {c["id"] for c in project.walk_clips(self.level()["tracks"])}
        if not self.selected_ids <= there:
            self.selected_ids &= there
            if self.primary not in self.selected_ids:
                self.primary = next(iter(sorted(self.selected_ids)), None)
            self.selectionChanged.emit()

    # -- selection -------------------------------------------------------------------------------
    def select(self, ids, primary=None):
        ids = set(ids or ())
        primary = primary if primary in ids else next(iter(sorted(ids)), None)
        if ids == self.selected_ids and primary == self.primary and not self.artboard_selected:
            return
        self.selected_ids, self.primary, self.artboard_selected = ids, primary, False
        self.selectionChanged.emit()

    def select_artboard(self):
        """The artboard itself (Lunacy: a click on its name above it)."""
        self.selected_ids, self.primary, self.artboard_selected = set(), None, True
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
