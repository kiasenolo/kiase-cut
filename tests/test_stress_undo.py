"""壓力測試 - 復原／重做風暴: hundreds of random edits (seeded: the seed is printed; KIASECUT_STRESS_SEED=<n> runs it again) on a
timeline with groups and boolean groups - move, trim, split, delete, ripple delete, duplicate, copy / paste, group, ungroup,
in / out of groups, booleans, speed, effects, texts, masks, tracks, markers - each one step of edit.History as the main window
makes it. Then undo all: the project is exactly the first one, and its picture too; redo all: exactly the last one. A refused
edit (EditError) leaves nothing behind. Also: the history's limit, merged steps, and an edit that raises half-way."""
import copy
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import edit, fx, project, render  # noqa: E402
import stresskit as sk  # noqa: E402

APP = QApplication.instance() or QApplication([])
S = sk.S
STEPS = int(os.environ.get("KIASECUT_STRESS_STEPS", "150"))
RUNS = int(os.environ.get("KIASECUT_STRESS_RUNS", "3"))


def timeline(rng):
    """A few tracks of shapes, paths, texts and pictures spread over 20 s, two of them grouped, one group a boolean."""
    tracks = []
    n = 0
    for ti in range(4):
        clips, at = [], 0
        for _ in range(rng.randint(2, 5)):
            c = sk.operand(rng, f"c{n}") if rng.random() < 0.8 else sk.base(f"c{n}", media={"path": "/x.png", "width": 640, "height": 480})
            n += 1
            at += rng.randrange(0, 2 * S)
            c["start_us"], c["duration_us"] = at, rng.randrange(S // 2, 4 * S)
            at += c["duration_us"]
            clips.append(c)
        tracks.append({"id": f"t{ti}", "kind": "video", "name": f"v{ti}", "clips": clips})
    tracks.append({"id": "ta", "kind": "audio", "name": "a", "clips": [
        {"id": "snd", "type": "audio", "name": "s", "start_us": 0, "duration_us": 5 * S, "source_start_us": 0,
         "media": {"path": "/x.mp3", "duration_us": 60 * S}, "volume": 1.0}]})
    p = project.new()
    p["tracks"] = tracks
    project.refresh_duration(p)
    p = project.link(p)
    a, b = tracks[0]["clips"][0]["id"], tracks[1]["clips"][0]["id"]
    try:
        g = edit.make_group(p, p, [a, b])
        edit.set_group_boolean(p, g["id"], "union")
    except edit.EditError:
        pass
    return p


def clip_ids(p, kind=None):
    return [c["id"] for t in project.all_tracks(p["tracks"]) for c in t["clips"]
            if kind is None or (kind == "group" and project.is_group(c)) or (kind == "visual" and c["type"] != "audio")]


def track_ids(p):
    return [t["id"] for t in p["tracks"]]


def random_edit(rng, p, clipboard):
    """(label, fn) of one random edit of p - many will be refused, which is part of the test."""
    ids = clip_ids(p) or ["none"]
    cid = rng.choice(ids)
    t = rng.randrange(0, 25 * S)
    kind = rng.choice(("move", "move_track", "trim_start", "trim_end", "split", "delete", "ripple", "duplicate", "copy", "paste",
                       "group", "ungroup", "into", "out", "boolean", "speed", "effect", "uneffect", "param", "text", "mask",
                       "add_track", "delete_track", "move_track_order", "marker", "rename", "color"))
    if kind == "move":
        return f"{kind} {cid} @{t}", lambda q: edit.move(q, cid, t)
    if kind == "move_track":
        tid = rng.choice(track_ids(p) or ["none"])
        return f"{kind} {cid} @{t} {tid}", lambda q: edit.move(q, cid, t, tid)
    if kind == "trim_start":
        return f"{kind} {cid} @{t}", lambda q: edit.trim_start(q, cid, t)
    if kind == "trim_end":
        return f"{kind} {cid} @{t}", lambda q: edit.trim_end(q, cid, t)
    if kind == "split":
        return f"{kind} {cid} @{t}", lambda q: edit.split(q, cid, t)
    if kind == "delete":
        return f"{kind} {cid} @{t}", lambda q: edit.delete(q, cid)
    if kind == "ripple":
        some = rng.sample(ids, min(len(ids), rng.randint(1, 3)))
        return f"ripple {some}", lambda q: edit.ripple_delete(q, some)
    if kind == "duplicate":
        return f"{kind} {cid} @{t}", lambda q: edit.duplicate_clips(q, q, [cid])
    if kind == "copy":
        def fn(q):
            clipboard[:] = [edit.copy_clips(q, [cid])]
        return f"copy {cid}", fn
    if kind == "paste":
        def fn(q):
            if not clipboard:
                raise edit.EditError("nothing copied")
            return edit.paste_clips(q, q, copy.deepcopy(clipboard[0]), t)
        return f"paste @{t}", fn
    if kind == "group":
        some = rng.sample(ids, min(len(ids), rng.randint(1, 3)))
        return f"group {some}", lambda q: edit.make_group(q, q, some)
    if kind == "ungroup":
        gids = clip_ids(p, "group") or [cid]
        gid = rng.choice(gids)
        return f"ungroup {gid}", lambda q: edit.ungroup(q, q, gid)
    if kind == "into":
        gids = clip_ids(p, "group") or [cid]
        gid = rng.choice(gids)
        return f"into {cid} -> {gid}", lambda q: edit.move_into_group(q, q, [cid], gid)
    if kind == "out":
        return f"{kind} {cid}", lambda q: edit.move_out_of_group(q, q, [cid])
    if kind == "boolean":
        gids = clip_ids(p, "group") or [cid]
        gid, op = rng.choice(gids), rng.choice(sk.OPS + (None,))
        return f"boolean {gid} {op}", lambda q: edit.set_group_boolean(q, gid, op)
    if kind == "speed":
        v = rng.choice((0.25, 0.5, 2.0, 4.0, 1.0))
        return f"{kind} {cid} {v}", lambda q: edit.set_speed(q, cid, v)
    if kind == "effect":
        ref = rng.choice(("builtin:blur", "builtin:invert", fx.GRAPH))
        return f"{kind} {cid} {ref}", lambda q: edit.add_effect(q, cid, ref)
    if kind == "uneffect":
        def fn(q):
            c = edit.find(q, cid)[1]
            if not c.get("effects"):
                raise edit.EditError("no effect")
            edit.remove_effect(q, cid, c["effects"][0]["id"])
        return kind, fn
    if kind == "param":
        key, val = rng.choice((("x", rng.uniform(-1, 1)), ("rotation", rng.uniform(-360, 360)), ("scale", rng.uniform(0.1, 3)),
                               ("opacity", rng.random())))
        return f"{kind} {cid} {key}={val:.3f}", lambda q: edit.set_param(q, cid, "transform", key, val)
    if kind == "text":
        words = rng.choice(("字", "A long line of text 文字", ""))
        return f"{kind} @{t} {words!r}", lambda q: edit.add_text(q, t, words)
    if kind == "mask":
        mk = rng.choice(("rect", "ellipse", None))
        return f"{kind} {cid} {mk}", lambda q: edit.set_mask(q, cid, mk)
    if kind == "add_track":
        kind_, near = rng.choice(("video", "audio")), rng.choice(track_ids(p) or [None])
        return f"{kind} {kind_} {near}", lambda q: edit.add_track(q, kind_, near)
    if kind == "delete_track":
        tid = rng.choice(track_ids(p) or ["none"])
        return f"{kind} {tid}", lambda q: edit.delete_track(q, tid)
    if kind == "move_track_order":
        tid, up = rng.choice(track_ids(p) or ["none"]), rng.random() < 0.5
        return f"{kind} {tid} {up}", lambda q: edit.move_track(q, tid, up)
    if kind == "marker":
        return kind, lambda q: edit.add_marker(q, t, "記號")
    if kind == "rename":
        name = rng.choice(("新名字", "", "x" * 300))
        return f"{kind} {cid}", lambda q: edit.rename_clip(q, cid, name)
    color = rng.choice(("#ff0000", "#00ff00", None))
    return f"{kind} {cid} {color}", lambda q: edit.set_clip_color(q, cid, color)


def frame(p, t_us=S):
    r = render.Renderer()
    img = sk.pixels(r.render(p, int(t_us * p["fps"] / S), 64, 36))
    return img, r.errors


class Storm(unittest.TestCase):
    def test_random_edits_undo_all_redo_all(self):
        for run in range(RUNS):
            rng, seed = sk.seeded(f"undo storm {run}")
            with self.subTest(run=run, seed=seed), sk.seeded_ids(seed):
                self.storm(rng, seed)

    def storm(self, rng, seed):
        p = timeline(rng)
        hist = edit.History(p, limit=10 ** 6)
        states, labels, clipboard, refused, other = [sk.canonical(p)], [], [], 0, {}
        first_pic = frame(p)[0]
        for i in range(STEPS):
            label, fn = random_edit(rng, p, clipboard)
            try:
                with sk.watchdog(60):
                    hist.do(label, fn)
            except edit.EditError:
                refused += 1
                self.assertEqual(sk.canonical(p), states[-1], f"seed {seed}: refused {label} (step {i}) left something behind")
                continue
            except Exception as exc:                         # (not an EditError: a bug - but the history must still be whole)
                other.setdefault(f"{label}: {type(exc).__name__}: {exc}", i)
                self.assertEqual(sk.canonical(p), states[-1], f"seed {seed}: {label} raised {exc!r} and left something behind")
                continue
            labels.append(label)
            states.append(sk.canonical(p))
            if i % 10 == 0:
                img, errors = frame(p)
                self.assertEqual(errors, [], f"seed {seed}: after {labels[-5:]}")
        last_pic = frame(p)[0]
        print(f"[stress] seed {seed}: {len(labels)} edits done, {refused} refused, other errors: {other or 'none'}", file=sys.stderr)
        # (an edit failing with something else than EditError is a bug of its own - see EditBugs; here only that the
        # history stays whole through it)
        for k in range(len(states) - 1, 0, -1):
            self.assertIsNotNone(hist.undo())
            self.assertEqual(sk.canonical(p), states[k - 1], f"seed {seed}: undo of step {k} ({labels[k - 1]})")
        self.assertIsNone(hist.undo())
        self.assertTrue(np.array_equal(frame(p)[0], first_pic), f"seed {seed}: undo all did not bring the first picture back")
        for k in range(1, len(states)):
            self.assertIsNotNone(hist.redo())
            self.assertEqual(sk.canonical(p), states[k], f"seed {seed}: redo of step {k} ({labels[k - 1]})")
        self.assertIsNone(hist.redo())
        self.assertTrue(np.array_equal(frame(p)[0], last_pic), f"seed {seed}: redo all did not bring the last picture back")

    def test_undo_half_then_new_edits_drop_the_redo(self):
        rng, seed = sk.seeded("undo half")
        p = timeline(rng)
        hist = edit.History(p, limit=10 ** 6)
        states = [sk.canonical(p)]
        for _ in range(60):
            label, fn = random_edit(rng, p, [])
            try:
                hist.do(label, fn)
            except Exception:
                continue
            states.append(sk.canonical(p))
        half = len(states) // 2
        for _ in range(len(states) - 1 - half):
            hist.undo()
        self.assertEqual(sk.canonical(p), states[half], f"seed {seed}")
        hist.do("move", lambda q: edit.set_param(q, clip_ids(q)[0], "transform", "x", 0.123) if clip_ids(q) else None)
        self.assertIsNone(hist.redo(), f"seed {seed}: a new edit kept the old redo steps")
        hist.undo()
        self.assertEqual(sk.canonical(p), states[half], f"seed {seed}")

    def test_limit_keeps_the_newest_steps(self):
        rng, seed = sk.seeded("limit")
        p = timeline(rng)
        hist = edit.History(p, limit=20)
        states = [sk.canonical(p)]
        cid = clip_ids(p, "visual")[0]
        for i in range(100):
            hist.do("x", lambda q, i=i: edit.set_param(q, cid, "transform", "x", i / 100))
            states.append(sk.canonical(p))
        n = 0
        while hist.undo():
            n += 1
        self.assertEqual(n, 20)
        self.assertEqual(sk.canonical(p), states[-21])

    def test_merged_drag_is_one_step(self):
        p = timeline(sk.seeded("merge")[0])
        hist = edit.History(p)
        before = sk.canonical(p)
        cid = clip_ids(p, "visual")[0]
        for i in range(500):
            hist.do("drag", lambda q, i=i: edit.set_param(q, cid, "transform", "x", i / 1000), merge="drag:1")
        self.assertEqual(len(hist.undo_stack), 1)
        hist.undo()
        self.assertEqual(sk.canonical(p), before)

    def test_an_edit_that_raises_half_way_leaves_nothing(self):
        p = timeline(sk.seeded("half way")[0])
        hist = edit.History(p)
        before = sk.canonical(p)

        def half(q):
            edit.set_param(q, clip_ids(q, "visual")[0], "transform", "x", 0.77)
            edit.delete(q, clip_ids(q)[0])
            raise RuntimeError("boom")
        with self.assertRaises(RuntimeError):
            hist.do("half", half)
        self.assertEqual(sk.canonical(p), before)
        self.assertEqual(hist.undo_stack, [])


class EditBugs(unittest.TestCase):
    """Edits that fail with a bare KeyError / RecursionError instead of an EditError the main window shows (found by the
    storm above; History puts the project back, so nothing is lost - but the user gets a traceback or nothing at all).
    Listed in tests/known_failing.txt until they are fixed."""

    def scene(self):
        return sk.project_of([sk.shape("a"), sk.shape("b"), sk.shape("c")])

    def only_edit_errors(self, fn):
        try:
            fn()
        except edit.EditError:
            pass

    def test_paste_a_group_after_ungrouping_it(self):
        """Ctrl+C a group, Ctrl+Shift+G it, Ctrl+V: KeyError 'k1' in paste_clips (project.contains of the gone compound)."""
        p = self.scene()
        g = edit.make_group(p, p, ["a", "b"])
        payload = edit.copy_clips(p, [g["id"]])
        edit.ungroup(p, p, g["id"])
        (pasted,) = edit.paste_clips(p, p, payload, 5 * S)
        self.assertIn(pasted["compound_id"], p["compounds"])
        inside = [k for t in pasted["tracks"] for k in t["clips"]]
        self.assertEqual(sorted(k["name"] for k in inside), ["a", "b"])            # what was copied ...
        self.assertFalse({k["id"] for k in inside} & {"a", "b"})                   # ... with ids of its own: a, b are out
        self.assertIsNone(project.shows_itself(p))

    def test_paste_a_group_whose_compound_id_went_to_another(self):
        """Ctrl+C a group, ungroup it, group other clips (the new group may get the freed compound id), Ctrl+V: the copy shows
        what was copied, not the new group's content."""
        p = self.scene()
        g = edit.make_group(p, p, ["a", "b"])
        payload = edit.copy_clips(p, [g["id"]])
        edit.ungroup(p, p, g["id"])
        other = edit.make_group(p, p, ["c"])
        self.assertEqual(other["compound_id"], g["compound_id"])                   # (the case: the id is reused)
        (pasted,) = edit.paste_clips(p, p, payload, 5 * S)
        self.assertNotEqual(pasted["compound_id"], other["compound_id"])
        self.assertEqual(sorted(k["name"] for t in pasted["tracks"] for k in t["clips"]), ["a", "b"])

    def test_paste_a_group_stays_linked_while_it_is_there(self):
        """Ctrl+C, Ctrl+V of a group still in the project: the copy shows the same content (關聯), also after an undo (which
        brings the compound back as a new dict) and after its content was edited in between."""
        p = self.scene()
        g = edit.make_group(p, p, ["a", "b"])
        payload = edit.copy_clips(p, [g["id"]])
        hist = edit.History(p)
        hist.do("x", lambda q: edit.set_param(q, "a", "transform", "x", 0.5))
        (one,) = edit.paste_clips(p, p, payload, 5 * S)
        self.assertEqual(one["compound_id"], g["compound_id"])
        hist.undo()
        (two,) = edit.paste_clips(p, p, payload, 9 * S)
        self.assertEqual(two["compound_id"], g["compound_id"])

    def test_paste_a_group_stays_linked_when_changed_and_an_undo_came_between(self):
        """Its content changed since Ctrl+C and the project's dicts made anew (an undo and redo, an edit that was refused):
        the copy still shares it - it became a copy of the old content, an undo in between or not deciding which."""
        p = self.scene()
        g = edit.make_group(p, p, ["a", "b"])
        payload = edit.copy_clips(p, [g["id"]])
        hist = edit.History(p)
        hist.do("x", lambda q: edit.set_param(q, "a", "transform", "x", 0.5))
        hist.undo()
        hist.redo()
        before = set(p["compounds"])
        (one,) = edit.paste_clips(p, p, payload, 5 * S)
        self.assertEqual(one["compound_id"], g["compound_id"])
        self.assertEqual(set(p["compounds"]), before)

    def test_move_a_duplicate_of_a_group_into_the_group(self):
        """Ctrl+D a group, then put the copy into the original: both show one compound, so it would show itself -
        RecursionError in project.all_tracks (move_into_group only refuses the very same clip id)."""
        p = self.scene()
        g = edit.make_group(p, p, ["a", "b"])
        copy_id = edit.duplicate_clips(p, p, [g["id"]])[0]["id"]
        self.only_edit_errors(lambda: edit.move_into_group(p, p, [copy_id], g["id"]))
        self.assertIsNone(project.shows_itself(p), "a group now shows itself")

    def test_ungroup_a_linked_group_that_holds_a_group(self):
        """Ctrl+D a group that holds a group, Ctrl+Shift+G the original: its clips come out as copies (the duplicate still
        shows the content) - the copy of the inner group was not linked yet, KeyError 'tracks' in group_of (seed 27)."""
        p = self.scene()
        inner = edit.make_group(p, p, ["a", "b"])
        outer = edit.make_group(p, p, [inner["id"], "c"])
        edit.duplicate_clips(p, p, [outer["id"]])
        out = edit.ungroup(p, p, outer["id"])
        self.assertEqual(len(out), 2)
        self.assertTrue(all("tracks" in k for k in out if project.is_group(k)))
        self.assertIsNone(project.shows_itself(p))

    def test_ungroup_a_group_a_deleted_group_still_shows(self):
        """A deleted group's compound stays in the project (and is linked when it is loaded); one of its clips showing the
        group's compound counts: ungroup took the compound away, KeyError 'k3' in project.link (seeds 9 and 143)."""
        p = self.scene()
        g = edit.make_group(p, p, ["a", "b"])
        d = edit.duplicate_clips(p, p, [g["id"]])[0]
        w = edit.make_group(p, p, [d["id"]])
        edit.delete(p, w["id"])
        edit.ungroup(p, p, g["id"])
        self.assertIn(g["compound_id"], p["compounds"])
        project.link(p)

    def test_known_seeds(self):
        """Storm runs that met such an error (KIASECUT_STRESS_SEED=<seed> repeats one in Storm): seed: steps."""
        for seed, steps in ((27, 143), (9, 219), (60, 234), (15, 238), (143, 159)):
            with self.subTest(seed=seed), sk.seeded_ids(seed):
                rng = random.Random(seed)
                p = timeline(rng)
                hist, clipboard = edit.History(p, limit=10 ** 6), []
                for i in range(steps):
                    label, fn = random_edit(rng, p, clipboard)
                    try:
                        hist.do(label, fn)
                    except edit.EditError:
                        pass
                    except Exception as exc:
                        self.fail(f"step {i}: {label}: {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    unittest.main()
