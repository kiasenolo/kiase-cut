"""批量匯出靜態片段: each still clip's own picture, on its canvas, named after it."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import assets, edit, gpu, renderexport  # noqa: E402
from test_edit import proj  # noqa: E402

APP = QApplication.instance() or QApplication([])


class StillBatchTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.was = gpu.enabled
        gpu.enabled = False
        p = proj()
        p["tracks"][0]["clips"] = p["tracks"][0]["clips"][:1]
        params = assets.make(assets.get("shape.rect"), "#ff0000", "", 1920, 1080)
        edit.replace_media(p, "c1", assets.item(params, "/nowhere.svg"), params)   # a 400 px red square
        self.p = p
        self.c = edit.make_compound(p, p, ["c1"], 0, True)

    def tearDown(self):
        gpu.enabled = self.was
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_the_pictures_not_the_clips_placing(self):
        self.c.setdefault("transform", {})["x"] = 5.0             # moved off the timeline's canvas
        comp = self.c["compound"]
        for clip in (self.c, None):                               # from the timeline, from the compound list
            view, t = renderexport.static_view(self.p, comp, clip)
            out = os.path.join(self.dir, "a.png")
            self.assertEqual(renderexport.still(view, t, (960, 540), out), [])
            im = QImage(out)
            self.assertEqual(im.pixelColor(480, 270).name(), "#ff0000")
            self.assertEqual(im.pixelColor(10, 10).alpha(), 0)

    def test_names(self):
        self.assertEqual(renderexport.still_names(["a", "A", "a 2", "x/y:z", "a"]),
                         ["a", "A 2", "a 2 2", "x_y_z", "a 3"])


if __name__ == "__main__":
    unittest.main()
