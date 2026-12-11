"""Long playback through the CPU renderer (render.py) keeps its memory flat: a node effect let go of every texture it drew
into. Its result's texture never went back to the pool, and moderngl frees nothing when the Python object goes - a
picture-sized texture stayed on the card every frame (16 MB a frame at 1080p: tools/stress.py's 30-minute playback was
OOM-killed at 5.3 GB within three minutes, while the process's RSS stayed at 500 MB - the driver's buffers are shared
memory, counted by the systemd scope and in nobody's RSS)."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import edit, fx, nodegraph as ng, project, render  # noqa: E402
import stresskit as sk  # noqa: E402

APP = QApplication.instance() or QApplication([])
W, H = 640, 360
FRAMES = 200


def rss_mb():
    try:
        with open("/proc/self/statm") as fh:
            return int(fh.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 2 ** 20
    except (OSError, ValueError, AttributeError):
        return None


def graph_project():
    """A clip with a node effect of three filters (blur, invert, swirl: what the stress test's video has)."""
    p = project.new(W, H, 30)
    c = sk.shape("c1", w=300.0, h=200.0)
    c["duration_us"] = 20 * sk.S
    c["transform"]["rotation"] = {"keys": [[0, 0.0, 0, 0, 0, 0], [20 * sk.S, 360.0, 0, 0, 0, 0]]}
    p["tracks"] = [{"id": "t0", "kind": "video", "name": "V", "clips": [c]}]
    project.refresh_duration(p)
    p = project.link(p)
    e = edit.add_effect(p, "c1", fx.GRAPH)
    prev = "input"
    for i, ref in enumerate(("builtin:blur", "builtin:invert", "builtin:swirl")):
        nid = edit.add_graph_node(p, "c1", e["id"], {"type": ng.FILTER, "ref": ref}, i * 200.0, 0)
        edit.connect_graph(p, "c1", e["id"], prev, nid, "src")
        prev = nid
    edit.connect_graph(p, "c1", e["id"], prev, "output", "src")
    return p


class CpuRenderMemoryTests(unittest.TestCase):
    def setUp(self):
        self.r = render.Renderer()
        eng = self.r.engine()
        if eng is None or not hasattr(eng.ctx, "texture"):
            self.skipTest("needs OpenGL 3.3 (moderngl) for node effects")
        self.made = []
        real = eng.ctx.texture

        def texture(*a, **k):                 # (every texture made on the engine's context, to see which are let go of)
            t = real(*a, **k)
            self.made.append(t)
            return t
        eng.ctx.texture = texture
        self.addCleanup(lambda: vars(eng.ctx).pop("texture", None))
        self.p = graph_project()

    def alive(self):
        return sum(1 for t in self.made if type(t.mglo).__name__ != "InvalidObject")

    def test_node_effect_lets_go_of_its_textures_frame_after_frame(self):
        self.r.render(self.p, 0, W, H)
        first = self.alive()
        for f in range(1, 30):
            self.r.render(self.p, f, W, H)
        self.assertEqual(self.r.errors, [])
        self.assertGreater(len(self.made), 30)           # (the effect did run: a texture or more a frame)
        self.assertLessEqual(self.alive(), first, "textures left on the card grow with the frames drawn")

    def test_memory_stays_flat_over_a_few_hundred_frames(self):
        for f in range(20):                              # (caches, shaders, Python's own pools fill first)
            self.r.render(self.p, f, W, H)
        start = rss_mb()
        if start is None:
            self.skipTest("no /proc/self/statm")
        for f in range(20, 20 + FRAMES):
            self.r.render(self.p, f, W, H)
        grown = rss_mb() - start
        # one 640 x 360 half-float texture lost a frame is 1.8 MB: 360 MB over these frames with a software OpenGL (CI's
        # llvmpipe keeps textures in the process); on a real card it is in the driver's memory and only alive() sees it
        self.assertLess(grown, 60, f"RSS grew {grown:.0f} MB over {FRAMES} frames")
        self.assertLessEqual(self.alive(), 8)


if __name__ == "__main__":
    unittest.main()
