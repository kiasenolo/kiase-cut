"""The panel layout as a tree (no Qt): what is where, and what dropping a panel somewhere does to it.

    Layout.root     Split(orient, [children], [sizes]) or Group([panel keys], current) - the main window
    Layout.floats   [Float(Group, geom)] - groups of panels in windows of their own

A Split holds its children side by side ("h") or above each other ("v") in the proportions of `sizes` (they add up to 1). A Group
is the panels in one set of tabs. A panel not in the tree is closed. docks.py makes widgets from the tree (it is the one truth:
every change is made here, then the widgets are made again from it) and saves it as JSON (see dumps / loads).

A lock (鎖定版面: the user's hands off the arrangement - no panel dragged, floated, closed or put back, no tab moved; the splitters still
resize and another layout can still be switched to) is the user's preference for a window, not a part of a layout: it is not in the
JSON here, so a layout file shared or switched to never locks or unlocks anything. It is kept in the settings under lock_key(window).
"""
import json

H, V = "h", "v"
SIDES = ("left", "right", "top", "bottom")
ROOT = "root"                                  # a drop target: the whole window (its edge)


class Group:
    def __init__(self, panels, current=None):
        self.panels = list(panels)
        self.current = current if current in self.panels else (self.panels[0] if self.panels else None)

    def to_json(self):
        return {"panels": self.panels, "current": self.current}

    def front_first(self):
        return [self.current] + [k for k in self.panels if k != self.current] if self.current in self.panels else list(self.panels)


class Split:
    def __init__(self, orient, children, sizes=None):
        self.orient = orient
        self.children = list(children)
        n = len(self.children)
        self.sizes = list(sizes) if sizes and len(sizes) == n else [1.0 / n] * n if n else []
        self.normalize_sizes()

    def normalize_sizes(self):
        total = sum(self.sizes)
        self.sizes = [s / total for s in self.sizes] if total > 0 else [1.0 / len(self.sizes)] * len(self.sizes) if self.sizes else []

    def to_json(self):
        return {"split": self.orient, "children": [c.to_json() for c in self.children], "sizes": self.sizes}


class Float:
    def __init__(self, group, geom=None):
        self.group = group
        self.geom = list(geom) if geom else None       # x, y, w, h on the screen

    def to_json(self):
        return {"group": self.group.to_json(), "geom": self.geom}


class Layout:
    def __init__(self, root=None, floats=()):
        self.root = root
        self.floats = list(floats)

    # -- looking ---------------------------------------------------------------------------------
    def groups(self):
        """Every Group of the window, left to right and top to bottom."""
        out = []

        def walk(n):
            if isinstance(n, Group):
                out.append(n)
            elif isinstance(n, Split):
                for c in n.children:
                    walk(c)
        if self.root is not None:
            walk(self.root)
        return out

    def all_groups(self):
        return self.groups() + [f.group for f in self.floats]

    def group_of(self, key):
        return next((g for g in self.all_groups() if key in g.panels), None)

    def float_of(self, group):
        return next((f for f in self.floats if f.group is group), None)

    def keys(self):
        return [k for g in self.all_groups() for k in g.panels]

    def parent_of(self, node):
        """The Split holding node, or None (it is the root, or in a float)."""
        def walk(n):
            if isinstance(n, Split):
                if any(c is node for c in n.children):
                    return n
                for c in n.children:
                    r = walk(c)
                    if r is not None:
                        return r
            return None
        return walk(self.root) if self.root is not None else None

    # -- changing ----------------------------------------------------------------------------------
    def remove(self, keys):
        """The panels out of their groups (closed, or about to go elsewhere); a group left empty goes."""
        for g in self.all_groups():
            if any(k in g.panels for k in keys):
                g.panels = [k for k in g.panels if k not in keys]
                if g.current not in g.panels:
                    g.current = g.panels[0] if g.panels else None
        self.floats = [f for f in self.floats if f.group.panels]
        if self.root is not None:
            self.root = self._prune(self.root)
        self.tidy()

    def _prune(self, n):
        if isinstance(n, Group):
            return n if n.panels else None
        kids = [(self._prune(c), s) for c, s in zip(n.children, n.sizes)]
        kids = [(c, s) for c, s in kids if c is not None]
        if not kids:
            return None
        n.children, n.sizes = [c for c, _ in kids], [s for _, s in kids]
        n.normalize_sizes()
        return n

    def tidy(self):
        """A Split of one child is the child; a Split in a Split of its way is its children there (the proportions kept)."""
        if self.root is not None:
            self.root = self._tidy(self.root)

    def _tidy(self, n):
        if isinstance(n, Group):
            return n
        kids, sizes = [], []
        for c, s in zip(n.children, n.sizes):
            c = self._tidy(c)
            if isinstance(c, Split) and c.orient == n.orient:
                kids += c.children
                sizes += [s * x for x in c.sizes]
            else:
                kids.append(c)
                sizes.append(s)
        if len(kids) == 1:
            return kids[0]
        n.children, n.sizes = kids, sizes
        n.normalize_sizes()
        return n

    def put(self, keys, target, zone):
        """keys (taken out of where they are) into the tabs of the Group target (zone "center"), or beside it ("left" "right" "top" "bottom"),
        or at the edge of the window (target ROOT; zone: the side). The proportions give the new group half of the target's room
        (a third of the window at its edge)."""
        keys = [k for k in keys]
        if isinstance(target, Group) and any(k in target.panels for k in keys):
            keys = [k for k in keys if k not in target.panels]
            if not keys:
                return
        self.remove(keys)
        if target is ROOT:
            if self.root is None:
                self.root = Group(keys)
                return
            orient = H if zone in ("left", "right") else V
            new = Group(keys)
            first = zone in ("left", "top")
            old = self.root
            if isinstance(old, Split) and old.orient == orient:
                share = 0.25
                old.sizes = [s * (1 - share) for s in old.sizes]
                if first:
                    old.children.insert(0, new)
                    old.sizes.insert(0, share)
                else:
                    old.children.append(new)
                    old.sizes.append(share)
                old.normalize_sizes()
            else:
                self.root = Split(orient, [new, old] if first else [old, new], [0.25, 0.75] if first else [0.75, 0.25])
            return
        if not any(g is target for g in self.all_groups()):        # (the target went with what was taken out): the window's edge
            self.put(keys, ROOT, zone if zone in SIDES else "right")
            return
        if self.float_of(target) is not None:                      # (a floating window is one set of tabs: beside it is in it)
            zone = "center"
        if zone == "center":
            target.panels += [k for k in keys if k not in target.panels]
            target.current = keys[0]
            return
        orient = H if zone in ("left", "right") else V
        first = zone in ("left", "top")
        new = Group(keys)
        par = self.parent_of(target)
        if par is not None and par.orient == orient:
            i = next(j for j, c in enumerate(par.children) if c is target)
            half = par.sizes[i] / 2
            par.sizes[i] = half
            par.children.insert(i if first else i + 1, new)
            par.sizes.insert(i if first else i + 1, half)
            par.normalize_sizes()
            return
        both = Split(orient, [new, target] if first else [target, new], [0.5, 0.5])
        if par is None:
            if self.root is target:
                self.root = both
        else:
            par.children = [both if c is target else c for c in par.children]

    def float_out(self, keys, geom=None):
        """keys (all of one group, or several) into a floating window of their own."""
        self.remove(keys)
        self.floats.append(Float(Group(keys), geom))

    def dock_back(self, group, anchors):
        """A floating group into the window: in the tabs of the first group holding a panel of `anchors` (the kind of panel it is), else at the
        right edge of the window."""
        keys = group.front_first()
        f = self.float_of(group)
        if f is not None:
            self.floats = [x for x in self.floats if x is not f]
        inside = self.groups()
        target = next((g for k in anchors if (g := self.group_of(k)) is not None and g in inside), None)
        if target is not None:
            target.panels += [k for k in keys if k not in target.panels]
            target.current = keys[0] if target.current is None else target.current
        elif self.root is None:
            self.root = Group(keys)
        else:
            self.put(keys, ROOT, "right")

    # -- keeping ------------------------------------------------------------------------------------
    def to_json(self):
        return {"v": 2, "root": self.root.to_json() if self.root is not None else None, "floats": [f.to_json() for f in self.floats]}

    def copy(self):
        return from_json(self.to_json(), None)


def _node(d, known):
    if "split" in d:
        kids = [(_node(c, known), s) for c, s in zip(d.get("children", []), d.get("sizes") or [1] * len(d.get("children", [])))]
        kids = [(c, s) for c, s in kids if c is not None]
        if not kids:
            return None
        return Split(H if d["split"] == H else V, [c for c, _ in kids], [float(s) for _, s in kids])
    keys = [k for k in d.get("panels", []) if known is None or k in known]
    return Group(keys, d.get("current")) if keys else None


def from_json(data, known):
    """A Layout from to_json()'s form (panels not in `known` dropped, a panel in two places kept once), or ValueError."""
    if not isinstance(data, dict) or data.get("v") != 2:
        raise ValueError("not a layout")
    try:
        lay = Layout(_node(data["root"], known) if data.get("root") else None)
        for f in data.get("floats", []):
            g = _node({"panels": f["group"]["panels"], "current": f["group"].get("current")}, known)
            if g is not None:
                geom = f.get("geom")
                lay.floats.append(Float(g, [int(x) for x in geom] if geom and len(geom) == 4 else None))
    except (KeyError, TypeError, ValueError, AttributeError, StopIteration) as exc:
        raise ValueError(str(exc)) from exc
    seen = set()
    for g in lay.all_groups():
        g.panels = [k for k in g.panels if not (k in seen or seen.add(k))]
        if g.current not in g.panels:
            g.current = g.panels[0] if g.panels else None
    lay.floats = [f for f in lay.floats if f.group.panels]
    if lay.root is not None:
        lay.root = lay._prune(lay.root)
    lay.tidy()
    return lay


def lock_key(window):
    """The settings key a window's lock (鎖定版面) is kept under; window: a name of the set of panels ("main", "audio", ...)."""
    return "dock_locked/" + str(window)


def as_flag(value):
    """A setting read back as a bool (an ini file gives "true" / "false" back as words)."""
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "on")
    return bool(value)


def of_qt(raw):
    """Whether these bytes are one of Qt's own (QMainWindow.saveState), from before the panels were a tree: no arrangement can be read from it."""
    return bytes(raw[:1]) in (b"\x00", b"\xff")


def dumps(layout):
    return json.dumps(layout.to_json(), ensure_ascii=False).encode("utf-8")


def loads(raw, known=None):
    """A Layout from dumps()'s bytes, or ValueError."""
    try:
        return from_json(json.loads(bytes(raw).decode("utf-8")), known)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(str(exc)) from exc
