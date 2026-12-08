"""相機跟隨: a path that stands in depth takes its followers along it in 3D; a 相機 object on a path with ↻ 跟隨旋轉 looks the way it goes;
對準物件 keeps a camera looking at an object wherever it goes (pathfollow.resolve)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import camera, curves, edit, pathfollow  # noqa: E402
from test_path_follow import scene, US  # noqa: E402

APP = QApplication.instance() or QApplication([])
S = 540.0                                       # (half the height of the 1080 canvas: a unit of y and z)


def cam_clip(p):
    """Turn the follower of test_path_follow's scene into a 相機 object."""
    f = p["tracks"][0]["clips"][0]
    f["camera"] = {"fov": 40.0, "aperture": 0.0}
    f["asset"] = {"family": "empty", "w": 100, "h": 100}
    return f


def placed(view, cid):
    return next(c for t in view["tracks"] for c in t["clips"] if c["id"] == cid)


class PathInSpace(unittest.TestCase):
    def test_a_path_back_in_depth_takes_the_follower_there(self):
        p, f, path = scene()
        edit.set_path_follow(p, "fol", "path")
        path["transform"]["z"] = 1.0
        f["transform"]["path_progress"] = 0.5
        tf = placed(pathfollow.resolved(p), "fol")["transform"]
        self.assertAlmostEqual(tf["x"], 0.0, 3)
        self.assertAlmostEqual(tf["z"], 1.0, 3)

    def test_a_path_turned_away_goes_into_depth(self):
        p, f, path = scene()
        edit.set_path_follow(p, "fol", "path")
        path["transform"]["rot_y"] = 90.0                       # (its right end goes away from the camera)
        f["transform"]["path_progress"] = 1.0
        tf = placed(pathfollow.resolved(p), "fol")["transform"]
        self.assertAlmostEqual(tf["x"], 0.0, 2)
        self.assertAlmostEqual(tf["z"], 500.0 / S, 2)
        f["transform"]["path_progress"] = 0.0
        self.assertAlmostEqual(placed(pathfollow.resolved(p), "fol")["transform"]["z"], -500.0 / S, 2)

    def test_a_flat_path_still_moves_only_in_the_plane(self):
        p, f, path = scene()
        edit.set_path_follow(p, "fol", "path")
        f["transform"]["path_progress"] = 0.25
        tf = placed(pathfollow.resolved(p), "fol")["transform"]
        self.assertAlmostEqual(960 + tf["x"] * 960, 710, delta=0.5)
        self.assertNotIn("z", {k for k, v in tf.items() if v})


class CameraOnPath(unittest.TestCase):
    def test_it_goes_on_the_path_and_faces_the_way_it_goes(self):
        p, f, path = scene()
        cam_clip(p)
        edit.set_path_follow(p, "fol", "path")
        self.assertEqual(f["transform"]["z"], 0.0)              # (on the path itself)
        f["transform"]["path_rotate"] = True
        f["transform"]["path_progress"] = {"keys": [[0, 0.0, 0.0, 0.0, 0.0, 0.0], [4 * US, 1.0, 0.0, 0.0, 0.0, 0.0]]}
        c = placed(pathfollow.resolved(p), "fol")
        at = 2 * US
        x, tx = curves.value(c["transform"]["x"], at), curves.value(c["camera"]["tx"], at)
        self.assertGreater(tx, x)                               # (the path runs to the right: it looks right)
        self.assertAlmostEqual(curves.value(c["camera"]["ty"], at), curves.value(c["transform"]["y"], at), 3)
        cam = camera.from_clip(c, at)
        self.assertNotIn("rot_y", cam)                          # (it has a target now: not turned by its angles)
        p2, f2, _ = scene()
        cam_clip(p2)
        edit.set_path_follow(p2, "fol", "path")
        self.assertNotIn("tx", placed(pathfollow.resolved(p2), "fol")["camera"])     # (without ↻: the camera keeps its own aim)

    def test_backwards_it_faces_the_other_way(self):
        p, f, path = scene()
        cam_clip(p)
        edit.set_path_follow(p, "fol", "path")
        f["transform"].update(path_rotate=True, path_reverse=True, path_progress=0.5)
        c = placed(pathfollow.resolved(p), "fol")
        self.assertLess(c["camera"]["tx"], c["transform"]["x"])


class LookAt(unittest.TestCase):
    def test_the_target_is_the_object_wherever_it_goes(self):
        p, f, other = scene()
        cam_clip(p)
        other["transform"].update(x=0.5, y=-0.25, z=1.5)
        edit.set_camera_look_at(p, "fol", "path")
        self.assertTrue(pathfollow.is_follower(f))
        c = placed(pathfollow.resolved(p), "fol")
        self.assertEqual((c["camera"]["tx"], c["camera"]["ty"], c["camera"]["tz"]), (0.5, -0.25, 1.5))
        self.assertNotIn("look_at", c["camera"])
        self.assertEqual(f["camera"]["look_at"], "path")                     # (the project keeps it)
        other["start_us"] = 1 * US                                            # (its own time runs a second behind the camera's)
        other["transform"]["x"] = {"keys": [[0, 0.0, 0.0, 0.0, 0.0, 0.0], [2 * US, 1.0, 0.0, 0.0, 0.0, 0.0]]}
        c = placed(pathfollow.resolved(p), "fol")
        self.assertAlmostEqual(curves.value(c["camera"]["tx"], 2 * US), 0.5, 2)

    def test_it_wins_over_facing_the_path_and_can_stop(self):
        p, f, other = scene()
        cam_clip(p)
        edit.set_path_follow(p, "fol", "path")
        f["transform"].update(path_rotate=True, path_progress=0.5)
        other["transform"]["z"] = 3.0
        edit.set_camera_look_at(p, "fol", "path")
        c = placed(pathfollow.resolved(p), "fol")
        self.assertEqual(c["camera"]["tz"], 3.0)
        edit.set_camera_look_at(p, "fol", None)
        self.assertNotIn("look_at", f["camera"])

    def test_only_a_camera_and_not_itself(self):
        p, f, other = scene()
        with self.assertRaises(edit.EditError):
            edit.set_camera_look_at(p, "fol", "path")                        # (not a camera)
        cam_clip(p)
        with self.assertRaises(edit.EditError):
            edit.set_camera_look_at(p, "fol", "fol")


if __name__ == "__main__":
    unittest.main()
