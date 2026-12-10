"""The Jianying (剪映) draft importer, on a small draft written here."""
import json
import os
import tempfile
import unittest

from kiasecut import assets, curves, library, project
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
        # a remapped drive whose file is not there either (the .SRC folder was renamed) is looked for too
        proj, _ = jianying.import_draft(self.file, [("C:/", "/nowhere/")], folder=os.path.join(home, "mine"))
        self.assertEqual(proj["tracks"][0]["clips"][0]["media"]["path"], kept.replace("\\", "/"))

    def test_detached_sound_silences_the_video(self):
        """分離音訊: the video clips of a file whose 原聲 is an audio clip play no sound; other videos do."""
        d = draft()
        d["materials"]["videos"] += [{"id": f"m{n}", "type": "video", "width": 8, "height": 8, "duration": 9_000_000,
                                      "path": f"C:/rec/{n}.mp4"} for n in (1, 2)]
        d["materials"]["audios"] = [{"id": "o", "type": "video_original_sound", "path": "C:/rec/1.mp4",
                                     "duration": 9_000_000}]
        d["tracks"] += [{"type": "video", "segments": [seg("m1", 0, 1_000_000), seg("m1", 1_000_000, 1_000_000),
                                                       seg("m2", 2_000_000, 1_000_000)]},
                        {"type": "audio", "segments": [seg("o", 0, 2_000_000, volume=2.0)]}]
        with open(self.file, "w", encoding="utf-8") as fh:
            json.dump(d, fh)
        proj, _ = jianying.import_draft(self.file)
        vids = [c for t in proj["tracks"] for c in t["clips"] if c["type"] == "video"]
        self.assertEqual([c["volume"] for c in vids], [0.0, 0.0, 1.0])
        sound = next(c for t in proj["tracks"] for c in t["clips"] if c["type"] == "audio")
        self.assertEqual((sound["media"]["path"], sound["volume"]), ("C:/rec/1.mp4", 2.0))

    def test_black_is_our_own_black(self):
        """剪映's 黑场 becomes the 內建素材 黑 at the canvas' size, its file made when the project is opened."""
        d = draft()
        d["materials"]["videos"].append({"id": "k", "type": "photo", "material_name": "黑场", "width": 1, "height": 1,
                                         "material_id": jianying.BLACK_ID,
                                         "path": "##_material_placeholder_23B2EC28_##"})
        d["tracks"].append({"type": "video", "segments": [seg("k", 0, 1_000_000)]})
        with open(self.file, "w", encoding="utf-8") as fh:
            json.dump(d, fh)
        proj, warnings = jianying.import_draft(self.file)
        black = next(c for t in proj["tracks"] for c in t["clips"] if c["name"] == "黑场")
        self.assertEqual((warnings, black["type"], black["asset"]["color"]), ([], "image", [0.0, 0.0, 0.0, 1.0]))
        self.assertEqual(assets.size_at(black["asset"], 0), (1920, 1080))
        assets.restore_project(proj, os.path.join(self.tmp.name, "Media"))
        self.assertTrue(os.path.isfile(black["media"]["path"]))

    def test_sound_split_off_a_compound_stays_with_it(self):
        """分離音訊 on a 複合片段 writes a 原聲 without a file: no audio clip, so the compound's sound is heard once."""
        d = draft()
        d["materials"]["audios"] = [{"id": "o", "type": "video_original_sound", "path": "", "name": "复合片段1"}]
        d["tracks"].append({"type": "audio", "segments": [seg("o", 0, 1_000_000)]})
        with open(self.file, "w", encoding="utf-8") as fh:
            json.dump(d, fh)
        proj, warnings = jianying.import_draft(self.file)
        self.assertEqual([c for t in proj["tracks"] for c in t["clips"] if c["type"] == "audio"], [])
        self.assertEqual(len(warnings), 1)

    def test_media_get_no_folder_of_their_own(self):
        library.add_from_project(self.proj)
        self.assertEqual(library.lib(self.proj)["folders"], [])
        root = os.path.join(self.tmp.name, "proj")
        plan = library.external_media(self.proj, root)
        self.assertEqual(list(plan.values()), [root.replace("\\", "/") + "/Media/still.png"])


if __name__ == "__main__":
    unittest.main()
