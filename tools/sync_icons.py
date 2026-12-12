"""Copy the icons exported from Lunacy (icon/) to where the program reads them (kiasecut/look/).

    python tools/sync_icons.py [--check]

start_kiasecut.sh / .bat run this before the program starts (and packaging/kiasecut.spec before a build), so an icon drawn and exported into icon/ is in the program the next
time it is opened. A file is written only when it differs. The map is `plan()`:

  icon/other/<name>.svg                   -> kiasecut/look/glyphs/<name>.svg   (add: plus, outSide: outside, next 2: end, prev 2: start)
  icon/other/{arrow-*,check,partial}.svg  -> kiasecut/look/<name>.svg          (a board's black square, if it has one, dropped)
  icon/project-manager/folder_card*.svg   -> kiasecut/look/glyphs/folder-card*.svg
  icon/media-library-kinds/<kind>.svg     -> kiasecut/look/glyphs/kind-<kind>.svg   (shap: shape)
  icon/drop-cross/<name>.svg              -> kiasecut/look/glyphs/drop-cross-<name>.svg

icon/app-icon/ (the programs' logos) is read where it is (kiasecut/logo.py), not copied.

--check writes nothing and exits 1 when something would change.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RENAMES = {"add": "plus", "outSide": "outside", "next 2": "end", "prev 2": "start"}
KIND_RENAMES = {"shap": "shape"}
BARE = ("arrow-down", "arrow-left", "arrow-right", "arrow-up", "check", "partial")     # (kiasecut/look/, no board square)
SQUARE = re.compile(r'[ \t]*<rect width="128" height="128" fill="#000000"[^>]*/>\r?\n?')


def _svgs(folder):
    try:
        return sorted(f[:-4] for f in os.listdir(folder) if f.lower().endswith(".svg"))
    except OSError:
        return []


def plan(root=ROOT):
    """[(source path, target path, drop the board square)] for every icon file there is."""
    icon, look = os.path.join(root, "icon"), os.path.join(root, "kiasecut", "look")
    glyphs = os.path.join(look, "glyphs")
    out = []
    other = os.path.join(icon, "other")
    for name in _svgs(other):
        if name in BARE:
            out.append((os.path.join(other, name + ".svg"), os.path.join(look, name + ".svg"), True))
        else:
            out.append((os.path.join(other, name + ".svg"), os.path.join(glyphs, RENAMES.get(name, name) + ".svg"), False))
    for name in _svgs(os.path.join(icon, "project-manager")):
        out.append((os.path.join(icon, "project-manager", name + ".svg"),
                    os.path.join(glyphs, name.replace("_", "-") + ".svg"), False))
    for name in _svgs(os.path.join(icon, "media-library-kinds")):
        out.append((os.path.join(icon, "media-library-kinds", name + ".svg"),
                    os.path.join(glyphs, "kind-" + KIND_RENAMES.get(name, name) + ".svg"), False))
    for name in _svgs(os.path.join(icon, "drop-cross")):
        out.append((os.path.join(icon, "drop-cross", name + ".svg"), os.path.join(glyphs, "drop-cross-" + name + ".svg"), False))
    return out


def sync(root=ROOT, check=False):
    """Bring the targets up to date; the targets that were (or, with check, would be) changed."""
    changed = []
    for src, dst, bare in plan(root):
        with open(src, "rb") as fh:
            data = fh.read()
        if bare:
            data = SQUARE.sub("", data.decode("utf-8")).encode("utf-8")
        try:
            with open(dst, "rb") as fh:
                same = fh.read() == data
        except OSError:
            same = False
        if not same:
            changed.append(dst)
            if not check:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "wb") as fh:
                    fh.write(data)
    return changed


if __name__ == "__main__":
    done = sync(check="--check" in sys.argv)
    for path in done:
        print(("would change " if "--check" in sys.argv else "icon updated: ") + os.path.relpath(path, ROOT))
    sys.exit(1 if done and "--check" in sys.argv else 0)
