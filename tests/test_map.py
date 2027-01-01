"""kiasecut/MAP.md (where to look for what) names files and functions that are there."""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
MAP = os.path.join(ROOT, "kiasecut", "MAP.md")
LONGEST = 12_000                       # characters: it is read at the start of a piece of work


def words():
    with open(MAP, encoding="utf-8") as fh:
        return fh.read()


def source(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
        return fh.read()


class MapTests(unittest.TestCase):
    def test_the_files_are_there(self):
        named = {m for m in re.findall(r"`((?:kiasecut|kiasedesign|kiaselive|packaging|tests|tools)/[\w./*-]*)`", words()) if "名字" not in m and "test_x" not in m}
        self.assertGreater(len(named), 80)
        gone = [m for m in sorted(named) if "*" not in m and not os.path.exists(os.path.join(ROOT, m))]
        self.assertEqual(gone, [])

    def test_the_names_are_there(self):
        """`file.py`（`name`、`name`）, and `module.name` of the core."""
        named = [(path, name) for path, names in re.findall(r"`((?:kiasecut|tests)/[\w/]+\.py)`(?: 的 |（)((?:`\w+`、?)+)", words())
                 for name in re.findall(r"`(\w+)`", names)]
        named += [(f"kiasecut/{module}.py", name) for module, name in re.findall(r"`([a-z]\w+)\.([A-Za-z_]\w+)`", words())
                  if name not in ("py", "md") and os.path.exists(os.path.join(ROOT, "kiasecut", module + ".py"))]
        self.assertGreater(len(named), 10)
        gone = [f"{path}: {name}" for path, name in named if not re.search(rf"^\s*(?:def|class) {name}\b|^{name}\s*=", source(path), re.M)]
        self.assertEqual(gone, [])

    def test_it_stays_short(self):
        self.assertLess(len(words()), LONGEST)


if __name__ == "__main__":
    unittest.main()
