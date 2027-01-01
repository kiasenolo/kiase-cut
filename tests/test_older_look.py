"""What an older project may look or sound different in now (kiasecut/olderlook.py), and the list of it in the window (ui/olderproject.py)."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tests  # noqa: E402,F401
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from kiasecut import curves, edit, fx, lfo, olderlook, project, workspace  # noqa: E402
from kiasecut.build import find_ffmpeg  # noqa: E402
from kiasecut.nodegraph import OUTPUT  # noqa: E402

APP = QApplication.instance() or QApplication([])
S, W, H = 1_000_000, 320, 180


def picture(cid, at=0, **transform):
    return {"id": cid, "type": "image", "name": cid, "start_us": at, "duration_us": 4 * S, "source_start_us": 0,
            "media": {"path": "/nowhere/a.png", "width": W, "height": H},
            "transform": {"x": 0.0, "y": 0.0, "scale": 1.0, "rotation": 0.0, "opacity": 1.0, **transform}}


def media(cid, kind, path, at=0, **more):
    c = {**picture(cid, at), "type": kind, "media": {"path": path, "width": W, "height": H, "duration_us": 4 * S}, "volume": 1.0, **more}
    if kind == "audio":
        del c["transform"]
    return c


def level(*clips):
    """A project with each of the clips on a track of its own."""
    p = project.new(W, H, 30)
    p["tracks"][:] = [{"id": "t" + c["id"], "kind": "audio" if c["type"] == "audio" else "video", "name": "", "clips": [c]} for c in clips]
    return project.link(p)


def kinds(p, was=13):
    return sorted((r.cid, r.kind) for got in olderlook.found(p, was) for r in got)


class Found(unittest.TestCase):
    def test_effects_only_where_something_lies_off_the_canvas(self):
        p = level(picture("whole"), picture("big", scale=2.0), picture("turned", scale=1.5, rotation=30.0), picture("plain", scale=2.0),
                  picture("moves", x={"keys": [[0, 0.0], [2 * S, 0.5]]}), picture("off", scale=2.0))
        for cid in ("whole", "big", "turned", "moves", "off"):
            e = edit.add_effect(p, cid, "builtin:scale")
            e["params"]["factor"] = [0.5, 0.5]
        edit.find(p, "off")[1]["effects"][0]["disabled"] = True
        edit.add_effect(p, "plain", "builtin:vignette")
        self.assertEqual(kinds(p), [("big", "reach"), ("moves", "reach"), ("turned", "reach")])
        self.assertEqual(kinds(p, project.VERSION), [])

    def test_a_compound_with_effects_as_a_source_of_a_graph_that_reaches(self):
        for effect, reach, want in (("vignette", 50, [("a", "source")]), ("bokeh_lights", 50, [("a", "source")]), ("particle_system", 50, [("a", "source")]),
                                    ("invert", 50, []), ("", 50, []), ("vignette", 0, [])):
            inside = level(picture("in"))
            if effect:
                edit.add_effect(inside, "in", "builtin:" + effect)
            p = level(picture("a"))
            p["compounds"]["cc"] = {"id": "cc", "name": "cc", "width": W, "height": H, "fps": 30, "duration_us": 4 * S, "tracks": inside["tracks"]}
            e = edit.add_effect(p, "a", fx.GRAPH)
            e["overscan"] = reach
            nid = edit.add_graph_node(p, "a", e["id"], {"type": "source", "kind": "compound"})
            e["sources"][nid].update(kind="compound", compound_id="cc", cmp_w=W, cmp_h=H, cx=0.0, cy=0.0, w=1.0, h=1.0)
            turn = edit.add_graph_node(p, "a", e["id"], {"type": "filter", "ref": "builtin:nodes/rotate"})
            edit.connect_graph(p, "a", e["id"], nid, turn, "src")
            edit.connect_graph(p, "a", e["id"], turn, next(k for k, d in e["graph"]["nodes"].items() if d["type"] == OUTPUT), "src")
            self.assertEqual([x for x in kinds(p) if x[1] == "source"], want, (effect, reach))

    def test_an_lfo_that_fades_and_holds(self):
        both, one = lfo.make(fade_out=1.0, hold=0.5), lfo.make(fade_out=1.0)
        p = level(dict(picture("both"), expr={"transform.x": both}), dict(picture("one"), expr={"transform.x": one}))
        self.assertEqual(kinds(p), [("both", "lfo")])
        self.assertEqual(kinds(p, 14), [])

    def test_what_else_moves_a_clip_counts(self):
        p = level(dict(picture("expr"), expr={"transform.scale": "2"}), dict(picture("other"), expr={"transform.opacity": "1", "clip.volume": "1"}),
                  dict(picture("child"), parent="other"))
        for cid in ("expr", "child"):
            edit.add_effect(p, cid, "builtin:scale")["params"]["factor"] = [0.5, 0.5]
        self.assertEqual(kinds(p), [("child", "reach"), ("expr", "reach")])

    def test_a_clip_that_is_damaged_does_not_stop_the_others(self):
        p = level(dict(picture("odd"), expr={"transform.x": lfo.make(fade_out=1.0, hold=0.5)}), dict(picture("both"), expr={"transform.x": lfo.make(fade_out=1.0, hold=0.5)}),
                  picture("one"))
        edit.find(p, "odd")[1]["expr"]["transform.x"]["fade_out"] = None
        edit.add_effect(p, "one", "builtin:scale")["params"]["factor"] = 0.5
        with contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(kinds(p), [("both", "lfo")])
        self.assertEqual(said.getvalue().count("could not be found out"), 2)

    def test_a_group_goes_by_the_canvas_it_is_on(self):
        p = level(picture("a", 2 * S), picture("b", 3 * S))
        edit.make_group(p, p, ["a", "b"])
        kid, = (k for k, c in p["compounds"].items() if c.get("canvas") == "parent")
        self.assertEqual({(k, c["id"]): (size, at + c["start_us"]) for k, c, size, at in olderlook.clips_of(p) if k == kid},
                         {(kid, "a"): ((W, H), 2 * S), (kid, "b"): ((W, H), 3 * S)})
        p["compounds"]["cc"] = {"id": "cc", "name": "cc", "width": 90, "height": 160, "fps": 30, "duration_us": 9 * S, "tracks": []}
        top = p["compounds"][p["active_timeline"]]
        p["compounds"]["cc"]["tracks"], top["tracks"][:] = list(top["tracks"]), []
        self.assertEqual({size for k, _c, size, _at in olderlook.clips_of(p) if k == kid}, {(90, 160)})

    def test_the_volume_times_a_number(self):
        keys = {"keys": [[0, 1.0, 0, 0.0, 9, 0.5], [S, 2.0, -9, -0.5, 0, 0.0]]}
        half = olderlook.quieter(keys, 0.5)
        for t in range(0, S + 1, S // 7):
            self.assertAlmostEqual(curves.value(half, t), curves.value(keys, t) / 2)
        self.assertEqual((olderlook.quieter(0.8, 0.5), keys["keys"][1][1]), (0.4, 2.0))


@unittest.skipUnless(find_ffmpeg(), "needs ffmpeg")
class Files(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp().replace("\\", "/")
        cls.addClassCleanup(shutil.rmtree, cls.dir, ignore_errors=True)
        cls.five, cls.two, cls.even, cls.odd = (f"{cls.dir}/{n}" for n in ("five.wav", "two.wav", "even.mp4", "odd.mp4"))
        each = "|".join(["0.1*sin(2*PI*440*t)"] * 6)
        cls.make("-f", "lavfi", "-i", f"aevalsrc={each}:c=5.1:s=48000:d=4", cls.five)
        cls.make("-f", "lavfi", "-i", "sine=d=4", "-ac", "2", cls.two)
        cls.make("-f", "lavfi", "-i", f"testsrc=s={W}x{H}:r=30:d=4", "-c:v", "mpeg4", cls.even)
        cls.make("-f", "lavfi", "-i", f"testsrc=s={W}x{H}:r=30:d=4", "-vf", "select='not(between(n,20,60)*mod(n,3))'", "-fps_mode", "vfr", "-c:v", "mpeg4", cls.odd)

    @staticmethod
    def make(*args):
        subprocess.run([find_ffmpeg(), "-v", "error", "-y", *args], check=True, timeout=60)

    def test_how_loud_it_was(self):
        half = 0.5 ** 0.5
        for layout, n, adds in (("5.1", 6, 1 + 2 * half), ("5.1(side)", 6, 1 + 2 * half), ("7.1", 8, 1 + 3 * half), ("quad", 4, 1 + half), ("3.0", 3, 1 + half)):
            self.assertAlmostEqual(olderlook.was_level(layout, n), 1 / adds, delta=0.002, msg=layout)

    def test_the_files_are_looked_at(self):
        p = level(media("five", "audio", self.five), media("two", "audio", self.two), media("level", "audio", self.five, normalize=-1.0),
                  media("even", "video", self.even), media("odd", "video", self.odd), media("gone", "audio", "/nowhere/b.wav"))
        rows, gone = olderlook.looked([r for got in olderlook.found(p, 13) for r in got])
        self.assertEqual(sorted((r.cid, r.kind) for r in rows), [("five", "sound"), ("odd", "rate")])
        self.assertEqual(gone, 1)

    # -- in the window --------------------------------------------------------------------------------
    def window(self):
        from kiasecut.ui.main_window import MainWindow
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, ignore_errors=True)
        for name, fn in (("app_root", lambda s: home), ("default_library_root", lambda s: os.path.join(home, "Library")),
                         ("show_project_manager", lambda s, *a, **k: None)):
            was = getattr(MainWindow, name)
            setattr(MainWindow, name, fn)
            self.addCleanup(setattr, MainWindow, name, was)
        win = MainWindow()

        def close():
            win.dirty = False
            win.close()
            win.deleteLater()
            self.wait(0.2)
        self.addCleanup(close)
        return win

    @staticmethod
    def wait(seconds=10.0, until=lambda: False):
        end = time.monotonic() + seconds
        while time.monotonic() < end and not until():
            APP.processEvents()
            time.sleep(0.01)

    def saved(self, p, name, version=13):
        data = json.loads(project.dumps(p))
        data.update(version=version, min_reader=11, info=workspace.new_info(name))
        path = f"{self.dir}/{name}.kiasecut.json"
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        return path

    def test_the_list_goes_there_and_keeps_the_volume(self):
        win = self.window()
        big = picture("big", 2 * S, scale=2.0)
        big["media"]["path"] = f"{self.dir}/a.png"
        self.make("-f", "lavfi", "-i", f"testsrc=s={W}x{H}:d=0.1", "-frames:v", "1", big["media"]["path"])
        p = level(big, media("five", "audio", self.five), media("silent", "audio", self.five, volume=0.0))
        edit.add_effect(p, "big", "builtin:scale")["params"]["factor"] = [0.5, 0.5]
        self.assertTrue(win.open_path(self.saved(p, "old")))
        control = win.older
        self.wait(until=lambda: control.dialog is not None)
        box = control.dialog
        self.assertEqual([box.list.topLevelItem(i).text(0) for i in range(box.list.topLevelItemCount())], ["five", "big"])
        box.list.itemClicked.emit(box.list.topLevelItem(1), 0)
        self.assertEqual(win.timeline.selected["id"], "big")
        self.wait(until=lambda: win.playhead_us() > S)
        self.assertAlmostEqual(win.playhead_us(), 2 * S, delta=S / 20)
        volume = lambda: edit.find(win.proj, "five")[1]["volume"]
        self.assertFalse(box.keep.isChecked())
        box.keep.click()
        self.assertAlmostEqual(volume(), 1 / (1 + 2 * 0.5 ** 0.5), delta=0.002)
        win.do_undo()
        self.assertEqual((volume(), box.keep.isChecked()), (1.0, False))
        win.do_redo()
        self.assertTrue(box.keep.isChecked())
        box.keep.click()
        self.assertEqual((volume(), box.keep.isChecked()), (1.0, False))
        box.close()
        self.wait(0.1)
        self.assertIsNone(control.dialog)
        control.show()                                                       # (its line in the menu)
        self.assertEqual(control.dialog.list.topLevelItemCount(), 2)

    def test_it_waits_for_a_question_that_is_open(self):
        win = self.window()
        ask = QDialog(win)
        ask.setModal(True)
        ask.show()
        self.assertTrue(win.open_path(self.saved(level(media("five", "audio", self.five)), "asked")))
        self.wait(2.0, lambda: win.older.dialog is not None)
        self.assertIsNone(win.older.dialog)
        ask.close()
        self.wait(until=lambda: win.older.dialog is not None)
        self.assertIsNotNone(win.older.dialog)

    def test_nothing_of_it_says_nothing(self):
        win = self.window()
        self.assertTrue(win.open_path(self.saved(level(media("two", "audio", self.two), media("even", "video", self.even)), "none")))
        self.wait(2.0)
        self.assertEqual((win.older.rows, win.older.dialog), ([], None))
        self.assertTrue(win.open_path(self.saved(level(media("five", "audio", self.five)), "new", project.VERSION)))
        self.wait(2.0)
        self.assertEqual((win.older.rows, win.older.dialog), ([], None))


if __name__ == "__main__":
    unittest.main()
