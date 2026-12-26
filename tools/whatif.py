#!/usr/bin/env python
"""What some ways to make up for the MLT engine would bring, tried without changing the program (it is patched here, in a process of
its own for each run). Nothing the program does by itself.

    .venv/bin/python tools/whatif.py --video some.mp4 [--work DIR] [--only yuv cuts play greys]

yuv:   the export's decoder hands its pictures over as they are in the file (4:2:0, turned into RGB by the card, as the preview has
       them: Readers.yuv), which it does now, and as RGBA, as it did; with as many streams as it needs, or (as it did) 6 kept open.
cuts:  exporting one cut a second, with the next clip's stream opened before the cut, as it is now (startsahead.py), and when its first
       picture is asked for, as it was.
play:  the same, playing.
greys: how far the brightness of an export is from the file's: a clip of known grey steps, exported lossless each way.

Run it alone: nothing else that uses the graphics card or its encoder."""
import argparse
import json
import os
import statistics
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mltbench as mb  # noqa: E402

PARTS = ("yuv", "cuts", "play", "greys")
USUAL = {"crf": 18, "preset": "medium"}


def export_rgba():
    """The export's readers hand over ffmpeg's RGBA, as they did up to 2026-12-26."""
    from kiasecut import renderexport
    real = renderexport.glrender

    class As:
        draws_yuv = staticmethod(lambda renderer: False)

        def __getattr__(self, name):
            return getattr(real, name)
    renderexport.glrender = As()


def keep_streams():
    """The export keeps up to MAX_STREAMS streams open, as it did up to 2026-12-26."""
    from kiasecut import videoreader
    videoreader.Readers.lean = property(lambda readers: False, lambda readers, on: None)


class Cuts:
    """How long the first picture of each clip is waited for, in the readers of the preview or of the export; ahead: how many seconds
    before its cut the next clip's stream is opened (startsahead.LEAD_S), 0: not before."""

    def __init__(self, a):
        from kiasecut import startsahead, videoreader as v
        preview, me = a["what"] == "play", self
        if a["ahead"]:
            startsahead.LEAD_S = startsahead.LEAD_BIG_S = a["ahead"]
        else:
            v.Readers.expect = lambda readers, coming: None
        self.starts = {round(c["start_us"] / mb.US * mb.FPS) for c in mb.cut_project(a["path"], a["seconds"], a["piece"])["tracks"][0]["clips"]}
        self.at, self.waits = -1, []
        real_next, real_get = v.Readers.next_frame, v.Readers.get

        def next_frame(readers):
            real_next(readers)
            if readers.preview == preview:               # (the other one's: the preview draws beside an export)
                me.at += not preview

        def get(readers, path, us, w, h):
            t = time.perf_counter()
            img = real_get(readers, path, us, w, h)
            if readers.preview == preview and me.at in me.starts and me.at > 0:
                me.waits.append((time.perf_counter() - t) * 1000)
            return img
        v.Readers.next_frame, v.Readers.get = next_frame, get
        if preview:
            from kiasecut.ui import player
            real_show = player.Worker._show

            def show(worker, pos):
                me.at = pos
                real_show(worker, pos)
            player.Worker._show = show


def few(v):
    return {"median": round(statistics.median(v), 1), "p95": round(mb.p95(v), 1), "most": round(max(v), 1), "n": len(v)} if v else None


def child(a):
    mb.app()
    from kiasecut import videoreader
    if not a["yuv"]:
        export_rgba()
    if a["streams"]:
        keep_streams()
        videoreader.MAX_STREAMS = a["streams"]
    cuts = Cuts(a) if a["ahead"] is not None else None
    if a["what"] == "play":
        got = mb.child_play(a)
        got.pop("waits")
    else:
        got = mb.child_export(a)
        got.pop("said")
    return dict(got, wait_at_cut=few(cuts.waits)) if cuts else got


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--work", default=os.path.join(tempfile.gettempdir(), "kiasecut-mltbench"))
    ap.add_argument("--only", nargs="*", default=PARTS, choices=PARTS)
    ap.add_argument("--seconds", type=float, default=60)
    ap.add_argument("--runs", type=int, default=2)
    a = ap.parse_args()
    os.makedirs(a.work, exist_ok=True)
    out = os.path.join(a.work, "whatif.mp4").replace("\\", "/")
    mb.__file__ = os.path.abspath(__file__)              # (mltbench.child starts this file)

    def run(name, off=True, keep=False, **k):
        if os.path.exists(out):                          # (the window would ask whether to write over it)
            os.remove(out)
        what = dict(dict(work=a.work, path=a.video, seconds=a.seconds, piece=5, nvenc=True, yuv=True, streams=None, ahead=None, what="export",
                         quality=1.0, opts=USUAL, out=out), **k)
        got = mb.child(what["what"], off, **what)
        print(f"{name}: " + json.dumps({x: y for x, y in got.items() if x not in ("plain", "size") and y not in (None, [])}, ensure_ascii=False), flush=True)
        if not keep and os.path.exists(out):
            os.remove(out)

    for _ in range(a.runs):
        if "yuv" in a.only:
            for yuv, streams in ((False, 6), (True, 6), (True, None)):
                run(f"export, NVENC, {'YUV' if yuv else 'RGBA'}, {'6 streams kept' if streams else 'the streams it needs'}", yuv=yuv, streams=streams)
        for what in ("cuts", "play"):
            if what in a.only:
                for ahead in (0, 0.5, 1.0):
                    run(f"{what}, opened {ahead} s ahead", what="play" if what == "play" else "export", piece=1, ahead=ahead)
    if "greys" in a.only:
        import numpy as np
        steps = mb.make(os.path.join(a.work, "greys-exact.mp4"), [
            "-f", "lavfi", "-i", "color=c=black:s=1920x1080:r=30:d=8,format=yuv420p,geq=lum='16+mod(floor(X/8)\\,220)':cb=128:cr=128,"
            "setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv",        # (as output options ffmpeg converts once more: 1 darker)
            "-f", "lavfi", "-i", "sine=d=8", "-c:v", "libx264", "-crf", "0", "-preset", "ultrafast", "-g", "30", "-pix_fmt", "yuv420p", "-c:a", "aac"])
        want = 16 + (np.arange(1920) // 8) % 220
        for name, off, yuv in (("MLT", False, False), ("own", True, False), ("own, YUV", True, True)):
            run(f"greys, {name}", off=off, keep=True, yuv=yuv, path=steps, seconds=5, nvenc=False, opts={"crf": 0, "preset": "ultrafast"})
            y, u, v = list(mb.frames_of(out, 1920, 1080))[20]
            d = y[540].astype(int) - want
            print(f"    Y is off by {d.mean():.2f} ({d.min()} to {d.max()}), U {u.mean() - 128:.2f}, V {v.mean() - 128:.2f}", flush=True)
            os.remove(out)


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[1] == "--child":
        from kiasecut import winjob
        winjob.kill_children_on_exit()
        print("\n" + json.dumps(child(json.loads(sys.argv[3])), ensure_ascii=False), flush=True)
        import atexit
        atexit._run_exitfuncs()
        os._exit(0)
    main()
