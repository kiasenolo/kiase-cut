"""Nodes that work a value out of values on the CPU and draw no picture: the 字串 nodes (design/node-rewrite.md, phase 4).

Each is a FilterDef made here (fx.register), so it is a filter node like any other to the menus, the editor, the panels, copy and
paste - with every input a parameter socket ("param:<name>": a field on its row while nothing is linked in) and typed outputs -
and a function in values.FILTERS that gives its value. The evaluator of pictures never draws one: what it gives reaches a
filter as one value, as an effect parameter does.

    define("str_length", "長度", "字串", "…", [Param("text", "string", "", label="字串")], [("", "int", "長度")], lambda s, out: len(s["text"]))
"""
from .. import fx
from ..i18n import N_
from . import kinds as K
from . import values

CATEGORY = N_("字串")
MATCH = (N_("包含"), N_("開頭是"), N_("等於"))
CASES = (N_("全部大寫"), N_("全部小寫"), N_("每字首大寫"))
_GLSL_WORDS = ("sign", "length", "mix", "min", "max", "mod", "step", "floor", "round", "input", "output", "float", "int", "bool", "sample", "filter", "common", "texture")
MAX_TEXT = 100000                            # (no string a node makes is longer than this: 重複 a million times is cut here)


def define(name, title, description, params, outputs, work, category=CATEGORY):
    """Register value node builtin:nodes/<name>. params: [fx.Param] - its inputs, each a socket with its field; outputs:
    [(output name ("" the only / main one), kind, label)]; work(s, out) -> the value of output `out`, s = {parameter: value now}
    (what is linked in already converted to the parameter's kind)."""
    taken = [p.name for p in params if p.name in fx.RESERVED or p.name in _GLSL_WORDS]
    assert not taken, f"{name}: {taken} are names of the shader's own"     # (it is a filter like any other: its parameters would be uniforms)
    d = fx.FilterDef(fx.BUILTIN + "nodes/" + name, title, "", params, category, description)
    d.outputs = [(o, label) for o, _kind, label in outputs] if len(outputs) > 1 else []
    d.out_label = outputs[0][2]
    for o, kind, _label in outputs:
        d.socket_types[("out", o)] = kind
    fx.register(d)
    kinds = {o: kind for o, kind, _l in outputs}

    def run(v, nid, node, out):
        s = v.filter_values(nid, d, strict=True)
        o = out if out in kinds else outputs[0][0]
        got = work(s, o)
        kind = kinds[o]
        if kind == K.STRING:
            got = str(got)[:MAX_TEXT]
        elif kind == K.INT:
            got = int(got)
        elif kind == K.BOOL:
            got = bool(got)
        elif kind == K.FLOAT:
            got = float(got)
        return kind, got
    values.FILTERS[name] = run
    return d


def text(name="text", label=N_("字串"), default=""):
    return fx.Param(name, "string", default, label=label)


def whole(name, label, default=0, lo=-MAX_TEXT, hi=MAX_TEXT):
    return fx.Param(name, "int", default, lo, hi, label)


def _piece(s, sep, index):
    """Piece number `index` (from 0; a negative one counts from the end) of s cut at every sep; "" when there is none. An empty
    sep cuts between every two characters."""
    parts = list(s) if sep == "" else s.split(sep)
    i = int(index)
    return parts[i] if -len(parts) <= i < len(parts) else ""


def _count(s, sep):
    return len(s) if sep == "" else len(s.split(sep))


def _slice(s, start, count):
    """`count` characters of s from character `start` (from 0; a negative start counts from the end)."""
    n = len(s)
    a = int(start)
    if a < 0:
        a = max(0, n + a)
    return s[a:a + max(0, int(count))]


def _title(s):
    """Every word's first letter a capital, the rest as written (str.title lowers the rest and breaks at apostrophes)."""
    out, new = [], True
    for ch in s:
        out.append(ch.upper() if new and ch.isalpha() else ch)
        new = not (ch.isalnum() or ch == "'")
    return "".join(out)


def _typed(s, progress):
    """The first part of s, as much of it as progress (0 none, 1 all of it) says: a typewriter."""
    k = min(max(float(progress), 0.0), 1.0)
    return s[:int(round(k * len(s)))]


# -- the basic ones (Blender's string nodes) ---------------------------------------------------------------------------------------
define("str_join", N_("接合字串"), N_("節點用：照 Blender 的「接合字串」（Join Strings）：把 A 和 B 接在一起，中間放分隔字串（空的就直接接）。數字、顏色、向量接進來會先寫成字"),
       [text("a", "A"), text("b", "B"), text("sep", N_("分隔"))], [("", "string", N_("字串"))],
       lambda s, out: s["a"] + s["sep"] + s["b"])
define("str_length", N_("字串長度"), N_("節點用：照 Blender 的「字串長度」（String Length）：字串有幾個字（空白和換行也算）"),
       [text()], [("", "int", N_("長度"))], lambda s, out: len(s["text"]))
define("str_slice", N_("擷取字串"), N_("節點用：照 Blender 的「擷取字串」（Slice String）：從第幾個字開始取幾個字。位置從 0 開始，負的從最後面數"),
       [text(), whole("start", N_("位置（從 0 開始）"), 0), whole("count", N_("長度"), 10, 0)], [("", "string", N_("字串"))],
       lambda s, out: _slice(s["text"], s["start"], s["count"]))
define("str_replace", N_("取代字串"), N_("節點用：照 Blender 的「取代字串」（Replace String）：把字串裡每一處「尋找」換成「取代成」。尋找是空的就不換"),
       [text(), text("find", N_("尋找")), text("with", N_("取代成"))], [("", "string", N_("字串"))],
       lambda s, out: s["text"].replace(s["find"], s["with"]) if s["find"] else s["text"])
define("str_find", N_("尋找字串"), N_("節點用：照 Blender 的「在字串中尋找」（Find in String）：「尋找」第一次出現在第幾個字（從 0 開始，找不到是 -1），以及一共出現幾次"),
       [text(), text("find", N_("尋找"))], [("position", "int", N_("位置")), ("count", "int", N_("次數"))],
       lambda s, out: (s["text"].count(s["find"]) if s["find"] else 0) if out == "count" else (s["text"].find(s["find"]) if s["find"] else -1))
define("str_match", N_("比對字串"), N_("節點用：字串有沒有包含「比對」、是不是用它開頭、或是不是和它一模一樣；成立輸出真。接到「切換」的開關就是 if"),
       [text(), text("with", N_("比對")), fx.Param("mode", "menu", MATCH[0], label=N_("方式"), items=list(MATCH))], [("", "bool", N_("結果"))],
       lambda s, out: {MATCH[0]: s["with"] in s["text"], MATCH[1]: s["text"].startswith(s["with"])}.get(s["mode"], s["text"] == s["with"]))
# -- cutting --------------------------------------------------------------------------------------------------------------------
define("str_split", N_("拆分字串"), N_("節點用：用分隔字串把字串切成好幾段，取其中第幾段（從 0 開始，負的從最後面數；沒有那一段就是空的），另外給一共幾段。分隔是空的就一個字一段。配迴圈區域可以一段一段處理"),
       [text(), text("sep", N_("分隔"), ","), whole("index", N_("第幾段（從 0 開始）"), 0)], [("piece", "string", N_("那一段")), ("count", "int", N_("段數"))],
       lambda s, out: _count(s["text"], s["sep"]) if out == "count" else _piece(s["text"], s["sep"], s["index"]))
define("str_line", N_("取第幾行"), N_("節點用：字串的第幾行（從 0 開始，負的從最後面數；沒有那一行就是空的）"),
       [text(), whole("index", N_("第幾行（從 0 開始）"), 0)], [("", "string", N_("那一行"))],
       lambda s, out: _piece(s["text"], "\n", s["index"]))
define("str_lines", N_("行數"), N_("節點用：字串有幾行"),
       [text()], [("", "int", N_("行數"))], lambda s, out: _count(s["text"], "\n"))
# -- changing ------------------------------------------------------------------------------------------------------------------
define("str_case", N_("大小寫"), N_("節點用：把英文字母改成全部大寫、全部小寫，或每個字的第一個字母大寫"),
       [text(), fx.Param("mode", "menu", CASES[0], label=N_("方式"), items=list(CASES))], [("", "string", N_("字串"))],
       lambda s, out: {CASES[0]: s["text"].upper(), CASES[1]: s["text"].lower()}.get(s["mode"], _title(s["text"])))
define("str_trim", N_("去空白"), N_("節點用：去掉字串頭尾的空白和換行"),
       [text()], [("", "string", N_("字串"))], lambda s, out: s["text"].strip())
define("str_reverse", N_("反轉字串"), N_("節點用：把字串倒過來"),
       [text()], [("", "string", N_("字串"))], lambda s, out: s["text"][::-1])
define("str_repeat", N_("重複字串"), N_("節點用：把字串重複幾次接在一起"),
       [text(), whole("count", N_("次數"), 2, 0, 10000)], [("", "string", N_("字串"))],
       lambda s, out: (s["text"] * max(0, int(s["count"])))[:MAX_TEXT] if len(s["text"]) * max(0, int(s["count"])) <= MAX_TEXT
       else (s["text"] * (MAX_TEXT // max(1, len(s["text"])) + 1))[:MAX_TEXT])
# -- animating -----------------------------------------------------------------------------------------------------------------
define("str_typewriter", N_("打字機"), N_("節點用：照進度一個字一個字打出來：進度 0 是空的，1 是整個字串。進度自己打關鍵幀或接 LFO、場景時間"),
       [text(), fx.Param("amount", "float", 1.0, 0.0, 1.0, N_("進度"))], [("", "string", N_("字串"))],
       lambda s, out: _typed(s["text"], s["amount"]))

# -- numbers and times written out -------------------------------------------------------------------------------------------------
TIME_STYLES = (N_("時:分:秒"), N_("分:秒.百分秒"), N_("時間碼（時:分:秒:格）"))


def _number(v, decimals, digits, thousands, sign):
    """Number v written with `decimals` places after the point, at least `digits` digits before it (zeros in front), a comma every
    three digits when asked, and a + in front of a positive one when asked."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        v = 0.0
    if v != v or abs(v) == float("inf"):
        v = 0.0
    decimals = min(max(int(decimals), 0), 12)
    body = f"{abs(v):.{decimals}f}"
    whole, _, frac = body.partition(".")
    whole = whole.rjust(min(max(int(digits), 1), 32), "0")
    if thousands:                                                  # (in threes from the right, the zeros in front too)
        parts = []
        while len(whole) > 3:
            parts.insert(0, whole[-3:])
            whole = whole[:-3]
        whole = ",".join([whole] + parts)
    negative = v < 0 and float(body) != 0.0
    return ("-" if negative else "+" if sign and not negative else "") + whole + ("." + frac if frac else "")


def _time(seconds, style, fps):
    """Seconds written as a time: 00:01:23, 1:23.45 or the timecode 00:01:23:15 (the last part: the frame of the second, at fps)."""
    try:
        t = float(seconds)
    except (TypeError, ValueError):
        t = 0.0
    if t != t or abs(t) == float("inf"):
        t = 0.0
    neg, t = ("-" if t < 0 else ""), abs(t)
    if style == TIME_STYLES[1]:
        cs = int(round(t * 100))
        return f"{neg}{cs // 6000}:{cs // 100 % 60:02d}.{cs % 100:02d}"
    if style == TIME_STYLES[2]:
        rate = max(1, int(round(fps)))
        frames = int(round(t * rate))
        s = frames // rate
        return f"{neg}{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}:{frames % rate:02d}"
    s = int(t)
    return f"{neg}{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}"


define("str_number", N_("數字轉文字"), N_("節點用：把數字寫成字，可以指定小數幾位、整數至少幾位（前面補 0）、要不要千分位的逗號、正數要不要寫 +。直接把數字接到字串也行，那樣是原樣寫出（最多四位小數）"),
       [fx.Param("value", "float", 0.0, -1e12, 1e12, N_("數值")), whole("decimals", N_("小數位數"), 0, 0, 12), whole("digits", N_("整數至少幾位"), 1, 1, 32),
        fx.Param("thousands", "bool", False, label=N_("千分位逗號")), fx.Param("plus", "bool", False, label=N_("正數寫 +"))],
       [("", "string", N_("字串"))], lambda s, out: _number(s["value"], s["decimals"], s["digits"], s["thousands"], s["plus"]))


def _define_time():
    d = define("str_time", N_("時間格式"), N_("節點用：把秒數寫成時間：時:分:秒（00:01:23）、分:秒.百分秒（1:23.45），或時間碼（00:01:23:15，最後是那一秒的第幾格，照專案的影格率）。秒數接「場景時間」的秒就是片段的時間"),
               [fx.Param("seconds", "float", 0.0, -1e9, 1e9, N_("秒")), fx.Param("style", "menu", TIME_STYLES[0], label=N_("樣式"), items=list(TIME_STYLES))],
               [("", "string", N_("字串"))], lambda s, out: "")

    def run(v, nid, node, out):                                    # (the timecode needs the frame rate: the evaluator's)
        s = v.filter_values(nid, d, strict=True)
        return K.STRING, _time(s["seconds"], s["style"], v.fps)
    values.FILTERS["str_time"] = run


_define_time()

REFS = tuple(fx.BUILTIN + "nodes/" + n for n in ("str_join", "str_length", "str_slice", "str_replace", "str_find", "str_match", "str_split", "str_line",
                                                 "str_lines", "str_case", "str_trim", "str_reverse", "str_repeat", "str_typewriter", "str_number", "str_time"))
