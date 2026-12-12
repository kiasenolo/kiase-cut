"""按鍵行為 (mousemap.py, ui/mousebind.py): which binding a press means (the keys held, an area over 全部, the order), the
conflicts, the sets (built-in ones as they are, the user's saved, exported and imported back the same), the old 使用習慣
choices moved over, and in the program: 當成另一個鍵 (a side button drags as the middle one), 執行快速鍵指令 and 不做事."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QAction, QMouseEvent, QWheelEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QScrollArea, QVBoxLayout, QWidget  # noqa: E402

from kiasecut import mousemap, shortcuts  # noqa: E402
from kiasecut.mousemap import B, W, M  # noqa: E402
from kiasecut.ui import middledrag, mousebind  # noqa: E402

APP = QApplication.instance() or QApplication([])
NONE = Qt.KeyboardModifier.NoModifier


class Settings:
    def __init__(self, **values):
        self.values = dict(values)

    def value(self, key, default=None):
        return self.values.get(key, default)

    def setValue(self, key, value):
        self.values[key] = value


def use(rows, key="user:test"):
    """Put rows in use for one test (KiaseCut 預設 again after it)."""
    mousemap.state.set(key, rows)


class Finding(unittest.TestCase):
    def test_the_keys_held_besides_a_bindings_do_not_stop_it(self):
        rows = mousemap.default()
        f = lambda mods: mousemap.find(rows, "timeline", "wheel", frozenset(mods), "wheel")
        self.assertEqual([f(()), f({"ctrl"}), f({"shift"}), f({"alt"})], ["scroll", "zoom", "hscroll", "zoom_v"])
        self.assertEqual(f({"ctrl", "alt"}), "zoom_v")          # (as before: Alt was asked first)
        self.assertEqual(f({"ctrl", "shift"}), "zoom")
        self.assertEqual(f({"meta"}), "scroll")

    def test_more_keys_win_then_the_area_then_the_order(self):
        rows = [W("all", "ctrl+shift", "cmd:edit.undo"), W("timeline", "ctrl", "zoom"), W("all", "ctrl", "scroll"),
                W("timeline", "shift", "hscroll"), W("timeline", "alt", "zoom_v")]
        f = lambda mods: mousemap.find(rows, "timeline", "wheel", frozenset(mods), "wheel")
        self.assertEqual(f({"ctrl", "shift"}), "cmd:edit.undo")   # (more keys: the 全部 one)
        self.assertEqual(f({"ctrl"}), "zoom")                     # (as many: the area's)
        self.assertEqual(mousemap.find(rows, "preview", "wheel", frozenset({"ctrl"}), "wheel"), "scroll")
        self.assertEqual(f({"shift", "alt"}), "hscroll")          # (as many and both the area's: the one higher up)
        self.assertIsNone(f(()))                                  # (nothing: the view's own)

    def test_value_fields_want_the_very_keys(self):
        rows = mousemap.default()
        f = lambda mods: mousemap.find(rows, "fields", "wheel", frozenset(mods), "wheel")
        self.assertEqual((f({"ctrl"}), f({"ctrl", "shift"}), f(())), ("value", None, None))

    def test_buttons_and_gestures_are_apart(self):
        rows = [B("all", "back", "", "drag", "remap:middle"), B("all", "back", "", "click", "cmd:edit.undo")]
        self.assertEqual(mousemap.find(rows, "node", "back", frozenset(), "drag"), "remap:middle")
        self.assertEqual(mousemap.find(rows, "node", "back", frozenset(), "click"), "cmd:edit.undo")
        self.assertIsNone(mousemap.find(rows, "node", "forward", frozenset(), "drag"))

    def test_conflicts(self):
        rows = [W("timeline", "ctrl", "zoom"), W("timeline", "ctrl", "scroll"), W("all", "ctrl", "zoom"),
                M("timeline", "ctrl", "zoom")]
        self.assertEqual(mousemap.conflicts(rows), {0, 1})
        self.assertEqual(mousemap.conflicts(mousemap.default()), set())
        for key in mousemap.PRESET_KEYS:
            self.assertEqual(mousemap.conflicts(mousemap.preset_rows(key)), set(), key)

    def test_built_in_sets_are_valid(self):
        for key in (mousemap.BUILTIN,) + mousemap.PRESET_KEYS:
            rows = mousemap.preset_rows(key)
            self.assertTrue(all(mousemap.valid(b) for b in rows), key)
            for b in rows:                                       # (every action is one its area's view does)
                self.assertTrue(mousemap.can(b.area, b.action, b.gesture), (key, b))

    def test_valid(self):
        self.assertFalse(mousemap.valid(B("all", "wheel", "", "drag", "pan")))
        self.assertFalse(mousemap.valid(B("all", "middle", "", "drag", "scroll")))      # (a wheel's action)
        self.assertFalse(mousemap.valid(B("all", "back", "", "click", "remap:middle")))  # (a remap is for the whole press)
        self.assertFalse(mousemap.valid(B("all", "back", "", "drag", "remap:back")))
        self.assertFalse(mousemap.valid(B("all", "back", "", "drag", "cmd:no.such")))
        self.assertTrue(mousemap.valid(B("all", "back", "ctrl+alt", "double", "cmd:edit.redo")))

    def test_words(self):
        b = B("timeline", "middle", "ctrl", "drag", "zoom")
        self.assertEqual(mousemap.describe(b), "時間線：Ctrl+中鍵 拖曳 → 縮放畫面")
        self.assertEqual(mousemap.action_text("remap:middle"), "當成中鍵")
        self.assertEqual(mousemap.action_text("cmd:edit.undo"), "指令：復原")


class Sets(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="mouse-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.addCleanup(mousemap.state.set, mousemap.BUILTIN, mousemap.default())

    def test_save_load_export_import(self):
        rows = mousemap.preset_rows("preset:lunacy") + [B("all", "back", "", "drag", "remap:middle"),
                                                         B("timeline", "forward", "ctrl+shift", "click", "cmd:edit.redo")]
        mousemap.write(self.dir, "Mine", rows)
        self.assertEqual(mousemap.list_user(self.dir), ["Mine"])
        got, notes = mousemap.read(self.dir, "Mine")
        self.assertEqual((got, notes), (rows, []))
        out = os.path.join(self.dir, "out", "x.json")
        os.makedirs(os.path.dirname(out))
        mousemap.export_to(out, "Mine", rows)
        name, notes = mousemap.import_from(self.dir, out)
        self.assertEqual((name, notes), ("Mine 2", []))
        self.assertEqual(mousemap.read(self.dir, "Mine 2")[0], rows)

    def test_a_bad_file_and_a_bad_row(self):
        import json
        path = os.path.join(self.dir, "bad.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"nothing": 1}, fh)
        with self.assertRaises(ValueError):
            mousemap.import_from(self.dir, path)
        data = mousemap.to_data("x", [W("timeline", "", "scroll")])
        data["bindings"].append({"area": "timeline", "button": "wheel", "mods": [], "gesture": "wheel", "action": "fly"})
        rows, notes = mousemap.parse(data)
        self.assertEqual((rows, len(notes)), ([W("timeline", "", "scroll")], 1))

    def test_built_in_names_are_not_the_users(self):
        with self.assertRaises(ValueError):
            mousemap.clean_name("Blender")
        self.assertEqual(mousemap.clean_name(" a/b "), "a_b")

    def test_the_set_in_use(self):
        s = Settings(mouse_set="preset:blender")
        self.assertEqual(mousemap.load_active(self.dir, s), "preset:blender")
        self.assertEqual(mousemap.rows(), mousemap.preset_rows("preset:blender"))
        mousemap.load_active(self.dir, Settings(mouse_set="user:gone"))
        self.assertEqual((mousemap.state.key, mousemap.rows()), (mousemap.BUILTIN, mousemap.default()))

    def test_no_old_choice_no_set(self):
        s = Settings()
        self.assertEqual(mousemap.load_active(self.dir, s), mousemap.BUILTIN)
        self.assertEqual((mousemap.list_user(self.dir), mousemap.rows()), ([], mousemap.default()))

    def test_old_habits_are_moved_into_a_set(self):
        s = Settings(habit_node_wheel="scroll", habit_value_wheel="direct")
        key = mousemap.load_active(self.dir, s)
        self.assertEqual((key, s.values["mouse_set"]), ("user:我的按鍵行為", "user:我的按鍵行為"))
        rows = mousemap.rows()
        f = lambda area, mods: mousemap.find(rows, area, "wheel", frozenset(mods), "wheel")
        self.assertEqual([f("node", ()), f("node", {"ctrl"}), f("node", {"shift"}), f("node", {"ctrl", "shift"})],
                         ["scroll", "zoom", "hscroll", "zoom"])
        self.assertEqual([f("sound_node", ()), f("fields", ()), f("fields", {"ctrl"})], ["scroll", "value", "value"])
        self.assertEqual(mousemap.find(rows, "node", "middle", frozenset({"alt"}), "drag"), "backdrop")
        self.assertEqual(mousemap.load_active(self.dir, s), key)        # (once: then the set is the settings')
        self.assertEqual(mousemap.list_user(self.dir), ["我的按鍵行為"])


class _Taken:
    def __init__(self):
        self.events = []

    def __call__(self, e):
        self.events.append((e.type(), e.button(), e.buttons()))


class InTheProgram(unittest.TestCase):
    def setUp(self):
        middledrag.install()
        mousebind.install()
        self.addCleanup(mousemap.state.set, mousemap.BUILTIN, mousemap.default())
        self.scroll = QScrollArea()
        inner = QWidget()
        lay = QVBoxLayout(inner)
        label = QLabel("tall")
        label.setFixedHeight(2000)
        lay.addWidget(label)
        self.scroll.setWidget(inner)
        self.scroll.setWidgetResizable(True)
        self.scroll.resize(300, 400)
        self.scroll.show()
        QTest.qWaitForWindowExposed(self.scroll)
        self.bar = self.scroll.verticalScrollBar()
        self.bar.setValue(500)
        self.addCleanup(self.scroll.close)

    def drag(self, button, mods=NONE):
        vp = self.scroll.viewport()
        QTest.mousePress(vp, button, mods, QPoint(100, 200))
        QTest.mouseMove(vp, QPoint(100, 150))
        QTest.mouseMove(vp, QPoint(100, 100))
        QTest.mouseRelease(vp, button, mods, QPoint(100, 100))
        QApplication.processEvents()

    def test_a_side_button_drags_nothing_by_default(self):
        self.drag(Qt.BackButton)
        self.assertEqual(self.bar.value(), 500)
        self.drag(Qt.MiddleButton)
        self.assertEqual(self.bar.value(), 600)

    def test_a_side_button_as_the_middle_one_drags(self):
        use(mousemap.default() + [B("all", "back", "", "drag", "remap:middle")])
        self.drag(Qt.BackButton)
        self.assertEqual(self.bar.value(), 600)
        self.assertEqual(mousebind._watcher.remap, {})
        self.drag(Qt.ForwardButton)
        self.assertEqual(self.bar.value(), 600)

    def test_a_remapped_press_is_the_other_button_for_any_widget(self):
        use(mousemap.default() + [B("all", "forward", "", "drag", "remap:right")])
        w = QWidget()
        got = _Taken()
        w.mousePressEvent = got
        w.mouseReleaseEvent = got
        w.resize(50, 50)
        w.show()
        self.addCleanup(w.close)
        QTest.mouseClick(w, Qt.ForwardButton, Qt.KeyboardModifier.ControlModifier, QPoint(10, 10))
        self.assertEqual([x[:2] for x in got.events], [(QEvent.MouseButtonPress, Qt.RightButton),
                                                      (QEvent.MouseButtonRelease, Qt.RightButton)])

    def test_a_command_on_a_click_and_on_the_wheel(self):
        fired = []
        act = QAction("x", self.scroll)
        act.triggered.connect(lambda: fired.append(1))
        shortcuts.bind("edit.undo", act)
        use(mousemap.default() + [B("all", "back", "", "click", "cmd:edit.undo"),
                                  W("panel", "alt", "cmd:edit.undo")])
        QTest.mouseClick(self.scroll.viewport(), Qt.BackButton, NONE, QPoint(10, 10))
        self.assertEqual(fired, [1])
        self.drag(Qt.BackButton)                               # (moved: not a click)
        self.assertEqual(fired, [1])
        vp = self.scroll.viewport()
        at = QPointF(20, 20)
        QApplication.sendEvent(vp, QWheelEvent(at, vp.mapToGlobal(at), QPoint(), QPoint(0, 240), Qt.NoButton,
                                               Qt.KeyboardModifier.AltModifier, Qt.NoScrollPhase, False))
        self.assertEqual((fired, self.bar.value()), ([1, 1, 1], 500))

    def test_nothing_goes_nowhere(self):
        use([b for b in mousemap.default() if b.area != "panel"] + [M("panel", "", "none")])
        self.drag(Qt.MiddleButton)
        self.assertEqual(self.bar.value(), 500)

    def test_default_lets_every_event_by(self):
        self.assertFalse(mousebind._watcher.need)
        use(mousemap.default() + [B("all", "back", "", "drag", "remap:middle")])
        self.assertTrue(mousebind._watcher.need)

    def taking(self):
        w = QWidget()
        got = _Taken()
        w.mousePressEvent = got
        w.mouseReleaseEvent = got
        w.mouseDoubleClickEvent = got
        w.menus = []
        w.contextMenuEvent = lambda e: w.menus.append(e.reason())
        w.resize(50, 50)
        w.show()
        self.addCleanup(w.close)
        return w, got

    def test_a_press_whose_release_never_came_does_not_take_the_next_release(self):
        """A command on a press that opens a dialog: the release goes by inside it. The button was still counted as held
        back afterwards, and the release of its next click - in any set - went nowhere."""
        fired = []
        act = QAction("x", self.scroll)
        act.triggered.connect(lambda: fired.append(set(mousebind._watcher.eaten)))
        shortcuts.bind("edit.redo", act)
        use(mousemap.default() + [B("all", "back", "", "drag", "cmd:edit.redo")])
        w, got = self.taking()
        QTest.mousePress(w, Qt.BackButton, NONE, QPoint(10, 10))
        self.assertEqual(fired, [{Qt.BackButton}])              # (held back before the command runs: its dialog sees the release)
        mousemap.state.set(mousemap.BUILTIN, mousemap.default())    # (the release never came; KiaseCut 預設 again)
        QTest.mouseClick(w, Qt.BackButton, NONE, QPoint(10, 10))
        self.assertEqual([x[:2] for x in got.events], [(QEvent.MouseButtonPress, Qt.BackButton),
                                                      (QEvent.MouseButtonRelease, Qt.BackButton)])

    def test_a_click_command_runs_for_every_click_of_a_quick_pair(self):
        fired = []
        act = QAction("x", self.scroll)
        act.triggered.connect(lambda: fired.append(1))
        shortcuts.bind("edit.cut", act)
        use(mousemap.default() + [B("all", "back", "", "click", "cmd:edit.cut")])
        w, got = self.taking()
        QTest.mouseClick(w, Qt.BackButton, NONE, QPoint(10, 10))
        QTest.mouseDClick(w, Qt.BackButton, NONE, QPoint(10, 10))     # (the second press comes as a double click)
        QTest.mouseRelease(w, Qt.BackButton, NONE, QPoint(10, 10))
        self.assertEqual(len(fired), 2)
        self.assertEqual(got.events, [])                        # (none of it reaches the widget)

    def test_the_plain_left_button_outside_the_views_is_never_taken(self):
        """所有地方 / 左鍵 / 不做事 (the row 新增 makes with the left button picked) left no button of the program to press."""
        from PySide6.QtWidgets import QPushButton
        use(mousemap.default() + [B("all", "left", "", "drag", "none")])
        b = QPushButton("ok")
        b.show()
        self.addCleanup(b.close)
        hit = []
        b.clicked.connect(lambda: hit.append(1))
        QTest.mouseClick(b, Qt.LeftButton, NONE, QPoint(5, 5))
        self.assertEqual(hit, [1])

    def test_the_right_buttons_menu_goes_with_the_button(self):
        from PySide6.QtGui import QContextMenuEvent
        w, got = self.taking()

        def menu():
            QApplication.sendEvent(w, QContextMenuEvent(QContextMenuEvent.Mouse, QPoint(10, 10), w.mapToGlobal(QPoint(10, 10))))
        use(mousemap.default() + [B("all", "right", "", "drag", "none")])
        QTest.mousePress(w, Qt.RightButton, NONE, QPoint(10, 10))
        menu()                                                  # (what Qt sends after the press)
        QTest.mouseRelease(w, Qt.RightButton, NONE, QPoint(10, 10))
        self.assertEqual((got.events, w.menus), ([], []))
        use(mousemap.default() + [B("all", "forward", "", "drag", "remap:right")])
        QTest.mouseClick(w, Qt.ForwardButton, NONE, QPoint(10, 10))
        self.assertEqual(w.menus, [QContextMenuEvent.Mouse])    # (as the real right button's)
        mousemap.state.set(mousemap.BUILTIN, mousemap.default())
        QTest.mousePress(w, Qt.RightButton, NONE, QPoint(10, 10))
        menu()
        QTest.mouseRelease(w, Qt.RightButton, NONE, QPoint(10, 10))
        self.assertEqual(len(w.menus), 2)                       # (KiaseCut 預設: untouched)


if __name__ == "__main__":
    unittest.main()
