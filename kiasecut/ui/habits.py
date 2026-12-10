"""使用習慣: how the program behaves for people used to other ways. For now where the timeline's Ctrl+wheel (and a touchpad's
pinch) zooms around: the mouse pointer (預設), or a fixed place of the time area, given as a percent of its width (0 % is
its left edge: with the start of the video in view it stays where it is). Saved in the program's settings (load / save);
the timeline asks `zoom_x` each time it zooms."""

from ..i18n import N_

POINTER, FIXED = "pointer", "fixed"
ZOOM_ANCHORS = ((POINTER, N_("跟著滑鼠游標")), (FIXED, N_("固定位置")))

state = {"zoom_anchor": POINTER, "zoom_at": 0}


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


def save(settings):
    settings.setValue("zoom_anchor", state["zoom_anchor"])
    settings.setValue("zoom_at", state["zoom_at"])
