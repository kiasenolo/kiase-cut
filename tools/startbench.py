"""How long KiaseCut takes to start, as the user starts it (mw.run), on the real display, in an isolated HOME.

    python tools/startbench.py                       this tree, 5 runs
    python tools/startbench.py --runs 7 before=/path/to/old/tree after=.
                                                     two trees, runs taking turns (A B A B ...), side by side
    python tools/startbench.py --project some.kiasecut.json   also open a copy of this project
    python tools/startbench.py --profile out.prof    one run under cProfile (numbers ~1.3x slower), for where it goes

Each run is a fresh process (see tools/benchhome.py: settings copied, Library / Projects empty real folders,
.pyc on). Times are from the script's start: imports done, MainWindow() started / built, go() reached, and the
event loop idle 300 ms later (first paints and queued single shots done).
Run it under the memory cap (see tools/benchhome.py).
"""
import os
import sys
import time

T0 = time.perf_counter()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import benchhome  # noqa: E402

MARKS = ["imports", "MainWindow() start", "MainWindow() built", "go(): begin_session", "idle after go"]


SAMPLES = []


def start_sampler(out, every=0.002):
    """Every `every` s, note the main thread's stack (wall clock, so time in Qt's C++ counts for the Python line that
    called it); written to out by write_samples()."""
    import threading
    main = threading.main_thread().ident

    def loop():
        while True:
            f = sys._current_frames().get(main)
            st = []
            while f is not None:
                st.append(f"{f.f_code.co_filename.split('/kiasecut/')[-1]}:{f.f_code.co_name}:{f.f_lineno}")
                f = f.f_back
            SAMPLES.append((time.perf_counter() - T0, st[::-1]))
            time.sleep(every)
    threading.Thread(target=loop, daemon=True).start()


def write_samples(out):
    with open(out, "w") as f:
        for t, st in list(SAMPLES):
            f.write(f"{t * 1000:.1f}\t" + " > ".join(st) + "\n")


def child(argv):
    import json
    benchhome.source_path()
    prof_out = argv[argv.index("--profile") + 1] if "--profile" in argv else None
    project = argv[argv.index("--project") + 1] if "--project" in argv else None
    sample_out = argv[argv.index("--sample") + 1] if "--sample" in argv else None
    if sample_out:
        start_sampler(sample_out)
    prof = None
    if prof_out:
        import cProfile
        prof = cProfile.Profile()
        prof.enable()
    marks = {}

    def mark(n):
        marks[n] = (time.perf_counter() - T0) * 1000

    import kiasecut.ui.main_window as mw
    mark("imports")
    from PySide6.QtCore import QTimer
    MW = mw.MainWindow
    _init = MW.__init__

    def init(self, *a, **k):
        mark("MainWindow() start")
        _init(self, *a, **k)
        mark("MainWindow() built")
    MW.__init__ = init
    MW.relink = lambda *a, **k: True
    _bs = MW.begin_session

    def bs(self, *a, **k):
        mark("go(): begin_session")
        r = _bs(self, *a, **k)

        def done():
            mark("idle after go")
            if prof:
                prof.disable()
                prof.dump_stats(prof_out)
            if sample_out:
                write_samples(sample_out)
            marks["MainWindow() alone"] = marks["MainWindow() built"] - marks["MainWindow() start"]
            print(json.dumps(marks))
            sys.stdout.flush()
            os._exit(0)
        QTimer.singleShot(300, done)
        return r
    MW.begin_session = bs
    mw.run(["kiasecut"] + ([project] if project else []))


def main(argv):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("sources", nargs="*", help="label=path of source trees to time (default: this one)")
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--project")
    ap.add_argument("--profile")
    ap.add_argument("--sample", help="one run, the main thread's stack every 2 ms written here (wall clock)")
    ap.add_argument("--home", default=benchhome.DEFAULT_ROOT)
    a = ap.parse_args(argv)
    sources = benchhome.parse_sources(a.sources)
    root = benchhome.prepare(a.home)
    extra = []
    if a.project:
        extra += ["--project", benchhome.copy_project(a.project, root)]
    if a.profile:
        label, src = next(iter(sources.items()))
        benchhome.run_child(__file__, extra, root, src)              # warm .pyc / caches
        r = benchhome.run_child(__file__, extra + ["--profile", os.path.abspath(a.profile)], root, src)
        print(r)
        return
    if a.sample:
        label, src = next(iter(sources.items()))
        benchhome.run_child(__file__, extra, root, src)
        print(benchhome.run_child(__file__, extra + ["--sample", os.path.abspath(a.sample)], root, src))
        return
    res = benchhome.interleave(__file__, lambda label: extra, sources, a.runs, root)
    benchhome.table(res, MARKS[:3] + ["MainWindow() alone"] + MARKS[3:])


if __name__ == "__main__":
    if "--child" in sys.argv:
        child(sys.argv[1:])
    else:
        main(sys.argv[1:])
