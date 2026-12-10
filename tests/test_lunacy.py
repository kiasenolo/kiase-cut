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

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtSvg import QSvgRenderer  # noqa: E402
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


K = 0.5523                                                    # (a quarter circle's handles, of its radius)
CIRCLE = [[0.5, 0, 3, 0, 0.5 + K / 2, 0, 0.5 - K / 2, 0], [1, 0.5, 3, 0, 1, 0.5 + K / 2, 1, 0.5 - K / 2],
          [0.5, 1, 3, 0, 0.5 - K / 2, 1, 0.5 + K / 2, 1], [0, 0.5, 3, 0, 0, 0.5 - K / 2, 0, 0.5 + K / 2]]


class CurveTest(unittest.TestCase):
    """Curved paths (Bézier handles), corner radii, open lines and the short way of writing a fill / border."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.was = gpu.enabled
        gpu.enabled = False
        self.addCleanup(setattr, gpu, "enabled", self.was)

    def test_points(self):
        # [x, y, mode, radius, out x, out y (, in x, in y)]: fractions of the size, where the handles are
        (sub,) = lunacy.subpaths({"_t": "PATH", "size": [100, 50], "points": [
            [0, 0, 4, 0, 0.2, 0], [1, 0, 3, 0, 1, 0.4, 0.8, 0], [1, 1], [0, 0, 5, 0, 0, 0, 0, 0.6]]})
        self.assertTrue(sub["closed"])
        self.assertEqual(sub["nodes"], [[0, 0, 0, 30, 20, 0],              # (the last point is the first: its way in kept)
                                        [100, 0, -20, 0, 0, 20], [100, 50, 0, 0, 0, 0]])
        (line,) = lunacy.subpaths({"_t": "LINE", "size": [10, 0], "open": True, "points": [[0, 0], [1, 0]]})
        self.assertEqual((line["closed"], len(line["nodes"])), (False, 2))

    def test_corner_radius(self):
        (sub,) = lunacy.subpaths({"_t": "RECT", "edited": True, "size": [100, 50],
                                  "points": [[0, 0, 0, 10], [1, 0, 0, 10], [1, 1], [0, 1]]})
        a, b = sub["nodes"][:2]
        self.assertEqual(len(sub["nodes"]), 6)
        self.assertEqual([round(v, 6) for v in a[:2] + b[:2]], [0, 10, 10, 0])     # (10 px along each side)
        self.assertAlmostEqual(a[5], -10 * K, 3)                         # (the arc's handles)
        self.assertAlmostEqual(b[2], -10 * K, 3)

    def test_circle_is_a_path_and_drawn(self):
        dot = {"_t": "PATH", "id": "c", "name": "Dot", "transform": [50, 0], "size": [100, 100], "points": CIRCLE, "fill": "F"}
        line = {"_t": "LINE", "id": "l", "transform": [0, 90], "size": [40, 0], "open": True, "points": [[0, 0], [1, 0]],
                "border": "00F", "thickness": 4}
        page = {"id": "pg", "layers": [{"_t": "FRAME", "id": "f", "name": "Dot", "size": [200, 100], "fill": "0",
                                        "layers": [dot, line]}]}
        path = os.path.join(self.dir, "Dot.free")
        write(path, {"document.json": {"id": "d", "pages": ["pg"]}, "meta.json": {}, "pages/pg.json": page})
        root = project.new(200, 100, 30.0)
        ids, warnings = lunacy.import_file(root, path, os.path.join(self.dir, "Media"))
        self.assertEqual(warnings, [])
        bg, circle, stroke = layers(root, ids[0])
        p = circle["asset"]
        self.assertEqual((p["family"], p["fill"], len(p["paths"][0]["nodes"])), ("path", True, 4))
        self.assertTrue(any(p["paths"][0]["nodes"][0][2:6]))
        self.assertEqual((stroke["asset"]["fill"], stroke["asset"]["stroke_on"], stroke["asset"]["paths"][0]["closed"]),
                         (False, True, False))
        self.assertEqual(stroke["asset"]["stroke_color"][:3], [0, 0, 1])
        view, t = renderexport.static_view(root, root["compounds"][ids[0]])
        out = os.path.join(self.dir, "dot.png")
        renderexport.still(view, t, (200, 100), out)
        with Image.open(out) as im:
            im = im.convert("RGB")
            self.assertEqual(im.getpixel((100, 50)), (255, 255, 255))
            self.assertEqual(im.getpixel((60, 8)), (0, 0, 0))            # (inside the box, outside the circle)
            white = sum(1 for x in range(50, 150) for y in range(100) if im.getpixel((x, y))[0] > 128)
            self.assertAlmostEqual(white / (3.14159 * 50 * 50), 1, delta=0.03)
            self.assertGreater(im.getpixel((20, 90))[2], 200)            # (the line)

    def test_curves_in_an_svg(self):
        """A masked group is drawn as an SVG: its curves as C."""
        group = {"_t": "GROUP", "id": "g", "size": [100, 100], "layers": [
            {"_t": "RECT", "id": "m", "mask": True, "size": [50, 100], "fill": "F"},
            {"_t": "PATH", "id": "c", "size": [100, 100], "points": CIRCLE, "fills": [{"color": "F00"}]}]}
        b = lunacy.Builder({"vars": {}, "components": {}}, {"_t": "FRAME", "size": [100, 100], "layers": [group]}, 1.0)
        d = lunacy.SvgWriter(b).d(group["layers"][1])
        self.assertEqual(d.count("C"), 4)
        self.assertEqual(lunacy._moved_d(d, (1, 0, 5, 0, 1, 5)).count("C"), 4)

    def test_like_lunacy_draws_it(self):
        """The 「text」 icon of the project's own icons.free (nested shapes of curves) against the SVG Lunacy exported of it."""
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        doc = lunacy.read(os.path.join(here, "icon", "icons.free"))
        frame = next(f for f in doc["frames"] if f.get("name") == "text")
        root = project.new(384, 224, 30.0)
        kid, warnings = lunacy.add_component(root, doc, frame, os.path.join(self.dir, "Media"))
        self.assertEqual(warnings, [])
        self.assertEqual([c["asset"]["family"] for c in layers(root, kid)], ["path"])
        view, t = renderexport.static_view(root, root["compounds"][kid])
        out = os.path.join(self.dir, "text.png")
        renderexport.still(view, t, (384, 224), out)
        want = QImage(384, 224, QImage.Format_ARGB32)
        want.fill(Qt.transparent)
        painter = QPainter(want)
        QSvgRenderer(os.path.join(here, "icon", "media-library-kinds", "text.svg")).render(painter)
        painter.end()
        ref = os.path.join(self.dir, "ref.png")
        want.save(ref)
        with Image.open(out) as a, Image.open(ref) as b:
            got = np.asarray(a.convert("RGBA"), dtype=float)[..., 3]              # (white on nothing)
            alpha = np.asarray(b.convert("RGBA"), dtype=float)[..., 3]
        self.assertGreater((alpha > 128).mean(), 0.1)
        self.assertLess(np.abs(got - alpha).mean(), 2.0)
        self.assertLess((np.abs(got - alpha) > 64).mean(), 0.002)


if __name__ == "__main__":
    unittest.main()
