"""Cut kiasecut/look/fonts/KiaseSymbols.ttf: the signs the interface writes (▸ ▾ ✎ ✕ ↺ ⌫ ◧ …), taken from Noto Sans Symbols,
Noto Sans Symbols 2 and Noto Sans Math (SIL Open Font License 1.1, LICENSES/third-party/NotoSans-OFL.txt) and put in one
small font under a family name of the program's own (ui/symbolfont.py loads it on every platform).

    python tools/make_symbol_font.py            # cut it again (after a new sign was added; tests/test_symbolfont.py says when)
    python tools/make_symbol_font.py --list     # the signs and the font each comes from

Needs fontTools (pip install fonttools)."""
import argparse
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGE = os.path.join(ROOT, "kiasecut")
OUT = os.path.join(PACKAGE, "look", "fonts", "KiaseSymbols.ttf")
NOTO = "/usr/share/fonts/noto"
SOURCES = [os.path.join(NOTO, n) for n in ("NotoSansSymbols2-Regular.ttf", "NotoSansSymbols-Regular.ttf",
                                           "NotoSansMath-Regular.ttf")]          # (first one with the sign wins)
FAMILY = "Kiase Sans Symbol"
ASCENT, DESCENT = 1069, 293                         # (Noto Sans', in units of 1000 to the em)

# the text every font has: Latin and the punctuation of General Punctuation, CJK (the Chinese font), and characters that are
# never drawn; above them the emoji, which the systems draw in colour
TEXT = [(0x0000, 0x20FF), (0x2E80, 0x9FFF), (0xAC00, 0xD7AF), (0xF900, 0xFAFF), (0xFE30, 0xFE4F), (0xFEFF, 0xFEFF),
        (0xFF00, 0xFFFF), (0x1F000, 0x10FFFF)]


def is_text(ch):
    """A character an ordinary font (or the emoji font) draws: not one the symbol font has to."""
    o = ord(ch)
    return any(a <= o <= b for a, b in TEXT)


def strings(path):
    """The string constants of a Python file, without its docstrings."""
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                docs.add(id(first.value))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
            yield node.value


def ui_signs(package=PACKAGE):
    """{sign: [files]}: every character in the program's strings (Chinese source, English translations, wiki) that is not
    ordinary text."""
    out = {}
    for folder, dirs, files in os.walk(package):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in files:
            if name.endswith(".py"):
                path = os.path.join(folder, name)
                for s in strings(path):
                    for ch in s:
                        if not is_text(ch):
                            out.setdefault(ch, set()).add(os.path.relpath(path, package))
    return {ch: sorted(fs) for ch, fs in sorted(out.items())}


def covered(path):
    """The characters a font file has."""
    from fontTools.ttLib import TTFont
    return {chr(c) for c in TTFont(path, lazy=True).getBestCmap()}


def plan(signs, sources=SOURCES):
    """{source file: [signs]}, and the signs none of them has."""
    have = [(src, covered(src)) for src in sources]
    picked, missing = {}, []
    for ch in signs:
        src = next((s for s, chars in have if ch in chars), None)
        if src is None:
            missing.append(ch)
        else:
            picked.setdefault(src, []).append(ch)
    return picked, missing


def _cut(src, chars):
    """The font src with only chars (and no hinting, layout or vertical tables)."""
    from fontTools import subset
    from fontTools.ttLib import TTFont
    options = subset.Options()
    options.drop_tables += ["MATH", "GSUB", "GPOS", "GDEF", "DSIG", "vhea", "vmtx"]
    options.layout_features = []
    options.hinting = False
    options.name_IDs = ["*"]
    options.notdef_outline = True
    font = TTFont(src)
    sub = subset.Subsetter(options)
    sub.populate(unicodes=[ord(c) for c in chars])
    sub.subset(font)
    return font


def build(signs, out=OUT, sources=SOURCES):
    """Write the font; the signs left out (in none of the sources). The first source's cut is the font; the others' glyphs
    are put into it under names of their own (all three have 1000 units to the em)."""
    picked, missing = plan(signs, sources)
    cuts = [(src, _cut(src, chars)) for src, chars in picked.items()]
    base = cuts[0][1]
    order = list(base.getGlyphOrder())
    glyf, hmtx = base["glyf"], base["hmtx"]
    cmap = dict(base.getBestCmap())
    for n, (src, font) in enumerate(cuts[1:], 1):
        rename = {g: f"s{n}_{g}" for g in font.getGlyphOrder() if g != ".notdef"}
        for old, new in rename.items():
            g = font["glyf"][old]
            if g.isComposite():
                for comp in g.components:
                    comp.glyphName = rename[comp.glyphName]
            glyf[new] = g
            hmtx[new] = font["hmtx"][old]
            order.append(new)
        for code, g in font.getBestCmap().items():
            cmap.setdefault(code, rename[g])
    base.setGlyphOrder(order)
    glyf.glyphOrder = order
    for table in base["cmap"].tables:
        if table.isUnicode():
            table.cmap = {c: g for c, g in cmap.items() if table.format != 4 or c <= 0xFFFF}
    base["post"].formatType = 2.0
    base["post"].extraNames, base["post"].mapping = [], {}
    # Noto Sans' line height, not Noto Sans Symbols' taller one: a line with a sign in it must not grow (Android's text drew
    # every line of the wiki farther apart once the font was in its list)
    hhea, os2 = base["hhea"], base["OS/2"]
    hhea.ascent, hhea.descent, hhea.lineGap = ASCENT, -DESCENT, 0
    os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap = ASCENT, -DESCENT, 0
    os2.usWinAscent, os2.usWinDescent = ASCENT, DESCENT
    name = base["name"]
    keep = {0, 7, 8, 9, 11, 12, 13, 14}             # copyright, trademark, makers, licence (the OFL asks them kept)
    name.names = [n for n in name.names if n.nameID in keep]
    for nid, text in ((1, FAMILY), (2, "Regular"), (3, FAMILY + " Regular"), (4, FAMILY + " Regular"),
                      (5, "Version 1.0"), (6, FAMILY.replace(" ", "") + "-Regular"),
                      (10, "The signs KiaseCut's interface writes, cut from Noto Sans Symbols, Symbols 2 and Math")):
        name.setName(text, nid, 3, 1, 0x409)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    base.save(out)
    return missing


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--list", action="store_true", help="list the signs and their source font; write nothing")
    args = ap.parse_args(argv)
    signs = ui_signs()
    if args.list:
        picked, missing = plan(signs)
        for src, chars in picked.items():
            print(os.path.basename(src) + ": " + "".join(chars))
        print("in none: " + " ".join(f"{c} U+{ord(c):04X} ({', '.join(signs[c])})" for c in missing))
        return 0
    missing = build(signs)
    print(f"{OUT}: {len(signs) - len(missing)} signs, {os.path.getsize(OUT)} bytes")
    if missing:
        print("in none of the sources: " + " ".join(f"{c} U+{ord(c):04X}" for c in missing), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
