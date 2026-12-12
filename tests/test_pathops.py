"""路徑運算的算法 (kiasecut/pathops.py): Clipper gives the same regions as Qt's QPainterPath booleans (fill rules kept: odd-even
and winding), curves stay smooth at any scale, results are kept, odd input (empty, a point, a line, huge numbers) works, and
the work leaves Python's lock to the other threads (the UI goes on while a frame with a big boolean is drawn)."""
import math
import os
import random
import sys
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPolygonF  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kiasecut import pathops, vector  # noqa: E402

APP = QApplication.instance() or QApplication([])
QUICK = unittest.skipUnless(pathops.available(), "pyclipper is not installed: Qt's booleans are used")


def poly(pts, rule=Qt.OddEvenFill):
    p = QPainterPath()
    p.addPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))
    p.closeSubpath()
    p.setFillRule(rule)
    return p


def star(n, k, r=40.0, cx=50.0, cy=50.0, rule=Qt.OddEvenFill):
    return poly([(cx + r * math.cos(2 * math.pi * i * k / n), cy + r * math.sin(2 * math.pi * i * k / n)) for i in range(n)], rule)


def mask(path, w=100, h=100, scale=1.0):
    """Which pixel centres path fills (no anti-aliasing), as a bool array."""
    img = QImage(int(w * scale), int(h * scale), QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.scale(scale, scale)
    p.fillPath(path, QColor("white"))
    p.end()
    a = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(img.height(), img.bytesPerLine())
    return a[:, 3:img.width() * 4:4] > 127


def off_edge(a, b):
    """Pixels where masks a and b differ that are more than 2 px away from an edge of a (pixel centres on an edge, or where
    pieces meet at a point, may go either way: Clipper's numbers are whole 1/1024 px, the odd-even way's are not)."""
    edge = np.zeros_like(a)
    edge[1:] |= a[1:] != a[:-1]
    edge[:-1] |= a[1:] != a[:-1]
    edge[:, 1:] |= a[:, 1:] != a[:, :-1]
    edge[:, :-1] |= a[:, 1:] != a[:, :-1]
    near = edge.copy()
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            near |= np.roll(np.roll(edge, dy, 0), dx, 1)
    return int(((a ^ b) & ~near).sum())


def qt(op, paths):
    keep = pathops.pyclipper
    pathops.pyclipper = None
    try:
        pathops.forget()
        return pathops.combine(op, paths)
    finally:
        pathops.pyclipper = keep
        pathops.forget()


@QUICK
class SameAsQt(unittest.TestCase):
    def assertSameRegion(self, a, b, slack=0, msg=None):
        ma, mb = mask(a), mask(b)
        self.assertLessEqual(int((ma ^ mb).sum()), slack, msg)

    def test_every_op_on_rectangles_and_stars(self):
        rect = poly([(20, 20), (80, 20), (80, 70), (20, 70)])
        for rule in (Qt.OddEvenFill, Qt.WindingFill):
            s = star(7, 3, rule=rule)
            for op in pathops.OPS:
                for paths in ([s, rect], [rect, s], [s, rect, star(5, 2, 30, 60, 40)]):
                    with self.subTest(op=op, rule=rule, n=len(paths)):
                        pathops.forget()
                        # (pixel centres on an edge may go either way)
                        self.assertSameRegion(pathops.combine(op, paths), qt(op, paths), slack=12)

    def test_fill_rules_stay_as_they_were(self):
        """A pentagram: odd-even leaves its middle empty, winding fills it - inside a boolean too."""
        big = poly([(0, 0), (100, 0), (100, 100), (0, 100)])
        for rule, middle in ((Qt.OddEvenFill, False), (Qt.WindingFill, True)):
            got = pathops.combine("intersect", [star(5, 2, rule=rule), big])
            self.assertEqual(bool(mask(got)[50, 50]), middle, rule)
            got = pathops.combine("subtract", [big, star(5, 2, rule=rule)])
            self.assertEqual(bool(mask(got)[50, 50]), not middle, rule)

    def test_random_polygons(self):
        rng = random.Random(5)
        for i in range(40):
            paths = [poly([(rng.uniform(0, 100), rng.uniform(0, 100)) for _ in range(rng.randint(3, 12))],
                          rng.choice((Qt.OddEvenFill, Qt.WindingFill))) for _ in range(rng.randint(2, 6))]
            op = rng.choice(pathops.OPS)
            with self.subTest(i=i, op=op):
                pathops.forget()
                self.assertSameRegion(pathops.combine(op, paths), qt(op, paths), slack=25)

    def test_curves_and_text(self):
        a = QPainterPath()
        a.addEllipse(QRectF(10, 10, 60, 50))
        b = QPainterPath()
        b.addRoundedRect(QRectF(40, 30, 50, 60), 12, 12)
        t = QPainterPath()
        t.addText(10, 80, vector.QFont("Sans", 40), "Ab8")
        for op in pathops.OPS:
            for paths in ([a, b], [t, a], [a, t, b]):
                with self.subTest(op=op):
                    pathops.forget()
                    self.assertSameRegion(pathops.combine(op, paths), qt(op, paths), slack=40)


def coverage(path, scale=4):
    """Anti-aliased coverage (0 - 1) of path's fill, as a float array."""
    img = QImage(100 * scale, 100 * scale, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(scale, scale)
    p.fillPath(path, QColor("white"))
    p.end()
    a = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(img.height(), img.bytesPerLine())
    return a[:, 3:img.width() * 4:4].astype(np.float64) / 255


@QUICK
class HeavyWay(unittest.TestCase):
    """Heavy outlines (a path crossing itself everywhere, or very many points) are combined from Clipper's differences
    and intersections, a piece at a time (pathops._heavy_step): the same clean result as Clipper's operation in one go."""

    def clean(self, op, paths):
        keep = pathops.HEAVY_CROSSINGS, pathops.HEAVY_POINTS
        try:
            pathops.HEAVY_CROSSINGS = pathops.HEAVY_POINTS = 10 ** 12
            pathops.forget()
            return pathops.combine(op, paths)
        finally:
            pathops.HEAVY_CROSSINGS, pathops.HEAVY_POINTS = keep
            pathops.forget()

    def test_every_op_both_ways_and_both_rules(self):
        """(Forced on for moderate stars, whose pieces are large next to a pixel, and in small pieces.)"""
        keep = pathops.HEAVY_CROSSINGS, pathops.PIECE_POINTS, pathops.CLEAN_HOLES
        self.addCleanup(lambda: setattr(pathops, "HEAVY_CROSSINGS", keep[0]) or setattr(pathops, "PIECE_POINTS", keep[1])
                        or setattr(pathops, "CLEAN_HOLES", keep[2]))
        heavy = star(23, 9, 45)
        circle = QPainterPath()
        circle.addEllipse(QRectF(30, 25, 45, 40))
        for pieces, holes in ((10 ** 9, 10 ** 9), (12, 10 ** 9), (10 ** 9, 0)):   # (in one piece; in small pieces;
            #                                                                         B − A as B ⊕ (A ∩ B))
            for other in (poly([(30, 20), (70, 35), (40, 80)], Qt.WindingFill), star(5, 2, 20, 40, 55, Qt.WindingFill),
                          star(7, 3, 25, 60, 40), poly([(90, 90), (99, 90), (99, 99)]), QPainterPath(), circle,
                          star(13, 5, 30, 55, 50)):
                for op in pathops.OPS:
                    for paths in ([heavy, other], [other, heavy], [heavy, other, poly([(10, 50), (90, 45), (50, 95)])]):
                        with self.subTest(op=op, first=paths[0] is heavy, n=len(paths), pieces=pieces, holes=holes):
                            want = self.clean(op, paths)
                            pathops.HEAVY_CROSSINGS, pathops.PIECE_POINTS, pathops.CLEAN_HOLES = 5, pieces, holes
                            pathops.forget()
                            got = pathops.combine(op, paths)
                            pathops.HEAVY_CROSSINGS, pathops.PIECE_POINTS, pathops.CLEAN_HOLES = keep
                            diff = off_edge(mask(want, scale=8), mask(got, scale=8))
                            self.assertLessEqual(diff, 5, f"{diff} px away from any edge differ (of 640 000 at 8x)")
                            if pieces > 100 and holes > 100 and not other.isEmpty():    # (with nothing to combine with, the path is
                                #  given back as it is, its crossings anti-aliased as Qt draws such a path)
                                area = np.abs(coverage(want) - coverage(got)).sum() / 16
                                # union, intersection, heavy − shape: clean, anti-aliased as Clipper's own result. XOR
                                # overlaps only over filled parts: off only where both outlines cross in one pixel.
                                # shape − heavy is the shape XOR its part in the heavy one: its edge pixels over filled
                                # cells are off (the price of not waiting half a minute for Clipper's difference)
                                most = {"xor": 5.0}.get(op, 20.0 if op == "subtract" and paths[0] is not heavy else 1.0)
                                self.assertLess(area, most, f"anti-aliased coverage differs by {area:.2f} px²")

    def test_normal_outlines_are_not_heavy(self):
        t = QPainterPath()
        t.addText(10, 80, vector.QFont("Sans", 40), "Ab8 字")
        c = QPainterPath()
        c.addEllipse(QRectF(10, 10, 60, 50))
        for path in (t, c, star(7, 3), poly([(0, 0), (10, 0), (10, 10), (0, 10)])):
            self.assertFalse(pathops._heavy(pathops._ints(path, pathops.FLAT)))
        self.assertTrue(pathops._heavy(pathops._ints(star(301, 113), pathops.FLAT)))
        self.assertTrue(pathops._heavy([np.zeros((pathops.HEAVY_POINTS + 1, 2), np.int64)]))

    def test_crossings_counted(self):
        self.assertEqual(pathops.crossings(pathops.polygons(star(5, 2))), 5)
        self.assertEqual(pathops.crossings(pathops.polygons(poly([(0, 0), (10, 0), (10, 10), (0, 10)]))), 0)
        self.assertGreater(pathops.crossings(pathops.polygons(star(1001, 401))), 50_000)     # (sampled: about right)


@QUICK
class Smooth(unittest.TestCase):
    def test_a_circle_stays_round_when_drawn_large(self):
        """The result's edge is within a fraction of a picture px of the circle at the scale it is drawn at."""
        c = QPainterPath()
        c.addEllipse(QPointF(0, 0), 100, 100)
        far = poly([(95, 95), (195, 95), (195, 195)])           # (in the circle's box, not in the circle: worked out, the circle whole)
        for scale in (1, 3, 8, 30):
            got = pathops.combine("union", [c, far], scale=scale)
            pts = np.concatenate(pathops.polygons(got, 1))
            near = pts[np.hypot(pts[:, 0], pts[:, 1]) < 150]
            # between two points of the outline: how far inside the circle the straight line runs (sagitta)
            d = np.hypot(np.diff(near[:, 0]), np.diff(near[:, 1]))
            d = d[d < 50]
            sag = 100 - np.sqrt(100 ** 2 - (d / 2) ** 2)
            self.assertLess(sag.max() * scale, 0.25, f"scale {scale}: {sag.max() * scale:.3f} px off the curve")

    def test_flatness_changes_only_at_doublings(self):
        self.assertEqual(pathops.flatness(1.0), pathops.flatness(0.3))
        self.assertEqual(pathops.flatness(1.5), pathops.flatness(2.0))
        self.assertLess(pathops.flatness(2.0), pathops.flatness(2.1))
        for bad in (0, -1, float("nan"), float("inf"), None):
            self.assertEqual(pathops.flatness(bad), pathops.flatness(1.0))


class OddInput(unittest.TestCase):
    def test_empty_point_line_and_one_path(self):
        rect = poly([(20, 20), (80, 20), (80, 70), (20, 70)])
        point = poly([(5, 5), (5, 5), (5, 5)])
        line = poly([(0, 0), (90, 90), (45, 45)])
        empty = QPainterPath()
        for op in pathops.OPS:
            for paths in ([empty, rect], [rect, empty], [point, rect], [rect, line], [line, point], [empty, empty]):
                with self.subTest(op=op):
                    got = pathops.combine(op, paths)
                    self.assertIsInstance(got, QPainterPath)
                    m = mask(got)
                    if op in ("union", "xor") or (op == "subtract" and paths[0] is rect):
                        self.assertEqual(bool(m[45, 50]), any(p is rect for p in paths))
                    elif op == "intersect":
                        self.assertFalse(m.any())
        self.assertIs(pathops.combine("union", [rect]), rect)
        self.assertTrue(pathops.combine("union", []).isEmpty())

    def test_not_numbers_count_as_empty(self):
        rect = poly([(20, 20), (80, 20), (80, 70), (20, 70)])
        bad = poly([(float("nan"), 0), (10, float("inf")), (5, 5)])
        got = vector.combine_paths("union", [bad, rect])
        self.assertTrue(mask(got)[45, 50])

    def test_huge_numbers(self):
        rect = poly([(20, 20), (80, 20), (80, 70), (20, 70)])
        for far in (1e7, 1e14, 1e300):
            big = poly([(-far, -far), (far, -far), (far, far)])
            with self.subTest(far=far):
                got = pathops.combine("intersect", [rect, big])
                if far < pathops.LIMIT:                     # (beyond it: Qt's booleans, which lose the small one there)
                    self.assertTrue(mask(got)[45, 50])

    def test_round_trip_of_polygons(self):
        pts = [np.array([[0, 0], [10, 0], [10, 10]], float), np.array([[20, 20], [30, 20], [30, 35], [20, 30]], float)]
        got = pathops.polygons(pathops.path_of(pts))
        self.assertEqual(len(got), 2)
        for a, b in zip(pts, got):
            self.assertTrue(np.allclose(a, b[:len(a)]))


@QUICK
class Kept(unittest.TestCase):
    def test_the_same_input_is_not_worked_out_again(self):
        pathops.forget()
        a, b = star(301, 113, 45), poly([(10, 10), (90, 10), (90, 60)])
        before = dict(pathops.stats)
        first = pathops.combine("xor", [a, b])
        self.assertEqual(pathops.stats["clipper"], before["clipper"] + 1)
        again = pathops.combine("xor", [QPainterPath(a), QPainterPath(b)])
        self.assertEqual(pathops.stats["clipper"], before["clipper"] + 1)
        self.assertEqual(pathops.stats["kept"], before["kept"] + 1)
        self.assertEqual(first, again)
        b.translate(1, 0)                                   # (a change: worked out again)
        pathops.combine("xor", [a, b])
        self.assertEqual(pathops.stats["clipper"], before["clipper"] + 2)
        a.setFillRule(Qt.WindingFill)                       # (so is another fill rule)
        pathops.combine("xor", [a, b])
        self.assertEqual(pathops.stats["clipper"], before["clipper"] + 3)

    def test_a_kept_result_is_a_copy(self):
        a, b = star(7, 3), poly([(10, 10), (90, 10), (90, 60)])
        got = pathops.combine("union", [a, b])
        got.translate(1000, 0)
        self.assertLess(pathops.combine("union", [a, b]).boundingRect().right(), 200)


@QUICK
class OtherThreadsGoOn(unittest.TestCase):
    def test_the_ui_thread_is_not_held_while_a_big_boolean_is_worked_out(self):
        """(Qt's booleans keep Python's lock: the UI stood still for as long as one took, while the player thread drew.)"""
        n = 1500
        a = poly([(960 + 400 * math.cos(i * 2.618), 540 + 400 * math.sin(i * 2.618)) for i in range(n)])
        b = poly([(510, 290), (1410, 290), (1410, 790), (510, 790)], Qt.WindingFill)
        pathops.forget()
        th = threading.Thread(target=lambda: pathops.combine("union", [a, b]))
        th.start()
        gaps, last = [], time.perf_counter()
        while th.is_alive():
            time.sleep(0.005)
            now = time.perf_counter()
            gaps.append(now - last)
            last = now
        th.join()
        self.assertLess(max(gaps or [0]), 0.25, f"the main thread stood still {max(gaps) * 1000:.0f} ms")


class ApartKeepTheirCurves(unittest.TestCase):
    """Outlines that do not meet come back as they are, curves and all (as Qt's operations gave them): flattened, 轉成路徑
    of a circle beside a rectangle had 128 corner points in place of 4 curve points."""

    def test_curves_stay(self):
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QPainterPath
        c, r = QPainterPath(), QPainterPath()
        c.addEllipse(QRectF(0, 0, 100, 100))
        r.addRect(QRectF(500, 0, 50, 50))
        pathops.forget()
        self.assertEqual(pathops.combine("union", [c, r]).elementCount(), c.elementCount() + r.elementCount())
        self.assertEqual(pathops.combine("subtract", [c, r]).elementCount(), c.elementCount())
        self.assertTrue(pathops.combine("intersect", [c, r]).isEmpty())
        curved = lambda p: any(p.elementAt(i).type == QPainterPath.CurveToElement for i in range(p.elementCount()))   # noqa: E731
        self.assertTrue(curved(pathops.combine("union", [c, r], scale=8.0)))
        r2 = QPainterPath()
        r2.addRect(QRectF(50, 0, 100, 50))                        # (meeting: worked out as before)
        self.assertFalse(curved(pathops.combine("union", [c, r2])) and pathops.available())


if __name__ == "__main__":
    unittest.main()
