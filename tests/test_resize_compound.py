"""解析度… (edit.resize_compound): a compound changed to another size looks the same - its content scaled as a whole and kept in
the middle (what the new proportions leave over is empty) - whatever its clips are: text (px of a 1080-high canvas), a picture
(fitted into the canvas), a shape (canvas px), one bound to another (父子綁定), keyframes."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PySide6.QtGui import QColor, QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import assets, edit, project, render, thumbnail  # noqa: E402
from test_edit import S, clip  # noqa: E402

APP = QApplication.instance() or QApplication([])


def picture_file():
    im = QImage(100, 50, QImage.Format_RGB32)
    im.fill(QColor("#d03030"))
    for x in range(50, 100):
        for y in range(50):
            im.setPixelColor(x, y, QColor("#3050e0"))
    path = os.path.join(tempfile.mkdtemp(), "pic.png")
    im.save(path)
    return path


def scene():
    """A 640 x 360 project with a compound of its size holding a picture, a shape bound to it, a text with keyframes."""
    p = project.new(640, 360, 30.0)
    pic = clip("p", 0, 2 * S)
    pic.update(type="image", media={"path": picture_file(), "width": 100, "height": 50})
    pic["transform"].update(x=0.2, y=-0.1, scale=0.5, rotation=10.0, radius_tl=40.0)
    box = clip("b", 0, 2 * S)
    a = assets.make(assets.get("shape.rect"), "#30d050", "", 640, 360)
    a.update(w=80, h=40)
    box["asset"], box["media"] = a, {"path": "/none.svg", "width": 80, "height": 40}
    box["transform"].update(x=-0.5, y=0.4, pivot_x=0.05)
    p["tracks"] = [{"id": "t0", "kind": "video", "name": "V1", "clips": [pic]},
                   {"id": "t1", "kind": "video", "name": "V2", "clips": [box]}]
    project.link(p)
    edit.set_parent(p, "b", "p")
    t = edit.add_text(p, 0, "Hi", 2 * S)
    t["transform"].update(x=-0.3, y={"keys": [[0, 0.3, -0.1, 0.0, 0.1, 0.0], [S, -0.2, -0.1, 0.0, 0.1, 0.0]]},
                          shadow_on=True, shadow_x=8.0)
    c = edit.make_compound(p, p, ["p", "b", t["id"]])
    return p, c["compound_id"]


def draw(p, kid, w, h, frame=10):
    view = thumbnail.compound_view(p, p["compounds"][kid])
    img = render.Renderer().render(view, frame, w, h).convertToFormat(QImage.Format_RGB888)
    return np.frombuffer(img.constBits(), np.uint8).reshape(h, img.bytesPerLine())[:, :w * 3].reshape(h, w, 3).astype(int)


class ResizeTests(unittest.TestCase):
    def check(self, size, out, part):
        p, kid = scene()
        before = draw(p, kid, 320, 180)
        self.assertGreater(before.max(), 100)                        # (something is drawn)
        edit.resize_compound(p, kid, size)
        self.assertEqual((p["compounds"][kid]["width"], p["compounds"][kid]["height"]), size)
        after = draw(p, kid, *out)
        y0, x0 = part
        got = after[y0:y0 + 180, x0:x0 + 320]
        diff = np.abs(got - before)
        self.assertLess(diff.mean(), 1.5, size)
        self.assertLess(np.percentile(diff, 99.5), 60, size)          # (an edge a pixel off here and there)
        rest = after.copy()
        rest[y0:y0 + 180, x0:x0 + 320] = 0
        self.assertLess(rest.max(), 8, size)                         # nothing outside it: the content kept its proportions

    def test_same_proportions_bigger(self):
        self.check((1280, 720), (320, 180), (0, 0))

    def test_square(self):
        self.check((360, 360), (320, 320), (70, 0))

    def test_wider(self):
        self.check((1280, 360), (640, 180), (0, 160))

    def test_same_proportions_changes_no_number(self):
        p, kid = scene()
        before = [dict(c.get("transform") or {}) for c in project.walk_clips(p["compounds"][kid]["tracks"])]
        edit.resize_compound(p, kid, (1920, 1080))
        after = [dict(c.get("transform") or {}) for c in project.walk_clips(p["compounds"][kid]["tracks"])]
        for b, a in zip(before, after):
            for k in ("x", "y", "pivot_x", "radius_tl"):
                self.assertEqual(a.get(k), b.get(k))

    def test_clip_showing_it_and_mask_take_new_proportions(self):
        p, kid = scene()
        other = clip("m", 0, 2 * S)
        other.update(type="image", media={"path": "/x.png", "width": 640, "height": 360})
        p["tracks"].append({"id": "t9", "kind": "video", "name": "V9", "clips": [other]})
        project.link(p)
        edit.set_mask(p, "m", "compound")
        m = other["mask"]
        edit.set_mask_compound(p, "m", kid, p["compounds"][kid])
        self.assertEqual((m["w"], m["h"]), (1.0, 1.0))
        edit.resize_compound(p, kid, (360, 360))
        self.assertEqual((m["w"], m["h"]), (0.5625, 1.0))

    def test_not_for_timelines_or_groups(self):
        p, _kid = scene()
        with self.assertRaises(edit.EditError):
            edit.resize_compound(p, "tl1", (100, 100))
        p["tracks"].append({"id": "tg", "kind": "video", "name": "V", "clips": [clip("g1", 0, S)]})
        project.link(p)
        g = edit.make_group(p, p, ["g1"])
        with self.assertRaises(edit.EditError):
            edit.resize_compound(p, g["compound_id"], (100, 100))


if __name__ == "__main__":
    unittest.main()
