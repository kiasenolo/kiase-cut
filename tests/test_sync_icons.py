"""tools/sync_icons.py: icon/ is copied to where the program reads the icons, only when it differs."""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import sync_icons  # noqa: E402

BOARD = '<rect width="128" height="128" fill="#000000" fill-rule="evenodd" fill-opacity="0.188" />'


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)

    def put(self, rel, text):
        path = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def read(self, rel):
        with open(os.path.join(self.tmp, rel), encoding="utf-8") as fh:
            return fh.read()

    def test_names_and_where_they_go(self):
        self.put("icon/other/add.svg", "<svg>a</svg>")
        self.put("icon/other/next 2.svg", "<svg>n</svg>")
        self.put("icon/other/arrow-up.svg", f"<svg>\n    {BOARD}\n<g/></svg>")
        self.put("icon/project-manager/folder_card_up.svg", "<svg>f</svg>")
        self.put("icon/media-library-kinds/shap.svg", "<svg>s</svg>")
        done = sync_icons.sync(self.tmp)
        self.assertEqual(len(done), 5)
        self.assertEqual(self.read("kiasecut/look/glyphs/plus.svg"), "<svg>a</svg>")
        self.assertEqual(self.read("kiasecut/look/glyphs/end.svg"), "<svg>n</svg>")
        self.assertEqual(self.read("kiasecut/look/arrow-up.svg"), "<svg>\n<g/></svg>")          # (the board's square dropped)
        self.assertEqual(self.read("kiasecut/look/glyphs/folder-card-up.svg"), "<svg>f</svg>")
        self.assertEqual(self.read("kiasecut/look/glyphs/kind-shape.svg"), "<svg>s</svg>")

    def test_only_what_changed_is_written_and_check_writes_nothing(self):
        self.put("icon/other/play.svg", "<svg>1</svg>")
        self.assertEqual(len(sync_icons.sync(self.tmp, check=True)), 1)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "kiasecut/look/glyphs/play.svg")))
        sync_icons.sync(self.tmp)
        self.assertEqual(sync_icons.sync(self.tmp), [])
        self.put("icon/other/play.svg", "<svg>2</svg>")
        self.assertEqual(len(sync_icons.sync(self.tmp)), 1)
        self.assertEqual(self.read("kiasecut/look/glyphs/play.svg"), "<svg>2</svg>")

    def test_the_real_icons_are_in_step(self):
        self.assertEqual(sync_icons.sync(ROOT, check=True), [])


class Logos(unittest.TestCase):
    def test_each_program_has_its_logo(self):
        """icon/app-icon/<program>/app-Icon.svg is there for KiaseCut and KiaseDesign, and is an SVG Qt can draw."""
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtSvg import QSvgRenderer

        from kiasecut import logo
        for program in logo.PROGRAMS:
            for name in ("app-Icon.svg", "app-Icon-stable.svg", "android-app-Icon-bg.svg"):
                path = logo.path(program, name)
                self.assertTrue(path, (program, name))
                self.assertTrue(QSvgRenderer(path).isValid(), path)
        self.assertIsNone(logo.path("kiase-none"))


if __name__ == "__main__":
    unittest.main()
