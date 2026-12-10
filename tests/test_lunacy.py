"""Lunacy designs (.free) as 靜態元件, and the 剪映 import swapping the pictures exported from them."""
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import gpu, project, renderexport  # noqa: E402
from kiasecut.importers import jianying, lunacy  # noqa: E402

APP = QApplication.instance() or QApplication([])

SQUARE = [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]


def design():
    """Three frames: a red board with a white box, a letter O (a square with a square hole) in a group turned 90°, and one
    whose content is masked (an SVG)."""
    box = {"_t": "RECT", "id": "r", "name": "Box", "transform": [50, 25], "size": [100, 50], "fills": [{"color": "F"}]}
    letter = {"_t": "SHAPE", "id": "s", "name": "O", "size": [60, 60], "fills": [{"colorId": "v"}], "layers": [
        {"_t": "PATH", "id": "p1", "size": [60, 60], "points": SQUARE},
        {"_t": "PATH", "id": "p2", "transform": [20, 20], "size": [20, 20], "points": SQUARE}]}
    text = {"_t": "TEXT", "id": "t", "transform": [10, 70], "size": [180, 20], "text": "Hi",
            "textStyle": {"font": "NoSuchFont-Bold", "size": 16, "color": "0", "align": 2}}
    masked = {"_t": "GROUP", "id": "g2", "size": [200, 100], "layers": [
        {"_t": "RECT", "id": "m", "mask": True, "size": [100, 100], "fills": [{"color": "F"}]},
        {"_t": "RECT", "id": "r2", "size": [200, 100], "fills": [{"color": "00F"}]}]}
    page = {"id": "pg", "layers": [
        {"_t": "FRAME", "id": "f1", "name": "Board", "size": [200, 100], "fills": [{"color": "F00"}], "layers": [box]},
        {"_t": "FRAME", "id": "f2", "name": "Letter", "size": [200, 100], "fills": [{"color": "0000"}], "layers": [
            {"_t": "GROUP", "id": "g", "transform": [0, -1, 130, 1, 0, 20], "size": [60, 60], "layers": [letter]}, text]},
        {"_t": "FRAME", "id": "f3", "name": "Masked", "size": [200, 100], "layers": [masked]}]}
    return {"document.json": {"id": "d", "pages": ["pg"], "colorVariables": [{"id": "v", "value": "4CAF50"}]},
            "meta.json": {"app": "lunacy"}, "pages/pg.json": page}


def write(path, files):
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(name, json.dumps(data))


def layers(root, kid):
    return [t["clips"][0] for t in root["compounds"][kid]["tracks"]]


class LunacyTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.file = os.path.join(self.dir, "Design.free")
        write(self.file, design())
        self.media = os.path.join(self.dir, "Media")
        self.was = gpu.enabled
        gpu.enabled = False
        self.addCleanup(setattr, gpu, "enabled", self.was)

    def test_colours(self):
        self.assertEqual(lunacy.rgba("F"), [1, 1, 1, 1])
        self.assertEqual(lunacy.rgba("1C")[:3], [0x1c / 255] * 3)
        self.assertEqual(lunacy.rgba("F00"), [1, 0, 0, 1])
        self.assertEqual(lunacy.rgba("0000"), [0, 0, 0, 0])
        self.assertEqual(lunacy.rgba("FF4D4D")[:3], [1, 0x4d / 255, 0x4d / 255])
        self.assertEqual(lunacy.rgba("FF000080")[3], 128 / 255)

    def test_frames_become_static_components(self):
        root = project.new(1920, 1080, 30.0)
        ids, warnings = lunacy.import_file(root, self.file, self.media)
        self.assertEqual((len(ids), warnings), (3, []))
        comp = root["compounds"][ids[0]]
        self.assertEqual((comp["name"], comp["static"], comp["component"], comp["width"], comp["height"]),
                         ("Board", True, True, 200, 100))
        bg, box = layers(root, ids[0])
        self.assertEqual((bg["asset"]["family"], bg["asset"]["color"]), ("solid", [1.0, 0.0, 0.0, 1.0]))
        self.assertEqual((box["asset"]["family"], box["asset"]["w"], box["asset"]["h"]), ("rect", 100, 50))
        self.assertEqual((box["transform"]["x"], box["transform"]["y"]), (0.0, 0.0))       # (its middle on the frame's)
        self.assertTrue(os.path.isfile(box["media"]["path"]))                                # (drawn into .內建素材)
        # importing it again uses the same components
        self.assertEqual(lunacy.import_file(root, self.file, self.media)[0], ids)

    def test_shape_turned_group_and_text(self):
        root = project.new(1920, 1080, 30.0)
        ids, _ = lunacy.import_file(root, self.file, self.media)
        shape, text = layers(root, ids[1])                   # (a see-through frame: no background)
        p = shape["asset"]
        self.assertEqual((p["family"], len(p["paths"]), p["color"][:3]), ("path", 2, [0x4c / 255, 0xaf / 255, 0x50 / 255]))
        # the group's turn moved the letter to x 70 - 130, y 20 - 80: its middle at (100, 50), the frame's own
        self.assertAlmostEqual(shape["transform"]["x"], 0.0)
        self.assertAlmostEqual(shape["transform"]["y"], 0.0)
        self.assertEqual((round(p["w"]), round(p["h"])), (60, 60))
        tx = text["text"]
        self.assertEqual((tx["content"], tx["align"], tx["font_path"]), ("Hi", "center", "NoSuchFont-Bold.ttf"))
        self.assertAlmostEqual(tx["size"] * 11.13 * 100 / 1080, 16, places=3)               # 16 px on a 100-high canvas
        self.assertAlmostEqual(text["transform"]["y"], -0.6)                                 # (y 70 - 90: middle 80)

    def test_masked_group_is_an_svg(self):
        root = project.new(1920, 1080, 30.0)
        ids, _ = lunacy.import_file(root, self.file, self.media)
        (pic,) = layers(root, ids[2])
        self.assertEqual(os.path.dirname(pic["media"]["path"]), self.media.replace("\\", "/") + "/" + lunacy.SVG_FOLDER)
        with open(pic["media"]["path"], encoding="utf-8") as fh:
            self.assertIn("clipPath", fh.read())
        # without a folder for the SVG the frame cannot be made
        with self.assertRaises(lunacy.Unsupported):
            lunacy.add_component(project.new(1920, 1080, 30.0), lunacy.read(self.file), lunacy.read(self.file)["frames"][2])

    def test_big_frames_are_scaled_to_the_canvas(self):
        root = project.new(100, 100, 30.0)
        ids, _ = lunacy.import_file(root, self.file, self.media)
        comp = root["compounds"][ids[0]]
        self.assertEqual((comp["width"], comp["height"]), (100, 50))
        self.assertEqual(layers(root, ids[0])[1]["asset"]["w"], 50)

    def test_drawn_as_designed(self):
        root = project.new(200, 100, 30.0)
        ids, _ = lunacy.import_file(root, self.file, self.media)
        view, t = renderexport.static_view(root, root["compounds"][ids[0]])
        out = os.path.join(self.dir, "board.png")
        renderexport.still(view, t, (200, 100), out)
        with Image.open(out) as im:
            im = im.convert("RGB")
            self.assertEqual(im.getpixel((10, 10)), (255, 0, 0))
            self.assertEqual(im.getpixel((100, 50)), (255, 255, 255))

    def test_pictures_exported_from_frames_are_swapped(self):
        folder = os.path.join(self.dir, "src")
        os.makedirs(folder)
        shutil.move(self.file, os.path.join(folder, "Design.free"))
        for name, size in (("Board@2x.png", (400, 200)), ("Letter.png", (300, 300)), ("Other.png", (200, 100))):
            Image.new("RGB", size).save(os.path.join(folder, name))
        root = project.new(1920, 1080, 30.0)
        clips = [{"id": f"c{i}", "type": "image", "name": n, "start_us": i * 1_000_000, "duration_us": 1_000_000,
                  "source_start_us": 0, "media": {"path": os.path.join(folder, n).replace("\\", "/"), "width": w, "height": h},
                  "transform": {"x": 0.5, "y": 0.0, "scale": 2.0, "rotation": 0.0, "opacity": 1.0}}
                 for i, (n, (w, h)) in enumerate((("Board@2x.png", (400, 200)), ("Letter.png", (300, 300)),
                                                  ("Other.png", (200, 100))))]
        root["tracks"] = project.timeline(root)["tracks"] = [{"id": "t0", "kind": "video", "name": "V", "clips": clips}]
        n, warnings = lunacy.swap_pictures(root, self.media, [folder])
        self.assertEqual((n, warnings), (1, []))                 # (Letter is not the frame's shape; Other is no frame)
        board, letter, other = clips
        self.assertEqual((board["type"], board["compound"]["name"], board["transform"]["scale"]), ("compound", "Board", 2.0))
        self.assertNotIn("media", board)
        self.assertEqual((letter["type"], other["type"]), ("image", "image"))

    def test_jianying_roots(self):
        drafts = os.path.join(self.dir, "Drafts")
        os.makedirs(os.path.join(drafts, "mine"))
        os.makedirs(os.path.join(drafts, ".SRC"))
        self.assertEqual(jianying.lunacy_roots(os.path.join(drafts, "mine")),
                         [os.path.join(drafts, "mine"), os.path.join(drafts, ".SRC")])


if __name__ == "__main__":
    unittest.main()
