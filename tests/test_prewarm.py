import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))          # (test_compound_mask's Scene)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from kiasecut import fx, nodegraph, prewarm  # noqa: E402


def wait_for(cond, timeout=60.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


def finished(p):
    return not any(p.queues) and p.total == 0


class Jobs(unittest.TestCase):
    def test_builtins_cover_every_filter_file_but_the_template(self):
        jobs = prewarm.builtin_jobs()
        refs = [j["ref"] for j in jobs if not j["variants"]]
        self.assertEqual(len(refs), len(set(refs)))
        files = [f for _d, _s, names in os.walk(fx.PKG) for f in names if f.endswith(".glsl") and not f.startswith("_template")]
        self.assertEqual(len(refs), len(files))
        self.assertLess(refs.index("builtin:nodes/value"), refs.index("builtin:blur"))
        with_bakes = [ref for ref in refs if fx.get(ref).bakes]
        self.assertEqual([j["ref"] for j in jobs if j["variants"]], with_bakes)
        self.assertTrue(all(j["variants"] for j in jobs[len(refs):]))                 # (last of all)

    def test_baked_settings_one_change_at_a_time_and_the_texts_the_engine_makes(self):
        for ref in ("builtin:blender_glare", "builtin:nodes/tex_voronoi"):
            d = fx.get(ref)
            default = fx.baked_values(d, {})
            self.assertEqual([f for f, _v in prewarm.sources(prewarm.job(ref))], [fx.shader_source(d, (), default)])
            by = {p.name: p for p in d.params}
            others = sum((len(by[n].items) if by[n].type == "menu" else 2) - 1 for n in d.bakes)
            texts = [f for f, _v in prewarm.sources(prewarm.job(ref, variants=True))]
            self.assertEqual((len(texts), len(set(texts))), (others, others))
            self.assertNotIn(fx.shader_source(d, (), default), texts)
            changed = ((default[0][0], default[0][1] + 1),) + default[1:]
            self.assertIn(fx.shader_source(d, (), changed), texts)

    def test_particles_give_both_programs(self):
        got = prewarm.sources(prewarm.job("builtin:confetti"))
        self.assertEqual(len(got), 2)
        self.assertIsNone(got[0][1])
        self.assertIn("VERTEX_STAGE", got[1][1])

    def test_a_broken_or_missing_user_filter_is_an_error_not_a_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = os.path.join(tmp, "bad.glsl")
            with open(bad, "w") as fh:
                fh.write("// @param x nonsense 1\n")
            for ref in (bad, os.path.join(tmp, "gone.glsl")):
                with self.assertRaises(fx.FilterError):
                    prewarm.sources(prewarm.job(ref))

    def test_an_edited_file_is_another_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "a.glsl")
            shutil.copyfile(fx.TEMPLATE_PATH, path)
            before = prewarm.key_of(prewarm.job(path))
            with open(path, "a") as fh:
                fh.write("\n// more\n")
            self.assertNotEqual(before, prewarm.key_of(prewarm.job(path)))

    def test_switched_off(self):
        for env in ({"MESA_SHADER_CACHE_DISABLE": "true"}, {"__GL_SHADER_DISK_CACHE": "0"}, {"KIASECUT_PREWARM": "0"},
                    {"KIASECUT_GLES": "1"}):
            with mock.patch.dict(os.environ, env):
                self.assertFalse(prewarm.allowed(), env)
        with mock.patch.object(sys, "platform", "android"):
            self.assertFalse(prewarm.allowed())


class Queue(unittest.TestCase):
    def queued(self, p):
        return [[j["ref"] for j in q] for q in p.queues]

    def test_the_projects_jobs_come_first_and_nothing_twice(self):
        p = prewarm.Prewarm(delay=3600)
        self.addCleanup(p.stop)
        p._add(2, [prewarm.job("builtin:blur"), prewarm.job("builtin:glow")])
        p._add(1, [prewarm.job("builtin:crt")])
        p._add(0, [prewarm.job("builtin:glow"), prewarm.job("builtin:glow")], first=True)
        p._add(2, [prewarm.job("builtin:blur")])
        self.assertEqual(self.queued(p), [["builtin:glow"], ["builtin:crt"], ["builtin:blur"]])
        self.assertEqual(p.total, 3)
        p._add(0, [prewarm.job("builtin:blur")], first=True)          # (another project, opened later: ahead of the one before)
        self.assertEqual(self.queued(p)[0], ["builtin:blur", "builtin:glow"])
        self.assertEqual(p.total, 3)

    def test_nothing_is_started_while_busy_and_stop_is_quick(self):
        p = prewarm.Prewarm(busy=lambda: True, delay=0)
        with mock.patch.object(prewarm.subprocess, "Popen", side_effect=AssertionError("started")):
            p._add(2, [prewarm.job("builtin:blur")])
            time.sleep(0.6)
            began = time.monotonic()
            p.stop()
        self.assertLess(time.monotonic() - began, 1.0)
        self.assertFalse(p.thread.is_alive())
        self.assertIsNone(p.progress())

    def test_a_process_that_cannot_start_ends_it_quietly(self):
        p = prewarm.Prewarm(delay=0)
        self.addCleanup(p.stop)
        with mock.patch.object(prewarm.subprocess, "Popen", side_effect=OSError("no")):
            p._add(2, [prewarm.job("builtin:blur")])
            self.assertTrue(wait_for(lambda: not p.thread.is_alive(), 10))
        self.assertTrue(p.given_up)
        self.assertIsNone(p.progress())


try:
    fx.make_context()[1].release()
    HAVE_GL = fx.missing() is None
except fx.FilterError:
    HAVE_GL = False


@unittest.skipUnless(HAVE_GL, "no OpenGL")
class Process(unittest.TestCase):
    def test_compiles_goes_on_past_a_broken_filter_and_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = os.path.join(tmp, "bad.glsl")
            with open(bad, "w") as fh:
                fh.write("vec4 effect(vec2 uv) { return nothing(uv); }\n")
            p = prewarm.Prewarm(delay=0)
            self.addCleanup(p.stop)
            p._add(2, [prewarm.job(bad), prewarm.job("builtin:snow"), prewarm.job(os.path.join(tmp, "gone.glsl"))])
            self.assertTrue(wait_for(lambda: finished(p)), (p.total, p.done, p.given_up))
            self.assertEqual(p.failed, 2)
            self.assertEqual(p.restarts, 0)
            self.assertTrue(wait_for(lambda: p.proc is None, 15))

    def test_another_card_than_the_previews_ends_it(self):
        p = prewarm.Prewarm(card=lambda: "some other card", delay=0)
        self.addCleanup(p.stop)
        p._add(2, [prewarm.job("builtin:blur")])
        self.assertTrue(wait_for(lambda: p.given_up and not p.thread.is_alive()))

    def test_a_process_that_dies_is_started_again(self):
        p = prewarm.Prewarm(delay=0)
        self.addCleanup(p.stop)
        real, killed = p._start, []

        def start_and_kill():
            real()
            if not killed:
                killed.append(p.proc)
                p.proc.kill()
                p.proc.wait()
        p._start = start_and_kill
        p._add(2, [prewarm.job("builtin:blur"), prewarm.job("builtin:crt")])
        self.assertTrue(wait_for(lambda: finished(p)), (p.total, p.done, p.given_up))
        self.assertEqual((p.restarts, p.failed), (1, 1))

    def test_stop_while_compiling(self):
        p = prewarm.Prewarm(delay=0)
        p._add(2, prewarm.builtin_jobs())
        self.assertTrue(wait_for(lambda: p.done >= 1))
        proc = p.proc
        began = time.monotonic()
        p.stop()
        self.assertLess(time.monotonic() - began, 3.0)
        self.assertFalse(p.thread.is_alive())
        self.assertIsNotNone(proc.poll())


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(HAVE_GL, "no OpenGL")
class SameTextAsTheRenderer(unittest.TestCase):
    """What a project's jobs compile is, text for text, what the renderer compiles when it draws it."""

    def test_pictures_read_by_parameters_baked_settings_and_node_effects(self):
        from PySide6.QtWidgets import QApplication
        from test_compound_mask import Scene
        from kiasecut import fuse, glrender
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            scene = Scene(tmp)
            view = scene.view()
            picture = {"kind": "image", "image": scene.alpha, "img_w": 160, "img_h": 90,
                       "cx": 0.0, "cy": 0.0, "w": 1.0, "h": 1.0, "rotation": 0.0}
            graph = nodegraph.new_graph()
            for nid, ref in (("blur", "builtin:blur"), ("level", "builtin:nodes/value")):
                graph["nodes"][nid] = {"type": nodegraph.FILTER, "ref": ref, "x": 0.0, "y": 0.0}
            number = next(p.name for p in fx.get("builtin:blur").params if p.type == "float")
            graph["links"] = [{"from": "input", "to": "blur", "socket": "src"},
                              {"from": "level", "to": "blur", "socket": nodegraph.PARAM + number},
                              {"from": "blur", "to": "output", "socket": "src"}]
            view["tracks"][0]["clips"][0]["effects"] = [
                {"id": "e1", "filter": "builtin:exposure", "params": {},
                 "sources": {next(p.name for p in fx.get("builtin:exposure").params if p.type == "float"): picture}},
                {"id": "e2", "filter": "builtin:blender_glare", "params": {"type": "Ghosts"}},
                {"id": "e3", "filter": fx.GRAPH, "params": {}, "graph": graph}]
            made = []
            real = fx.Engine._program

            def spy(engine, d, sampled=(), baked=()):
                if (d.key(), sampled, baked) not in engine.programs:
                    made.append((d.ref, sampled, fx.shader_source(d, sampled, baked)))
                return real(engine, d, sampled, baked)
            with mock.patch.object(fx.Engine, "_program", spy), mock.patch.object(fuse, "enabled", False):
                renderer = glrender.GLRenderer()
                renderer.render(view, 0, 160, 90)
                self.assertEqual(renderer.errors, [])
                renderer.gl.ctx.release()
            as_project = {"compounds": {"tl1": {"tracks": view["tracks"]}}}
            ahead = {fragment for j in prewarm.project_jobs(as_project) for fragment, _v in prewarm.sources(j)}
            self.assertEqual(sorted({ref for ref, sampled, _t in made if sampled}), ["builtin:blur", "builtin:exposure"])
            self.assertIn("builtin:blender_glare", [ref for ref, _s, _t in made])
            self.assertEqual([ref for ref, _s, text in made if text not in ahead], [])
