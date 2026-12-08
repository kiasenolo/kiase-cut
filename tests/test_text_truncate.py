"""文字專屬屬性: 大小寫, 詞距, 逐字顯示, 最多字數 / 最多行數 (截斷)."""
import unittest

from kiasecut import textlayout


def spec(**kw):
    return dict({"content": "hello world\nsecond line\nthird", "size": 5.0}, **kw)


class TruncateTests(unittest.TestCase):
    def test_case(self):
        self.assertEqual(textlayout.shown_text(spec(text_case="upper")).split("\n")[0], "HELLO WORLD")
        self.assertEqual(textlayout.shown_text(spec(text_case="title")).split("\n")[1], "Second Line")

    def test_max_chars_and_reveal(self):
        self.assertEqual(textlayout.shown_text(spec(max_chars=8)), "hello wo…")
        self.assertEqual(textlayout.shown_text(spec(max_chars=8, ellipsis=False)), "hello wo")
        self.assertEqual(textlayout.shown_text(spec(reveal=0.0)), "")
        self.assertEqual(textlayout.shown_text(spec(content="abcd", reveal=0.5)), "ab")

    def test_max_lines_cuts_the_picture(self):
        full = textlayout.render(spec(), 1.0)
        two = textlayout.render(spec(max_lines=2), 1.0)
        self.assertLess(two.size[1], full.size[1])
        self.assertEqual(textlayout._layout(spec(max_lines=2), 1.0, 1080)["lines"][-1][0][-1][1], "…")

    def test_word_spacing_widens(self):
        self.assertGreater(textlayout.render(spec(word_spacing=1.0), 1.0).size[0], textlayout.render(spec(), 1.0).size[0])

    def test_typing_shows_the_words_as_they_are(self):
        self.assertEqual(textlayout.shown_text(spec(text_case="upper", max_chars=2, editing={"caret": 0})), spec()["content"])


if __name__ == "__main__":
    unittest.main()
