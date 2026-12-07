"""主題 page of the settings (ui/theme_editor.py): themes, colours, live preview, Cancel, OK."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest import mock  # noqa: E402

import shiboken6  # noqa: E402
from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from kiasecut import theme  # noqa: E402
from kiasecut.ui import look, settings_dialog  # noqa: E402
from kiasecut.ui.settings_dialog import SettingsDialog  # noqa: E402

APP = QApplication.instance() or QApplication([])


class Page(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        self.ini = os.path.join(self.root, "s.ini")
        patch = mock.patch.object(settings_dialog, "_store", lambda: QSettings(self.ini, QSettings.IniFormat))
        patch.start()
        self.addCleanup(patch.stop)
        theme.use({})
        self.addCleanup(theme.use, {})
        self.name = "紅"

    def make(self):
        d = self.root
        dlg = SettingsDialog(None, d, d, d, 7, use_gpu=False, autosave_limit=12, autosave_dir=d, cache_mode="project",
                             root_dir=d, ui_scale=120, node_gl=False, preview_gl=True, preview_direct=False,
                             menu_anim=False, preview_proxy=False, ram_cache=True, ram_idle=False, ram_share=40,
                             language="en", new_size=(1080, 1920), new_fps=30, export_dir=d, snap_on=False)
        self.addCleanup(shiboken6.delete, dlg)
        ed = dlg.theme_editor
        ed._ask_name = lambda title, default: self.name
        return dlg, ed

    def test_first_change_makes_a_theme_and_shows_it(self):
        dlg, ed = self.make()
        self.assertEqual(ed.active, theme.BUILTIN)
        self.assertTrue(ed.assign("accent", "#ff0000"))
        self.assertEqual(ed.active, "user:紅")
        self.assertEqual(theme.hex("accent"), "#ff0000")          # (at once)
        self.assertEqual(look.ACCENT, "#ff0000")
        self.assertEqual(ed.changes(), {"accent": "#ff0000"})

    def test_style_sheet_waits_for_the_changes_to_stop(self):
        dlg, ed = self.make()
        calls = []
        with mock.patch.object(look, "restyle", lambda app: calls.append(1)):
            ed.assign("accent", "#ff0000")
            ed.assign("accent", "#00ff00")
            self.assertEqual(calls, [])                      # (theme.use is at once, the style sheet is not)
            self.assertEqual(theme.hex("accent"), "#00ff00")
            ed.restyle_now()
            self.assertEqual(calls, [1])

    def test_same_sheet_is_not_set_again(self):
        sets = []
        with mock.patch.object(look, "set_app_sheet", lambda app, sheet: sets.append(sheet)):
            look._sheet_in_use = look.style_sheet()
            with mock.patch.object(APP, "styleSheet", lambda: look.style_sheet()):
                look.restyle(APP)
            self.assertEqual(sets, [])

    def test_cancel_puts_back_ok_keeps(self):
        dlg, ed = self.make()
        ed.assign("panel", "#202020")
        dlg.reject()
        self.assertEqual(theme.hex("panel"), "#111111")
        dlg, ed = self.make()
        self.name = "灰"
        ed.assign("panel", "#202020")
        dlg._accept()
        self.assertEqual(theme.hex("panel"), "#202020")
        self.assertEqual(theme.read(theme.folder_in(self.root), "灰")[0], {"panel": "#202020"})
        self.assertEqual(str(QSettings(self.ini, QSettings.IniFormat).value("theme")), "user:灰")
        dlg2, ed2 = self.make()                                   # (remembered)
        self.assertEqual(ed2.active, "user:灰")

    def test_reset_role_and_default_value_dropped(self):
        dlg, ed = self.make()
        ed.assign("panel", "#202020")
        ed.select("panel")
        ed.reset_role()
        self.assertEqual(ed.changes(), {})
        self.assertEqual(theme.hex("panel"), "#111111")
        ed.assign("panel", "#111111")                             # (the default again: nothing to keep)
        self.assertEqual(ed.changes(), {})

    def test_accent_auto(self):
        dlg, ed = self.make()
        ed.assign("accent", "#ff0000")
        ed.select("accent")
        ed.use_system()
        self.assertEqual(ed.changes(), {})
        self.assertEqual(theme.hex("accent"), theme.SYSTEM_ACCENT)
        self.assertFalse(ed.assign("panel", "auto"))

    def test_pick_with_a_colour_dialog(self):
        dlg, ed = self.make()
        ed.select("text")
        ed._ask_color = lambda start: QColor(10, 20, 30, 128)
        ed.pick()
        self.assertEqual(ed.changes(), {"text": "#0a141e80"})
        self.assertEqual(theme.q("text").alpha(), 128)

    def test_duplicate_rename_delete(self):
        dlg, ed = self.make()
        ed.assign("line", "#222222")
        self.name = "二"
        ed.duplicate()
        self.assertEqual(sorted(ed.sets), ["二", "紅"])
        self.name = "三"
        ed.rename()
        self.assertEqual(sorted(ed.sets), ["三", "紅"])
        ed._confirm_delete = lambda n: True
        ed.delete()
        self.assertEqual(ed.active, theme.BUILTIN)
        self.assertEqual(sorted(ed.sets), ["紅"])
        self.assertEqual(theme.hex("line"), "#000000")
        dlg._accept()
        self.assertEqual(theme.list_user(theme.folder_in(self.root)), ["紅"])

    def test_export_import(self):
        dlg, ed = self.make()
        ed.assign("warning", "#ff8800")
        path = os.path.join(self.root, "out.json")
        ed.export_file(path)
        self.name = "新"
        ed.import_file(path)
        self.assertEqual(ed.active, "user:紅 2")
        self.assertEqual(ed.changes(), {"warning": "#ff8800"})

    def test_bad_file_refused(self):
        dlg, ed = self.make()
        path = os.path.join(self.root, "bad.json")
        with open(path, "w") as fh:
            fh.write('{"format": "kiasecut-theme", "version": 1, "colors": {"text": "banana"}}')
        with mock.patch("kiasecut.ui.theme_editor.QMessageBox.warning") as warn:
            ed.import_file(path)
        self.assertTrue(warn.called)
        self.assertEqual(ed.active, theme.BUILTIN)

    def test_builtin_cannot_be_deleted_or_renamed(self):
        dlg, ed = self.make()
        ed._fill_sets()
        ed._enable_set_actions()
        off = [a.text() for a in ed.more_menu.actions() if a.text() and not a.isEnabled()]
        self.assertEqual(len(off), 3)


if __name__ == "__main__":
    unittest.main()
