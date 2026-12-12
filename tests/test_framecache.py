"""RAM preview (framecache.py): what an edit drops, the memory limit, and the player keeping and drawing ahead."""
import copy
import os
import pickle
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QGuiApplication, QImage  # noqa: E402

from kiasecut import framecache  # noqa: E402

APP = QGuiApplication.instance() or QGuiApplication([])
S = 1_000_000
MOVING = {"keys": [[0, 1.0, 0, 0, 0, 0], [S, 1.0, 0, 0, 0, 0]]}     # (keyframes: each frame its own, not a still stretch)


def shape(cid, start_s, dur_s, x=0.0, **kw):
    c = {"id": cid, "type": "image", "name": cid, "start_us": int(start_s * S), "duration_us": int(dur_s * S),
         "source_start_us": 0, "media": {"path": ":shape:rect", "width": 100, "height": 100},
         "transform": {"x": x, "y": 0.0, "scale": 0.5, "rotation": 0.0, "opacity": MOVING}}
    c.update(kw)
    return c


def view():
    return {"width": 320, "height": 180, "fps": 10.0, "play_fps": 10.0, "duration_us": 10 * S, "compounds": {},
            "rack": [], "tracks": [{"id": "t1", "kind": "video", "name": "v1", "clips": [shape("a", 0, 4), shape("b", 5, 3)]},
                                   {"id": "t2", "kind": "video", "name": "v2", "clips": [shape("c", 2, 2)]},
                                   {"id": "t3", "kind": "video", "name": "bg", "clips": [shape("bg", 0, 10)]}]}


def pic():
    return QImage(4, 4, QImage.Format_RGBA8888)


def filled(v):
    fc = framecache.FrameCache(1 << 30)
    fc.set_view(v)
    for p in range(100):
        fc.put(p, "g", pic())
    return fc


class Invalidation(unittest.TestCase):
    def kept_after(self, edit):
        v = view()
        fc = filled(v)
        w = pickle.loads(pickle.dumps(v))
        edit(w)
        fc.set_view(w)
        return set(fc.frames)

    def test_the_same_state_again_keeps_everything(self):
        self.assertEqual(len(self.kept_after(lambda w: None)), 100)

    def test_a_changed_clip_drops_its_own_frames_only(self):
        kept = self.kept_after(lambda w: w["tracks"][0]["clips"][1]["transform"].update(x=0.3))     # b: 5 - 8 s
        self.assertEqual(set(range(100)) - kept, set(range(49, 81)))

    def test_a_moved_clip_drops_where_it_was_and_where_it_went(self):
        def move(w):
            w["tracks"][1]["clips"][0]["start_us"] = 7 * S                # c: 2 - 4 s -> 7 - 9 s
        kept = self.kept_after(move)
        self.assertEqual(set(range(100)) - kept, set(range(19, 41)) | set(range(69, 91)))

    def test_selection_matters_only_to_an_empty_object(self):
        self.assertEqual(len(self.kept_after(lambda w: w.update(selected=["a"]))), 100)
        v = view()
        v["tracks"][0]["clips"][0]["media"]["path"] = ":shape:empty"
        fc = filled(v)
        w = copy.deepcopy(v)
        w["selected"] = ["a"]
        fc.set_view(w)
        self.assertEqual(set(range(100)) - set(fc.frames), set(range(0, 41)))

    def test_the_canvas_the_rack_or_the_camera_drop_everything(self):
        self.assertEqual(self.kept_after(lambda w: w.update(width=640)), set())
        self.assertEqual(self.kept_after(lambda w: w.update(rack=[{"id": "p", "name": "a", "value": 1.0}])), set())
        self.assertEqual(self.kept_after(lambda w: w.update(camera={"on": True})), set())
        self.assertEqual(self.kept_after(lambda w: w.update(font_map={"linux": {"a": "b"}})), set())

    def lost(self, edit):
        return set(range(100)) - self.kept_after(edit)

    def test_what_the_project_only_stores_drops_nothing(self):
        """At the top level the view is the project itself: its time spent (written every few seconds), the saved view
        (every save and autosave) and the media library cleared the whole RAM preview at the next edit."""
        def edit(w):
            w.update(info={"time_spent_s": 12.5}, view={"vzoom": 2}, library={"items": [{"id": "x"}]},
                     compound_folders=[{"id": "f"}], vfx_nodes={"v": {}}, open_component={"tracks": []},
                     meter_channels=True, master_gain=0.5, buses=[{"id": "bus"}], master={"gain": 0.2})
        self.assertEqual(self.lost(edit), set())

    def test_the_order_of_the_keys_does_not_matter(self):
        """An undo puts the project's keys (and may put a clip's strings and dicts) back differently."""
        def edit(w):
            for k in list(w)[:3]:
                w[k] = w.pop(k)
            c = w["tracks"][0]["clips"][0]
            shared = c["transform"]["opacity"]
            c["transform"]["opacity"] = {"keys": [list(r) for r in shared["keys"]]}
            c["name"] = "".join(c["name"])
            for t in w["tracks"]:
                t["kind"] = t.pop("kind")
        self.assertEqual(self.lost(edit), set())

    def test_one_object_or_two_equal_ones_are_the_same_clip(self):
        v = view()
        word = "".join(["sha", "red"])
        v["tracks"][0]["clips"][0].update(p=word, q=word)
        fc = filled(v)
        w = copy.deepcopy(v)
        w["tracks"][0]["clips"][0].update(p="".join(["sha", "red"]), q="".join(["shar", "ed"]))
        fc.set_view(w)
        self.assertEqual(len(fc.frames), 100)

    def test_a_track_only_drops_what_it_changes_in_the_picture(self):
        self.assertEqual(self.lost(lambda w: w["tracks"][1].update(name="x", locked=True, color="#fff")), set())
        self.assertEqual(self.lost(lambda w: w["tracks"][1].update(muted=True, solo=True, gain=0.5)), set())
        self.assertEqual(self.lost(lambda w: w["tracks"].append({"id": "a1", "kind": "audio", "clips": [], "gain": 2})), set())
        self.assertEqual(self.lost(lambda w: w["tracks"].insert(0, {"id": "t0", "kind": "video", "clips": []})), set())
        self.assertEqual(self.lost(lambda w: w["tracks"][1].update(hidden=True)), set(range(19, 41)))     # c: 2 - 4 s

    def test_a_clip_on_a_new_track_drops_its_own_frames(self):
        def edit(w):
            c = w["tracks"][1]["clips"].pop()
            w["tracks"].insert(0, {"id": "t0", "kind": "video", "name": "n", "clips": [c]})
        self.assertEqual(self.lost(edit), set(range(19, 41)))

    def test_tracks_put_in_another_order_drop_the_moved_ones_clips(self):
        def to_the_top(w):
            w["tracks"].insert(0, w["tracks"].pop(1))                   # t2 (c) goes under t1 -> over it
        self.assertEqual(self.lost(to_the_top), set(range(19, 41)))
        self.assertEqual(self.lost(lambda w: w["tracks"].insert(0, w["tracks"].pop(2))), set(range(100)))   # bg moved

    def test_a_camera_object_anywhere_changes_every_frame(self):
        def edit(w):
            w["tracks"][1]["clips"].append(shape("cam", 8, 1, camera={"fov": 40}))
        from kiasecut import camera
        self.assertTrue(camera.is_clip(shape("cam", 8, 1, camera={"fov": 40})))
        self.assertEqual(self.lost(edit), set(range(100)))

    def test_the_mask_preview_shows_on_its_clip_alone(self):
        self.assertEqual(self.lost(lambda w: w.update(matte_preview={"clip": "c", "opacity": 0.5})), set(range(19, 41)))

    def test_a_new_measurement_of_a_sound_drops_only_who_hears_it(self):
        """meter_generation went into what every frame depends on: any new measurement cleared everything."""
        def listening(gen, rack=()):
            v = view()
            v["tracks"][0]["clips"][1]["effects"] = [{"id": "e", "filter": "graph", "params": {},
                                                      "graph": {"nodes": {"n": {"type": "soundlevel"}}}}]
            v.update(meter_generation=gen, rack=list(rack))
            return v
        fc = filled(listening(1))
        fc.set_view(listening(2))
        self.assertEqual(set(range(100)) - set(fc.frames), set(range(49, 81)))          # b hears: 5 - 8 s
        heard = [{"id": "p", "name": "a", "kind": "number", "sound": {"level": "t9"}}]  # (an expression anywhere may
        fc = filled(listening(1, heard))                                                # read it)
        fc.set_view(listening(2, heard))
        self.assertEqual(len(fc.frames), 0)

    def test_compound_k1_is_not_named_by_a_clip_of_k12(self):
        v = view()
        v["compounds"] = {"k1": {"tracks": []}, "k12": {"tracks": []}}
        v["tracks"][0]["clips"][1]["mask"] = {"kind": "compound", "compound_id": "k12"}
        fc = filled(v)
        w = copy.deepcopy(v)
        w["compounds"]["k1"]["tracks"].append({"id": "x", "kind": "video", "clips": []})
        fc.set_view(w)
        self.assertEqual(len(fc.frames), 100)

    def test_the_picture_of_a_still_stretch_outlasts_an_edit_next_to_it(self):
        """One frame stands for a still stretch, usually its first one - right after the clip before, within the frame
        dropped round that clip: editing it took the whole next stretch out of the RAM preview."""
        still = lambda cid, a, d: dict(shape(cid, a, d), transform={"x": 0.0, "y": 0.0, "scale": 0.5, "opacity": 1.0})
        v = view()
        v["tracks"] = [{"id": "t1", "kind": "video", "clips": [still("a", 0, 2), still("b", 2, 6), still("c", 8, 2)]}]
        fc = framecache.FrameCache(1 << 30)
        fc.set_view(v)
        for p in range(100):
            fc.put(p, "g", pic())
        self.assertEqual(len(fc.frames), 3)
        self.assertEqual(framecache.runs(fc.positions("g")), [(0, 100)])
        w = copy.deepcopy(v)
        w["tracks"][0]["clips"][0]["transform"]["x"] = 0.2
        fc.set_view(w)
        self.assertEqual(framecache.runs(fc.positions("g")), [(20, 100)])
        self.assertEqual(fc.bytes, 2 * pic().sizeInBytes())
        x = copy.deepcopy(w)
        x["tracks"][0]["clips"][2]["transform"]["x"] = 0.2             # c: its first frame is next to b's last
        fc.set_view(x)
        self.assertEqual(framecache.runs(fc.positions("g")), [(20, 80)])

    def test_a_compound_named_by_a_clip_counts_as_part_of_it(self):
        v = view()
        v["compounds"] = {"k1": {"width": 320, "height": 180, "tracks": []}}
        v["tracks"][0]["clips"][1]["mask"] = {"kind": "compound", "compound_id": "k1"}
        fc = filled(v)
        w = copy.deepcopy(v)
        w["compounds"]["k1"]["tracks"].append({"id": "x", "kind": "video", "clips": []})
        fc.set_view(w)
        self.assertEqual(set(range(100)) - set(fc.frames), set(range(49, 81)))

    def test_markers_and_audio_do_not_drop_pictures_but_a_visualizer_hears_the_sound(self):
        def audio(w):
            w["tracks"].append({"id": "t9", "kind": "audio", "clips": [{"id": "s", "type": "audio", "start_us": 0, "duration_us": S,
                                                                        "media": {"path": "x.wav"}}]})
        v = view()
        v["tracks"].append({"id": "t9", "kind": "audio", "clips": []})
        fc = filled(v)
        w = copy.deepcopy(v)
        w["markers"] = [{"t": 1}]
        w["tracks"][3]["clips"].append({"id": "s", "type": "audio", "start_us": 0, "duration_us": S, "media": {"path": "x.wav"}})
        fc.set_view(w)
        self.assertEqual(len(fc.frames), 100)
        v["tracks"][1]["clips"][0]["viz"] = {"kind": "bars"}
        fc = filled(v)
        fc.set_view(copy.deepcopy(w) | {"tracks": [*copy.deepcopy(v["tracks"][:3]), w["tracks"][3]]})
        self.assertEqual(set(range(100)) - set(fc.frames), set(range(19, 41)))


class Memory(unittest.TestCase):
    def test_the_least_recently_used_go_first_and_drawing_ahead_stops_when_full(self):
        one = pic().sizeInBytes()
        fc = framecache.FrameCache(3 * one)
        for p in range(3):
            fc.put(p, "g", pic())
        self.assertFalse(fc.room_for(one))
        fc.get(0, "g")
        fc.put(3, "g", pic())
        self.assertEqual(sorted(fc.frames), [0, 2, 3])
        self.assertIsNone(fc.get(2, "other size"))
        fc.set_limit(one)
        self.assertEqual(sorted(fc.frames), [3])

    def test_short_of_memory_half_goes_a_few_frames_at_a_time(self):
        fc = framecache.FrameCache(1 << 30)
        for p in range(framecache.FREE_CHECK * 2 - 1):
            fc.put(p, "g", pic(), lambda: False)
        n = len(fc.frames)
        fc.put(n, "g", pic(), lambda: True)                    # a look finds the memory short
        self.assertEqual(len(fc.frames), n + 1 - framecache.TRIM)
        for p in range(n + 1, n + framecache.FREE_CHECK):      # until half of what was kept is gone, then it grows again
            fc.put(p, "g", pic(), lambda: True)
        self.assertLess(len(fc.frames), n)
        self.assertGreaterEqual(len(fc.frames), n // 2)
        self.assertEqual(fc.bytes, len(fc.frames) * pic().sizeInBytes())
        self.assertIn(n + framecache.FREE_CHECK - 1, fc.frames)    # (the newest stay)

    def test_runs(self):
        self.assertEqual(framecache.runs([5, 1, 2, 3, 9]), [(1, 4), (5, 6), (9, 10)])
        self.assertEqual(framecache.runs([0, 2, 4, 8], step=2), [(0, 6), (8, 10)])


class PlayerKeeps(unittest.TestCase):
    """The player's worker: a frame shown is kept, the ones after it are drawn while it rests, and an edit drops only
    the frames of the clip it changed."""

    def setUp(self):
        import tempfile
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_keep_and_draw_ahead(self):
        from kiasecut import gpu
        from kiasecut.ui import player
        gpu.enabled = False                              # (the CPU renderer: no GL needed here)
        th = player.QThread()
        w = player.Worker()
        w.moveToThread(th)
        th.started.connect(w.run)
        bars, frames = [], []
        w.cacheChanged.connect(bars.append, player.Qt.DirectConnection)
        w.frameReady.connect(lambda img, pos: frames.append(pos), player.Qt.DirectConnection)
        errs = []
        w.failed.connect(errs.append, player.Qt.DirectConnection)
        w.set_render_width(160)
        w.set_cache(True, True, 0.05)
        from unittest import mock
        from kiasecut import sysmem
        free = mock.patch.object(sysmem, "available", lambda: (64 << 30, 128 << 30))     # (whatever this machine has free now)
        free.start()
        self.addCleanup(free.stop)
        th.start()
        try:
            v = view()
            w.set_view(v, self.dir)
            w.request_seek(30)
            self.wait(lambda: bars and bars[-1] == [(30, 100)], what=lambda: (bars[-3:], frames[-3:], errs))
            self.assertIn(30, frames)
            n = len(frames)
            w.request_seek(70)                           # (kept: shown without drawing)
            self.wait(lambda: len(frames) > n)
            self.assertEqual(frames[-1], 70)
            v2 = pickle.loads(pickle.dumps(v))
            v2["tracks"][0]["clips"][1]["transform"]["x"] = 0.4          # b: frames 50 - 80
            w.set_view(v2, self.dir)
            self.wait(lambda: bars and bars[-1] == [(30, 49), (70, 100)])     # (dropped round b, drawn again from the playhead on)
        finally:
            w.stop()
            th.quit()
            th.wait(5000)
            gpu.enabled = True

    def test_a_picture_played_in_time_is_not_kept(self):
        """Played through, a picture drawn well within its time on screen is not kept (a long plain video filled the
        RAM preview at 240 MB a second); a slow one is, and so is every stopped one."""
        from kiasecut.ui import player
        w = player.Worker()
        w.view = view()                                  # (10 pictures a second: 0.1 s each)
        w.playing = True
        self.assertFalse(w._worth_keeping(0.01))
        self.assertTrue(w._worth_keeping(0.08))
        w.rate = 2.0                                     # (twice as fast: 0.05 s each)
        self.assertTrue(w._worth_keeping(0.04))
        w.rate = 1.0
        w.view = dict(w.view, fps=w.view["fps"] * 2, play_fps=w.view["fps"])     # (時間線精度 twice the project's rate: still 0.1 s each)
        self.assertEqual(w.step(), 2)
        self.assertTrue(w._worth_keeping(0.06))
        self.assertFalse(w._worth_keeping(0.04))
        w.playing = False
        self.assertTrue(w._worth_keeping(0.001))

    def test_drawing_ahead_waits_while_the_user_is_at_work(self):
        """Drawing ahead holds the interpreter's lock most of the time: with it on, the interface repainted three times
        slower. It waits while the mouse and the keys are in use, and goes on once they rest."""
        from unittest import mock
        from kiasecut import gpu, sysmem
        from kiasecut.ui import player
        gpu.enabled = False
        free = mock.patch.object(sysmem, "available", lambda: (64 << 30, 128 << 30))
        free.start()
        self.addCleanup(free.stop)
        th = player.QThread()
        w = player.Worker()
        w.moveToThread(th)
        th.started.connect(w.run)
        bars, frames = [], []
        w.cacheChanged.connect(bars.append, player.Qt.DirectConnection)
        w.frameReady.connect(lambda img, pos: frames.append(pos), player.Qt.DirectConnection)
        w.set_render_width(160)
        w.set_cache(True, True, 0.05)
        hold = mock.patch.object(player, "INPUT_REST_S", 3600.0)
        hold.start()
        w.user_input()
        th.start()
        try:
            w.set_view(view(), self.dir)
            w.request_seek(30)
            self.wait(lambda: frames)                    # (the frame asked for is drawn all the same)
            time.sleep(4 * player.PREFETCH_REST_S)
            self.assertEqual(len(w.cache.frames), 1)
            hold.stop()                                  # (the input is long enough ago)
            self.wait(lambda: bars and bars[-1] == [(30, 100)])
        finally:
            w.stop()
            th.quit()
            th.wait(5000)
            gpu.enabled = True

    def test_drawing_ahead_short_of_memory_keeps_what_is_behind(self):
        """The system short of memory before the RAM preview is full: drawing ahead stops there. It halved what was kept
        (the frames behind first) and drew on, so the kept frames walked off forward (20260705_1930_射京, 15 GB, 4 GB free)."""
        from unittest import mock
        from kiasecut import gpu, sysmem
        from kiasecut.ui import player
        gpu.enabled = False
        th = player.QThread()
        w = player.Worker()
        w.moveToThread(th)
        th.started.connect(w.run)
        bars = []
        w.cacheChanged.connect(bars.append, player.Qt.DirectConnection)
        w.set_render_width(160)
        w.set_cache(True, True, 0.5)
        frame = 160 * 90 * 4
        floor = 768 << 20                                # (the least the player leaves the system: 8 % of 1 GB is less)
        free = mock.patch.object(sysmem, "available", lambda: (floor + 25 * frame - w.cache.bytes, 1 << 30))
        free.start()
        th.start()
        try:
            w.set_view(view(), self.dir)
            w.request_seek(10)
            self.wait(lambda: bars and not w.fill_pending and w.cache.bytes, what=lambda: bars[-3:])
            first = bars[-1]
            self.assertEqual(first[0][0], 10)
            self.assertLess(first[-1][1], 40)            # (stopped where the memory ran short)
            w.request_seek(60)
            time.sleep(1.0)
            self.wait(lambda: not w.fill_pending)
            kept = set(w.cache.frames)
            self.assertGreaterEqual(len(kept & set(range(10, 30))), 15)      # (what was drawn before stays)
            self.assertFalse(kept & set(range(70, 100)))                     # (and nothing walked off forward)
        finally:
            free.stop()
            w.stop()
            th.quit()
            th.wait(5000)
            gpu.enabled = True

    def wait(self, cond, timeout=20.0, what=None):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            APP.processEvents()
            if cond():
                return
            time.sleep(0.01)
        self.fail(f"timed out {what() if what else ''}")


if __name__ == "__main__":
    unittest.main()
