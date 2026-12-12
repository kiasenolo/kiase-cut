"""KiaseDesign's document model: what 新增 / 開啟 / 儲存 work on (the file itself: kdesign.py).

A document is a KiaseCut project (`root`, kiasecut/project.py) used the way KiaseCut's 製圖 page uses one:

- an **artboard** is a 靜態複合片段 (a static compound: one picture, its tracks are the layers), `root["compounds"][kid]`.
  Its size is the compound's width / height; KiaseDesign's own keys on it: `design_fill` / `design_fill_on` (its fill, or
  transparent) and `design_clip` (剪輯內容: what lies outside it is not drawn);
- a **page** is an entry of `root["pages"]`: `{"id", "name", "artboards": [{"kid", "x", "y"}], "pasteboard": kid or absent}`
  - its artboards with where they are on the page (px), and the area outside them (暫存區) as one more static compound that
  no export and no KiaseCut link ever shows;
- a **layer** is a clip; its `id` is made once (edit.new_clip_id: random, unique in the whole document) and never changes -
  KiaseCut maps a linked artboard's layers by it;
- the **colour variables** are the project's 全局參數架 (`root["rack"]`);
- `root["design"]["frame"]`: the frame time-varying effects are frozen at (stored; only frame 0 is drawn today, WALLS.md #7).

Everything here is plain data (JSON): the undo history snapshots it. Core: QtCore / QtGui only, no widget.
"""
import os
import uuid

from kiasecut import assets, edit, fx, gpu, library, project
from kiasecut.session import OPEN_PREFIX, level_view

ARTBOARD = (1280, 840)
ARTBOARD_FILL = "#ffffff"
ARTBOARD_GAP = 100          # between an artboard and the next one added to its page (px)
FPS = 30
PREVIEW = 512               # preview.png: the first artboard, its longer side at most this many px


# -- folders ------------------------------------------------------------------------------------------------------------
def cache_dir():
    """KiaseDesign's cache folder (made): the pictures of opened files (assets/, by hash) and new shapes' SVGs (media/).
    $XDG_CACHE_HOME when set (every platform: the tests' own home), else the system's cache folder."""
    base = os.environ.get("XDG_CACHE_HOME")
    if not base:
        from PySide6.QtCore import QStandardPaths
        base = QStandardPaths.writableLocation(QStandardPaths.GenericCacheLocation) or os.path.join(os.path.expanduser("~"), ".cache")
    d = os.path.join(base, "KiaseDesign")
    os.makedirs(d, exist_ok=True)
    return d


def media_dir():
    """Where built-in shapes write their SVG (WALLS.md #6: a shape is a picture file). A save copies what the layers use
    into the file's assets/ - nothing depends on this folder once saved."""
    d = os.path.join(cache_dir(), "media")
    os.makedirs(d, exist_ok=True)
    return d


_media_dir = media_dir      # (the skeleton's name for it)


# -- pages and artboards -----------------------------------------------------------------------------------------------
def _new_page_id():
    return "p" + uuid.uuid4().hex[:10]


def pages(root):
    """The document's pages (the list itself)."""
    return root.setdefault("pages", [])


def page_of(root, kid):
    """The page artboard (or pasteboard) kid is on, or None."""
    for pg in pages(root):
        if pg.get("pasteboard") == kid or any(a["kid"] == kid for a in pg.get("artboards") or ()):
            return pg
    return None


def artboard_ids(root, page=None):
    """The artboards' compound ids, in order: of one page, or of every page."""
    comps = root.get("compounds") or {}
    return [a["kid"] for pg in ([page] if page is not None else pages(root)) for a in pg.get("artboards") or () if a["kid"] in comps]


def first_artboard(root, page=None):
    return next(iter(artboard_ids(root, page)), None)


def add_artboard(root, page, size=ARTBOARD, name=None, at=None):
    """A new empty artboard on page (at: its top left corner on the page; else right of the others). Its compound id."""
    comps = root["compounds"]
    kid = edit.add_compound(root, static=True, size=tuple(size))
    boards = page.setdefault("artboards", [])
    comps[kid]["name"] = name or "畫板 {n}".format(n=len(boards) + 1)
    if at is None:
        right = [a["x"] + comps[a["kid"]]["width"] for a in boards if a["kid"] in comps]
        at = (max(right) + ARTBOARD_GAP if right else 0, 0)
    boards.append({"kid": kid, "x": at[0], "y": at[1]})
    return kid


def add_page(root, name=None, size=ARTBOARD):
    """A new page with one empty artboard. The page."""
    pg = {"id": _new_page_id(), "name": name or "頁面 {n}".format(n=len(pages(root)) + 1), "artboards": []}
    pages(root).append(pg)
    add_artboard(root, pg, size)
    return pg


def pasteboard(root, page, make=True):
    """The compound id of page's pasteboard (暫存區: the layers outside every artboard), made when there is none yet."""
    kid = page.get("pasteboard")
    if kid in root["compounds"] or not make:
        return kid if kid in root["compounds"] else None
    kid = edit.add_compound(root, static=True, size=ARTBOARD)
    root["compounds"][kid]["name"] = "暫存區"
    root["compounds"][kid].update(design_fill_on=False, design_clip=False)
    page["pasteboard"] = kid
    return kid


def frame(root):
    """The frame time-varying effects are frozen at."""
    try:
        return max(0, int((root.get("design") or {}).get("frame") or 0))
    except (TypeError, ValueError):
        return 0


def set_frame(root, n):
    root.setdefault("design", {})["frame"] = max(0, int(n))


# -- new documents -----------------------------------------------------------------------------------------------------
def new(size=ARTBOARD):
    """(root, artboard id) of a new, empty document: one page, one artboard."""
    root = project.new(*size, FPS)
    root["design"] = {"frame": 0}
    root["pages"] = []
    edit.ROOTS.append(root)
    try:
        pg = add_page(root, size=size)
    finally:
        edit.ROOTS.pop()
    project.link(root)
    return root, pg["artboards"][0]["kid"]


empty = new                 # (the skeleton's name for it)


def _shape(root, level, key, c1, c2, name, x, y, w=None, h=None):
    """A built-in shape layer (assets key "shape.rect" / "shape.circle" / ...) placed at transform x, y (half-canvas
    units, y up), sized w x h canvas px."""
    W, H = level["width"], level["height"]
    p = assets.make(assets.get(key), c1, c2, W, H)
    if w:
        p["w"] = w
    if h:
        p["h"] = h
    path = assets.store(media_dir(), p)
    c = library.place_item(level, assets.item(p, path), None, 0)
    c["asset"] = p                              # (WALLS.md #6: MainWindow.on_shape_drawn's glue, copied)
    edit.rename_clip(level, c["id"], name)
    edit.set_param(level, c["id"], "transform", "x", x)
    edit.set_param(level, c["id"], "transform", "y", y)
    return c


def demo():
    """(root, artboard id) of the demo document the tests, the screenshots and the QA pass ask for (the program starts on
    its home tab, not with this): an artboard with a background, a rectangle, an ellipse, a text, a group (a star with a
    node effect, a badge) and a boolean group (a square minus a circle)."""
    root, kid = new()
    level = root["compounds"][kid]
    edit.ROOTS.append(root)                     # (edits of a compound's content look up the root through edit.ROOTS)
    try:
        _shape(root, level, "shape.rect", "#f4f1ea", "#000000", "Background", 0, 0, *ARTBOARD)
        _shape(root, level, "shape.rect", "#3d7bd9", "#000000", "Rectangle", -0.55, 0.25, 300, 180)
        _shape(root, level, "shape.circle", "#e8a33d", "#000000", "Ellipse", 0.0, 0.2, 220, 220)
        a = _shape(root, level, "shape.rect", "#2f9e6a", "#000000", "Square", -0.55, -0.45, 220, 220)
        b = _shape(root, level, "shape.circle", "#d94b4b", "#000000", "Hole", -0.45, -0.35, 160, 160)
        g = edit.make_group(root, level, [a["id"], b["id"]])
        edit.set_group_boolean(level, g["id"], "subtract")
        edit.rename_clip(level, g["id"], "Boolean")
        s1 = _shape(root, level, "shape.star", "#8a4fd1", "#000000", "Star", 0.5, -0.4, 200, 200)
        s2 = _shape(root, level, "shape.roundrect", "#ffd34d", "#000000", "Badge", 0.62, -0.62, 160, 50)
        edit.add_effect(level, s1["id"], fx.GRAPH)          # (a node effect: what the node editor shows when the star is picked)
        g2 = edit.make_group(root, level, [s1["id"], s2["id"]])
        edit.rename_clip(level, g2["id"], "Group")
        t = edit.add_text(level, 0, "KiaseDesign", style={"size": 9.0, "color": [0.12, 0.12, 0.14]})
        edit.rename_clip(level, t["id"], "Title")
        edit.set_param(level, t["id"], "transform", "x", 0.12)
        edit.set_param(level, t["id"], "transform", "y", 0.72)
        edit.flatten_static(level, root["fps"])
    finally:
        edit.ROOTS.pop()
    return root, kid


build = demo                # (the skeleton's name for it)


# -- pictures ----------------------------------------------------------------------------------------------------------
def artboard_view(root, kid):
    """The project-like dict the renderer is given for artboard kid (session.level_view), on a clear background."""
    return dict(level_view(root, [OPEN_PREFIX + kid], root["compounds"][kid]), clear_under=True)


def picture(root, kid, longest=None, fill=True):
    """Artboard kid as a QImage, drawn with the core's CPU renderer at frame 0: its layers over its own fill (fill;
    transparent when it has none). longest: its longer side in px (None: the artboard's own size)."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QImage, QPainter

    from kiasecut import render
    lvl = root["compounds"][kid]
    k = min(1.0, longest / max(lvl["width"], lvl["height"])) if longest else 1.0
    w, h = max(1, round(lvl["width"] * k)), max(1, round(lvl["height"] * k))
    was = gpu.enabled
    gpu.enabled = False
    try:
        img = render.Renderer().render(artboard_view(root, kid), 0, w, h, alpha=True)
    finally:
        gpu.enabled = was
    out = QImage(img.size(), QImage.Format_ARGB32_Premultiplied)
    out.fill(QColor(lvl.get("design_fill", ARTBOARD_FILL)) if fill and lvl.get("design_fill_on", True) else Qt.transparent)
    p = QPainter(out)
    p.drawImage(0, 0, img)
    p.end()
    return out


def preview(root):
    """preview.png's picture: the first artboard, small. None when the document has no artboard."""
    kid = first_artboard(root)
    return picture(root, kid, PREVIEW) if kid else None
