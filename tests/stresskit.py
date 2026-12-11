"""Helpers of the stress tests (tests/test_stress_*.py; tools/stress.py uses them too): a seeded random source whose seed is
printed (KIASECUT_STRESS_SEED=<n> repeats a run), and scenes built from the editor's own data: shapes, pen paths, texts,
nested boolean groups. Not a test file itself (no test_ prefix)."""
import json
import math
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from kiasecut import assets, edit, project  # noqa: E402

S = 1_000_000
OPS = ("union", "subtract", "intersect", "xor")


def seeded(name):
    """random.Random for one test: KIASECUT_STRESS_SEED when set, else a new seed - printed either way (stderr, which
    tools/run_tests.py shows for a failed file) so a failure can be run again with the same seed."""
    env = os.environ.get("KIASECUT_STRESS_SEED")
    seed = int(env) if env else random.SystemRandom().randrange(1, 10 ** 9)
    print(f"[stress] {name}: seed {seed}  (KIASECUT_STRESS_SEED={seed} repeats it)", file=sys.stderr)
    return random.Random(seed), seed


def tf(**kw):
    t = {"x": 0.0, "y": 0.0, "scale": 1.0, "rotation": 0.0, "opacity": 1.0}
    t.update(kw)
    return t


def base(cid, dur=2 * S, **kw):
    c = {"id": cid, "type": "image", "name": cid, "start_us": 0, "duration_us": dur, "source_start_us": 0,
         "media": {"path": "/none.svg", "width": 192, "height": 108}, "transform": tf()}
    c.update(kw)
    return c


def shape(cid, key="shape.rect", color="#00ff00", w=400.0, h=300.0, **t):
    c = base(cid)
    a = assets.make(assets.get(key), color, "#000000", 1920, 1080)
    a.update(w=w, h=h)
    c["asset"], c["media"] = a, {"path": "/none.svg", "width": w, "height": h}
    c["transform"].update(t)
    return c


def path_clip(cid, paths, color="#ff00ff", **t):
    """A pen path clip of paths (canvas px, y down), placed where the paths are drawn (then moved by t)."""
    params, (cx, cy) = assets.path_params(paths, color)
    c = base(cid)
    c["asset"], c["media"] = params, {"path": "/none.svg", "width": params["w"], "height": params["h"]}
    c["transform"].update(x=(cx - 960) / 960, y=(540 - cy) / 540)
    c["transform"].update(t)
    return c


def text_clip(cid, content="KIASE", size=30.0, **t):
    return {"id": cid, "type": "text", "name": cid, "start_us": 0, "duration_us": 2 * S, "source_start_us": 0,
            "transform": tf(**t), "text": {"content": content, "size": size, "color": [1.0, 1.0, 1.0], "align": "center",
                                           "stroke_on": False}}


def polygon(pts, closed=True, smooth=0.0):
    """A path part through pts (px); smooth > 0 gives every node handles that long along the line to its neighbours."""
    nodes = []
    n = len(pts)
    for i, (x, y) in enumerate(pts):
        if smooth:
            px, py = pts[i - 1]
            qx, qy = pts[(i + 1) % n]
            dx, dy = (qx - px) * smooth, (qy - py) * smooth
            nodes.append([x, y, -dx, -dy, dx, dy])
        else:
            nodes.append([x, y, 0.0, 0.0, 0.0, 0.0])
    return {"nodes": nodes, "closed": closed}


def random_paths(rng, kind=None, n=None, cx=960.0, cy=540.0, r=300.0):
    """One of the nasty path kinds: many points, self-crossing (a star polygon), zero area (a line folded on itself),
    coincident edges (two squares sharing one), a single point, holes (two parts)."""
    kind = kind or rng.choice(("many", "star", "flat", "coincident", "point", "holes", "smooth"))
    if kind == "many":
        n = n or rng.randint(200, 600)
        pts = [(cx + r * (0.6 + 0.4 * rng.random()) * math.cos(2 * math.pi * i / n),
                cy + r * (0.6 + 0.4 * rng.random()) * math.sin(2 * math.pi * i / n)) for i in range(n)]
        return [polygon(pts)]
    if kind == "star":                                   # {7/3}: every edge crosses others
        k = n or rng.choice((5, 7, 9, 11))
        pts = [(cx + r * math.cos(2 * math.pi * (i * (k // 2)) / k), cy + r * math.sin(2 * math.pi * (i * (k // 2)) / k))
               for i in range(k)]
        return [polygon(pts)]
    if kind == "flat":                                   # all on one line: no area at all
        return [polygon([(cx - r, cy), (cx + r, cy), (cx, cy), (cx - r / 2, cy)])]
    if kind == "coincident":
        return [polygon([(cx - r, cy - r), (cx, cy - r), (cx, cy + r), (cx - r, cy + r)]),
                polygon([(cx, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx, cy + r)])]
    if kind == "point":
        return [polygon([(cx, cy), (cx, cy), (cx, cy)])]
    if kind == "holes":
        return [polygon([(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)]),
                polygon([(cx - r / 2, cy - r / 2), (cx - r / 2, cy + r / 2), (cx + r / 2, cy + r / 2), (cx + r / 2, cy - r / 2)])]
    n = n or rng.randint(5, 40)
    pts = [(cx + r * rng.uniform(-1, 1), cy + r * rng.uniform(-1, 1)) for _ in range(n)]
    return [polygon(pts, smooth=rng.uniform(0.05, 0.4))]


def project_of(clips, width=1920, height=1080):
    """A project with each clip on a track of its own (first on top), linked."""
    p = project.new(width, height, 30)
    p["tracks"] = [{"id": f"t{i}", "kind": "video", "name": "v", "clips": [c]} for i, c in enumerate(clips)]
    project.refresh_duration(p)
    return project.link(p)


def random_transform(rng, uneven=True):
    t = dict(x=rng.uniform(-0.3, 0.3), y=rng.uniform(-0.3, 0.3), rotation=rng.uniform(-180, 180), scale=rng.uniform(0.6, 1.4))
    if uneven:
        t.update(scale_y=t["scale"] * rng.uniform(0.5, 2.0), scale_link=False)
    return t


def operand(rng, cid):
    """A random boolean operand: a shape, a nasty pen path or a text."""
    what = rng.random()
    cx, cy = rng.uniform(500, 1400), rng.uniform(250, 800)
    if what < 0.25:
        key = rng.choice(("shape.rect", "shape.circle", "shape.star", "shape.heart", "shape.ring", "shape.triangle"))
        return shape(cid, key, w=rng.uniform(100, 700), h=rng.uniform(100, 500), x=(cx - 960) / 960, y=(540 - cy) / 540,
                     rotation=rng.uniform(-90, 90))
    if what < 0.35:
        return text_clip(cid, rng.choice(("KIASE", "字型 AV", "Wg@")), size=rng.uniform(10, 60), x=(cx - 960) / 960,
                         y=(540 - cy) / 540)
    return path_clip(cid, random_paths(rng, cx=cx, cy=cy, r=rng.uniform(40, 350)))


def nested_booleans(rng, depth=5, per_level=2):
    """(project, [group ids outermost first], [operand ids]): a group of booleans `depth` deep - each level a boolean group
    (a random op) of the level below and per_level fresh operands, every group moved, turned and scaled unevenly."""
    ids = iter(range(10 ** 6))
    clips = [operand(rng, f"o{next(ids)}") for _ in range(per_level + 1)]
    p = project_of(clips)
    operands = [c["id"] for c in clips]
    inner = edit.make_group(p, p, operands)
    edit.set_group_boolean(p, inner["id"], rng.choice(OPS))
    inner["transform"].update(random_transform(rng))
    groups = [inner["id"]]
    for _ in range(depth - 1):
        fresh = [operand(rng, f"o{next(ids)}") for _ in range(per_level)]
        for c in fresh:                                   # (each on a new top track of the level, as a drop puts it)
            p["tracks"].insert(0, {"id": f"t{c['id']}", "kind": "video", "name": "v", "clips": [c]})
        project.link(p)
        operands += [c["id"] for c in fresh]
        g = edit.make_group(p, p, [groups[0]] + [c["id"] for c in fresh])
        edit.set_group_boolean(p, g["id"], rng.choice(OPS))
        g["transform"].update(random_transform(rng))
        groups.insert(0, g["id"])
    project.refresh_duration(p)
    return p, groups, operands


def canonical(p):
    """The project as stored, keys sorted (what undo / save must give back)."""
    return json.dumps(json.loads(project.dumps(p)), sort_keys=True, ensure_ascii=False)


def pixels(img):
    """A QImage as a numpy array (h, w, 4) uint8 (copied)."""
    import numpy as np
    from PySide6.QtGui import QImage
    img = img.convertToFormat(QImage.Format_RGBA8888)
    ptr = img.constBits()
    a = np.frombuffer(ptr, np.uint8, img.sizeInBytes()).reshape(img.height(), img.bytesPerLine())[:, :img.width() * 4]
    return a.reshape(img.height(), img.width(), 4).copy()


class Timer:
    """with Timer() as t: ...; t.secs"""

    def __enter__(self):
        self.t0 = time.perf_counter()
        return self

    def __exit__(self, *exc):
        self.secs = time.perf_counter() - self.t0


class watchdog:
    """with watchdog(60, "what"): ... - a block still running after secs prints every thread's stack and ends the process
    (a hang shows where it is, instead of the whole file being stopped by tools/run_tests.py with nothing to go on)."""

    def __init__(self, secs, what=""):
        self.secs, self.what = secs, what

    def __enter__(self):
        import faulthandler
        if self.what:
            print(f"[stress] (watchdog {self.secs} s: {self.what})", file=sys.stderr, flush=True)
        faulthandler.dump_traceback_later(self.secs, exit=True)
        return self

    def __exit__(self, *exc):
        import faulthandler
        faulthandler.cancel_dump_traceback_later()


def rss_mb():
    """This process's resident memory now, MB (Linux; 0 elsewhere)."""
    try:
        with open("/proc/self/statm") as fh:
            return int(fh.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 2 ** 20
    except (OSError, ValueError):
        return 0.0


def huge_png(path, w=20000, h=20000, complete=True):
    """A real w x h grey PNG (all one value: a few hundred KB on disk, w*h*4 bytes once decoded); complete=False: only its
    header and a broken start of the pixels (a file cut short)."""
    import struct
    import zlib

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0)))
        if not complete:
            fh.write(chunk(b"IDAT", zlib.compress(b"\x00" * 1000)[:20]))
            return path
        z = zlib.compressobj(9)
        row = b"\x00" + b"\x80" * w
        data = bytearray()
        for _ in range(h):
            data += z.compress(row)
        data += z.flush()
        fh.write(chunk(b"IDAT", bytes(data)) + chunk(b"IEND", b""))
    return path


class seeded_ids:
    """with seeded_ids(seed): ... - the ids edits make (uuid4 in edit.py) come from a random source of that seed,
    so a run of random edits is the same again with the same seed (ids are part of what the edits pick)."""

    def __init__(self, seed):
        self.rng = random.Random(f"ids {seed}")

    def __enter__(self):
        import types
        import uuid
        from kiasecut import edit as _edit
        fake = types.SimpleNamespace(uuid4=lambda: uuid.UUID(int=self.rng.getrandbits(128), version=4), UUID=uuid.UUID)
        self.saved = [(_edit, _edit.uuid)]
        for m, _ in self.saved:
            m.uuid = fake
        return self

    def __exit__(self, *exc):
        for m, u in self.saved:
            m.uuid = u
