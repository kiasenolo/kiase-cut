"""Translations (i18n.py): none is missing, and the language changes only what is on screen - the
sound effect panel in English writes the same project as in Chinese."""
import json
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, tempfile.mkdtemp())
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tempfile.mkdtemp())
from PySide6.QtWidgets import QAbstractButton, QApplication, QCheckBox, QComboBox, QLabel, QMenu, QWidget  # noqa: E402

import i18n_check  # noqa: E402
from kiasecut import dsp, i18n, soundedit, soundfx  # noqa: E402
from kiasecut.ui import sound_follow  # noqa: E402
from kiasecut.ui.audio_page import effect_menu, effect_title  # noqa: E402
from kiasecut.ui.main_window import MainWindow  # noqa: E402
from test_soundedit import make  # noqa: E402

APP = QApplication.instance() or QApplication([])
HOME = tempfile.mkdtemp()                       # (never the user's own Library and root folder)
MainWindow.app_root = lambda self: HOME
MainWindow.default_library_root = lambda self: os.path.join(HOME, "Library")
CHINESE = re.compile("[㐀-鿿]")
CLIP = ("clip", "c1")


def menu_texts(menu):
    out = []
    for a in menu.actions():
        out.append(a.text())
        if a.menu() is not None:
            out += menu_texts(a.menu())
    return out


def widget_texts(root):
    """Everything written on root's widgets: labels, buttons, boxes' choices, tooltips."""
    out = []
    for w in root.findChildren(QWidget):
        out.append(w.toolTip())
        if isinstance(w, (QLabel, QAbstractButton)):
            out.append(w.text())
        if isinstance(w, QComboBox):
            out += [w.itemText(i) for i in range(w.count())]
    return [t for t in out if t]


class TranslationTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language(i18n.SOURCE)

    def test_nothing_is_missing_left_over_or_misfilled(self):
        for code in i18n.LANGUAGES:
            if code != i18n.SOURCE:
                self.assertEqual(i18n_check.problems(code), ([], [], []), code)

    def test_lookup(self):
        self.assertEqual(i18n.tr("限制器"), "限制器")
        i18n.set_language("en")
        self.assertEqual(i18n.tr("限制器"), "Limiter")
        self.assertEqual(i18n.tr("預設", "preset"), "Presets")
        self.assertEqual(i18n.tr("沒有翻譯的字"), "沒有翻譯的字")
        self.assertEqual(i18n.tr("限制器", "nothing says this"), "Limiter")
        i18n.set_language("xx")
        self.assertEqual((i18n.language(), i18n.tr("限制器")), (i18n.SOURCE, "限制器"))

    def test_a_name_the_user_gave_stays(self):
        i18n.set_language("en")
        self.assertEqual(effect_title({"effect": soundfx.GRAPH, "name": "混響"}), "混響")
        self.assertEqual(effect_title({"effect": soundfx.GRAPH}), "Sound node effect")
        self.assertEqual(effect_title({"effect": "reverb"}), "Reverb")


@unittest.skipIf(dsp.error(), "the sound effects library is not here")
class PanelTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language(i18n.SOURCE)

    def build(self, code):
        """The sound page in a language, every effect on one clip, every choice box used.
        -> (the chain as saved, without ids; what is written on the panel and its menus)."""
        i18n.set_language(code)
        win = MainWindow()
        self.addCleanup(win.close)
        self.addCleanup(setattr, win, "dirty", False)
        win.relink = lambda pr: True
        win.set_project(make())
        win.set_audio_page(True)
        page = win.audio_page
        page.select(CLIP)
        for kind in soundfx.EFFECTS:
            page.add_effect(kind)
        page.chain.refresh()
        APP.processEvents()
        for eid in [e["id"] for e in soundedit.chain(page.level(), CLIP)]:
            for name in list(page.chain.boxes[eid].choices):
                box = page.chain.boxes[eid].choices.get(name)
                if isinstance(box, QCheckBox):
                    box.click()
                elif box is not None:
                    box.activated.emit(box.count() - 1)
                page.chain.refresh()
                APP.processEvents()
        APP.processEvents()
        texts = widget_texts(page.chain)
        texts += menu_texts(effect_menu(page, lambda kind: None))
        menu = QMenu()
        sound_follow.add_items(menu, page, CLIP, soundedit.chain(page.level(), CLIP)[0]["id"],
                               soundfx.EFFECTS["gain"]["params"][0], 0)
        texts += menu_texts(menu)
        saved = [{k: v for k, v in e.items() if k != "id"} for e in soundedit.chain(page.level(), CLIP)]
        return json.dumps(saved, ensure_ascii=False, sort_keys=True), texts

    def test_english_writes_the_same_project_and_shows_no_chinese(self):
        chinese_saved, chinese_texts = self.build("zh_TW")
        english_saved, english_texts = self.build("en")
        self.assertEqual(english_saved, chinese_saved)
        self.assertIn("限制器", " ".join(chinese_texts))
        self.assertIn("Limiter", " ".join(english_texts))
        self.assertEqual(sorted({t for t in english_texts if CHINESE.search(t)}), [])


if __name__ == "__main__":
    unittest.main()
