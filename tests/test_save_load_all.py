"""Saving and loading again, for every kind of thing a project holds: a project with pictures, a video, a sound, texts, every
built-in asset (shapes, gradients, solids, empties, particles, the path), masks of every kind (an image's, a video's, a 路徑),
effects with keyframes, an LFO and expressions, an effect colour taken from a picture and from a video, a node effect, a 路徑效果,
a shared VFX Node, a group, a compound, a component with a picture parameter, a 3D 場景 with a camera, a light and a solid - saved
with project.save and loaded with project.load (as the program does, not a JSON copy):
  - saved again it is the very same file, and the project in memory is the one that was saved;
  - every frame looked at draws the same picture;
  - the project folder moved elsewhere, every file it uses is found (paths inside the folder are stored relative to it).
And every node of a node effect's and a 路徑效果's add menu, one by one, saved and loaded draws the same picture."""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import assets, edit, fx, glrender, library, lfo, project, renderexport  # noqa: E402
from kiasecut import nodegraph as ng  # noqa: E402

from tests import test_every_node as every  # noqa: E402

APP = QApplication.instance() or QApplication([])
W, H, US = 160, 90, 1_000_000
FRAMES = (0, 7, 20, 33, 47, 61, 75, 89)          # (30 fps: across the 3 seconds the clips play)


def pixels(image):
    return every.pixels(image)


def write_picture(path, colour):
    img = QImage(W, H, QImage.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    p.fillRect(10, 10, W - 20, H - 20, QColor(*colour))
    p.fillRect(W // 3, H // 3, W // 3, H // 3, QColor(240, 240, 240))
    p.end()
    img.save(path)


def vid_track(p, c):
    return edit.find(p, c["id"])[0]["id"]


def stored(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


class SaveLoadAll(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.folder = os.path.join(cls.dir, "專案")
        media = os.path.join(cls.folder, "Media")
        os.makedirs(media)
        cls.pic = os.path.join(media, "圖片.png").replace("\\", "/")
        cls.pic2 = os.path.join(media, "mask.png").replace("\\", "/")
        write_picture(cls.pic, (255, 60, 20, 255))
        write_picture(cls.pic2, (20, 90, 255, 200))
        cls.video = os.path.join(media, "影片.mp4").replace("\\", "/")
        cls.sound = os.path.join(media, "聲音.wav").replace("\\", "/")
        cls.have_ffmpeg = shutil.which("ffmpeg") is not None
        if cls.have_ffmpeg:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size={W}x{H}:rate=30:duration=3",
                            "-f", "lavfi", "-i", "sine=frequency=440:duration=3", "-shortest", "-pix_fmt", "yuv420p",
                            "-c:v", "libx264", "-c:a", "aac", cls.video], check=True, timeout=60)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=330:duration=3", cls.sound],
                           check=True, timeout=60)
        cls.video_frames = renderexport._Video(30, W, H)                # (the videos' pictures, read as an export reads them)
        cls.gl = glrender.make(cls.video_frames)
        cls.have_gl = isinstance(cls.gl, glrender.GLRenderer)

    @classmethod
    def tearDownClass(cls):
        cls.video_frames.close()
        shutil.rmtree(cls.dir, ignore_errors=True)

    def setUp(self):
        if not self.have_gl:
            self.skipTest("no OpenGL")
        if not self.have_ffmpeg:
            self.skipTest("no ffmpeg")

    # -- the project ------------------------------------------------------------------------------------------------------------
    def asset(self, level, key, at_us=0):
        params = assets.make(assets.get(key), "#ff8800", "#2040ff", W, H)
        if params["family"] == "particles":                             # (they start with none: the user adds them)
            params["pt_count"] = 60.0
        elif params["family"] == "path":                                 # (the pen draws it: a triangle)
            params = assets.path_params([{"nodes": [[0, 0, 0, 0, 0, 0], [60, 0, 0, 0, 0, 0], [30, 50, 0, 0, 0, 0]], "closed": True}],
                                        "#ff8800")[0]
        path = assets.store(os.path.join(self.folder, "Media"), params)
        c = library.place_item(level, assets.item(params, path), None, at_us)
        c["asset"] = params
        c["duration_us"] = 3 * US
        return c

    def media(self, level, path, at_us=0):
        it = dict(library.probe(path), path=path, name=os.path.basename(path))
        c = library.place_item(level, it, None, at_us)
        c["duration_us"] = min(c["duration_us"], 3 * US)
        return c

    def build(self):
        p = project.new(W, H, 30)
        pic = self.media(p, self.pic)                                    # a picture: keyframes, an expression, an LFO, a mask, effects
        edit.toggle_key(p, pic["id"], "transform", "opacity", 0)
        edit.set_param(p, pic["id"], "transform", "opacity", 0.3, 2 * US)
        pic["expr"] = {"transform.rotation": "time * 30", "transform.x": lfo.make("sine", unit="hz", rate=1.0, amp=0.2)}
        edit.set_mask(p, pic["id"], "circle")
        blur = edit.add_effect(p, pic["id"], "builtin:blur")
        edit.toggle_key(p, pic["id"], f"fx:{blur['id']}", next(iter(blur["params"]), "radius"), 0)
        glow = edit.add_effect(p, pic["id"], "builtin:glow")            # its 光的顏色 from a picture, then another from a video
        edit.set_effect_source(p, pic["id"], glow["id"], "tint", "image")
        edit.set_effect_source_media(p, pic["id"], glow["id"], "tint", image=(self.pic2, W, H))
        glow2 = edit.add_effect(p, pic["id"], "builtin:glow")
        edit.set_effect_source(p, pic["id"], glow2["id"], "tint", "video")
        edit.set_effect_source_media(p, pic["id"], glow2["id"], "tint", video=(self.video, W, H, 3 * US))

        vid = self.media(p, self.video)                                  # a video with a picture mask, a node effect
        edit.set_mask(p, vid["id"], "image")
        edit.set_mask_image(p, vid["id"], self.pic2, W, H)
        e = edit.add_effect(p, vid["id"], fx.GRAPH)
        nid = edit.add_graph_node(p, vid["id"], e["id"], {"type": ng.FILTER, "ref": every.EXPOSURE})
        ng.connect(e["graph"], "input", nid, "src")
        ng.connect(e["graph"], nid, "output", "src")
        e["params"][ng.param_key(nid, "exposure")] = 0.7
        self.media(p, self.sound)                                        # a sound

        pic2 = self.media(p, self.pic2, US)                              # a picture with a video mask and a 路徑 mask's clip
        edit.set_mask(p, pic2["id"], "video")
        edit.set_mask_video(p, pic2["id"], self.video, W, H, 3 * US)
        pic3 = self.media(p, self.pic, US // 2)
        edit.set_mask(p, pic3["id"], "path")

        txt = edit.add_text(p, 0, "存檔 Save 04", duration_us=3 * US)  # a text with an animator
        edit.add_animator(p, txt["id"])

        for a in assets.ASSETS:                                          # every built-in asset
            if a.cat in ("shape", "gradient", "solid", "empty", "particle", "path"):
                self.asset(p, a.key)
        shape = self.asset(p, "shape.star")                              # a 路徑效果 on a shape
        pe = edit.add_effect(p, shape["id"], fx.PATHFX)
        rid = edit.add_graph_node(p, shape["id"], pe["id"], {"type": ng.SOURCE, "kind": "vector", "op": "round"})
        ng.connect(pe["graph"], "input", rid, "v1")
        ng.connect(pe["graph"], rid, "output", "src")

        vn = edit.new_vfx_node(p, "共用", graph=copy.deepcopy(e["graph"]), params=dict(e["params"]))   # a VFX Node, used twice
        for c in (self.asset(p, "shape.circle"), self.asset(p, "shape.rect")):
            edit.add_vfx_effect(p, c["id"], vn)

        a, b = self.asset(p, "shape.circle"), self.asset(p, "shape.rect", US // 2)          # a group
        edit.make_group(p, p, [a["id"], b["id"]])
        a, b = self.asset(p, "shape.star"), self.media(p, self.pic)                        # a compound
        edit.make_compound(p, p, [a["id"], b["id"]])
        a = self.media(p, self.pic)                                                         # a component with a picture parameter
        inst = edit.make_compound(p, p, [a["id"]], component=True)
        kid = inst["compound_id"]
        pr = edit.add_param(p, kid, "image", "圖", [(a["id"], "source")])
        edit.set_param(p, inst["id"], "params", pr["id"], self.pic2)
        scene = edit.new_scene(p, p, 0)                                                     # a 3D 場景: camera, light, solid
        inside = project.timeline(p, scene["compound_id"])
        empty = assets.make(assets.get("empty.small"), "#ffffff", "#000000", W, H)
        epath = assets.store(os.path.join(self.folder, "Media"), empty)
        edit.new_light(inside, "sun", copy.deepcopy(empty), epath, 0)
        edit.new_primitive(inside, "cube", copy.deepcopy(empty), epath, 0, color="#ff0000")

        a = self.media(p, self.pic)                       # a node effect: an LFO into an 曝光, boxed up in a group node (a VFX Node tree),
        ge = edit.add_effect(p, a["id"], fx.GRAPH)        # that tree used again by a group node of another clip
        x = edit.add_graph_node(p, a["id"], ge["id"], {"type": ng.FILTER, "ref": every.EXPOSURE})
        w = edit.add_graph_node(p, a["id"], ge["id"], {"type": ng.LFO})
        edit.set_graph_lfo(p, a["id"], ge["id"], w, lfo.make(rate=1.0, amp=1.5, offset=0.5))
        edit.connect_graph(p, a["id"], ge["id"], "input", x, "src")
        edit.connect_graph(p, a["id"], ge["id"], x, "output", "src")
        edit.connect_graph(p, a["id"], ge["id"], w, x, ng.PARAM + "exposure")
        gid = edit.group_graph_nodes(p, a["id"], ge["id"], [x, w], "曝光群組")
        tree = ge["graph"]["nodes"][gid]["vfx"]
        b = self.asset(p, "shape.rect")
        be = edit.add_effect(p, b["id"], fx.GRAPH)
        edit.add_vfx_group(p, b["id"], be["id"], tree)
        edit.add_vfx_filter_clip(p, tree, 0)              # and in a filter clip
        f = edit.add_filter_clip(p, "builtin:blur", US // 2)   # a filter clip
        f["duration_us"] = 2 * US

        m = self.media(p, self.pic)                       # masks: a compound's picture, a track's
        edit.set_mask(p, m["id"], "compound")
        edit.set_mask_compound(p, m["id"], kid, p["compounds"][kid])
        m = self.media(p, self.pic)
        edit.set_mask(p, m["id"], "track")
        edit.set_mask_track(p, m["id"], vid_track(p, vid), (W, H))
        star = self.asset(p, "shape.star")                # a text set along a shape
        t2 = edit.add_text(p, 0, "沿著星星走", duration_us=3 * US)
        edit.set_text_path(p, t2["id"], star["id"])
        viz_pic = assets.store(os.path.join(self.folder, "Media"), empty)            # a sound visualizer of the sound track
        edit.add_visualizer(p, "bars", {"type": "track", "id": next(t["id"] for t in p["tracks"] if t["kind"] == "audio")},
                            viz_pic, 0, 3 * US, W, H)
        project.refresh_duration(p)
        return p

    # -- the checks -------------------------------------------------------------------------------------------------------------
    def frames(self, p):
        """{(track, frame): (pixels, errors)}: each picture track drawn alone (the others hidden: a full-canvas asset on top
        would hide what is below), at each of FRAMES."""
        out = {}
        for i, t in enumerate(p["tracks"]):
            if t["kind"] != "video":
                continue
            one = copy.deepcopy(p)
            for j, u in enumerate(one["tracks"]):
                u["hidden"] = j != i
            project.link(one)
            for f in FRAMES:
                img = self.gl.render(copy.deepcopy(one), f, W, H)
                out[(t["id"], ",".join(c["name"] for c in t["clips"]), f)] = (pixels(img), list(self.gl.errors))
                del self.gl.errors[:]
        return out

    def same_frames(self, a, b, what):
        self.assertEqual(list(a), list(b))
        for k in a:
            (x, ex), (y, ey) = a[k], b[k]
            self.assertEqual(ex, ey, f"{what}, {k}: other errors")
            self.assertEqual(int((np.abs(x - y).max(axis=2) > 2).sum()), 0, f"{what}, {k}: another picture")

    def test_everything_saved_and_loaded_is_the_same(self):
        p = self.build()
        first = os.path.join(self.folder, "專案.kiasecut.json")
        project.save(p, first)
        q = project.load(first)
        self.assertEqual(json.loads(project.dumps(q)), json.loads(project.dumps(p)), "loaded, it is not the project that was saved")
        again = os.path.join(self.folder, "again.kiasecut.json")
        project.save(q, again)
        self.assertEqual(stored(again), stored(first), "saved again, it is another file")
        self.same_frames(self.frames(p), self.frames(q), "saved and loaded")
        self.assertTrue(any(c.get("type") == "video" for c in project.all_clips(q)))

    def test_the_folder_moved_elsewhere_finds_its_files(self):
        p = self.build()
        project.save(p, os.path.join(self.folder, "專案.kiasecut.json"))
        text = json.dumps(stored(os.path.join(self.folder, "專案.kiasecut.json")), ensure_ascii=False)
        self.assertNotIn(self.folder.replace("\\", "/"), text, "a file inside the project folder is stored with its full path")
        moved = os.path.join(self.dir, "搬走", "專案二")
        shutil.copytree(self.folder, moved)
        q = project.load(os.path.join(moved, "專案.kiasecut.json"))
        seen = []
        for comp in q["compounds"].values():
            for t in project.all_tracks(comp["tracks"]):
                for c in t["clips"]:
                    project.map_clip_paths(copy.deepcopy(c), q["compounds"], lambda s, role: seen.append((s, role)) or s)
        self.assertTrue(seen)
        for path, role in seen:
            self.assertTrue(path.startswith(moved.replace("\\", "/")), f"{role} {path}: not in the moved folder")
            self.assertTrue(os.path.exists(path), f"{role} {path}: not found")
        self.same_frames(self.frames(p), self.frames(q), "moved")


    def test_every_layer_kept_in_the_library_and_put_in_another_project(self):
        """Each layer made a compound of its own, saved to the Library (存到 Library, a .kccomp) and put into a new project in another
        folder: the same picture as the compound clip in the project it came from."""
        from kiasecut import userlib
        p = self.build()
        made = []
        for t in list(p["tracks"]):
            if t["kind"] != "video" or not t["clips"]:
                continue
            c = t["clips"][0]
            inst = edit.make_compound(p, p, [c["id"]], at_us=0)        # (the layer itself goes in: a 3D 場景's camera, a component
                                                                        # instance's values and a group are the clip's own)
            made.append((inst, c["name"]))
        project.refresh_duration(p)
        lib = os.path.join(self.dir, "Library")
        self.addCleanup(setattr, project, "LIBRARY_ROOT", project.LIBRARY_ROOT)
        project.LIBRARY_ROOT = lib                                   # (as the program sets it from its settings)
        other = os.path.join(self.dir, "另一個專案")
        os.makedirs(other, exist_ok=True)
        for inst, name in made:
            with self.subTest(layer=name):
                path = userlib.save_compound(lib, os.path.join(lib, "compounds"), name or "層", p, inst["compound_id"])
                q = project.new(W, H, 30)
                placed = edit.place_library_compound(q, q, userlib.load_compound(path), None, inst["start_us"], os.path.join(other, "Media"))
                project.refresh_duration(q)
                alone = copy.deepcopy(p)
                for u in alone["tracks"]:
                    u["hidden"] = not any(x["id"] == inst["id"] for x in u["clips"])
                    if not u["hidden"]:
                        u["clips"] = [x for x in u["clips"] if x["id"] == inst["id"]]
                project.link(alone)
                self.assertEqual(placed["duration_us"], inst["duration_us"])
                for f in FRAMES:
                    a = pixels(self.gl.render(copy.deepcopy(alone), f, W, H))
                    ea = list(self.gl.errors)
                    del self.gl.errors[:]
                    b = pixels(self.gl.render(copy.deepcopy(q), f, W, H))
                    eb = list(self.gl.errors)
                    del self.gl.errors[:]
                    self.assertEqual(eb, ea, f"frame {f}")
                    self.assertEqual(int((np.abs(a - b).max(axis=2) > 2).sum()), 0, f"frame {f}: another picture")


    def library(self):
        lib = os.path.join(self.dir, "Library")
        self.addCleanup(setattr, project, "LIBRARY_ROOT", project.LIBRARY_ROOT)
        project.LIBRARY_ROOT = lib
        return lib

    def test_a_3d_scene_kept_in_the_library_keeps_its_camera(self):
        """A 3D 場景 saved to the Library by itself (its camera is its clip's, not its compound's) comes back a 3D 場景 with that
        camera, drawn the same - saved from the 複合片段 tab (no clip: the camera of a clip showing it) or from its clip."""
        from kiasecut import userlib
        p = project.new(W, H, 30)
        scene = edit.new_scene(p, p, 0)
        inside = project.timeline(p, scene["compound_id"])
        empty = assets.make(assets.get("empty.small"), "#ffffff", "#000000", W, H)
        epath = assets.store(os.path.join(self.folder, "Media"), empty)
        edit.new_light(inside, "sun", copy.deepcopy(empty), epath, 0)
        cube = edit.new_primitive(inside, "cube", copy.deepcopy(empty), epath, 0, color="#ff0000")
        cube["duration_us"] = scene["duration_us"] = 3 * US
        scene["camera"]["fov"] = 55.0
        project.refresh_duration(p)
        lib = self.library()
        for clip in (None, scene):
            path = userlib.save_compound(lib, os.path.join(lib, "compounds"), "場景", p, scene["compound_id"], clip)
            q = project.new(W, H, 30)
            placed = edit.place_library_compound(q, q, userlib.load_compound(path), None, 0, os.path.join(self.dir, "q", "Media"))
            self.assertEqual(placed["camera"], scene["camera"])
            project.refresh_duration(q)
            for f in FRAMES[:4]:
                a, b = pixels(self.gl.render(copy.deepcopy(p), f, W, H)), pixels(self.gl.render(copy.deepcopy(q), f, W, H))
                self.assertEqual(self.gl.errors, [])
                self.assertEqual(int((np.abs(a - b).max(axis=2) > 2).sum()), 0, f"frame {f}: another picture")
        plain = edit.new_compound(p, p, 0)                                   # (a compound that is no scene: no camera)
        path = userlib.save_compound(lib, os.path.join(lib, "compounds"), "平面", p, plain["compound_id"])
        self.assertNotIn("camera", userlib.load_compound(path))

    def test_a_group_kept_in_the_library_before_gets_the_project_s_canvas(self):
        """A group saved to the Library (before groups left the compound list) comes back a compound of the project's size: drawn,
        not an error."""
        from kiasecut import userlib
        p = project.new(W, H, 30)
        a, b = self.asset(p, "shape.circle"), self.asset(p, "shape.rect", US // 2)
        g = edit.make_group(p, p, [a["id"], b["id"]])
        project.refresh_duration(p)
        lib = self.library()
        path = userlib.save_compound(lib, os.path.join(lib, "compounds"), "群組", p, g["compound_id"])
        self.assertEqual(userlib.load_compound(path)["compounds"][g["compound_id"]].get("canvas"), "parent")
        q = project.new(W, H, 30)
        placed = edit.place_library_compound(q, q, userlib.load_compound(path), None, 0, os.path.join(self.dir, "q", "Media"))
        comp = q["compounds"][placed["compound_id"]]
        self.assertNotIn("canvas", comp)
        self.assertEqual((comp["width"], comp["height"]), (W, H))
        project.refresh_duration(q)
        for f in FRAMES[:4]:
            a, b = pixels(self.gl.render(copy.deepcopy(p), f, W, H)), pixels(self.gl.render(copy.deepcopy(q), f, W, H))
            self.assertEqual(self.gl.errors, [])
            self.assertEqual(int((np.abs(a - b).max(axis=2) > 2).sum()), 0, f"frame {f}: another picture")


class EveryNodeSavedAndLoaded(every.Nodes):
    """Every node of the add menu, shown at the effect's 輸出, saved with project.save and loaded with project.load: the same
    project and the same picture."""

    maxDiff = None

    def setUp(self):
        if not self.have_gl:
            self.skipTest("no OpenGL")

    def check(self):
        for label, node in self.nodes():
            with self.subTest(node=label):
                root, e, nid = self.build(node)
                if not self.first_shown(root, e, nid):
                    continue
                a, errors, _took = self.draw(self.gl, root)
                project.refresh_duration(root)                   # (as the program has it after an edit)
                path = os.path.join(self.dir, "n.kiasecut.json")
                project.save(root, path)
                loaded = project.load(path)
                self.assertEqual(json.loads(project.dumps(loaded)), json.loads(project.dumps(root)), "loaded, another project")
                b, errors2, _took = self.draw(self.gl, loaded)
                self.assertEqual(errors2, errors)
                self.assertEqual(every.unlike(a, b, 0), 0, "another picture once saved and loaded")

    def test_every_node_effect_node(self):
        self.path = False
        self.check()

    def test_every_path_effect_node(self):
        self.path = True
        self.check()


if __name__ == "__main__":
    unittest.main()
