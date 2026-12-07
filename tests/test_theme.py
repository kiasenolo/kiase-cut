"""The theme engine: the default theme is the look the program had (golden file), files round-trip and are validated."""
import json
import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from kiasecut import theme
from kiasecut.ui import look

app = QApplication.instance() or QApplication([])
HERE = os.path.dirname(os.path.abspath(__file__))


def palette_dump(p):
    return {f"{g.name}.{r.name}": p.color(g, r).name(QColor.HexArgb) for g in (QPalette.Active, QPalette.Disabled)
            for r in QPalette.ColorRole if r.name not in ("NColorRoles", "NoRole")}


class DefaultLook(unittest.TestCase):
    def setUp(self):
        theme.set_system_accent("#a4fef8")
        theme.use({})

    def test_default_theme_is_the_old_look(self):
        with open(os.path.join(HERE, "fixtures", "look_golden.json"), encoding="utf-8") as fh:
            gold = json.load(fh)
        self.assertEqual(look.style_sheet().replace(look.FILES, "@FILES"), gold["sheet"])
        self.assertEqual(palette_dump(look.palette()), gold["palette"])

    def test_other_theme_changes_both(self):
        theme.use({"accent": "#ff0000", "panel": "#202020", "text": "#eeeeee"})
        sheet = look.style_sheet()
        self.assertIn("#202020", sheet)
        self.assertNotIn("#111111", sheet)
        self.assertEqual(look.palette().color(QPalette.Highlight).name(), "#ff0000")
        self.assertEqual(look.ACCENT, "#ff0000")
        self.assertEqual(look.palette().color(QPalette.Window).name(), "#202020")

    def test_auto_accent_is_the_systems(self):
        theme.set_system_accent("#123456")
        self.assertEqual(theme.hex("accent"), "#123456")
        self.assertEqual(look.ACCENT, "#123456")

    def test_alpha_colours(self):
        theme.use({"text": "#ffffff80"})
        self.assertIn("rgba(255, 255, 255, 128)", theme.css("text"))
        self.assertEqual(theme.q("text").alpha(), 128)

    def test_roles_have_names_and_defaults(self):
        self.assertEqual(len(theme.ROLES), len(set(theme.ROLES)))
        for r in theme.ROLES:
            self.assertIn(r, theme.NAMES)
            theme.norm(theme.DEFAULT[r])


class Files(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.where = theme.folder_in(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_round_trip(self):
        theme.write(self.where, "我的", {"accent": "#ff3355", "panel": "#101018"})
        self.assertEqual(theme.list_user(self.where), ["我的"])
        colors, notes = theme.read(self.where, "我的")
        self.assertEqual(colors, {"accent": "#ff3355", "panel": "#101018"})
        self.assertEqual(notes, [])

    def test_default_values_are_not_stored(self):
        theme.write(self.where, "x", {"panel": "#111111"})
        # (write stores what it is given; parse drops what equals the default)
        self.assertEqual(theme.read(self.where, "x")[0], {})

    def test_unknown_role_noted_and_short_hex_widened(self):
        data = {"format": theme.FORMAT, "version": 1, "colors": {"nope": "#fff", "text": "#abc"}}
        colors, notes = theme.parse(data)
        self.assertEqual(colors, {"text": "#aabbcc"})
        self.assertEqual(len(notes), 1)

    def test_malformed_refused(self):
        for bad in ({"format": "x", "version": 1, "colors": {}},
                    {"format": theme.FORMAT, "version": 9, "colors": {}},
                    {"format": theme.FORMAT, "version": 1},
                    {"format": theme.FORMAT, "version": 1, "colors": {"text": "red"}},
                    {"format": theme.FORMAT, "version": 1, "colors": {"text": "auto"}},
                    {"format": theme.FORMAT, "version": 1, "colors": {"text": 5}}, []):
            with self.assertRaises(ValueError, msg=str(bad)):
                theme.parse(bad)

    def test_import_gives_a_free_name(self):
        path = os.path.join(self.tmp.name, "t.json")
        theme.export_to(path, "紅", {"accent": "#ff0000"})
        self.assertEqual(theme.import_from(self.where, path)[0], "紅")
        self.assertEqual(theme.import_from(self.where, path)[0], "紅 2")

    def test_names(self):
        with self.assertRaises(ValueError):
            theme.clean_name("")
        with self.assertRaises(ValueError):
            theme.clean_name("預設")
        self.assertEqual(theme.clean_name("a/b"), "a_b")


if __name__ == "__main__":
    unittest.main()
