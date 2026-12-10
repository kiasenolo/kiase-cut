"""How long every node takes: each node of the add menu (as tests/test_every_node.py builds them: the clip's picture in its picture
inputs, its first output shown) drawn by the GPU renderer at 1920 x 1080 on a clip that moves a little every frame, so that nothing is
kept from one frame to the next. The time of the same clip with an empty graph (Input -> Output) is taken off.

    python tools/nodebench.py [--path] [--top N] [--frames N] [--size WxH] [part of a node's name ...]

--path: the nodes of a 路徑效果, on a shape. Run it under a memory cap (a shader gone wrong can take all there is):
    systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 -- python tools/nodebench.py
"""
import copy
import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("KIASECUT_NO_WIKI_DEMOS", "1")

from tests import test_every_node as T  # noqa: E402


def main(argv):
    def option(name, default):
        if name in argv:
            i = argv.index(name)
            value = argv[i + 1]
            del argv[i:i + 2]
            return value
        return default

    top, frames = int(option("--top", "40")), int(option("--frames", "6"))
    T.W, T.H = (int(x) for x in option("--size", "1920x1080").split("x"))
    path = "--path" in argv
    wanted = [a for a in argv if not a.startswith("--")]

    case = type("Bench", (T.PathEffectTests if path else T.NodeEffectTests,), {"runTest": lambda self: None})
    case.setUpClass()
    x = case()
    if path:                                       # (a shape of a real size: half the frame)
        fresh = x.fresh

        def bigger():
            root, e = fresh()
            c = root["tracks"][0]["clips"][0]
            c["asset"].update(w=T.W // 2, h=T.H // 2)
            c["media"].update(width=T.W // 2, height=T.H // 2)
            return root, e
        x.fresh = bigger

    def timed(root):
        """The median seconds of a frame, each one with the clip somewhere else."""
        clip = root["tracks"][0]["clips"][0]
        took = []
        for i in range(frames + 2):
            clip["transform"]["x"] = 0.0005 * (i + 1)
            began = time.perf_counter()
            x.gl.render(copy.deepcopy(root), T.FRAME + i, T.W, T.H)
            took.append(time.perf_counter() - began)
        errors = list(x.gl.errors)
        del x.gl.errors[:]
        return statistics.median(took[2:]), took[0], errors      # (the first two: shaders being made)

    root, e = x.fresh()
    T.ng.connect(e["graph"], "input", "output", "src")
    base = timed(root)[0]
    print(f"{'GLRenderer' if x.have_gl else 'no OpenGL'}  {T.W} x {T.H}  empty graph {base * 1000:.1f} ms", flush=True)
    rows = []
    for label, node in x.nodes():
        if wanted and not any(w in label for w in wanted):
            continue
        try:
            root, e, nid = x.build(node)
            if not x.first_shown(root, e, nid):
                continue
            frame, first, errors = timed(root)
        except Exception as exc:
            print(f"  {label}: {type(exc).__name__}: {exc}", flush=True)
            continue
        rows.append((frame - base, first, label, errors))
        if wanted:
            print(f"{(frame - base) * 1000:8.1f} ms  first {first * 1000:7.0f} ms  {label} {errors or ''}", flush=True)
    rows.sort(reverse=True)
    print(f"\n{len(rows)} nodes; the slowest {top} (a frame, the empty graph taken off; the first frame with its shaders):")
    for frame, first, label, errors in rows[:top]:
        print(f"{frame * 1000:8.1f} ms  first {first * 1000:7.0f} ms  {label} {errors or ''}")
    slow_first = sorted(rows, key=lambda r: -r[1])[:15]
    print("\nthe slowest first frames:")
    for frame, first, label, _errors in slow_first:
        print(f"{first * 1000:8.0f} ms  {label}")


if __name__ == "__main__":
    main(sys.argv[1:])
