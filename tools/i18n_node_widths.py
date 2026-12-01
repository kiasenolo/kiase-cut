"""Which words do not fit a node of the default width, in either node editor.

    python tools/i18n_node_widths.py [language]      (default: en)

Every picture node is drawn with all its rows, and each label and each choice of its menus is
measured with the font the node is drawn with. A label cut short there ends in … on screen.
Run it with the system's own display (not offscreen): the widths are the fonts'."""
import glob
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["KIASECUT_NODE_GL"] = "0"
os.environ["KIASECUT_PREVIEW_GL"] = "0"

import tests  # noqa: E402,F401  (keeps QSettings out of the user's own)
from PySide6.QtCore import QRectF  # noqa: E402
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication, QStyleOptionGraphicsItem  # noqa: E402

from kiasecut import assets, fx, i18n, nodegraph as ng, soundfx, soundnodes, soundnumbers  # noqa: E402
from kiasecut.ui import look, node_editor, sound_node_editor as sne  # noqa: E402


def every_node():
    files = glob.glob(os.path.join(fx.PKG, "nodes", "*.glsl"))
    refs = set(fx.builtin_refs(nodes=True)) - set(fx.builtin_refs())
    refs |= set(node_editor.node_refs()) | {fx.BUILTIN + "nodes/" + os.path.basename(f)[:-5] for f in files}
    nodes = [{"type": ng.FILTER, "ref": r} for r in sorted(refs - {ng.PICTURE})]
    nodes += [{"type": ng.SOURCE, "kind": "text"}] + [{"type": ng.SOURCE, "kind": "vector", "op": op} for op, _n in ng.VECOPS]
    nodes += [{"type": ng.SOURCE, "kind": "shape", "asset": {"key": a.key}} for a in assets.ASSETS if a.cat == "shape"]
    return nodes + [{"type": ng.SOURCE, "kind": k} for k in ng.SOUND_PICTURES]


def cut_short(language):
    """[(node, "label" / "choice", the words, how many pixels too wide)]"""
    i18n.set_language(language)
    fx.shown = lambda *a: True                              # (the rows some settings hide, too)
    editor = node_editor.NodeEditor()
    editor.panel_opened = lambda *a: True
    clip = {"id": "c1", "type": "image", "effects": [fx.new_effect(fx.GRAPH, "e1")]}
    graph = clip["effects"][0]["graph"]
    ids = [ng.add_node(graph, node, i * 400.0, 0.0) for i, node in enumerate(every_node())]
    editor.show_clip(clip)

    out, fonts = [], {}
    elide = node_editor.fm_elide

    def measured(p, text, width):
        fonts["row"] = p.font()
        over = QFontMetricsF(p.font()).horizontalAdvance(text) - int(width)
        if over > 0:
            out.append((fonts["node"], "label", text, over))
        return elide(p, text, width)

    node_editor.fm_elide = measured
    image = QImage(800, 4000, QImage.Format_ARGB32)
    image.fill(QColor("black"))
    painter = QPainter(image)
    painter.setFont(QApplication.font())
    try:
        for nid in ids:
            item = editor.view.items_by_id[nid]
            fonts["node"] = item.title
            painter.save()
            item.paint(painter, QStyleOptionGraphicsItem())
            painter.restore()
            fm = QFontMetricsF(fonts.get("row", QApplication.font()))
            for r in item.rows:
                q = r["p"] if r["kind"] == "param" else None
                if q is None or q.type != "menu":
                    continue
                room = item.field_rect(r).width() - 20      # (the box less its margins and its ▾)
                for choice in q.items:
                    text = item.say_choice(q, choice)
                    over = fm.horizontalAdvance(text) - room
                    if over > 0:
                        out.append((item.title, "choice", text, over))
    finally:
        painter.end()
        node_editor.fm_elide = elide
    return out


def sound_cut_short(language):
    """The same of the sound nodes: a row holds its label on the left and its value on the right, and what does not
    fit runs over the other. The widths of a node as it is made; the font as the node paints it (11 px)."""
    i18n.set_language(language)
    font = QFont(QApplication.font())
    font.setPixelSize(11)
    fm = QFontMetricsF(font)
    nodes = [soundnodes.new_node(kind, 0.0, 0.0)
             for kind in list(soundfx.EFFECTS) + ["ext", "split", "merge", "mix"] + list(soundnumbers.TYPES)]
    out = []
    for node in nodes:
        own = node["type"] in sne.OWN_PICTURE or (soundfx.EFFECTS.get(node.get("effect")) or {}).get("visual")
        room = (sne.WIDE if own else sne.WIDTH) - 12 - 10
        if node["type"] == "fx":
            specs = (soundfx.EFFECTS.get(node["effect"]) or {}).get("params", [])
        else:
            specs = soundnumbers.specs(node) if node["type"] in soundnumbers.TYPES else []
        for p in specs:
            label = sne.say(node, p["label"])
            if p.get("choices"):
                values = [sne.say(node, c) for c in p["choices"]]
            else:                                    # (the longest of the ends and the default, as the row writes them)
                ends = [p["default"]] if p.get("free") else [p["min"], p["max"], p["default"]]
                values = [sne.value_text(p, v, node) for v in ends]
            value = max(values, key=fm.horizontalAdvance)
            over = fm.horizontalAdvance(label) + 8 + fm.horizontalAdvance(value) - room
            if over > 0:
                out.append((sne.title_text(node), "sound row", f"{label} | {value}", over))
    return out


def main(argv):
    app = QApplication.instance() or QApplication([])
    look.apply(app)
    language = argv[0] if argv else "en"
    out = cut_short(language) + sound_cut_short(language)
    seen = {}
    for node, kind, text, over in out:
        seen.setdefault((kind, text), [over, []])
        seen[(kind, text)][0] = max(seen[(kind, text)][0], over)
        if node not in seen[(kind, text)][1]:
            seen[(kind, text)][1].append(node)
    for (kind, text), (over, nodes) in seen.items():
        print(f"{kind}\t{over:5.1f} px\t{text!r}\t{nodes[0]}" + (f" +{len(nodes) - 1}" if len(nodes) > 1 else ""))
    print(f"{len(seen)} do not fit")
    return 1 if seen else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    code = main(sys.argv[1:])
    sys.stdout.flush()
    os._exit(code)                                          # (Qt's teardown of a widget never shown can crash)
