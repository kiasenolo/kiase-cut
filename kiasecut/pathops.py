"""路徑運算 (boolean operations on outlines) that stay quick on any path.

Qt's QPainterPath.united / subtracted / intersected grow far faster than the points of a path that crosses itself: one of
800 points in a boolean group took ~30 s, 1500 points minutes, and the program stood still meanwhile (Qt keeps Python's
lock all that time, so not even another thread can go on). Here the outlines are flattened into polygons (curves to lines
finer than a pixel at the scale they are drawn at) and combined by Clipper (Angus Johnson's polygon clipper, Boost
licence, through the pyclipper package). Where pyclipper is not there (a build without it) Qt's operations are used as
before.

Clipper lets go of Python's lock while it works, so a long one in the preview's render thread leaves the interface free
(measured: the main thread never waited more than 10 ms while Clipper spent minutes on a polygon of a million points). What
holds the lock (turning outlines into numbers and back) goes with the points, and they are kept to MAX_POINTS (_lean).

Results are kept (keyed by what went in: the outlines, their fill rules, the operation and the flattening), so a group
that does not change is not worked out again on every frame - dragging an operand works it out once per change.

    path = pathops.combine("subtract", [a, b, c], scale=2.0)     # a minus b minus c, for drawing at 2 px per unit
"""
import hashlib
import math
import threading
from collections import OrderedDict

import numpy as np
from PySide6.QtCore import QByteArray, QDataStream, QIODevice, Qt
from PySide6.QtGui import QPainterPath, QTransform

try:
    import pyclipper
except Exception:                                   # (not installed / not built for this platform: Qt's operations)
    pyclipper = None

OPS = ("union", "subtract", "intersect", "xor")
UNIT = 1024                     # Clipper works on whole numbers: 1/1024 of a unit (a canvas px)
FLAT = 4                        # curves flattened to within 0.5 / (FLAT * scale) units (Qt flattens to 0.5 at the scale given)
LIMIT = 2.0 ** 60 / UNIT        # outlines reaching further than this (units) go to Qt (Clipper's numbers end at 2^62)
KEEP = 64                       # results kept (at most)
KEEP_POINTS = 4_000_000         # and points in them all (~100 MB): a path crossing itself everywhere can give millions
_cache = OrderedDict()
_lock = threading.Lock()
stats = {"clipper": 0, "qt": 0, "kept": 0, "lean": 0}          # (how results were got: for tests and tools/stress.py)

_ELEM = np.dtype([("type", ">i4"), ("x", ">f8"), ("y", ">f8")])


def available():
    """Whether the quick operations (Clipper) are there."""
    return pyclipper is not None


def flatness(scale):
    """The flattening factor for drawing at `scale` px per unit: a power of 2 at or above it (so zooming changes it - and
    works the result out again - only at each doubling), times FLAT."""
    s = scale if (scale and math.isfinite(scale) and scale > 0) else 1.0
    return FLAT * 2.0 ** max(0, math.ceil(math.log2(min(max(s, 1.0), 4096.0)) - 1e-9))


# -- QPainterPath <-> polygons -----------------------------------------------------------------------------------------------
def _bytes(obj):
    ba = QByteArray()
    s = QDataStream(ba, QIODevice.WriteOnly)
    s << obj
    return bytes(ba)


def polygons(path, flat=FLAT):
    """The subpaths of QPainterPath path as float64 arrays of points (n x 2), curves flattened to within 0.5 / flat units."""
    out = []
    if path.isEmpty():
        return out
    k = float(flat)
    ba = QByteArray()
    s = QDataStream(ba, QIODevice.WriteOnly)
    for poly in path.toSubpathPolygons(QTransform.fromScale(k, k)):
        s << poly
    data = bytes(ba)
    at = 0
    while at < len(data):
        n = int.from_bytes(data[at:at + 4], "big")
        pts = np.frombuffer(data, ">f8", 2 * n, at + 4).reshape(n, 2)
        at += 4 + 16 * n
        if n >= 3:
            out.append(pts.astype(np.float64) / k)
    return out


def path_of(polys, fill=Qt.OddEvenFill):
    """A QPainterPath of closed polygons (arrays or lists of n x 2 points), built in one go."""
    polys = [np.asarray(p, np.float64).reshape(-1, 2) for p in polys if len(p) >= 3]
    path = QPainterPath()
    path.setFillRule(fill)
    if not polys:
        return path
    total = sum(len(p) + 1 for p in polys)
    rec = np.empty(total, _ELEM)
    at = 0
    for p in polys:
        n = len(p)
        rec["type"][at] = 0                             # MoveToElement, LineToElement..., back to the start
        rec["type"][at + 1:at + n + 1] = 1
        rec["x"][at:at + n], rec["y"][at:at + n] = p[:, 0], p[:, 1]
        rec["x"][at + n], rec["y"][at + n] = p[0, 0], p[0, 1]
        at += n + 1
    last = total - len(polys[-1]) - 1
    data = (np.array([total], ">i4").tobytes() + rec.tobytes()
            + np.array([last, 0 if fill == Qt.OddEvenFill else 1], ">i4").tobytes())
    ba = QByteArray(data)                               # (kept while the stream reads it)
    s = QDataStream(ba, QIODevice.ReadOnly)
    s >> path
    return path


# -- combining -----------------------------------------------------------------------------------------------------------
# Polygons are int64 arrays (n x 2, in 1/UNIT units). A list of them filled even-odd is the XOR of their regions - what
# lets a big operand be cut in pieces (_step): Clipper 1 slows down far more than the points on a result of many small
# pieces touching each other (what a path crossing itself everywhere gives), so a 4-point shape united with such a result
# of 500 000 points took 36 s in one go, and well under a second piece by piece.
PIECE = 64                      # polygons in an operand beyond which it is cut in pieces
PIECE_POINTS = 4096             # points in one piece (at most)
# A result can also come out as a few polygons of a million points, nearly all of them in slivers far thinner than a px -
# a path crossing itself everywhere, in a nest of groups (stress seed 392395135: one polygon of 1 135 683 points). Clipper
# then took minutes over the next 8-point operand. So:
CLEAN_AT = 20_000               # points in an operand / result beyond which it keeps only those it needs (simplified)
MAX_POINTS = 250_000            # and beyond which (a safety net, lossy) ever fewer until it has fewer than these
# A path of 1500 points crossing itself everywhere XORed with two rectangles took Clipper 20 s, the path on its own 1.4 s
# and then the XOR (of 625 polygons: in pieces, _step) no time (stress seed 448955963). So:
ALONE_AT = 500                  # points in an operand beyond which it is first worked out on its own


def _rule(path):
    return pyclipper.PFT_EVENODD if path.fillRule() == Qt.OddEvenFill else pyclipper.PFT_NONZERO


def _ints(path, flat):
    return [np.rint(p * UNIT).astype(np.int64) for p in polygons(path, flat)]


def _execute(ct, subj, subj_rule, clip=(), clip_rule=None):
    c = pyclipper.Pyclipper()
    added = False
    for paths, kind in ((subj, pyclipper.PT_SUBJECT), (clip, pyclipper.PT_CLIP)):
        for p in paths:
            try:
                c.AddPath(p.tolist(), kind, True)
                added = True
            except pyclipper.ClipperException:          # (no area: all on one line / one point)
                pass
    if not added:
        return []
    got = c.Execute(ct, subj_rule, subj_rule if clip_rule is None else clip_rule)
    return [np.array(p, np.int64) for p in got]


def simplified(p, eps, rounds=64):
    """Closed polygon p (n x 2) keeping only the points it needs to stay within eps of itself (Douglas - Peucker: every
    point dropped is within eps of the line that replaces it, measured from the points kept, so nothing creeps). All the
    stretches of the outline are split a round at a time with numpy; what is still unsplit after `rounds` keeps all its
    points (exact, merely not as lean)."""
    n = len(p)
    if n < 4:
        return p
    pts = np.vstack([p, p[:1]]).astype(np.float64)
    keep = np.zeros(n + 1, bool)
    far = int(np.argmax(((pts[:n] - pts[0]) ** 2).sum(1)))
    keep[[0, far, n]] = True
    s, e = np.array([0, far]), np.array([far, n])
    for _ in range(rounds):
        on = e - s > 1
        s, e = s[on], e[on]
        if not len(s):
            break
        inner = e - s - 1
        start = np.concatenate([[0], np.cumsum(inner)[:-1]])
        seg = np.repeat(np.arange(len(s)), inner)
        idx = s[seg] + np.arange(len(seg)) - start[seg] + 1
        a, b, q = pts[s[seg]], pts[e[seg]], pts[idx]
        ab, aq = b - a, q - a                           # (how far from the stretch between them, not its line: the
        ln2 = (ab * ab).sum(1)                          # outline may run past its ends and back)
        u = np.clip((aq * ab).sum(1) / np.where(ln2 > 0, ln2, 1.0), 0.0, 1.0)
        off = aq - u[:, None] * ab
        d = np.hypot(off[:, 0], off[:, 1])
        top = np.maximum.reduceat(d, start)
        split = top > eps
        if not split.any():
            break
        hit = (d == top[seg]) & split[seg]
        _, first = np.unique(seg[hit], return_index=True)
        k = idx[np.flatnonzero(hit)[first]]
        keep[k] = True
        s, e = np.concatenate([s[split], k]), np.concatenate([k, e[split]])
    else:
        for a_, b_ in zip(s, e):                        # (still unsplit: all their points)
            keep[a_:b_] = True
    return p[keep[:n]]


def _lean(polys, tol):
    """polys (int64 arrays) with, when they have more than CLEAN_AT points, the points each needs to stay within tol of
    itself (1/UNIT units: the flattening, far below a picture px) - which takes away the slivers thinner than that, and
    with them nearly all the points of a path crossing itself everywhere (one of 1 768 259 points: 1 500 points). While
    still more than MAX_POINTS: within twice as far (the safety net: lossy, but nothing stands still for minutes). A few
    thousand points (any ordinary outline) stay exactly as they are. (Clipper's own CleanPolygons ate a circle of 600 000
    points whole: each point dropped measured from the next, one by one.)"""
    n = sum(len(p) for p in polys)
    if n <= CLEAN_AT:
        return polys
    eps = max(float(tol), 1.0)
    for _ in range(24):
        got = [q.tolist() for q in (simplified(p, eps) for p in polys) if len(q) >= 3]
        got = [np.array(q, np.int64) for q in pyclipper.CleanPolygons(got, eps) if len(q) >= 3]
        stats["lean"] += 1
        if sum(len(p) for p in got) <= MAX_POINTS:
            return got
        eps *= 2
    return got


def _boxes(polys):
    return np.array([(p[:, 0].min(), p[:, 1].min(), p[:, 0].max(), p[:, 1].max()) for p in polys], np.int64).reshape(-1, 4)


def _pieces(polys):
    """polys (a list) in pieces of nearby polygons, each at most PIECE_POINTS points (or one polygon)."""
    order = np.argsort(_boxes(polys)[:, 0], kind="stable")
    piece, n = [], 0
    for i in order:
        p = polys[i]
        if piece and n + len(p) > PIECE_POINTS:
            yield piece
            piece, n = [], 0
        piece.append(p)
        n += len(p)
    if piece:
        yield piece


def _step(op, a, a_rule, b, b_rule):
    """Polygons of a op b (each filled by its rule): filled even-odd, they may overlap."""
    eo = pyclipper.PFT_EVENODD
    ct = {"union": pyclipper.CT_UNION, "subtract": pyclipper.CT_DIFFERENCE, "intersect": pyclipper.CT_INTERSECTION,
          "xor": pyclipper.CT_XOR}[op]
    first = len(a) >= len(b)
    big, big_rule, small, small_rule = (a, a_rule, b, b_rule) if first else (b, b_rule, a, a_rule)
    if len(big) <= PIECE or big_rule != eo:
        return _execute(ct, a, a_rule, b, b_rule)
    if small_rule != eo:                                # (by its own rule first: then even-odd is the same)
        small = _execute(pyclipper.CT_UNION, small, small_rule)
    if op == "xor":                                     # big XOR small: one or the other, as even-odd fills them
        return list(big) + list(small)
    if not small:
        return [] if op == "intersect" or (op == "subtract" and not first) else list(big)
    sb = _boxes(small)
    box = (sb[:, 0].min(), sb[:, 1].min(), sb[:, 2].max(), sb[:, 3].max())
    bb = _boxes(big)
    near = (bb[:, 0] <= box[2]) & (bb[:, 2] >= box[0]) & (bb[:, 1] <= box[3]) & (bb[:, 3] >= box[1])
    far = [p for p, k in zip(big, near) if not k]       # (polygons away from small: small does nothing to them)
    near = [p for p, k in zip(big, near) if k]
    out = []
    if op == "union":                                   # small XOR (each piece minus small)
        out = list(small) + far
        for piece in _pieces(near):
            out += _execute(pyclipper.CT_DIFFERENCE, piece, eo, small, eo)
    elif op == "intersect" or not first:                # (each piece with small; small minus big: small XOR that)
        out = [] if op == "intersect" else list(small)
        for piece in _pieces(near):
            out += _execute(pyclipper.CT_INTERSECTION, piece, eo, small, eo)
    else:                                               # big minus small: each piece minus small
        out = far
        for piece in _pieces(near):
            out += _execute(pyclipper.CT_DIFFERENCE, piece, eo, small, eo)
    return out


def _clipper(op, qpaths, flat):
    tol = 0.5 * UNIT / flat                             # (the flattening, in 1/UNIT units)
    ints = [_lean(_ints(q, flat), tol) for q in qpaths]
    rules = [_rule(q) for q in qpaths]
    eo, nz = pyclipper.PFT_EVENODD, pyclipper.PFT_NONZERO
    alone = [False] * len(ints)                         # (already worked out on its own)
    try:
        for i, p in enumerate(ints):
            if sum(len(x) for x in p) > ALONE_AT:       # a long outline first on its own (by its rule: the same region)
                ints[i], rules[i], alone[i] = _lean(_execute(pyclipper.CT_UNION, p, rules[i]), tol), eo, True
        if op == "union" and len(ints) > 4:
            # many outlines: each on its own (by its fill rule: outer edges one way round, holes the other), then all at once
            parts = []
            for p, r, done in zip(ints, rules, alone):
                parts += (list(p) if done else _execute(pyclipper.CT_UNION, p, r)) if p else []
            got = _lean(_execute(pyclipper.CT_UNION, _lean(parts, tol), nz), tol) if parts else []
        else:
            got, rule = ints[0], rules[0]
            for p, r in zip(ints[1:], rules[1:]):
                got = _lean(_step(op, got, rule, p, r), tol)
                rule = eo
    except pyclipper.ClipperException:
        return None
    return path_of([p / UNIT for p in got])


def _qt(op, qpaths):
    path = qpaths[0]
    for other in qpaths[1:]:
        if op == "subtract":
            path = path.subtracted(other)
        elif op == "intersect":
            path = path.intersected(other)
        elif op == "xor":
            path = path.united(other).subtracted(path.intersected(other))
        else:
            path = path.united(other)
    return path


def _reach(qpaths):
    r = 0.0
    for q in qpaths:
        b = q.boundingRect()
        r = max(r, abs(b.left()), abs(b.right()), abs(b.top()), abs(b.bottom()))
    return r


def combine(op, qpaths, scale=1.0):
    """The QPainterPath of boolean operation op ("union", "subtract", "intersect", "xor") over qpaths, in order (the first
    minus / with / ... the next, then the next ...), each outline filled by its own fill rule. scale: px per unit where the
    result is drawn (curves are flattened finer for larger scales). Only one path: it as it is. The paths must be all
    numbers (vector.combine_paths sees to it)."""
    op = op if op in OPS else "union"
    qpaths = list(qpaths)
    if not qpaths:
        return QPainterPath()
    if len(qpaths) == 1:
        return qpaths[0]
    flat = flatness(scale)
    quick = pyclipper is not None and _reach(qpaths) < LIMIT
    h = hashlib.sha1()
    for q in qpaths:
        b = _bytes(q)
        h.update(len(b).to_bytes(8, "little") + b)
    key = (op, flat if quick else 0.0, h.digest())
    with _lock:
        got = _cache.get(key)
        if got is not None:
            _cache.move_to_end(key)
            stats["kept"] += 1
            return QPainterPath(got)
    got = _clipper(op, qpaths, flat) if quick else None
    if got is None:
        got = _qt(op, qpaths)
        stats["qt"] += 1
    else:
        stats["clipper"] += 1
    with _lock:
        _cache[key] = got
        total = sum(p.elementCount() for p in _cache.values())
        while len(_cache) > 1 and (len(_cache) > KEEP or total > KEEP_POINTS):
            total -= _cache.popitem(last=False)[1].elementCount()
    return QPainterPath(got)


def forget():
    """Drop the kept results (tests; memory)."""
    with _lock:
        _cache.clear()
