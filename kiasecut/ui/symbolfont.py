"""The signs the interface writes as text (✎ ☰ ✦ ◧ …) on Android, where they were drawn as empty boxes: the system has
them in its Noto Sans Symbols, which the program loads itself, under a family name of its own.

The name is the point: the system comes with more than one file of that family (parts of the font, each with its own
signs), and in the running program a font loaded under the system's name was still not the one asked: the family found
had none of the signs. Under its own name Qt finds it for every font that lacks one of them. So the file's bytes are given
to Qt with the name in them changed (as long as the old one, so nothing in the file moves)."""
import glob
import os

from PySide6.QtCore import QByteArray
from PySide6.QtGui import QFontDatabase, QRawFont

FOLDER = "/system/fonts"
PATTERN = "NotoSansSymbols*"
WANTED = "✎☰✦◧"
SYSTEM_NAME, OWN_NAME = "Noto Sans Symbols", "Kiase Sans Symbol"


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


def install(folder=FOLDER):
    """Load the first such file; the families it adds (none: there is no such font here)."""
    for path in files(folder):
        with open(path, "rb") as f:
            loaded = QFontDatabase.addApplicationFontFromData(QByteArray(renamed(f.read())))
        if loaded >= 0:
            return QFontDatabase.applicationFontFamilies(loaded)
    return []
