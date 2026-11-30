"""The Blender Glare's 光散到透明區域: on for a new one, off for one saved before it was there (project, VFX Node, Library
preset and compound), and what it draws: over clear parts the light shows as over a black part of the picture, over opaque
parts nothing changes."""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402

from kiasecut import edit, fx, nodegraph as ng, project, userlib  # noqa: E402

GLARE = "builtin:blender_glare"
TYPES = ("Bloom", "Ghosts", "Streaks", "Fog Glow", "Simple Star", "Sun Beams")

try:
    _ENGINE = fx.Engine()
except Exception:                                    # no OpenGL 3.3 / moderngl here
    _ENGINE = None


def base():
    p = project.new(320, 180, 30)
    edit.add_text(p, 0, "HHHH")
    return p, next(c for t in p["tracks"] for c in t["clips"])


def graph_effect(inside_group=False):
    """A node effect with a Glare (in a node group when asked), and the Glare's node id as the parameters name it."""
    g = ng.new_graph()
    nid = ng.add_node(g, {"type": ng.FILTER, "ref": GLARE})
    ng.connect(g, "input", nid, "src")
    ng.connect(g, nid, "output", "src")
    e = ng.new_effect("e9", g)
    return e, nid


def as_saved_before(p):
    """p as the program before the setting would have stored it: version 7 and no "spill" anywhere."""
    raw = json.loads(project.dumps(p))
    raw["version"] = 7

    def strip(d):
        if isinstance(d, dict):
            for k in [k for k in d if k == "spill" or k.endswith(".spill")]:
                del d[k]
            for v in d.values():
                strip(v)
        elif isinstance(d, list):
            for v in d:
                strip(v)
    strip(raw)
    return raw


class OldGlaresStayAsTheyWere(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def load(self, raw):
        path = os.path.join(self.dir, "old.kcut")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(raw, fh)
        return project.load(path)

    def test_a_new_one_has_it_on(self):
        p, c = base()
        self.assertTrue(edit.put_effect(p, c["id"], GLARE)["params"]["spill"])
        e, nid = graph_effect()
        self.assertTrue(e["params"][ng.param_key(nid, "spill")])
        e = edit.put_effect(p, c["id"], fx.GRAPH)
        made = edit.add_graph_node(p, c["id"], e["id"], {"type": ng.FILTER, "ref": GLARE})
        self.assertIs(e["params"][ng.param_key(made, "spill")], True)

    def test_an_old_project(self):
        p, c = base()
        edit.put_effect(p, c["id"], GLARE)
        node, nid = graph_effect()
        c["effects"].append(node)
        other = edit.put_effect(p, c["id"], "builtin:blur")
        got = self.load(as_saved_before(p))
        effects = next(c for t in got["tracks"] for c in t["clips"])["effects"]
        self.assertIs(effects[0]["params"]["spill"], False)
        self.assertIs(effects[1]["params"][ng.param_key(nid, "spill")], False)
        self.assertNotIn("spill", effects[2]["params"])
        self.assertEqual(effects[2]["filter"], other["filter"])
        self.assertEqual(got["version"], project.VERSION)

    def test_an_old_shared_vfx_node(self):
        p, c = base()
        node, nid = graph_effect()
        vid = edit.new_vfx_node(p, graph=node["graph"])
        edit.add_vfx_effect(p, c["id"], vid)
        got = self.load(as_saved_before(p))
        e = next(c for t in got["tracks"] for c in t["clips"])["effects"][0]
        key = ng.param_key(nid, "spill")
        self.assertIs(e["params"][key], False)
        self.assertIs(got["vfx_nodes"][vid]["params"][key], False)       # (what a new use of that old node starts with)

    def test_saved_again_it_keeps_what_was_chosen(self):
        p, c = base()
        edit.put_effect(p, c["id"], GLARE)
        path = os.path.join(self.dir, "new.kcut")
        project.save(p, path)
        got = project.load(path)
        self.assertIs(next(c for t in got["tracks"] for c in t["clips"])["effects"][0]["params"]["spill"], True)

    def test_a_library_preset(self):
        p, c = base()
        e = edit.put_effect(p, c["id"], GLARE)
        node, nid = graph_effect()
        new = userlib.save_preset(self.dir, "new", [e, node])
        got = userlib.load_preset(new)
        self.assertIs(got[0]["params"]["spill"], True)
        self.assertIs(got[1]["params"][ng.param_key(nid, "spill")], True)
        with open(new, encoding="utf-8") as fh:
            pack = json.load(fh)
        del pack["version"], pack["effects"][0]["params"]["spill"], pack["effects"][1]["params"][ng.param_key(nid, "spill")]
        old = os.path.join(self.dir, "old.kcfx")
        with open(old, "w", encoding="utf-8") as fh:
            json.dump(pack, fh)
        got = userlib.load_preset(old)
        self.assertIs(got[0]["params"]["spill"], False)
        self.assertIs(got[1]["params"][ng.param_key(nid, "spill")], False)

    def test_a_library_compound(self):
        p, c = base()
        edit.put_effect(p, c["id"], GLARE)
        edit.make_group(p, p, [c["id"]])                                   # (a compound with a group inside it)
        group = next(c for t in p["tracks"] for c in t["clips"])
        clip = edit.make_compound(p, p, [group["id"]])
        new = userlib.save_compound(os.path.join(self.dir, "lib"), self.dir, "new", p, clip["compound_id"])

        def glares(pack):
            return [e for comp in pack["compounds"].values() for t in comp["tracks"] for k in t["clips"]
                    for e in k.get("effects") or () if e["filter"] == GLARE]

        def stored(path):
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)
        found = glares(userlib.load_compound(new))
        self.assertEqual([e["params"]["spill"] for e in found], [True])
        pack = stored(new)
        del pack["version"]
        for e in glares(pack):
            del e["params"]["spill"]
        old = os.path.join(self.dir, "old.kccomp")
        with open(old, "w", encoding="utf-8") as fh:
            json.dump(pack, fh)
        self.assertEqual([e["params"]["spill"] for e in glares(userlib.load_compound(old))], [False])


@unittest.skipUnless(_ENGINE, "needs OpenGL 3.3")
class WhatItDraws(unittest.TestCase):
    W, H = 320, 180

    def picture(self, opaque):
        """A white disc on black, or the same disc cut out."""
        yy, xx = np.mgrid[0:self.H, 0:self.W]
        disc = (np.hypot(xx - 160, yy - 90) <= 20).astype(np.uint8) * 255
        a = np.stack([disc] * 4, axis=2)
        if opaque:
            a[..., 3] = 255
        return a

    def run_glare(self, rgba, kind, spill, output=0, quality="高"):
        d = fx.get(GLARE)
        values = {q.name: fx.uniform_value(q, q.default, 0) for q in d.params}
        values.update(type=TYPES.index(kind), quality=("高", "中", "低").index(quality), threshold=0.3, spill=spill)
        e = _ENGINE
        with e.ctx:
            src = e.ctx.texture((self.W, self.H), 4, rgba.tobytes())
            dst = e.ctx.texture((self.W, self.H), 4)
            fbo = e.ctx.framebuffer(color_attachments=[dst])
            try:
                src.repeat_x = src.repeat_y = False
                e.run_tex(d, values, src, self.W, self.H, dest=(dst, fbo), output=output)
                return np.frombuffer(fbo.read(components=4), np.uint8).reshape(self.H, self.W, 4).astype(int)
            finally:
                for o in (fbo, dst, src):
                    o.release()

    def test_over_opaque_parts_nothing_changes(self):
        for kind in TYPES:
            for output in (0, 2):
                off = self.run_glare(self.picture(True), kind, False, output)
                on = self.run_glare(self.picture(True), kind, True, output)
                np.testing.assert_array_equal(on, off, err_msg=f"{kind} output {output}")

    def test_over_clear_parts_the_light_shows_as_over_black(self):
        yy, xx = np.mgrid[0:self.H, 0:self.W]
        away = np.hypot(xx - 160, yy - 90) > 23                    # (not the disc's soft rim)
        for kind in TYPES:
            black = self.run_glare(self.picture(True), kind, True)[..., :3][away]
            on = self.run_glare(self.picture(False), kind, True)
            off = self.run_glare(self.picture(False), kind, False)
            # (premultiplied: over a black layer under it, what shows is the colour itself)
            self.assertLessEqual(np.abs(on[..., :3][away] - black).max(), 2, kind)
            self.assertTrue((on[..., :3] <= on[..., 3:]).all(), kind)
            self.assertGreater(on[..., 3][away].sum(), off[..., 3][away].sum(), kind)

    def test_the_light_alone_too(self):
        black = self.run_glare(self.picture(True), "Bloom", True, 0)
        alone = self.run_glare(self.picture(False), "Bloom", True, 1)
        yy, xx = np.mgrid[0:self.H, 0:self.W]
        away = np.hypot(xx - 160, yy - 90) > 23
        self.assertLessEqual(np.abs(alone[..., :3][away] - black[..., :3][away]).max(), 2)
        self.assertTrue((alone[..., :3] <= alone[..., 3:]).all())


if __name__ == "__main__":
    unittest.main()
