"""The signs the interface writes as text (▸ ▾ ✎ ✕ ↺ ⌫ ◧ …): a font of them comes with the program
(look/fonts/KiaseSymbols.ttf, cut from Noto Sans Symbols, Symbols 2 and Math by tools/make_symbol_font.py) and is loaded on
every platform. Android drew most of them as empty boxes without it: its own fonts have them only in a cut-down file.

The name is the point: a font loaded under the name of a system family was, in the running program on Android, not the one
asked (the system has more than one file of that family, each with other signs). Under a name of its own Qt finds it for every
font that lacks one of the signs. On Android the system's symbol font is loaded too, as a spare (signs added to the program
before the font is cut again), its bytes given to Qt with the name in them changed (as long as the old one, so nothing in the
file moves)."""
import glob
import os
import sys

from PySide6.QtCore import QByteArray
from PySide6.QtGui import QFontDatabase, QRawFont

BUNDLED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "look", "fonts", "KiaseSymbols.ttf")
FAMILY = "Kiase Sans Symbol"
FOLDER = "/system/fonts"
PATTERN = "NotoSansSymbols*"
WANTED = "✎☰✦◧"
SYSTEM_NAME, OWN_NAME = "Noto Sans Symbols", "Kiase Sys Symbols"


def files(folder=FOLDER):
    """The symbol fonts' files in folder that have all of the signs wanted."""
    out = []
    for path in sorted(glob.glob(os.path.join(folder, PATTERN))):
        font = QRawFont(path, 16)
        if font.isValid() and all(font.supportsCharacter(ord(ch)) for ch in WANTED):
            out.append(path)
    return out


def renamed(data):
    """The font file's bytes with its family's name changed (its name table writes it in UTF-16, high byte first)."""
    return data.replace(SYSTEM_NAME.encode("utf-16-be"), OWN_NAME.encode("utf-16-be"))


def with_symbols(sheet, android=None):
    """The style sheet with the symbol fonts named in its font lists after Noto Sans CJK (Android). Qt picks a fallback font
    by script, and a sign among Chinese text is taken as Han: only Chinese fonts were tried and ▸ in 「設定 ▸ 快速鍵」 was a
    box, while a sign alone on a button was drawn. Named in the list, the font is tried for every character before them."""
    if not (sys.platform == "android" if android is None else android):
        return sheet
    return sheet.replace("'Noto Sans CJK TC', sans-serif", f"'Noto Sans CJK TC', '{FAMILY}', '{OWN_NAME}', sans-serif")


def install(folder=None, bundled=BUNDLED):
    """Load the program's symbol font and (on Android, or from folder when given) the system's spare; the families added."""
    out = []
    if bundled and os.path.isfile(bundled):
        loaded = QFontDatabase.addApplicationFont(bundled)
        if loaded >= 0:
            out += QFontDatabase.applicationFontFamilies(loaded)
    if folder is None and sys.platform == "android":
        folder = FOLDER
    for path in files(folder) if folder else []:
        with open(path, "rb") as f:
            loaded = QFontDatabase.addApplicationFontFromData(QByteArray(renamed(f.read())))
        if loaded >= 0:
            out += QFontDatabase.applicationFontFamilies(loaded)
            break
    if sys.platform == "android" and out:         # (fonts made in code from the application's font: the same, see with_symbols)
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is not None:
            font = app.font()
            font.setFamilies(list(dict.fromkeys(font.families() + out)))
            app.setFont(font)
    return out
