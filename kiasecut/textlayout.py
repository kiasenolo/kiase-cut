"""Text rendering that reproduces Jianying's layout.

Calibrated frame by frame against a Jianying export:
  * em (px) = font size * PX_PER_FONT_UNIT on a 1080-high canvas, times the clip scale
  * letter spacing adds letter_spacing * em between characters (not after the last)
  * line pitch is exactly em * (1 + line_spacing) for fonts with ascent + descent = 1 em
  * the box grows to fit glyphs above the ascent (first line) / below the descent (last)
  * lines are centred (or, by spec["align"], left / right aligned or justified: every line
    but the last spread to the widest one, as CSS does); the box centre is the clip
    position; italic shears every line about its own middle, so the lines stay aligned as
    they were (spec["italic_each"] off: the whole text about its centre, as one)
  * a 文字框 (box_w / box_h, in px of a 1080-high canvas at scale 1; 0 or none: as wide /
    as high as the text, the default) is like Lunacy's fixed-size text: lines wrap at its
    width (a Latin word goes down whole, CJK breaks anywhere) and the text sits at its top,
    middle or bottom (spec["valign"]); text that does not fit runs over it. Its centre is
    the clip position
  * text on a path (路徑文字): spec["path_pts"] [[x, y], ...] (px of a 1080-high canvas at scale 1, the polyline's bounding box centred
    on 0) sets every glyph on it, turned to the line, from spec["path_offset"] (0 - 1 of the line's length, where the text starts;
    its alignment says which end of it: the left, middle or right) - lines below the first sit under it, off the line's left. The
    image is as big as the polyline plus room for the text round it; 文字框, justify, slant and the background do not apply
  * a shadow (shadow_on: the drawn text and its outline in shadow_color, moved shadow_x /
    shadow_y and blurred by shadow_blur) and a background (bg_on: a rectangle in bg_color
    round the text's frame, bg_pad_l / _r / _t / _b (left, right, top, bottom) further out -
    less than 0: inside it - with corners of bg_radius; a file with only bg_pad has it on every side); lengths in px of a 1080-high canvas at scale 1, colours [r, g, b, a] (DECOR)
"""
import json
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import curves, fonts

PX_PER_FONT_UNIT = 11.13
DECOR = {"shadow_on": False, "shadow_color": [0.0, 0.0, 0.0, 0.6], "shadow_x": 4.0, "shadow_y": 4.0,
         "shadow_blur": 6.0, "bg_on": False, "bg_color": [0.0, 0.0, 0.0, 0.6], "bg_pad": 12.0, "bg_radius": 0.0,
         "bg_pad_l": 12.0, "bg_pad_r": 12.0, "bg_pad_t": 12.0, "bg_pad_b": 12.0}
PADS = ("l", "r", "t", "b")                      # the background's padding, side by side (bg_pad: every side, older files)
FALLBACK_FONTS = [
    r"C:\Windows\Fonts\GenSekiGothic2-M.ttc", r"C:\Windows\Fonts\msjh.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/system/fonts/NotoSansCJK-Regular.ttc",       # Android
]
_fonts = {}
MAX_FONTS = 24      # a CJK face is ~10 MB in memory: a size that is animated asks for a new one every frame


def font(path, size):
    if not isinstance(path, (str, bytes, os.PathLike)):
        path = None                             # (PIL's built-in font has no file: its .path is a BytesIO)
    size = max(size, 0.01)                      # (字號 0: FreeType wants more than nothing; draws nothing seen)
    # (asked for once a character: no look at the disk unless the font is not open yet - hundreds of words took a fifth of a
    # second a layout for it)
    key = (path, round(size * 100), fonts.map_key())
    got = _fonts.pop(key, None)
    if got is None:
        path = fonts.resolve(path)              # a font this system lacks: its stand-in (font map)
        while len(_fonts) >= MAX_FONTS:
            del _fonts[next(iter(_fonts))]
        for p in [path] + FALLBACK_FONTS:
            if p and fonts.exists(p):
                got = _open(p, size)
                break
        else:
            got = ImageFont.load_default(size)
    _fonts[key] = got                           # (most recently used last)
    return got


def _open(name, size):
    """The font a font's name ("path" or "path|N", fonts.py) stands for; its .kc_name says which
    face it is (face_name). A collection without that face any more gives its first."""
    file, face = fonts.split(name)
    try:
        f = ImageFont.truetype(file, size, index=face)
    except OSError:
        if not face:
            raise
        face, f = 0, ImageFont.truetype(file, size, index=0)
    f.kc_name = fonts.join(file, face)
    return f


def face_name(f):
    """The name (file and face) of a font made by font(): what to ask for it again with. Its
    .path alone does not say the face."""
    return getattr(f, "kc_name", f.path)


def forget():
    """Drop the opened fonts (the installed ones changed)."""
    _fonts.clear()
    _has.clear()
    _fallbacks.clear()


_has = {}
_fallbacks = {}                                 # FALLBACK_FONTS: whether this computer has it


def has_glyph(f, ch):
    """Whether font f draws ch (a font without it draws its "missing" box, the same one it
    draws for a code point no font has)."""
    if ch.isspace() or ord(ch) < 128:
        return True
    key = (face_name(f), ch)
    if key not in _has:
        try:
            _has[key] = bytes(f.getmask(ch)) != bytes(f.getmask("\uffff"))
        except (OSError, ValueError):
            _has[key] = True
    return _has[key]


def with_fallback(f, ch, em):
    """f, or a font that has ch (a Latin-only font picked for Chinese text, say)."""
    if has_glyph(f, ch):
        return f
    for p in FALLBACK_FONTS:
        here = _fallbacks.get(p)
        if here is None:
            here = _fallbacks[p] = os.path.exists(p)
        if here and p != face_name(f):
            g = font(p, em)
            if has_glyph(g, ch):
                return g
    return f


# the text fields that can have keyframes, besides the words
ANIM_FIELDS = ("size", "color", "fill", "stroke_on", "stroke_color", "stroke", "stroke_align",
               "letter_spacing", "line_spacing", "italic_deg", "italic_each", "font_path", "align", "valign",
               "box_w", "box_h", "path_offset")


def _style_at(spec, i):
    for st in spec.get("styles") or []:
        a, b = st.get("range", [0, len(spec["content"])])
        if a <= i < b:
            return st
    return {}


def boxed(tx):
    """Whether text spec tx has a fixed frame (文字框): a width it wraps in or a height it
    sits in (box_w / box_h above 0, either can have keyframes)."""
    return not tx.get("path_pts") and any(curves.max_abs(tx.get(k) or 0.0) > 0 for k in ("box_w", "box_h"))


def _wordish(ch):
    """A letter or digit of a word that wraps whole (not CJK, which breaks anywhere)."""
    return ch.isalnum() and ord(ch) < 0x2E80


def _layout(spec, scale, canvas_h):
    text = spec["content"]
    unit = PX_PER_FONT_UNIT * canvas_h / 1080 * scale
    base_em = spec.get("size", 5.0) * unit
    ls = spec.get("letter_spacing", 0.0)
    lsp = spec.get("line_spacing", 0.0)
    path = spec.get("font_path")
    px = canvas_h / 1080 * scale
    fix_w = max(0.0, spec.get("box_w") or 0.0) * px
    fix_h = max(0.0, spec.get("box_h") or 0.0) * px
    limit = fix_w + 0.01 * base_em                # (a width measured from the text fits it again)

    def rebase(glyphs):
        x0 = glyphs[0][0] if glyphs else 0.0
        return [(g[0] - x0,) + g[1:] for g in glyphs]

    def width(glyphs):
        return glyphs[-1][0] + glyphs[-1][4] if glyphs else 0.0

    lines, cur = [], []
    for i, ch in enumerate(text):
        if ch == "\n":
            lines.append(cur)
            cur = []
            continue
        st = _style_at(spec, i)
        em = st.get("size", spec.get("size", 5.0)) * unit
        f = with_fallback(font(st.get("font_path") or path, em), ch, em)
        col = st.get("color") or spec.get("color") or [1, 1, 1]
        rgba = tuple(int(round(v * 255)) for v in col[:3]) + (255,)
        # unhinted advance: small sizes round each glyph and drift across a long line
        adv = font(face_name(f), 1000).getlength(ch) / 1000 * em
        x = width(cur) + ls * base_em if cur else 0.0
        if fix_w and cur and x + adv > limit:      # 文字框: wrap
            if ch.isspace():
                lines.append(cur)
                cur = []
                continue
            sp = next((j for j in range(len(cur) - 1, -1, -1) if cur[j][1].isspace()), None)
            if _wordish(ch) and sp is not None and sp > 0 and all(_wordish(g[1]) for g in cur[sp + 1:]):
                lines.append(cur[:sp])             # a word goes down whole
                cur = rebase(cur[sp + 1:])
            else:
                lines.append(cur)
                cur = []
            x = width(cur) + ls * base_em if cur else 0.0
        cur.append((x, ch, f, rgba, adv))
    lines.append(cur)
    lines = [(g, width(g)) for g in lines]

    # PIL rounds metrics up to whole pixels; use exact ratios
    asc, desc = (m / 1000 * base_em for m in font(path, 1000).getmetrics())
    line_h = asc + desc
    step = line_h + lsp * base_em
    content_w = max(w for _, w in lines)

    def ink(glyphs, top):
        vals = [(-g[2].getbbox(g[1], anchor="ls")[1]) if top else g[2].getbbox(g[1], anchor="ls")[3]
                for g in glyphs if g[1].strip()]
        return max(vals, default=0)

    ext_top = max(0.0, ink(lines[0][0], True) - asc)
    ext_bot = max(0.0, ink(lines[-1][0], False) - desc)
    content_h = ext_top + line_h + step * (len(lines) - 1) + ext_bot
    fw, fh = fix_w or content_w, fix_h or content_h
    # where the text's top is, from the frame's centre (垂直對齊)
    ct = {"middle": -content_h / 2, "bottom": fh / 2 - content_h}.get(spec.get("valign"), -fh / 2)
    return dict(lines=lines, base_em=base_em, asc=asc, desc=desc, step=step, ext_top=ext_top, fw=fw, fh=fh, ct=ct,
                half_w=max(fw / 2, content_w - fw / 2), half_h=max(fh / 2, -ct, ct + content_h))


def _line_x(align, lines, li, fw):
    """(left of line li from the frame's centre, px added between every two of its characters)."""
    glyphs, lw = lines[li]
    left = -fw / 2
    ox = {"left": left, "justify": left, "right": left + fw - lw}.get(align, -lw / 2)
    spread = 0.0
    if align == "justify" and li < len(lines) - 1 and len(glyphs) > 1:
        spread = (fw - lw) / (len(glyphs) - 1)          # between every two characters
    return ox, spread


def slant_of(spec):
    return math.tan(math.radians(spec.get("italic_deg", 0.0) or 0.0))


def line_slant(spec, lay, li):
    """px line li is moved sideways before the whole picture is slanted about its centre: what makes that a slant about the
    line's own middle (italic_each, 逐行斜; on unless turned off)."""
    if not spec.get("italic_each", True):
        return 0.0
    middle = lay["ct"] + lay["ext_top"] + li * lay["step"] + (lay["asc"] + lay["desc"]) / 2
    return slant_of(spec) * middle


# -- words being typed: the caret and the selection are part of the picture (spec["editing"]), so every effect is on them too --------

SELECTION = (77, 163, 255, 150)
_carets = {}


def _line_spans(text, lines):
    """[(first index in text of each laid-out line, [index of each of its characters])]: a line ends at a "\\n" or where it
    wraps, and a space it wraps at is on neither line."""
    out, pos = [], 0
    for li, (glyphs, _w) in enumerate(lines):
        start, at = pos, []
        for g in glyphs:
            while pos < len(text) - 1 and text[pos] != g[1]:
                pos += 1
            at.append(pos)
            pos += 1
        out.append((at[0] if at else start, at))
        if li + 1 < len(lines) and pos < len(text):
            following = lines[li + 1][0]
            if text[pos] == "\n" or text[pos].isspace() and (not following or following[0][1] != text[pos]):
                pos += 1
    return out


def _stops(spec, lay, geo):
    """The places a caret can be, line by line: [(index in the words, its top, its bottom)], px from the picture's centre,
    before the slant."""
    lines, asc, desc = lay["lines"], lay["asc"], lay["desc"]
    align = spec.get("align") or "center"
    out = []
    for li, ((start, at), (glyphs, lw)) in enumerate(zip(_line_spans(spec["content"], lines), lines)):
        n = len(glyphs)
        index = at + [at[-1] + 1 if at else start]
        if geo:
            offset = float(spec.get("path_offset") or 0.0) * geo.length
            s0 = {"right": offset - lw, "center": offset - lw / 2}.get(align, offset)
            down = li * lay["step"]
            stops = []
            for i, gx in zip(index, [g[0] for g in glyphs] + [lw]):
                (x, y), deg = geo.at(s0 + gx)
                nx, ny = -math.sin(math.radians(deg)), math.cos(math.radians(deg))
                stops.append((i, (x + nx * (down - asc), y + ny * (down - asc)), (x + nx * (down + desc), y + ny * (down + desc))))
        else:
            ox, spread = _line_x(align, lines, li, lay["fw"])
            ox += line_slant(spec, lay, li)
            top = lay["ct"] + lay["ext_top"] + li * lay["step"]
            xs = [ox + g[0] + j * spread for j, g in enumerate(glyphs)] + [ox + lw + max(n - 1, 0) * spread]
            stops = [(i, (x, top), (x, top + asc + desc)) for i, x in zip(index, xs)]
        out.append(stops)
    return out


def carets(spec, canvas_h=1080):
    """_stops at scale 1 as they show (slanted): for the mouse and the keys on words typed on the picture."""
    key = json.dumps([{k: v for k, v in spec.items() if k != "editing"}, canvas_h, fonts.map_key()], sort_keys=True, default=str)
    got = _carets.get(key)                      # (asked for at every move of the mouse over them)
    if got is None:
        lay = _layout(spec, 1.0, canvas_h)
        m = _margins(spec, 1.0, canvas_h, lay)
        k = m["shear"]
        got = [[(i, (a[0] - k * a[1], a[1]), (b[0] - k * b[1], b[1])) for i, a, b in line] for line in _stops(spec, lay, m["geo"])]
        if len(_carets) >= 16:
            del _carets[next(iter(_carets))]
        _carets[key] = got
    return got


def _draw_editing(spec, lay, geo, im, W, H):
    """im with the selection behind the words, a line under those the input method is still composing, and the caret."""
    ed = spec["editing"]
    text, em = spec["content"], lay["base_em"]
    lines = _stops(spec, lay, geo)
    at = lambda p: (W / 2 + p[0], H / 2 + p[1])
    lo, hi = sorted((ed.get("caret", 0), ed.get("anchor", ed.get("caret", 0))))
    if hi > lo:
        under = Image.new("RGBA", im.size, (0, 0, 0, 0))
        dr = ImageDraw.Draw(under)
        for line in lines:
            for (i, a, b), (j, c, d) in zip(line, line[1:]):
                if i >= lo and j <= hi:
                    dr.polygon([at(a), at(c), at(d), at(b)], fill=SELECTION)
            i, a, b = line[-1]
            if lo <= i < hi and i < len(text) and text[i] == "\n":           # (the line break is selected too)
                more = em * 0.3
                dr.polygon([at(a), at((a[0] + more, a[1])), at((b[0] + more, b[1])), at(b)], fill=SELECTION)
        under.alpha_composite(im)
        im = under
    color = spec.get("color") if spec.get("fill", True) else spec.get("stroke_color")
    color = tuple(int(round(v * 255)) for v in (color or [1, 1, 1])[:3]) + (255,)
    over = Image.new("RGBA", im.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(over)
    thick = max(1, int(round(em * 0.05)))
    first, last = ed.get("compose") or (0, 0)
    for line in lines:
        for (i, a, b), (j, c, d) in zip(line, line[1:]):
            if first <= i < last:
                low = lambda p, q: at((p[0] + (q[0] - p[0]) * 0.97, p[1] + (q[1] - p[1]) * 0.97))
                dr.line([low(a, b), low(c, d)], fill=color, width=thick)
    if ed.get("on", True):
        found = next((s for line in reversed(lines) for s in line if s[0] == ed.get("caret", 0)), None)
        if found:
            dr.line([at(found[1]), at(found[2])], fill=color, width=max(2, int(round(em * 0.06))))
    im.alpha_composite(over)
    return im


def frame_size(spec, canvas_h=1080, scale=1.0):
    """(w, h) of the text's frame in px: its 文字框 where fixed, else what the text takes up
    (without render's margin for overhangs and slant)."""
    lay = _layout(spec, scale, canvas_h)
    return lay["fw"], lay["fh"]


class PathGeo:
    """A polyline (points px) with its cumulative lengths: where a distance along it is, and which way it runs there (the line
    goes on straight past its ends)."""

    def __init__(self, pts):
        self.pts = [(float(x), float(y)) for x, y in pts]
        self.cum = [0.0]
        for a, b in zip(self.pts, self.pts[1:]):
            self.cum.append(self.cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        self.length = self.cum[-1]
        xs, ys = [p[0] for p in self.pts], [p[1] for p in self.pts]
        self.w, self.h = (max(xs) - min(xs), max(ys) - min(ys)) if self.pts else (0.0, 0.0)

    def at(self, s):
        """((x, y), degrees clockwise on a y-down canvas) at distance s."""
        pts, cum = self.pts, self.cum
        if len(pts) < 2 or self.length <= 0:
            return (pts[0] if pts else (0.0, 0.0)), 0.0
        i = 0
        if s >= self.length:
            i = len(pts) - 2
        elif s > 0:
            lo, hi = 0, len(pts) - 1
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if cum[mid] <= s:
                    lo = mid
                else:
                    hi = mid
            i = lo
        a, b = pts[i], pts[i + 1]
        seg = cum[i + 1] - cum[i]
        while seg <= 1e-9 and i > 0:                      # (a point on top of the one before it has no direction)
            i -= 1
            a, b, seg = pts[i], pts[i + 1], cum[i + 1] - cum[i]
        u = (s - cum[i]) / seg if seg > 1e-9 else 0.0
        return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u), math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def _draw_on_path(spec, lay, geo, px, im, glyph_mask, fill_on, W, H):
    """Every glyph of the laid-out text on the polyline geo (px): a tile each, turned to the line, put on im (and its outline mask)."""
    align = spec.get("align") or "center"
    start = float(spec.get("path_offset") or 0.0) * geo.length
    em = lay["base_em"]
    T = int(em * 2.4) + 8
    T += T % 2
    for li, (glyphs, lw) in enumerate(lay["lines"]):
        s0 = {"right": start - lw, "center": start - lw / 2}.get(align, start)
        down = li * lay["step"]
        for gx, ch, f, rgba, adv in glyphs:
            if not ch.strip():
                continue
            (x, y), deg = geo.at(s0 + gx + adv / 2)
            a = math.radians(deg)
            x, y = x - math.sin(a) * down, y + math.cos(a) * down       # (below the line, off its left)
            for target, color in ((im, rgba if fill_on else (0, 0, 0, 0)), (glyph_mask, 255)):
                if target is None:
                    continue
                tile = Image.new("RGBA" if target is im else "L", (T, T), 0)
                ImageDraw.Draw(tile).text((T / 2 - adv / 2, T / 2), ch, font=f, fill=color, anchor="ls")
                tile = tile.rotate(-deg, resample=Image.BICUBIC, center=(T / 2, T / 2))
                dx, dy = int(round(W / 2 + x - T / 2)), int(round(H / 2 + y - T / 2))
                x0, y0, x1, y1 = max(dx, 0), max(dy, 0), min(dx + T, W), min(dy + T, H)
                if x1 <= x0 or y1 <= y0:
                    continue
                tile = tile.crop((x0 - dx, y0 - dy, x1 - dx, y1 - dy))
                if target is im:
                    im.alpha_composite(tile, (x0, y0))
                else:
                    region = target.crop((x0, y0, x1, y1))
                    target.paste(Image.fromarray(np.maximum(np.asarray(region), np.asarray(tile))), (x0, y0))


def _dilate(a, r):
    """a (uint8, H x W) grown by a round brush of radius r px: every pixel takes the largest value within r."""
    if r <= 0:
        return a
    h, w = a.shape
    pad = np.pad(a, r)
    rows = [int(math.sqrt(r * r - dy * dy) + 0.5) for dy in range(-r, r + 1)]
    out = a.copy()
    wide = pad                                               # pad grown sideways by k px
    for k in range(r + 1):
        if k:
            wide = np.maximum(wide, np.maximum(np.roll(pad, k, 1), np.roll(pad, -k, 1)))
        for i, hw in enumerate(rows):
            if hw == k:
                np.maximum(out, wide[i:i + h, r:r + w], out=out)
    return out


def _margins(spec, scale, canvas_h, lay):
    """What render draws round the laid-out text, and the size (W, H) of the image it makes for that."""
    base_em = lay["base_em"]
    shear = math.tan(math.radians(spec.get("italic_deg", 0.0)))
    stroke_width = max(0, int(round(spec.get("stroke", 2.0) * canvas_h / 1080 * scale))) \
        if spec.get("stroke_on", False) else 0
    stroke_align = spec.get("stroke_align", "inside")
    pad = int(base_em * (0.3 + abs(shear))) + (stroke_width if stroke_align != "inside" else 0) + 4
    px = canvas_h / 1080 * scale
    d = {k: spec.get(k, v) for k, v in DECOR.items()}
    shadow = d["shadow_on"] and _rgba(d["shadow_color"])[3] > 0
    sx = sy = blur = 0.0
    if shadow:                                          # room for the shadow's offset and blur
        sx, sy, blur = d["shadow_x"] * px, d["shadow_y"] * px, max(0.0, d["shadow_blur"]) * px
        pad += int(math.ceil(max(abs(sx), abs(sy)) + 2 * blur))
    pads = {k: (spec[f"bg_pad_{k}"] if f"bg_pad_{k}" in spec else d["bg_pad"]) * px for k in PADS}
    if d["bg_on"]:
        pad = max(pad, int(math.ceil(max(pads.values()))) + 2)
    geo = PathGeo([(x * px, y * px) for x, y in spec["path_pts"]]) if spec.get("path_pts") else None
    if geo:
        d["bg_on"], shear = False, 0.0
        pad += int(base_em * 1.4)
        W, H = int(math.ceil(geo.w)) + 2 * pad, int(math.ceil(geo.h)) + 2 * pad
    else:
        W = int(math.ceil(2 * lay["half_w"])) + 2 * pad
        H = int(math.ceil(2 * lay["half_h"])) + 2 * pad
    return dict(W=W + W % 2, H=H + H % 2, shear=shear, stroke_width=stroke_width, stroke_align=stroke_align, px=px,
                d=d, shadow=shadow, sx=sx, sy=sy, blur=blur, pads=pads, geo=geo)


_box_sizes = {}


def box_size(spec, canvas_h=1080):
    """(w, h) in canvas px, at scale 1, of a text clip's box - the one outlined on the preview, which its 中心點 and 錨點 are
    measured in: the 文字框 when it has one, else the size of the image render makes for it."""
    key = json.dumps([spec, canvas_h, fonts.map_key()], sort_keys=True, default=str)
    got = _box_sizes.get(key)
    if got is None:
        lay = _layout(spec, 1.0, canvas_h)
        if boxed(spec):
            got = lay["fw"], lay["fh"]
        else:
            m = _margins(spec, 1.0, canvas_h, lay)
            got = m["W"], m["H"]
        if len(_box_sizes) > 4000:
            _box_sizes.clear()
        _box_sizes[key] = got
    return got


def render(spec, scale, canvas_h=1080):
    """Render text spec at `scale` (1 = clip scale 1). Returns an RGBA image whose centre
    is the text box centre (the 文字框's, when it has one)."""
    lay = _layout(spec, scale, canvas_h)
    lines, base_em, fw = lay["lines"], lay["base_em"], lay["fw"]
    m = _margins(spec, scale, canvas_h, lay)
    W, H, shear, stroke_width, stroke_align = (m[k] for k in ("W", "H", "shear", "stroke_width", "stroke_align"))
    px, d, shadow, sx, sy, blur, pads, geo = (m[k] for k in ("px", "d", "shadow", "sx", "sy", "blur", "pads", "geo"))
    moved = [0.0 if geo else line_slant(spec, lay, li) for li in range(len(lines))]
    extra = int(math.ceil(max(map(abs, moved)))) + 2 if any(moved) else 0      # (room at the sides until the slant is made)
    W += 2 * extra
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    glyph_mask = Image.new("L", im.size, 0) if stroke_width else None
    mask_draw = ImageDraw.Draw(glyph_mask) if glyph_mask else None
    align = spec.get("align") or "center"
    fill_on = spec.get("fill", True)
    for li, (glyphs, lw) in enumerate([] if geo else lines):
        ox, spread = _line_x(align, lines, li, fw)
        ox += W / 2 + moved[li]
        top = H / 2 + lay["ct"] + lay["ext_top"] + li * lay["step"]
        for gi, (gx, ch, f, rgba, _adv) in enumerate(glyphs):
            at = (ox + gx + gi * spread, top + lay["asc"])
            dr.text(at, ch, font=f, fill=rgba if fill_on else (0, 0, 0, 0), anchor="ls")
            if mask_draw:
                mask_draw.text(at, ch, font=f, fill=255, anchor="ls")
    if geo:
        _draw_on_path(spec, lay, geo, px, im, glyph_mask, fill_on, W, H)
    if glyph_mask:
        radius = stroke_width if stroke_align != "center" else (stroke_width + 1) // 2
        g = np.asarray(glyph_mask)
        expanded = _dilate(g, radius) if stroke_align != "inside" else g
        contracted = 255 - _dilate(255 - g, radius) if stroke_align != "outside" else g
        outline = np.clip(expanded.astype(np.int16) - contracted, 0, 255).astype(np.uint8)
        stroke_color = tuple(int(round(v * 255)) for v in (spec.get("stroke_color") or [0, 0, 0])[:3]) + (255,)
        stroke_layer = Image.new("RGBA", im.size, stroke_color)
        stroke_layer.putalpha(Image.fromarray(outline, "L"))
        im = Image.alpha_composite(im, stroke_layer)             # (the outline over the fill: inside and centre show)
    if spec.get("editing"):                                      # (before the slant and the shadow: they are on these too)
        im = _draw_editing(spec, lay, geo, im, W, H)
    if shear:
        im = im.transform(im.size, Image.AFFINE, (1, shear, -shear * H / 2, 0, 1, 0),
                          resample=Image.BICUBIC)
    if extra:
        W -= 2 * extra
        im = im.crop((extra, 0, extra + W, H))
    if not (shadow or d["bg_on"]):
        return im
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    if d["bg_on"]:                                      # round the frame (not slanted), bg_pad out
        x0, x1 = W / 2 - lay["fw"] / 2 - pads["l"], W / 2 + lay["fw"] / 2 + pads["r"]
        y0, y1 = H / 2 - lay["fh"] / 2 - pads["t"], H / 2 + lay["fh"] / 2 + pads["b"]
        if x1 > x0 and y1 > y0:
            r = max(0.0, min(d["bg_radius"] * px, (x1 - x0) / 2, (y1 - y0) / 2))
            ImageDraw.Draw(out).rounded_rectangle((x0, y0, x1, y1), radius=r, fill=_rgba(d["bg_color"]))
    if shadow:                                          # the drawn text's shape, moved and blurred
        col = _rgba(d["shadow_color"])
        a = im.getchannel("A")
        if blur > 0:
            a = a.filter(ImageFilter.GaussianBlur(blur))
        a = a.point(lambda v: v * col[3] // 255)
        layer = Image.new("RGBA", im.size, col[:3] + (0,))
        layer.putalpha(a)
        out.alpha_composite(layer, (int(round(sx)), int(round(sy))))
    out.alpha_composite(im)
    return out


def _rgba(col):
    """A colour [r, g, b(, a)] (0 - 1) as 0 - 255 RGBA."""
    col = list(col or [0, 0, 0]) + [1.0] * (4 - len(col or [0, 0, 0]))
    return tuple(int(round(min(1.0, max(0.0, v)) * 255)) for v in col[:4])
