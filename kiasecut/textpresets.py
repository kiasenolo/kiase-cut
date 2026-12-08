"""Text presets of the 內建素材 tab (文字): a text clip's looks - colours, outline, background - to drag onto the timeline
(a new text clip with the words 輸入文字) or into the node editor (a text node set the same way). Their ident in the drag
data is "text:<key>"; fields are the ones of a clip's text (project.py), colours [r, g, b(, a)] (0 - 1)."""

import copy

from . import curves

PREFIX = "text:"
BLACK, WHITE = [0.0, 0.0, 0.0], [1.0, 1.0, 1.0]
OUTLINE = {"stroke_on": True, "stroke": 4.0, "stroke_align": "outside"}
BOX = {"bg_on": True, "bg_radius": 8.0}

US = 1_000_000


def _ramp(a, b, seconds, loop=False):
    """A number going from a to b in the first `seconds` of the clip (and again and again with loop)."""
    out = {"keys": [[0, a, 0.0, 0.0, 0.0, 0.0], [int(seconds * US), b, 0.0, 0.0, 0.0, 0.0]]}
    if loop:
        out["extrap"] = "loop"
    return out


def _sweep(seconds, loop=False, to=1.4):
    """文字動畫器 1's range moved on past the end of the words, letter after letter (the range starts over all of them)."""
    return _ramp(0.0, to, seconds, loop)


# 動畫 (text animators, see textanim.py): the first seconds of the clip, or all the time (loop)
ANIM = {"an_count": 1, "an1_on": True, "an1_based": "char", "an1_start": -0.15, "an1_end": 1.15}      # (a little more than the words: the first and the last are reached whole)
PREVIEW_US = 500_000                              # (the moment of an animated preset shown as its picture)

PRESETS = (
    ("white", "白字", {"color": WHITE}),
    ("black", "黑字", {"color": BLACK}),
    ("black_outline", "黑框白字", {"color": WHITE, "stroke_color": BLACK, **OUTLINE}),
    ("white_outline", "白框黑字", {"color": BLACK, "stroke_color": WHITE, **OUTLINE}),
    ("black_box", "黑底白字", {"color": WHITE, "bg_color": [0.0, 0.0, 0.0, 1.0], **BOX}),
    ("white_box", "白底黑字", {"color": BLACK, "bg_color": [1.0, 1.0, 1.0, 1.0], **BOX}),
    ("shadow", "白字陰影", {"color": WHITE, "shadow_on": True}),
    ("typewriter", "打字機", {"color": WHITE, "reveal": _ramp(0.0, 1.0, 1.5)}),
    ("fade_up", "逐字淡入上浮", {"color": WHITE, **ANIM, "an1_opacity": 0.0, "an1_pos_y": 40.0, "an1_offset": _sweep(1.5)}),
    ("pop_in", "逐字放大進場", {"color": WHITE, **ANIM, "an1_scale": 0.0, "an1_opacity": 0.0, "an1_rotation": -25.0,
                              "an1_offset": _sweep(1.5)}),
    ("blur_in", "逐字模糊進場", {"color": WHITE, **ANIM, "an1_blur": 24.0, "an1_opacity": 0.0, "an1_offset": _sweep(1.5)}),
    ("random_in", "隨機淡入", {"color": WHITE, **ANIM, "an1_opacity": 0.0, "an1_random": True, "an1_offset": _sweep(1.5)}),
    ("spread_in", "字距收攏", {"color": WHITE, **ANIM, "an1_tracking": 0.8, "an1_opacity": 0.0, "an1_amount": _ramp(1.0, 0.0, 1.2)}),
    ("wave", "波浪", {"color": WHITE, **ANIM, "an1_pos_y": -30.0, "an1_shape": "smooth", "an1_start": 0.0, "an1_end": 0.4,
                    "an1_offset": _ramp(-0.4, 1.0, 1.6, True)}),
    ("bounce", "彈跳", {"color": WHITE, **ANIM, "an1_pos_y": -50.0, "an1_scale": 1.3, "an1_shape": "triangle", "an1_start": 0.0,
                      "an1_end": 0.3, "an1_offset": _ramp(-0.3, 1.0, 1.2, True)}),
)
_BY_KEY = {k: (name, fields) for k, name, fields in PRESETS}


def ident(key):
    return PREFIX + key


def fields(text, still=False):
    """A copy of the looks of the preset an ident() names, or None. still: a number that has keys is its value at PREVIEW_US
    (for a picture, or a node, that cannot move)."""
    got = _BY_KEY.get(text[len(PREFIX):]) if text.startswith(PREFIX) else None
    if not got:
        return None
    out = {}
    for k, v in got[1].items():
        if isinstance(v, dict):
            out[k] = curves.value(v, PREVIEW_US) if still else copy.deepcopy(v)
        else:
            out[k] = list(v) if isinstance(v, list) else v
    return out
