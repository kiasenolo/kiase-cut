"""The .kdesign file (kiasedesign/kdesign.py): a document written and read back draws the same pixels - every kind of layer
the skeleton makes (shapes, a pen path, text, a group, a boolean group, effects with 套用至背景 and 隱藏本體, a node effect),
the colour variables, several pages and artboards, a pasteboard; the pictures the layers use are in assets/ by their hash,
once each, uncompressed, and an opened file needs nothing of where they were; KiaseCut's version rule (a file needing a newer
reader is refused, a newer one that can be read keeps what this program does not know); writing is atomic."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PySide6.QtGui import QColor, QImage  # noqa: E402

from kiasedesign.app import make_app  # noqa: E402

APP = make_app([])

from kiasecut import assets, edit, fx, library, project, rack  # noqa: E402
from kiasedesign import document, kdesign  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def pixels(img):
    img = img.convertToFormat(QImage.Format_RGBA8888)
    return np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.width(), 4).copy()


def pictures(root):
    """{artboard or pasteboard id: its pixels}."""
    ids = document.artboard_ids(root) + [pg["pasteboard"] for pg in document.pages(root) if pg.get("pasteboard")]
    return {kid: pixels(document.picture(root, kid)) for kid in ids}


def layer_ids(root):
    return {kid: [c["id"] for c in project.walk_clips(root["compounds"][kid]["tracks"])] for kid in document.artboard_ids(root)}


def members(path):
    with zipfile.ZipFile(path) as z:
        return {i.filename: i for i in z.infolist()}


def member(path, name):
    with zipfile.ZipFile(path) as z:
        return z.read(name)


def rewrite(path, change):
    """The zip at path written again with change({name: bytes}) applied."""
    with zipfile.ZipFile(path) as z:
        files = {i.filename: z.read(i) for i in z.infolist()}
    change(files)
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)


def png(folder, name, colour, size=(60, 40)):
    img = QImage(*size, QImage.Format_ARGB32)
    img.fill(QColor(colour))
    for x in range(0, size[0], 7):                       # (not one flat colour: a wrong picture would show)
        img.setPixelColor(x, x % size[1], QColor("#000000"))
    path = os.path.join(folder, name)
    img.save(path)
    return path


def full_document(folder):
    """A document with every kind of layer; (root, {name: clip id})."""
    root, kid = document.new((640, 420))
    ids = {}
    edit.ROOTS.append(root)
    try:
        a = root["compounds"][kid]
        document._shape(root, a, "shape.rect", "#f4f1ea", "#000000", "Background", 0, 0, 640, 420)
        ids["rect"] = document._shape(root, a, "shape.rect", "#3d7bd9", "#102030", "Rectangle", -0.5, 0.3, 150, 90)["id"]
        ids["ellipse"] = document._shape(root, a, "shape.circle", "#e8a33d", "#000000", "Ellipse", 0.0, 0.2, 110, 110)["id"]
        sq = document._shape(root, a, "shape.rect", "#2f9e6a", "#000000", "Square", -0.5, -0.45, 110, 110)
        hole = document._shape(root, a, "shape.circle", "#d94b4b", "#000000", "Hole", -0.4, -0.35, 80, 80)
        g = edit.make_group(root, a, [sq["id"], hole["id"]])
        edit.set_group_boolean(a, g["id"], "subtract")
        ids["boolean"] = g["id"]
        star = document._shape(root, a, "shape.star", "#8a4fd1", "#000000", "Star", 0.5, -0.4, 100, 100)
        badge = document._shape(root, a, "shape.roundrect", "#ffd34d", "#000000", "Badge", 0.62, -0.62, 80, 26)
        edit.add_effect(a, star["id"], fx.GRAPH)                              # (a node effect)
        ids["group"] = edit.make_group(root, a, [star["id"], badge["id"]])["id"]
        t = edit.add_text(a, 0, "KiaseDesign 設計", style={"size": 9.0, "color": [0.12, 0.12, 0.14]})
        edit.set_param(a, t["id"], "transform", "y", 0.72)
        ids["text"] = t["id"]
        p, (cx, cy) = assets.path_params([{"nodes": [[300, 60, 0, 0, 30, -40], [380, 120, -20, -30, 0, 0], [330, 170, 0, 0, 0, 0]],
                                           "closed": True}], "#7a7aff")
        pen = library.place_item(a, assets.item(p, assets.store(document.media_dir(), p)), None, 0)
        pen["asset"] = p
        pen["transform"]["x"], pen["transform"]["y"] = (cx - 320) / 320, (210 - cy) / 210
        ids["pen"] = pen["id"]
        blur = document._shape(root, a, "shape.rect", "#ffffff", "#000000", "Frosted", 0.1, 0.25, 160, 120)
        edit.add_effect(a, blur["id"], "builtin:blur")
        edit.set_backdrop(a, blur["id"], True, True)                          # 套用至背景 + 隱藏本體
        ids["backdrop"] = blur["id"]
        glow = document._shape(root, a, "shape.circle", "#ff5577", "#000000", "Glow", 0.75, 0.6, 60, 60)
        edit.add_effect(a, glow["id"], "builtin:blur")
        edit.set_backdrop(a, glow["id"], True, False)                         # 套用至背景, its body shown
        picture = png(folder, "photo.png", "#20c0a0")
        for x in (-0.8, 0.85):                                               # (the same picture twice)
            c = library.place_item(a, {"kind": "image", "name": "photo", "path": picture, "width": 60, "height": 40}, None, 0)
            c["transform"]["x"], c["transform"]["y"] = x, -0.8
        edit.flatten_static(a, root["fps"])
        # a second artboard on the first page: transparent, not clipping; a pasteboard; a second page
        page = document.pages(root)[0]
        b = root["compounds"][document.add_artboard(root, page, (300, 200), "Icon")]
        b.update(design_fill_on=False, design_fill="#123456", design_clip=False)
        document._shape(root, b, "shape.star", "#ff8800", "#000000", "Big star", 0.6, 0.0, 260, 260)
        edit.flatten_static(b, root["fps"])
        pb = root["compounds"][document.pasteboard(root, page)]
        document._shape(root, pb, "shape.circle", "#00aaff", "#000000", "Spare", 0.2, 0.1, 300, 300)
        edit.flatten_static(pb, root["fps"])
        second = document.add_page(root, "第二頁", (200, 300))
        c2 = root["compounds"][second["artboards"][0]["kid"]]
        c2["design_fill"] = "#202830"
        document._shape(root, c2, "shape.roundrect", "#ffffff", "#000000", "Card", 0, 0, 150, 220)
        edit.flatten_static(c2, root["fps"])
        edit.add_rack_param(root, "brand", [0.2, 0.4, 0.9, 1.0], "color")
        edit.add_rack_param(root, "accent", [1.0, 0.5, 0.0, 1.0], "color")
    finally:
        edit.ROOTS.pop()
    document.set_frame(root, 7)
    return root, ids


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="kdesign-test-")
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)

    def path(self, name="a.kdesign"):
        return os.path.join(self.dir, name)

    def forget_cache(self):
        """The copies of opened files' pictures gone, and the new shapes' SVGs: as on another computer."""
        shutil.rmtree(document.cache_dir(), ignore_errors=True)


class RoundTripTests(Base):
    def test_every_layer_kind_draws_the_same_after_a_round_trip(self):
        root, ids = full_document(self.dir)
        before, layers = pictures(root), layer_ids(root)
        self.assertEqual(len(before), 4)                                     # (3 artboards and a pasteboard)
        for kid, px in before.items():
            self.assertGreater(px[..., :3].std(), 3, f"{kid} draws something")
        kdesign.write(self.path(), root)
        self.forget_cache()
        os.remove(os.path.join(self.dir, "photo.png"))
        back, _kept = kdesign.read(self.path())
        after = pictures(back)
        self.assertEqual(list(after), list(before))                          # (the same artboards, in the same order)
        for kid in before:
            self.assertEqual(before[kid].shape, after[kid].shape)
            self.assertEqual(int(np.abs(before[kid].astype(int) - after[kid]).max()), 0, f"artboard {kid} looks the same")
        self.assertEqual(layer_ids(back), layers)                             # every layer keeps its id
        for name, cid in ids.items():
            self.assertIn(cid, layers[document.first_artboard(root)], name)

    def test_what_the_document_holds_comes_back(self):
        root, ids = full_document(self.dir)
        kdesign.write(self.path(), root)
        back, _kept = kdesign.read(self.path())
        self.assertEqual([(pg["id"], pg["name"], len(pg["artboards"])) for pg in document.pages(back)],
                         [(pg["id"], pg["name"], len(pg["artboards"])) for pg in document.pages(root)])
        self.assertEqual(document.pages(back)[1]["name"], "第二頁")
        first, icon = document.artboard_ids(back)[:2]
        a, b = back["compounds"][first], back["compounds"][icon]
        self.assertEqual((a["width"], a["height"], a.get("design_fill_on", True), a["design_clip"]), (640, 420, True, True))
        self.assertEqual((b["name"], b["width"], b["height"], b["design_fill_on"], b["design_fill"], b["design_clip"]),
                         ("Icon", 300, 200, False, "#123456", False))        # (transparent; the colour it had is kept)
        self.assertEqual(document.pages(back)[0]["artboards"][1], {"kid": icon, "x": 740, "y": 0})
        self.assertTrue(a["static"] and b["static"])
        self.assertEqual([(p["name"], rack.kind_of(p), p["value"]) for p in rack.params(back)],
                         [("brand", "color", [0.2, 0.4, 0.9, 1.0]), ("accent", "color", [1.0, 0.5, 0.0, 1.0])])
        self.assertEqual(document.frame(back), 7)
        clip = edit.find(a, ids["backdrop"])[1]
        self.assertEqual(project.backdrop_of(clip), (True, True))
        self.assertEqual(edit.find(a, ids["boolean"])[1]["matte"]["boolean"], "subtract")
        self.assertEqual(json.loads(project.dumps(back)), json.loads(project.dumps(kdesign.read(self.path())[0])))

    def test_artboards_made_moved_sized_copied_and_reordered_come_back(self):
        """(the artboards block: document.new_artboard / move / resize / duplicate / order / move_layers)"""
        root, ids = full_document(self.dir)
        page = document.pages(root)[0]
        first, icon = document.artboard_ids(root, page)
        edit.ROOTS.append(root)
        try:
            phone = document.new_artboard(root, page, (393, 852))
            document.move_artboard(root, icon, 700, -350)
            document.resize_artboard(root, first, (800, 500), at=(-40, -20))
            copy = document.duplicate_artboard(root, icon)
            document.move_layers(root, page, first, [ids["boolean"]], phone)
            document.move_layers(root, page, first, [ids["backdrop"]], None)
            document.order_artboards(root, page, [first, copy, phone, icon])        # (top first)
        finally:
            edit.ROOTS.pop()
        kdesign.write(self.path(), root)
        doc = json.loads(member(self.path(), "document.json"))
        boards = doc["pages"][0]["artboards"]
        self.assertEqual([(b["id"], b["x"], b["y"], b["width"], b["height"]) for b in boards],
                         [(k, *document.rect_of(root, k)) for k in (icon, phone, copy, first)])     # (from the bottom up)
        self.assertEqual(boards[3]["x"], -40)
        self.assertEqual(boards[2]["name"], "Icon 複本")
        self.assertEqual((boards[2]["fill"], boards[2]["last_fill"], boards[2]["clip"]), (None, "#123456", False))
        back, _kept = kdesign.read(self.path())
        self.assertEqual(json.loads(project.dumps(back))["pages"], json.loads(project.dumps(root))["pages"])
        self.assertEqual(document.artboard_ids(back, document.pages(back)[0]), [icon, phone, copy, first])
        self.assertEqual(document.first_artboard(back), icon)                   # (preview.png: the first one)
        self.assertEqual(document.level_of(back, document.pages(back)[0], ids["boolean"]), phone)
        self.assertEqual(document.level_of(back, document.pages(back)[0], ids["backdrop"]), document.pages(back)[0]["pasteboard"])
        for kid in document.levels(root, page):
            self.assertEqual([c["id"] for c in edit.layers(back["compounds"][kid])], [c["id"] for c in edit.layers(root["compounds"][kid])])
            want, got = document.boxes(root["compounds"][kid]), document.boxes(back["compounds"][kid])
            for u, v in zip(document.extents(want) or (), document.extents(got) or ()):
                self.assertAlmostEqual(u, v, places=3)
        img = QImage.fromData(kdesign.read_preview(self.path()))
        self.assertEqual((img.width(), img.height()), (300, 200))                # (Icon: the first artboard now)

    def test_the_file_is_what_the_format_says(self):
        root, _ids = full_document(self.dir)
        kdesign.write(self.path(), root)
        inside = members(self.path())
        self.assertEqual(list(inside)[:2], ["manifest.json", "document.json"])
        self.assertIn("preview.png", inside)
        manifest = json.loads(member(self.path(), "manifest.json"))
        self.assertEqual((manifest["format"], manifest["version"], manifest["min_reader"]), ("kdesign", kdesign.VERSION, kdesign.MIN_READER))
        self.assertTrue(manifest["written_by"].startswith("KiaseDesign "))
        doc = json.loads(member(self.path(), "document.json"))
        self.assertEqual(doc["frame"], 7)
        self.assertEqual([len(pg["artboards"]) for pg in doc["pages"]], [2, 1])
        board, icon = doc["pages"][0]["artboards"]
        self.assertEqual((board["width"], board["height"], board["fill"], board["clip"]), (640, 420, "#ffffff", True))
        self.assertEqual((icon["fill"], icon["last_fill"], icon["clip"], icon["x"]), (None, "#123456", False, 740))
        self.assertIn("layers", doc["pages"][0]["pasteboard"])
        self.assertEqual([v["name"] for v in doc["variables"]], ["brand", "accent"])
        self.assertEqual(doc["project"]["version"], project.VERSION)          # (the layers: KiaseCut's own numbers)
        for comp in doc["project"]["compounds"].values():                   # (the artboards are in the pages, nowhere else)
            self.assertFalse(comp.get("static") and "design_clip" in comp)
        text = json.dumps(doc)
        self.assertNotIn(self.dir, text)                                      # no path of this computer
        self.assertNotIn(document.cache_dir(), text)

    def test_the_preview_is_the_first_artboard_small(self):
        root, _ids = full_document(self.dir)
        kdesign.write(self.path(), root)
        img = QImage.fromData(kdesign.read_preview(self.path()))
        self.assertEqual((img.width(), img.height()), (512, 336))
        want = pixels(document.picture(root, document.first_artboard(root), 512))
        self.assertEqual(int(np.abs(pixels(img).astype(int) - want).max()), 0)
        kdesign.write(self.path("bare.kdesign"), root, preview=False)
        self.assertNotIn("preview.png", members(self.path("bare.kdesign")))
        self.assertIsNone(kdesign.read_preview(self.path("bare.kdesign")))

    def test_a_save_leaves_the_open_document_as_it_was(self):
        root, _ids = full_document(self.dir)
        before = project.dumps(root)
        kdesign.write(self.path(), root)
        self.assertEqual(project.dumps(root), before)                         # (its paths are put back)

    def test_a_new_empty_document_round_trips(self):
        root, kid = document.new()
        kdesign.write(self.path(), root)
        back, _kept = kdesign.read(self.path())
        self.assertEqual(document.artboard_ids(back), [kid])
        self.assertEqual([i for i in members(self.path()) if i.startswith("assets/")], [])


class AssetTests(Base):
    def test_assets_are_named_by_their_hash_stored_once_and_uncompressed(self):
        root, _ids = full_document(self.dir)
        with open(os.path.join(self.dir, "photo.png"), "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest()
        kdesign.write(self.path(), root)
        inside = members(self.path())
        held = [n for n in inside if n.startswith("assets/")]
        self.assertEqual(held.count(f"assets/{digest}.png"), 1)               # used by two layers, there once
        self.assertEqual(len([n for n in held if n.endswith(".png")]), 1)
        for name in held:
            self.assertEqual(inside[name].compress_type, zipfile.ZIP_STORED, name)
            self.assertEqual(hashlib.sha256(member(self.path(), name)).hexdigest(), os.path.splitext(name)[0][len("assets/"):])
        manifest = json.loads(member(self.path(), "manifest.json"))
        self.assertEqual(sorted(i["file"] for i in manifest["embedded"]), sorted(held))
        item = next(i for i in manifest["embedded"] if i["hash"] == digest)
        self.assertEqual((item["kind"], item["size"]), ("image", inside[f"assets/{digest}.png"].file_size))
        doc = member(self.path(), "document.json").decode()
        self.assertEqual(doc.count(f"assets/{digest}.png"), 2)

    def test_a_file_moved_to_another_folder_opens_without_the_original_pictures(self):
        root, _ids = full_document(self.dir)
        before = pictures(root)
        kdesign.write(self.path(), root)
        elsewhere = tempfile.mkdtemp(prefix="kdesign-moved-")
        self.addCleanup(shutil.rmtree, elsewhere, ignore_errors=True)
        moved = shutil.move(self.path(), os.path.join(elsewhere, "moved.kdesign"))
        shutil.rmtree(self.dir)                                               # the folder it was made in, its pictures: gone
        self.forget_cache()
        back, _kept = kdesign.read(moved)
        paths = []
        library.map_paths(back, lambda p, _role, _clip: paths.append(p) or p)
        self.assertTrue(paths)
        for p in paths:
            self.assertTrue(os.path.isfile(p), p)
            self.assertTrue(os.path.abspath(p).startswith(os.path.abspath(document.cache_dir())), p)
        after = pictures(back)
        for kid in before:
            self.assertEqual(int(np.abs(before[kid].astype(int) - after[kid]).max()), 0)
        kdesign.write(os.path.join(elsewhere, "again.kdesign"), back)        # (saved again from the opened copies: the same files)
        self.assertEqual(sorted(n for n in members(os.path.join(elsewhere, "again.kdesign")) if n.startswith("assets/")),
                         sorted(n for n in members(moved) if n.startswith("assets/")))

    def test_a_picture_no_layer_uses_any_more_is_not_saved(self):
        root, _ids = full_document(self.dir)
        kdesign.write(self.path(), root)
        back, kept = kdesign.read(self.path())
        a = back["compounds"][document.first_artboard(back)]
        for c in [c for c in project.walk_clips(a["tracks"]) if c.get("name") == "photo"]:
            edit.delete_many(a, [c["id"]])
        kdesign.write(self.path(), back, kept)
        self.assertEqual([n for n in members(self.path()) if n.endswith(".png") and n.startswith("assets/")], [])

    def test_an_asset_that_is_not_what_its_name_says_is_damage(self):
        root, _ids = full_document(self.dir)
        kdesign.write(self.path(), root)
        name = next(n for n in members(self.path()) if n.endswith(".png") and n.startswith("assets/"))
        rewrite(self.path(), lambda files: files.__setitem__(name, b"not the picture"))
        self.forget_cache()
        with self.assertRaises(kdesign.Damaged):
            kdesign.read(self.path())
        self.assertFalse(os.path.exists(os.path.join(kdesign.assets_dir(), os.path.basename(name))))


class VersionTests(Base):
    def saved(self, change_manifest=None, change_doc=None, extra=None):
        root, _ids = full_document(self.dir)
        kdesign.write(self.path(), root)

        def change(files):
            for name, fn in (("manifest.json", change_manifest), ("document.json", change_doc)):
                if fn:
                    data = json.loads(files[name])
                    fn(data)
                    files[name] = json.dumps(data).encode()
            files.update(extra or {})
        rewrite(self.path(), change)
        return self.path()

    def test_a_file_needing_a_newer_reader_is_refused(self):
        path = self.saved(lambda m: m.update(version=kdesign.VERSION + 2, min_reader=kdesign.VERSION + 1, written_by="KiaseDesign 9.0"))
        with open(path, "rb") as fh:
            before = fh.read()
        with self.assertRaises(kdesign.TooNew) as caught:
            kdesign.read(path)
        text = str(caught.exception)
        self.assertIn("KiaseDesign", text)
        self.assertIn("KiaseDesign 9.0", text)
        self.assertNotIn("KiaseCut", text)
        self.assertEqual((caught.exception.version, caught.exception.min_reader), (kdesign.VERSION + 2, kdesign.VERSION + 1))
        with open(path, "rb") as fh:
            self.assertEqual(fh.read(), before)                               # nothing written

    def test_layers_needing_a_newer_kiasecut_are_refused(self):
        path = self.saved(change_doc=lambda d: d["project"].update(version=project.VERSION + 5, min_reader=project.VERSION + 5))
        with self.assertRaises(kdesign.TooNew) as caught:
            kdesign.read(path)
        self.assertIn("KiaseDesign", str(caught.exception))
        self.assertNotIn(document.cache_dir(), str(caught.exception))

    def test_a_newer_file_this_version_reads_keeps_what_it_does_not_know(self):
        font = b"\x00\x01\x00\x00 not really a font"
        font_name = f"assets/{hashlib.sha256(font).hexdigest()}.ttf"
        spare = b"a picture only the newer program's feature uses"
        spare_name = f"assets/{hashlib.sha256(spare).hexdigest()}.png"

        def manifest(m):
            m.update(version=kdesign.VERSION + 3, min_reader=kdesign.VERSION, written_by="KiaseDesign 9.0", library={"shared": True})
            m["embedded"].append({"kind": "font", "hash": font_name[7:-4], "size": len(font), "file": font_name, "family": "Some Sans"})
            m["embedded"].append({"kind": "image", "hash": spare_name[7:-4], "size": len(spare), "file": spare_name})

        def doc(d):
            d["components"] = [{"id": "cmp1", "of": "something new"}]
            d["pages"][0]["grid"] = {"size": 8}
            d["pages"][0]["artboards"][0]["auto_layout"] = {"direction": "row"}
            d["pages"][0]["artboards"][0]["layers"][1]["clips"][0]["future"] = [1, 2, 3]
            d["project"]["version"] = project.VERSION + 1                     # (newer layers an older KiaseCut may still read)
            d["project"]["new_thing"] = "kept"
        path = self.saved(manifest, doc, {font_name: font, spare_name: spare, "components/cmp1.json": b'{"a": 1}'})
        root, kept = kdesign.read(path)
        root["compounds"][document.first_artboard(root)]["name"] = "Renamed"   # (an edit, then a save)
        out = self.path("out.kdesign")
        kdesign.write(out, root, kept)
        m = json.loads(member(out, "manifest.json"))
        self.assertEqual((m["version"], m["min_reader"]), (kdesign.VERSION + 3, kdesign.VERSION))     # (not brought down)
        self.assertEqual(m["library"], {"shared": True})
        self.assertIn({"kind": "font", "hash": font_name[7:-4], "size": len(font), "file": font_name, "family": "Some Sans"}, m["embedded"])
        self.assertEqual(member(out, font_name), font)
        self.assertEqual(member(out, spare_name), spare)
        self.assertEqual(members(out)[font_name].compress_type, zipfile.ZIP_STORED)
        self.assertEqual(member(out, "components/cmp1.json"), b'{"a": 1}')
        d = json.loads(member(out, "document.json"))
        self.assertEqual(d["components"], [{"id": "cmp1", "of": "something new"}])
        self.assertEqual(d["pages"][0]["grid"], {"size": 8})
        board = d["pages"][0]["artboards"][0]
        self.assertEqual((board["name"], board["auto_layout"]), ("Renamed", {"direction": "row"}))
        self.assertEqual(board["layers"][1]["clips"][0]["future"], [1, 2, 3])
        self.assertEqual((d["project"]["version"], d["project"]["new_thing"]), (project.VERSION + 1, "kept"))
        again, kept2 = kdesign.read(out)                                       # (and once more: still all there)
        kdesign.write(out, again, kept2)
        self.assertEqual(member(out, font_name), font)
        self.assertEqual(json.loads(member(out, "document.json"))["components"], d["components"])

    def test_a_font_embedded_by_this_version_of_the_format_is_kept_too(self):
        font = b"OTTO a font"
        name = f"assets/{hashlib.sha256(font).hexdigest()}.otf"
        entry = {"kind": "font", "hash": name[7:-4], "size": len(font), "file": name}
        path = self.saved(lambda m: m["embedded"].append(entry), None, {name: font})
        root, kept = kdesign.read(path)
        kdesign.write(path, root, kept)
        self.assertEqual(member(path, name), font)
        self.assertIn(entry, json.loads(member(path, "manifest.json"))["embedded"])

    def test_what_is_not_a_kdesign_is_said_to_be_damaged(self):
        cases = {"empty": b"", "text": b"hello", "json": b'{"format": "kdesign"}'}
        for name, data in cases.items():
            with open(self.path(name), "wb") as fh:
                fh.write(data)
            with self.assertRaises(kdesign.Damaged, msg=name):
                kdesign.read(self.path(name))
        with zipfile.ZipFile(self.path("zip"), "w") as z:
            z.writestr("something.txt", "x")
        with self.assertRaises(kdesign.Damaged):
            kdesign.read(self.path("zip"))
        with zipfile.ZipFile(self.path("other"), "w") as z:
            z.writestr("manifest.json", json.dumps({"format": "sketch", "version": 1}))
        with self.assertRaises(kdesign.Damaged):
            kdesign.read(self.path("other"))
        path = self.saved(change_doc=lambda d: d.update(pages="none"))
        with self.assertRaises(kdesign.Damaged):
            kdesign.read(path)
        with self.assertRaises(OSError):
            kdesign.read(self.path("not there.kdesign"))

    def test_the_version_rule_is_kiasecuts(self):
        self.assertIsInstance(kdesign.RULE, project.Rule)
        self.assertIs(kdesign.TooNew, project.TooNew)
        m = {"version": 5, "min_reader": 1}
        self.assertEqual(project.stamp_version(dict(m), rule=kdesign.RULE)["version"], 5)
        self.assertEqual(project.stamp_version({}, rule=kdesign.RULE)["written_by"], kdesign.RULE.written_by)
        self.assertEqual(project.stamp_version({})["version"], project.VERSION)         # (KiaseCut's own, as before)
        self.assertEqual(project.versions({}), (project.VERSION, project.VERSION))
        with self.assertRaises(project.TooNew) as caught:
            project.check_readable({"version": project.VERSION + 1, "min_reader": project.VERSION + 1})
        self.assertIn("KiaseCut", str(caught.exception))


class AtomicTests(Base):
    def test_a_failure_while_writing_leaves_the_old_file_as_it_was(self):
        root, _ids = full_document(self.dir)
        kdesign.write(self.path(), root)
        with open(self.path(), "rb") as fh:
            before = fh.read()
        root["compounds"][document.first_artboard(root)]["name"] = "Changed"
        real = zipfile.ZipFile.write
        calls = []

        def failing(z, *a, **kw):
            calls.append(a)
            if len(calls) == 3:                                               # (part of the way through the assets)
                raise OSError(28, "No space left on device")
            return real(z, *a, **kw)
        with mock.patch.object(zipfile.ZipFile, "write", failing), self.assertRaises(OSError):
            kdesign.write(self.path(), root)
        with open(self.path(), "rb") as fh:
            self.assertEqual(fh.read(), before)
        self.assertEqual(sorted(os.listdir(self.dir)), ["a.kdesign", "photo.png"])     # no half-written file left beside it
        with mock.patch("os.replace", side_effect=OSError(13, "Permission denied")), self.assertRaises(OSError):
            kdesign.write(self.path(), root)
        with open(self.path(), "rb") as fh:
            self.assertEqual(fh.read(), before)
        self.assertEqual(sorted(os.listdir(self.dir)), ["a.kdesign", "photo.png"])
        self.assertEqual(kdesign.read(self.path())[0]["compounds"][document.first_artboard(root)]["name"], "畫板 1")
        kdesign.write(self.path(), root)                                      # (and then it works)
        self.assertEqual(kdesign.read(self.path())[0]["compounds"][document.first_artboard(root)]["name"], "Changed")

    def test_a_first_save_that_fails_leaves_nothing(self):
        root, _kid = document.new()
        with mock.patch("os.replace", side_effect=OSError(13, "Permission denied")), self.assertRaises(OSError):
            kdesign.write(self.path(), root)
        self.assertEqual(os.listdir(self.dir), [])


class CoreTests(unittest.TestCase):
    def test_the_format_and_the_model_load_no_widgets(self):
        code = ("import sys; from kiasedesign import document, kdesign; "
                "bad = [m for m in sys.modules if m.startswith('PySide6.') and 'Widgets' in m or m.startswith('kiasecut.ui')]; "
                "print(bad); sys.exit(1 if bad else 0)")
        done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_the_cache_is_in_the_tests_own_home(self):
        self.assertTrue(os.path.abspath(document.cache_dir()).startswith(os.path.abspath(os.environ["HOME"])))


if __name__ == "__main__":
    unittest.main()
