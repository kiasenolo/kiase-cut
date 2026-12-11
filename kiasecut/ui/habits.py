"""使用習慣: how the program behaves for people used to other ways. Where the timeline's Ctrl+wheel (and a touchpad's
pinch) zooms around: the mouse pointer (預設), or a fixed place of the time area, given as a percent of its width (0 % is
its left edge: with the start of the video in view it stays where it is). And the CHOICES: a scroll bar under the tracks,
what Delete does, where a clip added from a list goes, what the node editor's wheel does, whether the wheel alone changes a
value, what a click on empty track space does. Saved in the program's settings (load / save); the places that do these ask
`state` each time."""

from ..i18n import N_

POINTER, FIXED = "pointer", "fixed"
ZOOM_ANCHORS = ((POINTER, N_("跟著滑鼠游標")), (FIXED, N_("固定位置")))

# key: (the default first, then the others), with the words of each in the settings page
CHOICES = {
    "hscroll": ((False, N_("不顯示")), (True, N_("顯示"))),
    "delete": (("gap", N_("留下空隙")), ("close", N_("後面的片段補上空隙"))),
    "add_at": (("playhead", N_("播放頭的位置（新的軌道）")), ("end", N_("接在軌道最後面"))),
    "node_wheel": (("zoom", N_("縮放（像 Blender）")), ("scroll", N_("捲動畫面，Ctrl+滾輪縮放"))),
    "value_wheel": (("ctrl", N_("要按住 Ctrl")), ("direct", N_("直接改"))),
    "empty_click": (("seek", N_("播放頭移過去")), ("deselect", N_("只取消選取"))),
}

state = {"zoom_anchor": POINTER, "zoom_at": 0, **{k: v[0][0] for k, v in CHOICES.items()}}


def zoom_x(pointer_x, left, right, own=None):
    """The x the time zooms around: the pointer's, or the fixed place between left and right (the time area). own: a
    state to ask instead (the settings page's preview, before OK)."""
    st = own or state
    if st["zoom_anchor"] != FIXED:
        return pointer_x
    return left + (right - left) * st["zoom_at"] / 100.0


def load(settings):
    anchor = str(settings.value("zoom_anchor", POINTER))
    state["zoom_anchor"] = anchor if anchor in (POINTER, FIXED) else POINTER
    try:
        state["zoom_at"] = max(0, min(100, int(settings.value("zoom_at", 0))))
    except (TypeError, ValueError):
        state["zoom_at"] = 0
    for key, options in CHOICES.items():
        v = settings.value("habit_" + key, options[0][0])
        if isinstance(options[0][0], bool):
            v = v in (True, "true", "1", 1)
        state[key] = v if v in [o[0] for o in options] else options[0][0]


def save(settings):
    settings.setValue("zoom_anchor", state["zoom_anchor"])
    settings.setValue("zoom_at", state["zoom_at"])
    for key in CHOICES:
        settings.setValue("habit_" + key, state[key])


def value_wheel(mods):
    """Whether a wheel with these keys held changes the value under it: Ctrl alone, or (直接改) no key too."""
    from PySide6.QtCore import Qt
    mods = mods & ~Qt.KeypadModifier
    return mods == Qt.ControlModifier or state["value_wheel"] == "direct" and mods == Qt.NoModifier
