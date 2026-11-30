"""Installed fonts: every face of a collection (.ttc) can be chosen and is what draws, the saved list is read again
when the font files change, and the fonts Windows has registered are found (with a stand-in for winreg)."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import ImageFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import edit, fonts, mesh, textlayout, vector  # noqa: E402
from test_edit import proj  # noqa: E402

APP = QApplication.instance() or QApplication([])


def a_collection():
    """(an installed .ttc whose faces draw 骨 differently, two such face numbers), or None."""
    for path in fonts.font_files():
        if not path.lower().endswith(".ttc"):
            continue
        seen = {}
        for face in range(8):
            try:
                f = ImageFont.truetype(path, 100, index=face)
            except OSError:
                break
            if not all(textlayout.has_glyph(textlayout.font(fonts.join(path, face), 100), ch) for ch in "骨直"):
                continue                                    # (Windows' Sitka has no 中文: the stand-in would draw it)
            seen.setdefault(bytes(f.getmask("骨直ABg")), face)
        if len(seen) > 1:
            return path, sorted(seen.values())[:2]
    return None


FOUND = a_collection()


class Names(unittest.TestCase):
    def test_the_first_face_is_named_by_its_file_alone(self):
        self.assertEqual(fonts.join("a/x.ttc", 0), "a/x.ttc")           # (as projects saved before)
        self.assertEqual(fonts.join("a/x.ttc", 3), "a/x.ttc|3")
        self.assertEqual(fonts.split("a/x.ttc|3"), ("a/x.ttc", 3))
        self.assertEqual(fonts.split("C:\\F\\X.TTC|12"), ("C:\\F\\X.TTC", 12))
        self.assertEqual(fonts.split("a/x.ttf"), ("a/x.ttf", 0))
        self.assertEqual(fonts.split("a/odd|3.ttf"), ("a/odd|3.ttf", 0))    # only a collection's name takes a face
        self.assertEqual(fonts.split(None), (None, 0))

    def test_a_stand_in_for_a_missing_face(self):
        gone = "C:/Windows/Fonts/surely-not-here.ttc|2"
        here = __file__
        p = proj()
        edit.add_text(p, 0, "字")["text"]["font_path"] = gone
        self.assertEqual(fonts.missing(p, {}), [gone])
        self.assertEqual(fonts.missing(p, {gone: here}), [])
        installed = [{"path": "/f/surely-not-here.ttc", "name": "A"}, {"path": "/f/surely-not-here.ttc|2", "name": "B"}]
        self.assertEqual(fonts.guess(gone, installed), "/f/surely-not-here.ttc|2")   # the same face of the same file


class Changes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.dir = os.path.join(self.tmp, "fonts")
        os.makedirs(os.path.join(self.dir, "sub"))
        self.cache = os.path.join(self.tmp, fonts.CACHE_FILE)
        self.fonts = [p for p in fonts.font_files() if p.lower().endswith((".ttf", ".otf")) and fonts.describe(p)]
        if len(self.fonts) < 2:
            self.skipTest("needs two font files on this computer")
        first = fonts.describe(self.fonts[0])["name"]
        self.other = next(p for p in self.fonts if fonts.describe(p)["name"] != first)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_read_again_only_when_the_files_change(self):
        shutil.copy(self.fonts[0], os.path.join(self.dir, "a.ttf"))
        self.assertIsNone(fonts.load_cache(self.cache))
        found, files = fonts.refresh(self.cache, None, [self.dir])
        self.assertEqual(len(found), 1)
        saved = fonts.load_cache(self.cache)
        self.assertEqual(saved, (found, files))
        self.assertIsNone(fonts.refresh(self.cache, saved[1], [self.dir]))              # nothing changed
        shutil.copy(self.other, os.path.join(self.dir, "sub", "b.ttf"))                # a font installed
        more, files2 = fonts.refresh(self.cache, saved[1], [self.dir])
        self.assertEqual(len(more), 2)
        os.remove(os.path.join(self.dir, "a.ttf"))                                     # and one removed
        less, _ = fonts.refresh(self.cache, files2, [self.dir])
        self.assertEqual(len(less), 1)
        self.assertEqual(len(fonts.load_cache(self.cache)[0]), 1)
        self.assertIsNotNone(fonts.refresh(self.cache, None, [self.dir]))              # 重新掃描: whatever

    def test_a_cache_of_an_older_version_is_not_used(self):
        with open(self.cache, "w", encoding="utf-8") as fh:
            json.dump({"time": 0, "fonts": [{"path": self.fonts[0], "name": "x"}]}, fh)
        self.assertIsNone(fonts.load_cache(self.cache))

    def test_registry(self):
        outside = os.path.join(self.tmp, "elsewhere.ttf")           # installed by a font manager, outside the folders
        shutil.copy(self.fonts[0], outside)
        windir = os.path.join(self.tmp, "Windows")
        os.makedirs(os.path.join(windir, "Fonts"))
        shutil.copy(self.other, os.path.join(windir, "Fonts", "sys.ttf"))

        class Key:
            def __init__(self, values):
                self.values = values

            def __enter__(self):
                return self

            def __exit__(self, *_a):
                return False

        class FakeWinreg:
            HKEY_LOCAL_MACHINE, HKEY_CURRENT_USER = "lm", "cu"
            hives = {"lm": [("Sys (TrueType)", "sys.ttf"), ("Old (All res)", "gone.fon")],
                     "cu": [("Mine (TrueType)", outside), ("Number", 3), ("Missing", os.path.join(windir, "no.ttf"))]}

            def OpenKey(self, hive, sub):
                assert sub.endswith("CurrentVersion\\Fonts")
                return Key(self.hives[hive])

            def QueryInfoKey(self, key):
                return 0, len(key.values), 0

            def EnumValue(self, key, i):
                return key.values[i] + (1,)

        with mock.patch.dict(os.environ, {"WINDIR": windir}), mock.patch.object(fonts, "font_dirs", lambda: [os.path.join(windir, "Fonts")]):
            got = fonts.font_files(winreg=FakeWinreg())
        self.assertEqual(sorted(os.path.basename(p) for p in got), ["elsewhere.ttf", "sys.ttf"])   # each file once

        class NoKey(FakeWinreg):
            def OpenKey(self, hive, sub):
                raise OSError("no such key")

        self.assertEqual(fonts.registry_files(NoKey()), [])

    def test_a_change_makes_texts_be_drawn_again(self):
        before = fonts.map_key()
        fonts.changed()
        self.assertNotEqual(fonts.map_key(), before)


@unittest.skipUnless(FOUND, "no font collection with different faces on this computer")
class Faces(unittest.TestCase):
    def setUp(self):
        self.file, (self.a, self.b) = FOUND
        self.name = fonts.join(self.file, self.b)
        self.first = fonts.join(self.file, self.a)

    def spec(self, name, **more):
        return {"content": "骨直ABg", "font_path": name, "size": 8.0, **more}

    def test_every_face_is_listed(self):
        listed = {f["path"] for f in fonts.scan(files=[self.file])}
        self.assertLessEqual({self.first, self.name}, listed)

    def test_the_text_picture_uses_the_face(self):
        a, b = (textlayout.render(self.spec(n), 1.0) for n in (self.first, self.name))
        self.assertNotEqual((a.size, a.tobytes()), (b.size, b.tobytes()))
        f = textlayout.font(self.name, 50)
        self.assertEqual(textlayout.face_name(f), self.name)
        self.assertEqual(textlayout.face_name(textlayout.font(textlayout.face_name(f), 1000)), self.name)
        glyphs = textlayout._layout(self.spec(self.name), 1.0, 1080)["lines"][0][0]
        self.assertEqual({textlayout.face_name(g[2]) for g in glyphs}, {self.name})

    def test_a_styled_range_and_keyframes_use_it(self):
        spec = self.spec(self.first, styles=[{"range": [0, 2], "font_path": self.name}])
        glyphs = textlayout._layout(spec, 1.0, 1080)["lines"][0][0]
        self.assertEqual([textlayout.face_name(g[2]) for g in glyphs], [self.name] * 2 + [self.first] * 3)

    def test_a_face_the_collection_does_not_have_gives_the_first(self):
        f = textlayout.font(self.file + "|60", 30)
        self.assertEqual(textlayout.face_name(f), self.file)

    def test_vector_and_solid_text_use_the_face(self):
        def vec(name):
            p = vector.text_layers(self.spec(name))[0].path
            return [(round(p.elementAt(i).x, 1), round(p.elementAt(i).y, 1)) for i in range(p.elementCount())]

        def solid(name):
            return [c.round(1).tolist() for letters, _col in mesh.text_letters(self.spec(name), 1080) for c in letters]

        self.assertTrue(vec(self.name))
        self.assertNotEqual(vec(self.first), vec(self.name))
        self.assertNotEqual(solid(self.first), solid(self.name))

        # the outlines are the very ones the flat picture is drawn with: they cover the same box
        p = vector.text_layers(self.spec(self.name))[0].path.boundingRect()
        im = textlayout.render(self.spec(self.name), 1.0)
        box = im.getbbox()
        self.assertAlmostEqual(p.width(), box[2] - box[0], delta=4)
        self.assertAlmostEqual(p.height(), box[3] - box[1], delta=4)

    def test_forgetting_the_opened_fonts(self):
        vector.text_layers(self.spec(self.name))
        mesh.text_letters(self.spec(self.name), 1080)
        textlayout.forget()
        vector.forget_fonts()
        mesh.forget_fonts()
        self.assertEqual(textlayout.face_name(textlayout.font(self.name, 40)), self.name)
        self.assertTrue(vector.text_layers(self.spec(self.name))[0].path.elementCount())


if __name__ == "__main__":
    unittest.main()
