"""素材找不到 (relink.py and its window): every file a project holds is looked for, used places are counted, files are
found again by hand, from one another and by searching a folder, and everything that held an old path takes the new
one - the undo history and the saved file too."""
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor, QImage  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from kiasecut import edit, library, project, relink, render, renderexport, workspace  # noqa: E402

APP = QApplication.instance() or QApplication([])
S = 1_000_000


def picture(path, color="#00ff00"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im = QImage(64, 36, QImage.Format_ARGB32)
    im.fill(QColor(color))
    assert im.save(path, "PNG")
    return library.norm(path)


def made(names, where):
    """A project of image clips c0, c1 … (one a track) and library items for the paths where/name."""
    p = project.new(640, 360, 30)
    p["tracks"][:] = [{"id": f"t{i}", "kind": "video", "name": "v", "clips": []} for i in range(len(names))]
    for i, name in enumerate(names):
        path = library.norm(os.path.join(where, name))
        it = {"id": f"m{i}", "name": os.path.basename(path), "path": path, "kind": "image", "width": 64, "height": 36,
              "folder": None}
        library.lib(p)["items"].append(it)
        c = library.clip_from(it, 0)
        c["id"] = f"c{i}"
        p["tracks"][i]["clips"].append(c)
    return project.normalize(p)


class Dirs(unittest.TestCase):
    def setUp(self):
        self.tmp = library.norm(tempfile.mkdtemp(prefix="relink-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.old, self.new = self.tmp + "/old", self.tmp + "/new"


class Looking(Dirs):
    def test_every_held_file_counts_and_uses_are_listed(self):
        p = made(["a.png"], self.old)
        c = p["tracks"][0]["clips"][0]
        c["mask"] = {"kind": "image", "image": self.old + "/mask.png"}
        c["effects"] = [{"id": "e", "filter": self.old + "/mine.glsl", "params": {},
                         "sources": {"x": {"kind": "video", "video": self.old + "/src.mp4"}}}]
        gone = relink.missing(p)
        self.assertEqual({os.path.basename(x) for x in gone}, {"a.png", "mask.png", "mine.glsl", "src.mp4"})
        a = next(e for e in relink.entries(p, gone) if e["name"] == "a.png")
        self.assertTrue(a["library"])
        self.assertEqual([c["id"] for _, c in a["clips"]], ["c0"])          # (once, though it is walked from two sides)
        self.assertEqual(relink.broken(p, gone)[0], {"c0"})

    def test_a_drawn_assets_own_picture_is_not_missed_but_its_fill_is(self):
        p = made(["a.svg"], self.old)
        c = p["tracks"][0]["clips"][0]
        c["asset"] = {"family": "shape", "fill_image": self.old + "/fill.png"}
        library.lib(p)["items"].clear()
        self.assertEqual({os.path.basename(x) for x in relink.missing(p)}, {"fill.png"})

    def test_compounds_holding_a_broken_clip_are_told_apart(self):
        p = made(["a.png"], self.old)
        edit.make_compound(p, p, ["c0"])
        outer = p["tracks"][0]["clips"][0]
        own, holding = relink.broken(p, relink.missing(p))
        self.assertEqual((own, holding), ({"c0"}, {outer["id"]}))


class Finding(Dirs):
    def test_search_prefers_the_folders_most_like_the_old_ones(self):
        picture(self.new + "/other/a.png")
        want = picture(self.new + "/deep/shots/a.png")
        old = self.old + "/shots/a.png"
        self.assertEqual(relink.search(self.new, [old]), {old: want})
        self.assertEqual(relink.search(self.new, [self.old + "/b.png"]), {})
        self.assertEqual(relink.search(self.new, [old], tick=lambda d: False), {})

    def test_one_found_file_brings_the_ones_placed_like_it(self):
        a = picture(self.new + "/pics/a.png")
        beside = picture(self.new + "/pics/b.png")
        sibling = picture(self.new + "/sound/c.png")
        deeper = picture(self.new + "/pics/sub/d.png")
        others = [self.old + "/pics/b.png", self.old + "/sound/c.png", self.old + "/pics/sub/d.png", self.old + "/x/none.png"]
        got = relink.nearby(self.old + "/pics/a.png", a, others)
        self.assertEqual(got, {others[0]: beside, others[1]: sibling, others[2]: deeper})


class Applying(Dirs):
    def test_items_clips_history_and_the_saved_file_follow(self):
        root = self.tmp + "/proj"
        os.makedirs(root)
        p = made(["a.png"], self.old)
        old = p["tracks"][0]["clips"][0]["media"]["path"]
        p["tracks"][0]["clips"][0]["mask"] = {"kind": "image", "image": old, "img_w": 64, "img_h": 36}
        history = edit.History(p)
        history.do("move", lambda pr: pr["tracks"][0]["clips"][0].update(start_us=S))
        new = picture(root + "/Media/z.png")
        relink.apply(p, {old: new}, {new: {"kind": "image", "width": 10, "height": 20}})
        history.rewrite(lambda t: relink.apply_text(t, {old: new}, {new: {"kind": "image", "width": 10, "height": 20}}))
        self.assertEqual(relink.missing(p), set())
        history.undo()
        c = p["tracks"][0]["clips"][0]
        self.assertEqual((c["start_us"], c["media"]["path"], c["mask"]["image"]), (0, new, new))
        self.assertEqual((c["media"]["width"], c["mask"]["img_h"]), (10, 20))
        it = library.lib(p)["items"][0]
        self.assertEqual((it["path"], it["height"]), (new, 20))
        fn = root + "/x.kiasecut.json"
        project.save(p, fn)
        with open(fn, encoding="utf-8") as fh:
            stored = json.load(fh)
        self.assertEqual(stored["library"]["items"][0]["path"], "Media/z.png")
        self.assertEqual(relink.missing(project.load(fn)), set())

    def test_a_lost_media_item_stays_while_clips_use_it(self):
        root = self.tmp + "/proj"
        os.makedirs(root + "/Media")
        p = made(["used.png", "unused.png"], root + "/Media")
        p["tracks"][1]["clips"].clear()
        library.apply_scan(p, root, library.scan(root))
        self.assertEqual([i["name"] for i in library.lib(p)["items"]], ["used.png"])

    def test_copies_of_relinked_files_go_straight_into_media(self):
        root = self.tmp + "/proj"
        os.makedirs(root + "/Media")
        found = picture(self.new + "/deep/a.png")
        p = made(["a.png"], self.old)
        relink.apply(p, {p["tracks"][0]["clips"][0]["media"]["path"]: found})
        self.assertEqual(library.plan_for(p, root, [found]), {found: library.norm(root) + "/Media/a.png"})


class Drawing(Dirs):
    def test_the_preview_and_an_export_both_say_so(self):
        p = made(["a.png"], self.old)
        gone = relink.missing(p)
        r = render.Renderer()
        for editing in (True, False):
            view = dict(json.loads(project.dumps(p)), tracks=p["tracks"], missing=sorted(gone), editing=editing)
            self.assertTrue(renderexport.needs_renderer(view))
            im = r.render(view, 0, 320, 180)
            c = QColor(im.pixel(20, 20))
            self.assertTrue(c.red() > 30 and c.blue() < 100, c.name())


class Window(Dirs):
    def setUp(self):
        super().setUp()
        from kiasecut.ui.main_window import MainWindow
        self.root = self.tmp + "/proj"
        os.makedirs(self.root)
        self.win = MainWindow()
        self.addCleanup(self.win.close)
        self.addCleanup(lambda: setattr(self.win, "dirty", False))      # (closing asks nothing)
        a = picture(self.new + "/a.png")
        self.found = {"a.png": a, "b.png": picture(self.new + "/b.png")}
        p = made(["a.png", "b.png", "c.png"], self.old)
        workspace.ensure_info(p, self.root + "/x.kiasecut.json")
        self.proj = p

    def test_the_builtin_folder_deleted_is_no_loss(self):
        from kiasecut import assets
        p = made([], self.old)
        media = workspace.media_dir(self.root)
        folder = media + "/" + assets.FOLDER

        def delete():                                        # (Windows: not while a thread is reading a file)
            for _ in range(100):
                shutil.rmtree(folder, ignore_errors=True)
                if not os.path.exists(folder):
                    return
                time.sleep(0.05)
            self.fail("the folder would not go")
        library.place_item(p, assets.test_item(media, "example-filter"), None, 0)
        workspace.ensure_info(p, self.root + "/x.kiasecut.json")
        self.win.path = self.root + "/x.kiasecut.json"
        delete()
        self.assertTrue(self.win.set_project(p))             # (on opening: nothing is asked)
        self.assertEqual(self.win.gone, set())
        delete()
        self.win.recheck_missing()                           # (deleted while it is open)
        self.win.refresh_library()
        self.assertEqual(self.win.gone, set())
        self.assertTrue(os.listdir(folder))

    def open_with(self, act):
        from kiasecut.ui.relink_dialog import RelinkDialog
        seen = []

        def run(dlg):
            seen.append(dlg)
            return act(dlg)
        self.win.path = self.root + "/x.kiasecut.json"
        with mock.patch.object(RelinkDialog, "exec", run):
            ok = self.win.set_project(self.proj)
        return ok, seen

    def test_one_pick_brings_the_rest_and_the_project_is_unsaved(self):
        def act(dlg):
            dlg.take(self.old + "/a.png", self.found["a.png"])
            self.assertEqual(set(dlg.found), {self.old + "/a.png", self.old + "/b.png"})
            self.assertEqual(dlg.unfound(), [self.old + "/c.png"])
            return QDialog.Accepted
        ok, seen = self.open_with(act)
        self.assertTrue(ok)
        self.assertEqual(len(seen), 1)
        self.assertTrue(self.win.dirty)
        self.assertEqual(self.win.gone, {self.old + "/c.png"})
        self.assertEqual(self.win.timeline.lost_ids, {"c2"})
        self.assertEqual(self.win.library.lost, {"m2"})
        self.assertEqual(self.win.snapshot()["missing"], [self.old + "/c.png"])

    def test_skip_marks_them_and_the_menu_finds_them_later(self):
        from kiasecut.ui.relink_dialog import RelinkDialog
        ok, _ = self.open_with(lambda dlg: QDialog.Rejected)
        self.assertTrue(ok)
        self.assertEqual(len(self.win.gone), 3)
        self.assertFalse(self.win.dirty)
        self.win.apply("移動", lambda tl: tl["tracks"][0]["clips"][0].update(start_us=S))

        def act(dlg):
            dlg.ask_folder = lambda: self.new
            dlg.search_folder()
            return QDialog.Accepted
        with mock.patch.object(RelinkDialog, "exec", act):
            self.win.relink_media()
        self.assertEqual(self.win.gone, {self.old + "/c.png"})
        self.win.do_undo()
        self.assertEqual(self.win.proj["tracks"][0]["clips"][0]["media"]["path"], self.found["a.png"])
        self.assertEqual(self.win.proj["tracks"][0]["clips"][0]["start_us"], 0)

    def test_not_opening(self):
        from kiasecut.ui.relink_dialog import DONT_OPEN
        ok, _ = self.open_with(lambda dlg: DONT_OPEN)
        self.assertFalse(ok)
        self.assertIsNone(self.win.proj)


if __name__ == "__main__":
    unittest.main()
