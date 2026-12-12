"""The project file's two version numbers (version, min_reader): a file a newer KiaseCut needs is refused, one only
newer in version opens with what this program does not know kept, an older one is brought up (its original kept once)."""
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from kiasecut import __version__, edit, fx, project, workspace  # noqa: E402
from test_edit import proj  # noqa: E402

UNKNOWN = {"future_thing": {"a": [1, 2, {"b": "三"}], "n": 1.5}}


def stored(p):
    return json.loads(project.dumps(p))


class VersionTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.path = os.path.join(self.dir, "片.kiasecut.json")

    def write(self, data):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)

    def read(self, path=None):
        with open(path or self.path, encoding="utf-8") as fh:
            return json.load(fh)

    def test_saved_project_has_both_numbers_and_writer(self):
        project.save(proj(), self.path)
        d = self.read()
        self.assertEqual((d["version"], d["min_reader"]), (project.VERSION, project.MIN_READER))
        self.assertEqual(d["written_by"], f"KiaseCut {__version__}")
        self.assertLessEqual(project.MIN_READER, project.VERSION)

    def test_too_new_is_refused_and_nothing_written(self):
        d = stored(proj())
        d.update(version=99, min_reader=99, written_by="KiaseCut 9.0")
        self.write(d)
        before = sorted(os.listdir(self.dir)), self.read()
        with self.assertRaises(project.TooNew) as got:
            project.load(self.path)
        e = got.exception
        self.assertEqual((e.version, e.min_reader, e.written_by), (99, 99, "KiaseCut 9.0"))
        self.assertIn("KiaseCut 9.0", str(e))
        self.assertIsInstance(e, ValueError)
        self.assertEqual((sorted(os.listdir(self.dir)), self.read()), before)

    def test_newer_version_without_min_reader_counts_as_min_reader_version(self):
        d = stored(proj())
        d["version"] = project.VERSION + 1
        d.pop("min_reader", None)
        self.write(d)
        with self.assertRaises(project.TooNew):
            project.load(self.path)

    def newer_file(self):
        p = proj()
        e = edit.add_effect(p, "c1", fx.GRAPH)
        e["graph"]["future_graph"] = copy.deepcopy(UNKNOWN)
        next(iter(e["graph"]["nodes"].values()))["future_node"] = copy.deepcopy(UNKNOWN)
        d = stored(p)
        d.update(version=99, min_reader=project.VERSION, written_by="KiaseCut 9.0")
        d["future_project"] = copy.deepcopy(UNKNOWN)
        tl = d["compounds"][d["active_timeline"]]
        tl["future_compound"] = copy.deepcopy(UNKNOWN)
        tl["tracks"][0]["future_track"] = copy.deepcopy(UNKNOWN)
        c1 = tl["tracks"][0]["clips"][0]
        c1["future_clip"] = copy.deepcopy(UNKNOWN)
        c1["transform"]["future_transform"] = copy.deepcopy(UNKNOWN)
        c1["effects"][0]["future_effect"] = copy.deepcopy(UNKNOWN)
        self.write(d)
        return d

    def unknown_of(self, d):
        tl = d["compounds"][d["active_timeline"]]
        c1 = tl["tracks"][0]["clips"][0]
        g = c1["effects"][0]["graph"]
        return [d["future_project"], tl["future_compound"], tl["tracks"][0]["future_track"], c1["future_clip"],
                c1["transform"]["future_transform"], c1["effects"][0]["future_effect"], g["future_graph"],
                next(iter(g["nodes"].values()))["future_node"]]

    def test_newer_but_readable_opens_and_keeps_what_it_does_not_know(self):
        self.newer_file()
        p = project.load(self.path)
        self.assertTrue(project.newer(p))
        self.assertEqual(p.get("written_by"), "KiaseCut 9.0")
        self.assertEqual(sorted(os.listdir(self.dir)), ["片.kiasecut.json"])         # (no backup: not older)
        out = os.path.join(self.dir, "again.kiasecut.json")
        project.save(p, out)
        d = self.read(out)
        self.assertEqual((d["version"], d["min_reader"]), (99, project.VERSION))
        self.assertEqual(d["written_by"], f"KiaseCut {__version__}")
        for got in self.unknown_of(d):
            self.assertEqual(json.dumps(got, ensure_ascii=False, sort_keys=True),
                             json.dumps(UNKNOWN, ensure_ascii=False, sort_keys=True))
        p2 = project.load(out)                           # and again: still there, still 99
        project.save(p2, out)
        d2 = self.read(out)
        self.assertEqual(d2["version"], 99)
        self.assertEqual(self.unknown_of(d2), self.unknown_of(d))

    def test_newer_kept_through_an_edit(self):
        self.newer_file()
        p = project.load(self.path)
        edit.move(p, "c2", 6_000_000)
        project.save(p, self.path)
        d = self.read()
        self.assertEqual(d["version"], 99)
        self.assertTrue(all(u == UNKNOWN for u in self.unknown_of(d)))

    def test_older_is_migrated_and_its_original_kept_once(self):
        d = stored(proj())
        d["version"] = 10
        d.pop("min_reader", None)
        d.pop("written_by", None)
        self.write(d)
        original = open(self.path, encoding="utf-8").read()
        p = project.load(self.path)
        self.assertEqual((p["version"], p["min_reader"]), (project.VERSION, project.MIN_READER))
        self.assertFalse(project.newer(p))
        backup = os.path.join(self.dir, workspace.BACKUP, "片.v10" + workspace.EXT)
        self.assertEqual(open(backup, encoding="utf-8").read(), original)
        mtime = os.path.getmtime(backup)
        os.utime(backup, (mtime - 100, mtime - 100))
        project.load(self.path)                          # (opened again before saving: not copied again)
        self.assertEqual(os.listdir(os.path.join(self.dir, workspace.BACKUP)), ["片.v10" + workspace.EXT])
        self.assertEqual(os.path.getmtime(backup), mtime - 100)
        project.save(p, self.path)
        d = self.read()
        self.assertEqual((d["version"], d["min_reader"], d["written_by"]),
                         (project.VERSION, project.MIN_READER, f"KiaseCut {__version__}"))
        project.load(self.path)                          # (now current: no copy of it)
        self.assertEqual(len(os.listdir(os.path.join(self.dir, workspace.BACKUP))), 1)

    def test_old_original_survives_the_save_backups_limit(self):
        d = stored(proj())
        d["version"] = 10
        self.write(d)
        project.load(self.path)
        for i in range(workspace.BACKUPS_KEPT + 3):
            workspace.make_backup(self.path, tag=str(i))
        self.assertIn("片.v10" + workspace.EXT, os.listdir(os.path.join(self.dir, workspace.BACKUP)))

    def test_load_without_keeping_original(self):
        d = stored(proj())
        d["version"] = 10
        self.write(d)
        project.load(self.path, keep_original=False)
        self.assertFalse(os.path.exists(os.path.join(self.dir, workspace.BACKUP)))

    def test_current_file_not_copied(self):
        project.save(proj(), self.path)
        project.load(self.path)
        self.assertEqual(os.listdir(self.dir), ["片.kiasecut.json"])


class WindowTests(unittest.TestCase):
    """What the editor shows: a message box for each case, and a save that keeps a newer file's data."""

    def setUp(self):
        from PySide6.QtWidgets import QApplication
        from kiasecut import assets, library
        from kiasecut.ui.main_window import MainWindow
        self.app = QApplication.instance() or QApplication([])
        self.tmp = library.norm(tempfile.mkdtemp(prefix="version-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.file = self.tmp + "/one/one.kiasecut.json"
        os.makedirs(self.tmp + "/one")
        p = project.new(640, 360, 30)
        workspace.ensure_info(p, self.file)
        params = assets.make(assets.get("solid.2"), "#808080", "#000000", 640, 360)
        path = assets.store(workspace.media_dir(self.tmp + "/one"), params)
        c = library.place_item(p, assets.item(params, path), None, 0)
        c["asset"] = params
        workspace.save(p, self.file, backup=False)
        self.win = MainWindow()
        self.addCleanup(self.close_window)

    def close_window(self):
        self.win.dirty = False
        if self.win.proj is not None:
            self.win.close_project()
        self.win.close()

    def rewrite(self, **kw):
        with open(self.file, encoding="utf-8") as fh:
            d = json.load(fh)
        d.update(kw)
        with open(self.file, "w", encoding="utf-8") as fh:
            json.dump(d, fh, ensure_ascii=False)

    def test_too_new_says_update_and_does_not_open(self):
        from PySide6.QtWidgets import QMessageBox
        self.rewrite(version=99, min_reader=99, written_by="KiaseCut 9.0")
        before = open(self.file, encoding="utf-8").read()
        with mock.patch.object(QMessageBox, "warning") as warn, mock.patch.object(QMessageBox, "critical") as crit:
            self.assertFalse(self.win.open_path(self.file))
        self.assertEqual(warn.call_count, 1)
        crit.assert_not_called()
        self.assertIn("請先更新 KiaseCut", warn.call_args[0][2])
        self.assertIn("KiaseCut 9.0", warn.call_args[0][2])
        self.assertIsNone(self.win.proj)
        self.assertEqual(open(self.file, encoding="utf-8").read(), before)

    def test_newer_opens_with_a_note_and_saves_what_it_does_not_know(self):
        from PySide6.QtWidgets import QMessageBox
        self.rewrite(version=99, min_reader=project.VERSION, written_by="KiaseCut 9.0", future_project=UNKNOWN)
        with mock.patch.object(QMessageBox, "information") as info:
            self.assertTrue(self.win.open_path(self.file))
        notes = [c for c in info.call_args_list if "較新版本" in c[0][1]]
        self.assertEqual(len(notes), 1)
        self.assertIn("KiaseCut 9.0", notes[0][0][2])
        self.assertTrue(self.win.save_project())
        with open(self.file, encoding="utf-8") as fh:
            d = json.load(fh)
        self.assertEqual((d["version"], d["min_reader"], d["future_project"]), (99, project.VERSION, UNKNOWN))

    def test_current_opens_without_a_note(self):
        from PySide6.QtWidgets import QMessageBox
        with mock.patch.object(QMessageBox, "information") as info:
            self.assertTrue(self.win.open_path(self.file))
        self.assertFalse([c for c in info.call_args_list if "較新版本" in c[0][1]])


if __name__ == "__main__":
    unittest.main()
