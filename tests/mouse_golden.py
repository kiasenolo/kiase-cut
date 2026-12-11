"""What the views' mouse did before 按鍵行為 (mousemap.py): each view is sent the middle button dragged and the wheel turned
with every mix of Ctrl / Shift / Alt (and the side buttons, which did nothing), and where its view went is written down.
test_mouse_views.py sends them again with KiaseCut 預設 and wants the very same; mouse_golden.json was made by

    QT_QPA_PLATFORM=offscreen python tests/mouse_golden.py > tests/mouse_golden.json

on the program before the views asked the map (main, 955490c). The node editors' scroll bars are written down as how far
they moved from where the view started: where a new view starts (it centres its scene) is the layout's, not the mouse's,
and is a pixel apart from one machine to another.
`geometry()` says the views' sizes, for a failure's message."""
import itertools
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("KIASECUT_PREVIEW_GL", "0")
os.environ.setdefault("KIASECUT_NODE_GL", "0")
os.environ.setdefault("KIASECUT_NO_WIKI_DEMOS", "1")

from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

APP = QApplication.instance() or QApplication([])

MODS = {"ctrl": Qt.ControlModifier, "shift": Qt.ShiftModifier, "alt": Qt.AltModifier}
COMBOS = [c for n in range(4) for c in itertools.combinations(MODS, n)]
BUTTONS = {"middle": Qt.MiddleButton, "back": Qt.BackButton, "forward": Qt.ForwardButton}


def qmods(combo):
    out = Qt.KeyboardModifier.NoModifier
    for m in combo:
        out |= MODS[m]
    return out


def r(x):
    return round(float(x), 5)


# --- the views: (make() -> (widget to send to, state() -> dict)) ---------------------------------------------
def timeline():
    from kiasecut.ui.timeline import Timeline
    from test_tracks import proj
    tl = Timeline()
    tl.resize(900, 400)
    p = proj()
    for i in range(8):
        p["tracks"].append({"id": f"x{i}", "kind": "video", "name": f"x{i}", "clips": []})
    tl.set_project(p)
    tl.px_per_s, tl.scroll_s = 100.0, 2.0
    return tl, lambda: {"s": r(tl.scroll_s), "y": r(tl.scroll_y), "px": r(tl.px_per_s), "vz": r(tl.vzoom)}


def preview(view3d=False):
    from kiasecut.ui.preview import Preview
    pv = Preview()
    pv.resize(960, 540)
    if view3d:
        from test_view3d import scene_view
        pv.set_scene(scene_view(), 1_000_000, "c1")
        pv.set_view3d(True)
        return pv, lambda: {k: r(v) for k, v in sorted(pv.render_camera().items()) if isinstance(v, (int, float))}
    from test_edit import S, proj
    pv.set_scene(proj(), S // 2, "c1")
    return pv, lambda: {"x": r(pv.pan.x()), "y": r(pv.pan.y()), "zoom": r(pv.zoom)}


def node():
    from test_node_editor import NodeEditor, clip_with
    from kiasecut import nodegraph as ng

    def build(e):
        for i in range(6):
            ng.add_node(e["graph"], {"type": ng.FILTER, "ref": "builtin:nodes/exposure"}, 400 * i, 300 * (i % 3), base="a")
        e["params"].update(ng.default_params(e["graph"]))
    ed = NodeEditor()
    ed.resize(900, 500)
    ed.show()
    ed.show_clip(clip_with(build))
    APP.processEvents()
    v = ed.view

    h0, v0 = v.horizontalScrollBar().value(), v.verticalScrollBar().value()

    def state():
        t = v.transform()
        return {"k": r(t.m11()), "h": v.horizontalScrollBar().value() - h0, "v": v.verticalScrollBar().value() - v0,
                "bx": r(v.backdrop_offset.x()), "by": r(v.backdrop_offset.y())}
    return v.viewport(), state


def sound_node():
    from kiasecut.ui.sound_node_editor import GraphView
    v = GraphView(None)
    v.resize(600, 400)
    v.show()

    h0, v0 = v.horizontalScrollBar().value(), v.verticalScrollBar().value()

    def state():
        t = v.transform()
        return {"k": r(t.m11()), "dx": r(t.dx()), "dy": r(t.dy()), "h": v.horizontalScrollBar().value() - h0,
                "v": v.verticalScrollBar().value() - v0}
    return v.viewport(), state


def curve():
    from kiasecut.ui.curve_editor import CurveCanvas
    cv = CurveCanvas()
    cv.resize(800, 400)
    S = 1_000_000
    keys = [[0, 0.0, 0, 0, 0, 0], [2 * S, 100.0, 0, 0, 0, 0]]
    cv.set_curves([{"label": "x", "factor": 1.0, "keys": keys, "static": 0.0}], 2 * S, 30.0, 0)
    return cv, lambda: {"t0": r(cv.t0), "t1": r(cv.t1), "lo": r(cv.vrange[0]), "hi": r(cv.vrange[1]),
                        "lane": r(getattr(cv, "lane_scroll", 0.0))}


def keysheet():
    from kiasecut.ui.keysheet import KeySheet
    from test_keysheet import clip
    ks = KeySheet()
    ks.resize(900, 500)
    ks.set_clip(clip(), 500_000, 30.0)
    ks.show()
    sh = ks.sheet
    return sh.viewport(), lambda: {"t0": r(sh.t0), "t1": r(sh.t1), "v": sh.verticalScrollBar().value(),
                                   "g": sorted([str(k), r(v[0]), r(v[1])] for k, v in sh.gzoom.items())}


VIEWS = {"timeline": timeline, "preview": preview, "view3d": lambda: preview(True), "node": node,
         "sound_node": sound_node, "curve": curve, "keysheet": keysheet}
# where on each view to press / turn the wheel, and where the drag ends
SPOTS = {"timeline": ((500, 200), (440, 170)), "preview": ((400, 260), (340, 230)), "view3d": ((400, 260), (340, 230)),
         "node": ((400, 250), (340, 220)), "sound_node": ((300, 200), (240, 170)), "curve": ((400, 200), (340, 170)),
         "keysheet": ((400, 60), (340, 40))}


def geometry():
    """The sizes the views had here (a failure on another machine: told apart from a layout of its own)."""
    out = {}
    for name, make in VIEWS.items():
        w, _state = make()
        out[name] = (w.width(), w.height())
        w.window().close()
    return out


def settle():
    """Every glide at once (慣性 0) and the posted events done."""
    APP.processEvents()


def drag(w, button, mods, a, b):
    QTest.mousePress(w, button, mods, QPoint(*a))
    QTest.mouseMove(w, QPoint((a[0] + b[0]) // 2, (a[1] + b[1]) // 2))
    QTest.mouseMove(w, QPoint(*b))
    QTest.mouseRelease(w, button, mods, QPoint(*b))
    settle()


def turn(w, mods, a, notches):
    at = QPointF(*a)
    QApplication.sendEvent(w, QWheelEvent(at, QPointF(w.mapToGlobal(at.toPoint())), QPoint(), QPoint(0, 120 * notches),
                                          Qt.NoButton, mods, Qt.NoScrollPhase, False))
    settle()


def run(only=None):
    """{view: {"middle ctrl": state after, "wheel ctrl": ..., ...}} with 慣性 off."""
    from kiasecut.ui import inertia, middledrag
    inertia.state.update(separate=False, all=0)
    middledrag.install()
    out = {}
    for name, make in VIEWS.items():
        if only and name not in only:
            continue
        got = {}
        for combo in COMBOS:
            label = "+".join(combo)
            for bname, button in BUTTONS.items():
                w, state = make()
                drag(w, button, qmods(combo), *SPOTS[name])
                got[f"{bname} {label}"] = state()
                w.window().close()
            for notches in (1, -2):
                w, state = make()
                turn(w, qmods(combo), SPOTS[name][0], notches)
                got[f"wheel{notches} {label}"] = state()
                w.window().close()
        w, state = make()
        got["start"] = state()
        w.window().close()
        out[name] = got
    return out


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1:] or None), indent=1, sort_keys=True))
