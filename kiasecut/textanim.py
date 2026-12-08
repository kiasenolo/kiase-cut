"""文字動畫器 (After Effects' text animators): up to SLOTS of them, each a 範圍選擇器 (which letters it reaches, and how
much) and what it does to those letters (位置, 縮放, 旋轉, 不透明度, 字距, 模糊).

An animator is a few flat text fields (so every one can have keyframes like the rest of the text): an<slot>_<name>,
defaults in FIELDS.  Ranges are fractions of the whole text (the 起點 / 終點 / 偏移 of AE, shown as %).

  based   what the range is counted in: char (字元), nospace (字元，不含空白), word (詞), line (行)
  shape   how much of the effect each letter inside the range gets: square (方形), ramp_up (上斜坡), ramp_down (下斜坡),
          triangle (三角形), round (圓形), smooth (平滑)
  smooth  how soft the edges of a square range are, in letters (1 = one letter wide), inside the range
  random  the letters are reached in a shuffled order (seed 隨機種子)
  amount  how strongly the whole animator works

A letter's reach (0 - 1) times the animator's values is what is done to it: moved by pos_x / pos_y (px of a 1080-high
canvas), scaled to `scale` of its size, turned rotation degrees, `opacity` of its opacity, spaced tracking em further from
the next letter, and blurred blur px; with more animators the effects are added (position, turn, spacing, blur) or
multiplied (scale, opacity).
"""
import math
import random

SLOTS = 12                  # (as many as can be added: the 新增動畫器 button of the panel)
FIELDS = {"on": False, "start": 0.0, "end": 1.0, "offset": 0.0, "based": "char", "shape": "square", "smooth": 1.0,
          "random": False, "seed": 0.0, "amount": 1.0,
          "pos_x": 0.0, "pos_y": 0.0, "scale": 1.0, "rotation": 0.0, "opacity": 1.0, "tracking": 0.0, "blur": 0.0}
BASED = ("char", "nospace", "word", "line")
SHAPES = ("square", "ramp_up", "ramp_down", "triangle", "round", "smooth")
CHOICES = {"based": BASED, "shape": SHAPES}
EFFECTS = ("pos_x", "pos_y", "scale", "rotation", "opacity", "tracking", "blur")


def key(slot, name):
    return f"an{slot}_{name}"


# every flat field of every animator, with its default (text.py adds these to textlayout.DECOR)
DEFAULTS = {key(s, n): v for s in range(1, SLOTS + 1) for n, v in FIELDS.items()}
DEFAULTS["an_count"] = 0     # (how many are in the panel: the ones made, on or off)
CHOICE_KEYS = {key(s, n): c for s in range(1, SLOTS + 1) for n, c in CHOICES.items()}


def count(tx):
    """How many animators a text has (an_count, or more where a file has settings for later ones)."""
    n = int(tx.get("an_count") or 0)
    for s in range(SLOTS, n, -1):
        if any(key(s, name) in tx for name in FIELDS):
            return s
    return min(n, SLOTS)


def active(spec):
    """[(slot, {field: value})] of the animators that are on and change something."""
    out = []
    for s in range(1, SLOTS + 1):
        a = {n: spec.get(key(s, n), v) for n, v in FIELDS.items()}
        if not a["on"] or a["amount"] == 0:
            continue
        if a["based"] not in BASED:
            a["based"] = "char"
        if a["shape"] not in SHAPES:
            a["shape"] = "square"
        if any(a[n] != FIELDS[n] for n in EFFECTS):
            out.append((s, a))
    return out


def _shape(name, t):
    """How much a letter at t (0 - 1) along the range gets."""
    if not 0.0 <= t <= 1.0:
        return 0.0
    if name == "ramp_up":
        return t
    if name == "ramp_down":
        return 1.0 - t
    tri = 1.0 - abs(2.0 * t - 1.0)
    if name == "triangle":
        return tri
    if name == "round":
        return math.sqrt(max(0.0, 1.0 - (2.0 * t - 1.0) ** 2))
    if name == "smooth":
        return tri * tri * (3.0 - 2.0 * tri)
    return 1.0


def reach(a, n, rank):
    """How much of animator a (see active) letter number `rank` of n units gets (0 - 1)."""
    lo, hi = sorted((min(a["start"], a["end"]), max(a["start"], a["end"])))
    lo, hi = lo + a["offset"], hi + a["offset"]
    span = max(hi - lo, 1e-9)
    w = max(a["smooth"], 0.0) / n if a["shape"] == "square" else 0.0
    total = 0.0
    for k in range(8):                              # (the share of the unit's width that is in the range)
        x = (rank + (k + 0.5) / 8) / n
        if a["shape"] == "square":
            if w > 1e-9:                    # (the soft edge is inside the range, and only an edge that stands in the words:
                v = 1.0                     #  a range that is over the end of them reaches none, one that covers them all, all)
                if lo > 0.0:
                    v *= min(1.0, max(0.0, (x - lo) / w))
                if hi < 1.0:
                    v *= min(1.0, max(0.0, (hi - x) / w))
                if x < lo or x > hi:
                    v = 0.0
            else:
                v = 1.0 if lo <= x <= hi else 0.0
        else:
            v = _shape(a["shape"], (x - lo) / span)
        total += v
    return total / 8 * a["amount"]


def _units(lines, based):
    """(unit number of every glyph, as [[...] per line], count of units): letters, letters but spaces, words or lines."""
    out, n, in_word = [], 0, False
    for li, (glyphs, _w) in enumerate(lines):
        row = []
        for g in glyphs:
            space = g[1].isspace()
            if based == "line":
                row.append(li)
            elif based == "word":
                if space:
                    in_word = False
                    row.append(None)
                else:
                    if not in_word:
                        n += 1
                        in_word = True
                    row.append(n - 1)
            elif based == "nospace":
                if space:
                    row.append(None)
                else:
                    row.append(n)
                    n += 1
            else:
                row.append(n)
                n += 1
        in_word = False
        out.append(row)
    return out, (len(lines) if based == "line" else n)


def neutral():
    return {"dx": 0.0, "dy": 0.0, "scale": 1.0, "sx": 1.0, "sy": 1.0, "rot": 0.0, "alpha": 1.0, "track": 0.0, "blur": 0.0}


def states(spec, lines):
    """[[state or None for each glyph] for each line]: what the animators do to every letter, as
    {"dx", "dy", "scale", "rot", "alpha", "track", "blur"} (px at canvas scale 1, em, degrees); None where nothing."""
    anims = active(spec)
    if not anims:
        return None
    out = [[neutral() for _ in g] for g, _w in lines]
    for _s, a in anims:
        units, n = _units(lines, a["based"])
        if n <= 0:
            continue
        order = list(range(n))
        if a["random"]:
            random.Random(int(a["seed"])).shuffle(order)
        for li, row in enumerate(units):
            for gi, u in enumerate(row):
                if u is None:
                    continue
                r = reach(a, n, order[u])
                if r <= 0:
                    continue
                st = out[li][gi]
                st["dx"] += r * a["pos_x"]
                st["dy"] += r * a["pos_y"]
                st["scale"] *= 1.0 + r * (a["scale"] - 1.0)
                st["rot"] += r * a["rotation"]
                st["alpha"] *= 1.0 + r * (a["opacity"] - 1.0)
                st["track"] += r * a["tracking"]
                st["blur"] += r * a["blur"]
    return out


def pad(spec, base_em, px):
    """Room (px) the picture needs for the most the animators can move, grow and blur a letter."""
    room = 0.0
    for _s, a in active(spec):
        room += (math.hypot(a["pos_x"], a["pos_y"]) * px + max(a["scale"] - 1.0, 0.0) * base_em
                 + 3 * max(a["blur"], 0.0) * px) * abs(a["amount"])
    return int(math.ceil(room))
