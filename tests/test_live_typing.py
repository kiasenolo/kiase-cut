"""Words typed show in the picture as they are typed, the caret and the selection drawn with them."""
import os
import shutil
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, Qt  # noqa: E402
from PySide6.QtGui import QInputMethodEvent, QMouseEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import edit, library, project, textlayout, textvars, workspace  # noqa: E402
from kiasecut.ui import typecaret  # noqa: E402

APP = QApplication.instance() or QApplication([])


def spec(words, **more):
    return dict({"content": words, "size": 10.0, "color": [1, 1, 1]}, **more)


class Drawing(unittest.TestCase):
    def test_the_caret_and_the_selection_are_part_of_the_picture(self):
        plain = textlayout.render(spec("abc"), 1.0)
        caret = textlayout.render(spec("abc", editing={"caret": 3, "anchor": 3, "on": True}), 1.0)
        off = textlayout.render(spec("abc", editing={"caret": 3, "anchor": 3, "on": False}), 1.0)
        chosen = textlayout.render(spec("abc", editing={"caret": 3, "anchor": 0, "on": False}), 1.0)
        self.assertEqual(plain.size, caret.size)
        self.assertEqual(plain.tobytes(), off.tobytes())
        self.assertNotEqual(plain.tobytes(), caret.tobytes())
        self.assertNotEqual(plain.tobytes(), chosen.tobytes())

    def test_every_place_in_the_words_has_a_caret(self):
        for words, more in (("ab\n\ncd", {}), ("hello world again", {"box_w": 300.0}), ("中文換行測試中文換行測試", {"box_w": 300.0}),
                            ("", {}), ("end\n", {}), ("on a path", {"path_pts": [[-400, 0], [0, 80], [400, 0]]})):
            places = {s[0] for line in textlayout.carets(spec(words, **more)) for s in line}
            self.assertEqual(places, set(range(len(words) + 1)), repr(words))

    def test_words_being_typed_show_their_variables_as_typed(self):
        tx = spec("{n}", vars=[{"name": "n", "kind": "number", "value": 5}])
        self.assertEqual(textvars.spec_at(tx, 0, ())["content"], "5")
        self.assertEqual(textvars.spec_at(dict(tx, editing={"caret": 0}), 0, ())["content"], "{n}")

    def test_qt_positions_count_an_emoji_twice(self):
        self.assertEqual(typecaret.to_position("a\U0001F600b", 2), 3)
        self.assertEqual(typecaret.to_index("a\U0001F600b", 3), 2)


def wait(s=0.2):
    end = time.monotonic() + s
    while time.monotonic() < end:
        APP.processEvents()
        time.sleep(0.01)


class OnThePreview(unittest.TestCase):
    def setUp(self):
        from kiasecut.ui.main_window import MainWindow
        self.tmp = library.norm(tempfile.mkdtemp(prefix="typing-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        file = self.tmp + "/one/one.kiasecut.json"
        os.makedirs(self.tmp + "/one")
        p = project.new(1280, 720, 30)
        workspace.ensure_info(p, file)
        made = edit.add_text(p, 0, "Hello world")
        self.cid = made if isinstance(made, str) else made["id"]
        edit.set_text(p, self.cid, size=14.0)
        workspace.save(p, file, backup=False)
        self.win = MainWindow()
        self.addCleanup(self.win.close)
        self.addCleanup(lambda: setattr(self.win, "dirty", False))
        self.win.resize(1500, 900)
        self.win.show()
        self.win.activateWindow()
        self.assertTrue(self.win.open_path(file))
        wait(0.4)
        self.win.timeline.set_selection({self.cid}, self.cid)
        self.win.refresh_inspector()
        self.win.seek(10)
        wait()
        self.pv = self.win.preview
        self.pv.edit_text(next(b for b in self.pv.visible_boxes() if b.clip["id"] == self.cid))
        wait()
        self.box = self.pv.text_box

    def clip(self, view):
        return edit.find(view, self.cid)[1]

    def at(self, index):
        _w, _s, lines, xf = self.pv._typed()
        s = next(s for line in lines for s in line if s[0] == index)
        return xf.map(QPointF((s[1][0] + s[2][0]) / 2, (s[1][1] + s[2][1]) / 2)).toPoint()

    def test_each_key_is_in_the_picture_before_it_is_an_edit(self):
        QTest.keyClick(self.box, Qt.Key_End, Qt.ControlModifier)
        QTest.keyClicks(self.box, "!")
        drawn = self.clip(self.win.snapshot())["text"]
        self.assertEqual((drawn["content"], drawn["editing"]["caret"]), ("Hello world!", 12))
        self.assertNotIn("editing", self.clip(self.win.view())["text"])

    def test_the_input_methods_unfinished_words_show(self):
        QTest.keyClick(self.box, Qt.Key_End, Qt.ControlModifier)
        QApplication.sendEvent(self.box, QInputMethodEvent("ㄋㄧ", []))
        drawn = self.clip(self.win.snapshot())["text"]
        self.assertEqual((drawn["content"], tuple(drawn["editing"]["compose"])), ("Hello worldㄋㄧ", (11, 13)))
        self.assertEqual(self.box.toPlainText(), "Hello world")

    def test_a_drag_over_the_words_selects_and_typing_goes_on(self):
        QTest.mousePress(self.pv, Qt.LeftButton, pos=self.at(0))
        to = self.at(5)
        APP.sendEvent(self.pv, QMouseEvent(QMouseEvent.MouseMove, QPointF(to), QPointF(self.pv.mapToGlobal(to)),
                                           Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
        QTest.mouseRelease(self.pv, Qt.LeftButton, pos=to)
        wait()
        self.assertIs(self.pv.text_box, self.box)
        self.assertIs(QApplication.focusWidget(), self.box)
        self.assertEqual(self.box.textCursor().selectedText(), "Hello")

    def test_esc_finishes_and_takes_the_caret_away(self):
        QTest.keyClick(self.box, Qt.Key_End, Qt.ControlModifier)
        QTest.keyClicks(self.box, "?")
        QTest.keyClick(self.box, Qt.Key_Escape)
        wait()
        self.assertIsNone(self.pv.text_box)
        view = self.win.snapshot()
        self.assertNotIn("typing", view)
        self.assertEqual(self.clip(view)["text"]["content"], "Hello world?")
        self.assertNotIn("editing", self.clip(view)["text"])

    def test_the_slant_switch_in_the_properties(self):
        QTest.keyClick(self.box, Qt.Key_Escape)
        wait()
        switch = self.win.inspector.widgets["italic_each"]
        self.assertTrue(switch.isChecked())                       # (on unless turned off)
        switch.click()
        wait()
        self.assertIs(self.clip(self.win.view())["text"]["italic_each"], False)
        self.assertFalse(self.win.inspector.widgets["italic_each"].isChecked())

    def test_typing_in_the_properties_shows_too(self):
        QTest.keyClick(self.box, Qt.Key_Escape)
        wait()
        field = self.win.inspector.widgets["content"]
        self.win.panels.show("inspector")
        wait()
        field.setFocus()
        QTest.keyClick(field, Qt.Key_End, Qt.ControlModifier)
        QTest.keyClicks(field, "XY")
        drawn = self.clip(self.win.snapshot())["text"]
        self.assertEqual((drawn["content"], drawn["editing"]["caret"]), ("Hello worldXY", 13))
        field.clearFocus()
        wait()
        self.assertEqual(self.clip(self.win.view())["text"]["content"], "Hello worldXY")
        self.assertNotIn("typing", self.win.snapshot())


if __name__ == "__main__":
    unittest.main()
