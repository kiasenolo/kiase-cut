"""KiaseDesign's small hard-coded document, built with KiaseCut's project model (no file format yet).

A design is a KiaseCut project holding one 靜態複合片段 (a static compound: one picture, its tracks are the layers) - the
model KiaseCut's 製圖 page already edits as a picture. The "artboard" is that compound (its width / height). Shapes are
built-in assets (assets.py) whose SVG must be written somewhere (assets.store): a scratch folder, since nothing is saved.
"""
import os
import tempfile

from kiasecut import assets, edit, fx, library, project

ARTBOARD = (1280, 840)


def _media_dir():
    """Where built-in shapes write their SVG (WALLS.md #6: a shape is a picture file, even with no project folder)."""
    d = os.path.join(tempfile.gettempdir(), "kiasedesign-media")
    os.makedirs(d, exist_ok=True)
    return d


def _shape(root, level, key, c1, c2, name, x, y, w=None, h=None):
    """A built-in shape layer (assets key "shape.rect" / "shape.circle" / ...) placed at transform x, y (half-canvas
    units, y up), sized w x h canvas px."""
    W, H = level["width"], level["height"]
    p = assets.make(assets.get(key), c1, c2, W, H)
    if w:
        p["w"] = w
    if h:
        p["h"] = h
    path = assets.store(_media_dir(), p)
    c = library.place_item(level, assets.item(p, path), None, 0)
    c["asset"] = p                              # (WALLS.md #6: MainWindow.on_shape_drawn's glue, copied)
    edit.rename_clip(level, c["id"], name)
    edit.set_param(level, c["id"], "transform", "x", x)
    edit.set_param(level, c["id"], "transform", "y", y)
    return c


def build():
    """(root project, artboard compound id): an artboard with a background, a rectangle, an ellipse, a text, a group (a
    star with a node effect, a badge) and a boolean group (a square minus a circle)."""
    root = project.new(*ARTBOARD, 30)
    kid = edit.add_compound(root, static=True, size=ARTBOARD)
    level = root["compounds"][kid]
    level["name"] = "畫板 1"
    project.link(root)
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
    root["pages"] = [{"kid": kid, "name": "頁面 1"}]
    return root, kid


def empty(n=2):
    """(root, artboard id) of a new, empty document: one artboard of the same size."""
    root = project.new(*ARTBOARD, 30)
    kid = edit.add_compound(root, static=True, size=ARTBOARD)
    root["compounds"][kid]["name"] = "畫板 1"
    project.link(root)
    root["pages"] = [{"kid": kid, "name": "頁面 1"}]
    return root, kid
