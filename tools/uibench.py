"""Everyday interface operations on the real display with a big project, in an isolated HOME.

    python tools/uibench.py PROJECT.kiasecut.json                 this tree, 3 runs
    python tools/uibench.py PROJECT --runs 5 before=/old/tree after=.   two trees, runs taking turns, side by side
    python tools/uibench.py PROJECT --profile out.prof            one run of the operations under cProfile

The project is copied (its .json and Media folder) into the isolated Projects first (see tools/benchhome.py); the
original is never opened. Each operation is done n times with the event loop let run after each (3 processEvents),
and its median and worst are kept; the table shows the median over runs of those.
Run it under the memory cap (see tools/benchhome.py).
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import benchhome  # noqa: E402
import startbench  # noqa: E402  (its sampler)

OPS = ["open project", "seek 1 frame (scrub)", "select a clip (inspector)", "timeline zoom step", "zoom: painting alone", "zoom: paints per step",
       "timeline repaint", "timeline painting alone",
       "layout switch", "page 剪輯/聲音/製圖", "page 剪輯 → 聲音", "page 聲音 → 製圖", "page 製圖 → 剪輯",
       "undo + redo", "mouse move over preview", "mouse move over timeline"]


def child(argv):
    import json
    import statistics
    benchhome.source_path()
    path = argv[argv.index("--project") + 1]
    prof_out = argv[argv.index("--profile") + 1] if "--profile" in argv else None
    sample_out = argv[argv.index("--sample") + 1] if "--sample" in argv else None
    from PySide6.QtCore import QPoint, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from kiasecut import project
    from kiasecut.ui.main_window import MainWindow

    app = QApplication(["kiasecut"])
    MainWindow.relink = lambda *a, **k: True
    win = MainWindow()
    win.resize(1600, 940)
    win.show()
    res = {}

    def settle():
        for _ in range(3):
            app.processEvents()

    def timed(name, fn, n):
        ts = []
        for i in range(n):
            t = time.perf_counter()
            fn(i)
            settle()
            ts.append((time.perf_counter() - t) * 1000)
        res[name] = statistics.median(ts)
        res[name + " worst"] = max(ts)

    def run():
        settle()
        if sample_out:
            startbench.start_sampler(sample_out)
        t = time.perf_counter()
        win.path = path
        win.set_project(project.load(path))
        settle()
        res["open project"] = (time.perf_counter() - t) * 1000
        if sample_out:
            startbench.write_samples(sample_out)
        for _ in range(20):
            settle()
        prof = None
        if prof_out:
            import cProfile
            prof = cProfile.Profile()
            prof.enable()
        clips = list(project.walk_clips(win.proj["tracks"]))[:40]
        tl = win.timeline
        painted = []                                    # (the time inside the timeline's paintEvent: the rest is waiting for the screen)
        real_paint = type(tl)._paint                    # (paintEvent itself cannot be wrapped once Qt knows the class)

        def paint(self, p):
            t0 = time.perf_counter()
            real_paint(self, p)
            painted.append((time.perf_counter() - t0) * 1000)
        type(tl)._paint = paint
        timed("seek 1 frame (scrub)", lambda i: win.seek(100 + i), 40)
        timed("select a clip (inspector)", lambda i: tl.select(clips[i % len(clips)]), 40)
        del painted[:]
        timed("timeline zoom step", lambda i: (tl.zoom_time(1.1 if i % 2 else 1 / 1.1, 600), tl.update()), 40)
        res["zoom: painting alone"] = statistics.median(painted) if painted else 0.0
        res["zoom: paints per step"] = len(painted) / 40
        del painted[:]
        timed("timeline repaint", lambda i: tl.repaint(), 40)
        res["timeline painting alone"] = statistics.median(painted) if painted else 0.0
        res["timeline painting alone worst"] = max(painted) if painted else 0.0
        keys = win.layout_keys()[:4]
        timed("layout switch", lambda i: win.use_layout(keys[i % len(keys)]), 8)
        win.use_layout(keys[0])
        settle()
        timed("page 剪輯/聲音/製圖", lambda i: win.set_page(i % 3), 9)
        win.set_page(0)
        settle()
        for a, b, name in ((0, 1, "剪輯 → 聲音"), (1, 2, "聲音 → 製圖"), (2, 0, "製圖 → 剪輯")):
            ts = []
            for _ in range(4):
                win.set_page(a)
                settle()
                t = time.perf_counter()
                win.set_page(b)
                settle()
                ts.append((time.perf_counter() - t) * 1000)
            res["page " + name] = statistics.median(ts)
        win.set_page(0)
        tl.select(clips[0])
        settle()
        timed("undo + redo", lambda i: (win.history.undo(), win.history.redo()) if hasattr(win.history, "undo")
              else None, 10)
        pv = win.preview
        c = pv.rect().center()
        timed("mouse move over preview", lambda i: QTest.mouseMove(pv, QPoint(c.x() + (i % 20) * 10, c.y())), 40)
        timed("mouse move over timeline", lambda i: QTest.mouseMove(tl, QPoint(200 + (i % 40) * 15, 60)), 40)
        if prof:
            prof.disable()
            prof.dump_stats(prof_out)
        print(json.dumps(res))
        sys.stdout.flush()
        os._exit(0)

    def safe():
        try:
            run()
        except BaseException:
            import traceback
            traceback.print_exc()
            sys.stdout.flush()
            os._exit(1)
    QTimer.singleShot(1500, safe)
    app.exec()


def main(argv):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("sources", nargs="*", help="label=path of source trees to time (default: this one)")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--profile")
    ap.add_argument("--sample", help="one run, the main thread's stack every 2 ms while the project opens, written here")
    ap.add_argument("--home", default=benchhome.DEFAULT_ROOT)
    a = ap.parse_args(argv)
    sources = benchhome.parse_sources(a.sources)
    root = benchhome.prepare(a.home)

    def args_for(_label):
        return ["--project", benchhome.copy_project(a.project, root)]     # a fresh copy for every run
    if a.sample:
        src = next(iter(sources.values()))
        print(benchhome.run_child(__file__, args_for(None) + ["--sample", os.path.abspath(a.sample)], root, src))
        return
    if a.profile:
        src = next(iter(sources.values()))
        print(benchhome.run_child(__file__, args_for(None) + ["--profile", os.path.abspath(a.profile)], root, src))
        return
    res = benchhome.interleave(__file__, args_for, sources, a.runs, root)
    keys = []
    for k in OPS:
        keys += [k] if k.startswith(("open project", "zoom: ")) or "→" in k else [k, k + " worst"]
    benchhome.table(res, keys)


if __name__ == "__main__":
    if "--child" in sys.argv:
        child(sys.argv[1:])
    else:
        main(sys.argv[1:])
