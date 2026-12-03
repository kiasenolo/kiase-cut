"""The Jianying (剪映) draft importer, on a small draft written here."""
import json
import os
import tempfile
import unittest

from kiasecut import curves, library, project
from kiasecut.importers import jianying


def seg(mid, start, duration, **more):
    return dict(material_id=mid, target_timerange={"start": start, "duration": duration}, **more)


def draft():
    content = {"text": "hi", "styles": [{"size": 15, "fill": {"content": {"solid": {"color": [1, 0, 0]}}},
                                         "strokes": [{"width": 0.08, "content": {"solid": {"color": [0, 0, 0]}}}]}]}
    return {                                                       # no "fps", as older drafts
        "canvas_config": {"width": 1920, "height": 1080}, "duration": 4_000_000,
        "materials": {
            "videos": [{"id": "v", "type": "photo", "width": 8, "height": 8,
                        "path": "##_draftpath_placeholder_0E68-18CE_##/still.png"}],
            "texts": [{"id": "t", "content": json.dumps(content)}],
            "effects": [{"id": "mix", "type": "mix_mode", "name": "叠加"}],
            "material_animations": [{"id": "a", "animations": [{"type": "in", "name": "渐显", "duration": 500_000}]}],
            "video_effects": [{"id": "blur", "name": "模糊",
                               "adjust_params": [{"name": "effects_adjust_blur", "value": 0.5}]}]},
        "tracks": [
            {"type": "effect", "segments": [seg("blur", 0, 4_000_000)]},
            {"type": "video", "segments": [seg("v", 0, 4_000_000, extra_material_refs=["mix"])]},
            {"type": "text", "segments": [seg("t", 0, 4_000_000, extra_material_refs=["a"])]}]}


class ImportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file = os.path.join(self.tmp.name, "draft_content.json")
        with open(self.file, "w", encoding="utf-8") as fh:
            json.dump(draft(), fh)
        self.proj, self.warnings = jianying.import_draft(self.file)

    def test_clips_arrive_with_their_looks(self):
        self.assertEqual((self.warnings, self.proj["fps"]), ([], 30.0))
        still, text, blur = (t["clips"][0] for t in self.proj["tracks"])
        self.assertEqual([c["type"] for c in (still, text, blur)], ["image", "text", "filter"])     # 特效 on top
        self.assertEqual(still["media"]["path"], self.tmp.name.replace("\\", "/") + "/still.png")
        self.assertEqual(still["blend"], "overlay")
        self.assertTrue(text["text"]["stroke_on"])
        self.assertAlmostEqual(text["text"]["stroke"], 0.08 * 15 * 11.13, places=1)
        op = text["transform"]["opacity"]
        self.assertEqual((curves.value(op, 0), curves.value(op, 500_000)), (0.0, 1.0))
        self.assertEqual(blur["effects"][0]["filter"], "builtin:blur")
        self.assertIs(self.proj["tracks"], project.timeline(self.proj)["tracks"])

    def test_moved_media_are_found_in_src(self):
        home = os.path.join(self.tmp.name, "drafts")
        kept = os.path.join(home, ".SRC", "mine", "sub", "a.png")
        os.makedirs(os.path.dirname(kept))
        open(kept, "wb").close()
        d = draft()
        d["materials"]["videos"][0]["path"] = "C:/gone/.SRC/x/A.png"
        with open(self.file, "w", encoding="utf-8") as fh:
            json.dump(d, fh)
        proj, _ = jianying.import_draft(self.file, folder=os.path.join(home, "mine"))
        self.assertEqual(proj["tracks"][0]["clips"][0]["media"]["path"], kept.replace("\\", "/"))

    def test_media_get_no_folder_of_their_own(self):
        library.add_from_project(self.proj)
        self.assertEqual(library.lib(self.proj)["folders"], [])
        root = os.path.join(self.tmp.name, "proj")
        plan = library.external_media(self.proj, root)
        self.assertEqual(list(plan.values()), [root.replace("\\", "/") + "/Media/still.png"])


if __name__ == "__main__":
    unittest.main()
