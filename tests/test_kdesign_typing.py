"""KiaseDesign: words typed on the canvas show in the picture as they are typed - the words, the caret and what is selected - before they
are an edit, as on KiaseCut's preview."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tests  # noqa: E402,F401
from PySide6.QtCore import QRect, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from test_kdesign_artboards import APP, Base  # noqa: E402
from kiasecut import edit, render  # noqa: E402
from kiasedesign import shots  # noqa: E402


class TypingTests(Base):
    def setUp(self):
        super().setUp()
        self.s.set_level(self.b)
        self.cid = self.w.add_text()["id"]
        shots.settle()
        self.pv = self.w.preview
        self.drawn()
        self.before = self.picture()
        self.steps = len(self.s.history.undo_stack)
        self.pv.edit_text(next(b for b in self.pv.visible_boxes() if b.clip["id"] == self.cid))
        self.box = self.pv.text_box
        self.box.timer.setInterval(10 ** 6)                 # (the pause that makes it an edit never comes in a test)
        self.box.caret.blink.stop()
        self.drawn()

    def drawn(self):
        for _ in range(4):
            APP.processEvents()
        self.w.canvas.source.draw()

    def picture(self):
        """What the canvas shows of the open level (not the handles over it)."""
        img = self.pv.img
        return render.image_to_array(img.copy(QRect(0, 0, img.width(), img.height()))).astype(int)

    def changed(self, a, b):
        return int((abs(a - b).max(axis=2) > 8).sum()) if a.shape == b.shape else a.size

    def text(self, view):
        return edit.find(view, self.cid)[1]["text"]

    def test_what_is_selected_shows(self):
        self.assertEqual(self.box.textCursor().selectedText(), "Text")
        self.assertGreater(self.changed(self.before, self.picture()), 100)
        every = self.picture()
        QTest.keyClick(self.box, Qt.Key_End)
        self.drawn()
        self.assertGreater(self.changed(every, self.picture()), 100)               # (only the caret now)

    def test_the_caret_blinks_in_the_picture(self):
        QTest.keyClick(self.box, Qt.Key_End)
        self.drawn()
        on = self.picture()
        self.box.caret._blink()
        self.drawn()
        self.assertGreater(self.changed(on, self.picture()), 5)

    def test_a_letter_shows_before_it_is_an_edit(self):
        QTest.keyClick(self.box, Qt.Key_End)
        self.drawn()
        was = self.picture()
        QTest.keyClicks(self.box, "WW")
        self.drawn()
        self.assertGreater(self.changed(was, self.picture()), 100)
        self.assertEqual(self.text(self.s.shown_view())["content"], "TextWW")
        self.assertEqual(self.text(self.s.view())["content"], "Text")
        self.assertEqual(len(self.s.history.undo_stack), self.steps)

    def test_a_value_dragged_meanwhile_keeps_the_words(self):
        QTest.keyClicks(self.box, "New")
        self.drawn()
        self.s.set_live((self.cid, "transform", {"opacity": 0.5}))
        c = edit.find(self.s.shown_view(), self.cid)[1]
        self.assertEqual((c["text"]["content"], c["transform"]["opacity"]), ("New", 0.5))

    def test_done_takes_the_caret_away_and_is_one_edit(self):
        QTest.keyClicks(self.box, "Done")
        self.pv.close_text_box()
        self.drawn()
        self.assertIsNone(self.s.typing)
        self.assertNotIn("editing", self.text(self.s.shown_view()))
        self.assertEqual(self.text(self.s.view())["content"], "Done")
        self.assertEqual(len(self.s.history.undo_stack), self.steps + 1)


if __name__ == "__main__":
    unittest.main()
