"""匯出節點圖: the node graph open in the node editor as an SVG or a PNG file, drawn in tiles (分塊).

A big graph drawn at 4× in one go needs one huge picture; here the range is cut into tiles drawn one after
the other. PNG: each strip of tiles is drawn into small pictures, copied into one strip of rows and
written out (a PNG is written row by row), so no more than a strip is ever in memory. The tiles of a PNG are
the same mapping shifted by whole pixels, each drawn a little larger and cut to size, so the seams cannot show: the result is the same, pixel for pixel,
as the picture drawn in one go. SVG: every item (node, link, frame...) belongs to the one tile its middle is
in, and is drawn there whole (a link crossing tiles is one unbroken path, nothing is drawn twice); each tile
of each layer (frames under links under nodes) is its own <g id="z<layer>-tile-<row>-<column>">.

Options (a dict; DEFAULTS):
  format     "svg" / "png"
  selection  True: only the selected nodes (and the links between them); False: the whole graph
  scale      PNG only: pixels per unit of the graph (1, 2, 4 or any number)
  grid       the background colour and the grid lines (False: a transparent background)
  thumbs     the nodes' pictures (縮圖) - in an SVG, embedded as pictures
  errors     the red outline of what is wrong and why (the reasons written on the links)
  frames     the frames (框架)
  outline    the selection's outline
  text_paths SVG only: the words as outlines (True) or as text a program can still edit (False)
  simplify   簡化顯示: the nodes as the editor draws them zoomed far out (a head and a box, nothing inside)
  compress   PNG only, 壓縮 (always lossless): "none" (stored, the fastest to write, the biggest), "fast",
             "normal", "small" (zlib level 9 and each row's PNG filter chosen as libpng does: the one
             leaving the smallest sum of bytes, read as signed). With grid the picture has no transparency
             and is written as RGB (a quarter fewer bytes) at every setting.

Every item is drawn with all its details whatever the scale, unless simplify asks for the zoomed-out boxes
(NodeEditor.exporting is set while drawing, node_items.py reads it).
"""
import math
import re
import struct
import zlib
from xml.sax.saxutils import escape

import numpy as np

from PySide6.QtCore import QBuffer, QByteArray, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPainterPathStroker, QPen, QTextLayout, QTextOption, QTransform
from PySide6.QtSvg import QSvgGenerator
from PySide6.QtWidgets import QStyleOptionGraphicsItem

from .node_items import FrameItem, Link, draw_border
from .node_style import CANVAS, GRID, LINK_BORDER, WRONG

DEFAULTS = {"format": "svg", "selection": True, "scale": 1.0, "grid": False, "thumbs": True, "errors": True,
            "frames": True, "outline": False, "text_paths": True, "simplify": False, "compress": "normal"}
COMPRESS = {"none": (0, 0), "fast": (1, 1), "normal": (6, 1), "small": (9, None)}   # (zlib level, PNG filter; None: each row's best)
TILE = 1024                    # (a tile's side, in pixels / SVG units)
STRIP_BYTES = 64 << 20         # (a PNG's strip of rows at most this big: wide pictures get lower strips)
MARGIN = 16.0                  # (round what is drawn, in graph units)
APRON = 16                     # (a PNG tile is drawn this many pixels larger on every side)
MAX_SIDE = 1 << 16             # (a PNG's side at most: what most programs still open)


class Drawn:
    """One thing drawn: where it is (scene), its layer (drawn in order of layer) and how to draw it (fn(painter, base))."""
    __slots__ = ("rect", "layer", "fn")

    def __init__(self, rect, layer, fn):
        self.rect, self.layer, self.fn = rect, layer, fn


def has_selection(editor):
    return any(it.isSelected() for it in editor.view.items_by_id.values())


def _chosen(editor, opts):
    """The items to draw: {node id: item} and [(Link, from, to)]."""
    items = dict(editor.view.items_by_id)
    if opts.get("selection") and has_selection(editor):
        items = {i: it for i, it in items.items() if it.isSelected()}
    if not opts.get("frames", True):
        items = {i: it for i, it in items.items() if not isinstance(it, FrameItem)}
    links = [ln for ln, a, b, *_ in editor.view.link_items if a in items and b in items and ln.isVisible()]
    return items, links


def _whole_rect(it):
    """The scene rect of an item and the widgets in it."""
    r = it.sceneBoundingRect()
    for ch in it.childItems():
        if ch.isVisible():
            r = r.united(_whole_rect(ch))
    return r


def _paint_item(p, base, it, opts):
    p.save()
    p.setTransform(it.sceneTransform() * base)
    if isinstance(it, Link):
        _paint_link(p, it, opts)
    else:
        o = QStyleOptionGraphicsItem()
        o.exposedRect = it.boundingRect()
        it.paint(p, o, None)
    p.restore()
    if opts.get("simplify"):                            # (簡化顯示: not the widgets in a node either)
        return
    for ch in sorted(it.childItems(), key=lambda c: c.zValue()):
        if ch.isVisible():
            _paint_item(p, base, ch, opts)


def _paint_link(p, ln, opts):
    """Link.paint, its line drawn here (QGraphicsPathItem's C++ paint would not reach SvgPainter.drawPath: a gradient pen)."""
    path = ln.path()
    if ln.problem and opts.get("errors", True):
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(WRONG), ln.pen().widthF() + 2 * LINK_BORDER + 2, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
    else:
        draw_border(p, path, ln.pen().widthF())
    p.setPen(ln.pen())
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)


def drawn(editor, opts):
    """Everything to draw, in order (zones, then the items as the scene stacks them, then the links' reasons)."""
    view = editor.view
    items, links = _chosen(editor, opts)
    out = []
    for kind, ids in view.zones or ():                  # (迴圈區域: under the nodes, as the view draws them)
        mine = [i for i in ids if i in items]
        if not mine:
            continue
        r = QRectF()
        for i in mine:
            r = r.united(items[i].sceneBoundingRect())
        pad = view.ZONE_PAD + 2

        def zone(p, base, z=(kind, mine)):
            saved = view.zones
            view.zones = [z]
            try:
                p.setTransform(base)
                view._draw_zones(p)
            finally:
                view.zones = saved
        out.append(Drawn(r.adjusted(-pad, -pad, pad, pad), -1e9, zone))
    wanted = {id(it) for it in items.values()} | {id(ln) for ln in links}
    for it in view.scene().items(Qt.AscendingOrder):
        if it.parentItem() is None and id(it) in wanted:
            out.append(Drawn(_whole_rect(it), it.zValue(), lambda p, base, it=it: _paint_item(p, base, it, opts)))
    if opts.get("errors", True) and not opts.get("simplify"):      # (the view writes no reasons zoomed out either)
        for ln in links:
            if ln.problem:
                def reason(p, base, ln=ln):
                    p.save()
                    p.setTransform(ln.sceneTransform() * base)
                    ln.paint_reason(p)
                    p.restore()
                out.append(Drawn(ln.mapRectToScene(ln._label_rect()[0]).adjusted(-2, -2, 2, 2), 1e9, reason))
    return out


def bounds(items):
    """The scene rect drawn (whole units), None when there is nothing."""
    if not items:
        return None
    r = QRectF(items[0].rect)
    for d in items[1:]:
        r = r.united(d.rect)
    r = r.adjusted(-MARGIN, -MARGIN, MARGIN, MARGIN)
    left, top = math.floor(r.left()), math.floor(r.top())
    return QRectF(left, top, math.ceil(r.right()) - left, math.ceil(r.bottom()) - top)


def size_of(editor, opts):
    """(width, height) of the file in pixels (SVG: its units), or None when there is nothing to draw."""
    r = bounds(drawn(editor, opts))
    if r is None:
        return None
    if opts.get("format") == "png":
        k = float(opts.get("scale", 1.0))
        x0, y0 = math.floor(r.left() * k), math.floor(r.top() * k)
        return math.ceil(r.right() * k) - x0, math.ceil(r.bottom() * k) - y0
    return int(r.width()), int(r.height())


def _grid(p, rect, half_open=False):
    """The editor's grid (node_view._draw_grid, as close up: every line) over the scene rect. half_open: only the
    lines at left <= x < right and top <= y < bottom (an SVG's tiles: none twice)."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing, False)
    for step, alpha in ((GRID, 9), (GRID * 5, 16)):
        p.setPen(QPen(QColor(255, 255, 255, alpha), 0))
        lines = []
        x = math.ceil(rect.left() / step) * step if half_open else math.floor(rect.left() / step) * step
        while x < rect.right() or (not half_open and x <= rect.right()):
            lines.append((QPointF(x, rect.top()), QPointF(x, rect.bottom())))
            x += step
        y = math.ceil(rect.top() / step) * step if half_open else math.floor(rect.top() / step) * step
        while y < rect.bottom() or (not half_open and y <= rect.bottom()):
            lines.append((QPointF(rect.left(), y), QPointF(rect.right(), y)))
            y += step
        for a, b in lines:
            p.drawLine(a, b)
    p.restore()


def _start(p, view):
    p.setRenderHints(view.renderHints())
    p.setFont(view.viewport().font())


class _Drawing:
    """editor.exporting set (every detail; the options the items read) while the graph is drawn."""

    def __init__(self, editor, opts):
        self.editor, self.opts = editor, opts

    def __enter__(self):
        self.editor.exporting = {"selection": self.opts.get("outline", False), "errors": self.opts.get("errors", True),
                                 "thumbs": self.opts.get("thumbs", True), "simplify": self.opts.get("simplify", False)}

    def __exit__(self, *exc):
        self.editor.exporting = None


# --- PNG -----------------------------------------------------------------------------------------------
def render_tile(editor, items, opts, k, x, y, w, h):
    """The picture of the pixels x..x+w, y..y+h of the whole (pixel 0 is scene k * left, whole pixels)."""
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    base = QTransform(k, 0, 0, k, -x, -y)
    pad = 2.0 / k + 1
    scene = QRectF(x / k, y / k, w / k, h / k).adjusted(-pad, -pad, pad, pad)
    p = QPainter(img)
    _start(p, editor.view)
    if opts.get("grid"):
        p.fillRect(QRect(0, 0, w, h), QColor(CANVAS))
        p.setTransform(base)
        _grid(p, scene)
    for d in items:
        if d.rect.intersects(scene):
            p.setTransform(base)
            d.fn(p, base)
    p.end()
    return img


def _chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)


def _paeth(a, b, c):
    pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
    return np.where((pa <= pb) & (pa <= pc), a, np.where(pb <= pc, b, c))


def filter_rows(px, above, bpp, kind):
    """The PNG-filtered rows of px (uint8, rows × bytes), each with its filter type byte in front; above: the
    row before the first (zeros for a picture's first row). kind: 0..4, or None: each row's best (the least
    sum of its bytes read as signed, libpng's way)."""
    x = px.astype(np.int16)
    b = np.vstack([above[None].astype(np.int16), x[:-1]])
    a = np.zeros_like(x)
    a[:, bpp:] = x[:, :-bpp]
    c = np.zeros_like(x)
    c[:, bpp:] = b[:, :-bpp]
    ways = {0: lambda: x, 1: lambda: x - a, 2: lambda: x - b, 3: lambda: x - (a + b) // 2, 4: lambda: x - _paeth(a, b, c)}
    if kind is None:
        tries = [ways[k]().astype(np.uint8) for k in range(5)]
        cost = np.stack([np.abs(t.view(np.int8).astype(np.int32)).sum(1) for t in tries])
        best = cost.argmin(0)
        out = np.choose(best[:, None], tries)
    else:
        best = np.full(len(px), kind)
        out = ways[kind]().astype(np.uint8)
    return np.hstack([best.astype(np.uint8)[:, None], out])


def write_png(editor, path, opts, tile=TILE, strip_bytes=STRIP_BYTES):
    """Draw the graph to path tile by tile; returns (width, height) or None (nothing to draw)."""
    with _Drawing(editor, opts):
        items = drawn(editor, opts)
        r = bounds(items)
        if r is None:
            return None
        k = float(opts.get("scale", 1.0))
        x0, y0 = math.floor(r.left() * k), math.floor(r.top() * k)
        W, H = math.ceil(r.right() * k) - x0, math.ceil(r.bottom() * k) - y0
        if max(W, H) > MAX_SIDE:
            raise ValueError(f"{W} × {H}")
        level, kind = COMPRESS.get(opts.get("compress"), COMPRESS["normal"])
        bpp = 3 if opts.get("grid") else 4                  # (the grid's background covers every pixel: no transparency)
        if kind is None:
            strip_bytes //= 12                             # (five filtered copies, 16 bits a byte, are made of a strip)
        rows = max(1, min(tile, strip_bytes // (W * 4)))
        z = zlib.compressobj(level)
        above = np.zeros(W * bpp, np.uint8)
        with open(path, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 6 if bpp == 4 else 2, 0, 0, 0)))
            for sy in range(0, H, rows):
                sh = min(rows, H - sy)
                strip = np.empty((sh, W, 4), np.uint8)
                for sx in range(0, W, tile):
                    sw = min(tile, W - sx)
                    m = APRON                              # (drawn larger, only its middle kept: Qt clips a path at the picture's edge, which shifts the smoothing there)
                    img = render_tile(editor, items, opts, k, x0 + sx - m, y0 + sy - m, sw + 2 * m, sh + 2 * m).convertToFormat(QImage.Format_RGBA8888)
                    a = np.frombuffer(img.constBits(), np.uint8, img.bytesPerLine() * img.height()).reshape(img.height(), img.bytesPerLine())
                    strip[:, sx:sx + sw] = a[m:m + sh, m * 4:(m + sw) * 4].reshape(sh, sw, 4)
                px = np.ascontiguousarray(strip[:, :, :bpp]).reshape(sh, W * bpp)
                data = z.compress(filter_rows(px, above, bpp, kind).tobytes())
                above = px[-1]
                if data:
                    f.write(_chunk(b"IDAT", data))
            f.write(_chunk(b"IDAT", z.flush()) + _chunk(b"IEND", b""))
    return W, H


# --- SVG -----------------------------------------------------------------------------------------------
def _value(x):
    return x.value if hasattr(x, "value") else int(x)


def text_path(font, rect, flags, text, at=None):
    """The outline of text as QPainter.drawText(rect, flags, text) lays it out (at: drawText(point, text) instead:
    one line, its baseline at the point). Returns (path, whether it goes outside rect)."""
    layout = QTextLayout(text.replace("\n", " "), font)
    opt = QTextOption()
    wrap = at is None and _value(flags) & _value(Qt.TextWordWrap)
    opt.setWrapMode(QTextOption.WordWrap if wrap else QTextOption.ManualWrap)
    if at is None:
        opt.setAlignment(Qt.AlignmentFlag(_value(flags) & _value(Qt.AlignHorizontal_Mask)))
    layout.setTextOption(opt)
    layout.beginLayout()
    h, width = 0.0, rect.width() if at is None else 1e6
    lines = []
    while True:
        line = layout.createLine()
        if not line.isValid():
            break
        line.setLineWidth(width)
        line.setPosition(QPointF(0, h))
        h += line.height()
        lines.append(line)
    layout.endLayout()
    if at is not None:
        dx, dy = at.x(), at.y() - (lines[0].ascent() if lines else 0.0)
    else:
        v = _value(flags)
        dx = rect.left()
        dy = rect.top() if v & _value(Qt.AlignTop) else rect.bottom() - h if v & _value(Qt.AlignBottom) \
            else rect.top() + (rect.height() - h) / 2 if v & _value(Qt.AlignVCenter) else rect.top()
    path = QPainterPath()
    path.setFillRule(Qt.WindingFill)
    for run in layout.glyphRuns():
        raw = run.rawFont()
        for g, pos in zip(run.glyphIndexes(), run.positions()):
            path.addPath(raw.pathForGlyph(g).translated(pos.x() + dx, pos.y() + dy))
    over = at is None and not (_value(flags) & _value(Qt.TextDontClip)) and not rect.contains(path.boundingRect())
    return path, over


class SvgPainter(QPainter):
    """The painter of an SVG: a link's gradient (an SVG file from Qt would draw it black) is filled as the outline of
    its stroke; with text_paths, words are drawn as their outlines."""

    def __init__(self, device, text_paths):
        super().__init__(device)
        self.text_paths = text_paths

    def drawPath(self, path):
        pen = self.pen()
        if pen.style() == Qt.NoPen or pen.brush().gradient() is None:
            return super().drawPath(path)
        brush = self.brush()
        self.save()
        if brush.style() != Qt.NoBrush:
            self.setPen(Qt.NoPen)
            super().drawPath(path)
        stroke = QPainterPathStroker(pen).createStroke(path)
        self.setPen(Qt.NoPen)
        self.setBrush(pen.brush())
        super().drawPath(stroke)
        self.restore()

    def drawText(self, *args):
        if not self.text_paths:
            return super().drawText(*args)
        at = rect = None
        flags, text = 0, None
        if len(args) == 2 and isinstance(args[1], str) and hasattr(args[0], "toPointF"):
            at, text = args[0].toPointF(), args[1]
        elif len(args) == 2 and isinstance(args[1], str) and isinstance(args[0], QPointF):
            at, text = args
        elif len(args) == 2 and isinstance(args[1], str):
            rect, text = QRectF(args[0]), args[1]
        elif len(args) == 3 and isinstance(args[2], str) and isinstance(args[0], (QRectF, QRect)):
            rect, flags, text = QRectF(args[0]), args[1], args[2]
        elif len(args) == 3 and isinstance(args[2], str):
            at, text = QPointF(args[0], args[1]), args[2]
        elif len(args) == 6 and isinstance(args[5], str):
            rect, flags, text = QRectF(*args[:4]), args[4], args[5]
        if text is None:
            return super().drawText(*args)
        if not text:
            return None
        path, over = text_path(self.font(), rect or QRectF(), flags, text, at)
        brush = self.pen().brush()
        self.save()
        if over:
            self.setClipRect(rect, Qt.IntersectClip)
        self.fillPath(path, brush)
        self.restore()
        return None


_IDS = re.compile(r'(\bid="|url\(#|href="#)([^")]+)')


def _svg_part(W, H, opts, view, base, draw, prefix):
    """What draw(painter, base) makes, as SVG (its own defs, the ids made its own with prefix)."""
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QBuffer.WriteOnly)
    gen = QSvgGenerator(QSvgGenerator.SvgVersion.Svg11)
    gen.setOutputDevice(buf)
    gen.setSize(QSize(W, H))
    gen.setViewBox(QRect(0, 0, W, H))
    gen.setResolution(QImage(1, 1, QImage.Format_ARGB32).logicalDpiX())     # (the words as big as in a PNG and on screen)
    p = SvgPainter(gen, opts.get("text_paths", True))
    _start(p, view)
    p.setTransform(base)
    draw(p, base)
    p.end()
    s = bytes(ba).decode("utf-8")
    s = s[s.index("</desc>") + len("</desc>"):s.rindex("</svg>")].strip()
    return _IDS.sub(lambda m: m.group(1) + prefix + m.group(2), s)


def write_svg(editor, path, opts, tile=TILE, title="KiaseCut"):
    """Draw the graph to path, one <g> for each tile of each layer; returns (width, height) or None."""
    view = editor.view
    with _Drawing(editor, opts):
        items = drawn(editor, opts)
        r = bounds(items)
        if r is None:
            return None
        W, H = int(r.width()), int(r.height())
        base = QTransform.fromTranslate(-r.left(), -r.top())
        cols, rows = max(1, math.ceil(W / tile)), max(1, math.ceil(H / tile))
        n = 0

        def tile_rect(row, col):
            return QRectF(r.left() + col * tile, r.top() + row * tile, min(tile, W - col * tile), min(tile, H - row * tile))

        def tile_of(d):
            c = d.rect.center()
            return (min(rows - 1, max(0, int((c.y() - r.top()) // tile))), min(cols - 1, max(0, int((c.x() - r.left()) // tile))))

        with open(path, "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'
                    f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" version="1.1" '
                    f'width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n<title>{escape(title)}</title>\n')
            if opts.get("grid"):
                f.write(f'<rect id="background" x="0" y="0" width="{W}" height="{H}" fill="{QColor(CANVAS).name()}"/>\n')
                for row in range(rows):
                    for col in range(cols):
                        n += 1
                        part = _svg_part(W, H, opts, view, base, lambda p, b, t=tile_rect(row, col): _grid(p, t, True), f"t{n}_")
                        f.write(f'<g id="grid-tile-{row}-{col}">\n{part}\n</g>\n')
            layers = sorted({d.layer for d in items})
            for li, layer in enumerate(layers):
                by_tile = {}
                for d in items:
                    if d.layer == layer:
                        by_tile.setdefault(tile_of(d), []).append(d)
                for (row, col), ds in sorted(by_tile.items()):
                    n += 1

                    def draw(p, b, ds=ds):
                        for d in ds:
                            p.setTransform(b)
                            d.fn(p, b)
                    part = _svg_part(W, H, opts, view, base, draw, f"t{n}_")
                    f.write(f'<g id="z{li}-tile-{row}-{col}">\n{part}\n</g>\n')
            f.write("</svg>\n")
    return W, H


def export(editor, path, opts, title="KiaseCut"):
    """Write the graph open in editor to path as opts says (DEFAULTS); returns (width, height) or None (nothing to draw)."""
    opts = dict(DEFAULTS, **opts)
    if opts["format"] == "png":
        return write_png(editor, path, opts)
    return write_svg(editor, path, opts, title=title)
