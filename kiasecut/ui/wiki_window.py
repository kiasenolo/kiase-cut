"""說明 Wiki (說明 menu, F1): a window with the pages of wiki.py - a tree of them and a search field at the left, the page at the right
(links between pages, 上一頁 / 下一頁). The window is made when first wanted and keeps its place."""
import os

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QKeySequence, QShortcut, QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QSplitter, QTextBrowser, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from .. import wiki, wikidata, wikidemo
from ..i18n import tr
from . import branchdrag

STYLE = ("table {border-color: #555555;} th {background-color: #2a2a2a;} code {color: #c8c85a;} a {color: #6a9fd0;} "
         "a.key {color: #e0b860; text-decoration: none;} "               # (a key: the user's own, a link to 設定 ▸ 快速鍵)
         ".android {background-color: #1e2a24;}")            # (在 Android 上: a box of its own on the pages)


def socket_image(colour, shape, size=64):
    """A socket as the node editor draws it (NodeItem._socket): a circle holds one value, a diamond a value for every pixel (a field), a
    diamond with a dot either."""
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(0, 0, 0, 160), size / 16))
    p.setBrush(QColor(colour))
    c, r = QPointF(size / 2, size / 2), size * 0.36
    if shape == "single":
        p.drawEllipse(c, r, r)
    elif shape == "list":                                  # (a 列表: a square)
        p.drawRect(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r))
    else:
        r *= 1.3
        p.drawPolygon(QPolygonF([c + QPointF(0, -r), c + QPointF(r, 0), c + QPointF(0, r), c + QPointF(-r, 0)]))
        if shape == "either":
            p.setBrush(QColor(0, 0, 0, 200))
            p.drawEllipse(c, r * 0.25, r * 0.25)
    p.end()
    return img


def diagram_image(name, scale=2):
    """A little node graph drawn as the node editor draws one (its colours, sockets and links): square nodes with a head in the node's
    colour, a socket at the side of a row (a circle, a diamond for a picture), links in the sockets' colours with a dark edge."""
    from . import node_editor as ne
    w, h, nodes, links = wikidata.DIAGRAMS[name]
    img = QImage(w * scale, h * scale, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(scale, scale)
    NW = 130
    font = QFont(p.font())
    font.setPixelSize(12)
    p.setFont(font)
    rows_at, sockets = {}, {}

    def colour(row):                                         # (a row may name its socket's colour: wikidata.DIAGRAMS)
        at = 2 if row[0] == "out" else 3
        return ne.SOCKET_COLORS[row[at] if len(row) > at else "image"]
    for nid, (kind, ref, title, x, y, rows) in nodes.items():
        for i, r in enumerate(rows):
            sockets[nid, i] = QPointF(x + (NW if r[0] == "out" else 0), y + ne.HEAD + ne.PAD + ne.ROW * (i + .5))
    for a, o, b, i in links:
        s, e = sockets[a, o], sockets[b, i]
        path = QPainterPath(s)
        dx = max(40.0, abs(e.x() - s.x()) * 0.5)
        path.cubicTo(s + QPointF(dx, 0), e - QPointF(dx, 0), e)
        ne.draw_border(p, path, ne.LINK_W)
        grad = QLinearGradient(s, e)
        grad.setColorAt(0, QColor(colour(nodes[a][5][o])))
        grad.setColorAt(1, QColor(colour(nodes[b][5][i])))
        p.setPen(QPen(QBrush(grad), ne.LINK_W))
        p.drawPath(path)
    for nid, (kind, ref, title, x, y, rows) in nodes.items():
        height = ne.HEAD + 2 * ne.PAD + ne.ROW * len(rows)
        node = {"type": kind, "ref": ref}
        p.fillRect(QRectF(x, y, NW, height), QColor(ne.NODE_BODY))
        p.fillRect(QRectF(x, y, NW, ne.HEAD), ne.head_colour(node))
        p.setPen(QPen(QColor("#000000"), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(x, y, NW, height))
        bold = QFont(font)
        bold.setBold(True)
        p.setFont(bold)
        p.setPen(QColor("white"))
        name = tr(title, "diagram")
        wide = QFontMetricsF(bold).horizontalAdvance(name)
        if wide > NW - 16:                     # (a long name is written smaller, not cut off)
            small = QFont(bold)
            if bold.pixelSize() > 0:
                small.setPixelSize(int(bold.pixelSize() * (NW - 16) / wide))
            else:
                small.setPointSizeF(bold.pointSizeF() * (NW - 16) / wide)
            p.setFont(small)
        p.drawText(QRectF(x + 8, y, NW - 16, ne.HEAD), Qt.AlignVCenter | Qt.AlignLeft, name)
        p.setFont(font)
        for i, r in enumerate(rows):
            ry = y + ne.HEAD + ne.PAD + ne.ROW * i
            p.setPen(QColor(ne.LABEL))
            if r[0] == "out":
                p.drawText(QRectF(x + 10, ry, NW - 20, ne.ROW), Qt.AlignVCenter | Qt.AlignRight, tr(r[1], "diagram"))
            elif r[0] == "in":
                p.drawText(QRectF(x + 10, ry, NW - 20, ne.ROW), Qt.AlignVCenter | Qt.AlignLeft, tr(r[1], "diagram"))
            else:
                p.drawText(QRectF(x + 10, ry, NW * ne.LABEL_W + 4, ne.ROW), Qt.AlignVCenter | Qt.AlignLeft, tr(r[1], "diagram"))
                box = QRectF(x + NW * ne.LABEL_W + 10, ry + 3, NW * (1 - ne.LABEL_W) - 20, ne.ROW - 6)
                p.setPen(QPen(QColor(ne.FIELD_LINE), 1))
                p.setBrush(QColor(ne.FIELD_BG))
                p.drawRect(box.adjusted(.5, .5, -.5, -.5))
                p.setPen(QColor(ne.INK))
                p.drawText(box, Qt.AlignCenter, tr(r[2], "diagram"))
    for nid, (kind, ref, title, x, y, rows) in nodes.items():
        for i, r in enumerate(rows):
            if r[0] != "field":
                ne.NodeItem._socket(p, sockets[nid, i], colour(r),
                                   r[2] if r[0] == "in" else "single" if len(r) > 2 else "field")   # (a sound or a number: one value)
    p.end()
    return img


def shot_image(name, ratio=1.0, zoom=1.0, room=None):
    """A screenshot of the pages (wiki.shot_file: an SVG in the interface's language) drawn at its own size times the page's zoom,
    but grown no wider than `room` (the page's width), sharp at the screen's pixel ratio; None when there is none."""
    from PySide6.QtSvg import QSvgRenderer
    path = wiki.shot_file(name)
    r = QSvgRenderer(path) if path else None
    if r is None or not r.isValid():
        return None
    size = r.defaultSize()
    if room and zoom > 1:
        zoom = max(1.0, min(zoom, room / size.width()))
    img = QImage(round(size.width() * ratio * zoom), round(size.height() * ratio * zoom), QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    r.render(p, QRectF(0, 0, img.width(), img.height()))
    p.end()
    img.setDevicePixelRatio(ratio)
    return img


def arrow_image(size=44):
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor("#9a9a9a"), size / 9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    m = size / 2
    p.drawLine(QPointF(size * .15, m), QPointF(size * .85, m))
    p.drawPolyline(QPolygonF([QPointF(size * .58, m - size * .26), QPointF(size * .85, m), QPointF(size * .58, m + size * .26)]))
    p.end()
    return img


ZOOMS = (0.8, 0.9, 1.0, 1.1, 1.25, 1.4, 1.6, 1.8, 2.0, 2.3, 2.6)     # (how big the page is drawn: the text and the screenshots)
ZOOM = 1.25                                                             # (a bit bigger than the interface's own text)


class Browser(QTextBrowser):
    """The page: it draws the "socket:<colour>:<shape>" images the pages hold (wiki.dot). No wheelEvent of its own, so the wheel
    glides as in every other panel (smoothscroll); Ctrl+wheel zooms through WikiWindow.eventFilter."""
    zoom = 1.0

    def loadResource(self, kind, url):
        if url.scheme() == "socket":
            colour, _, shape = url.path().partition(":")
            return socket_image("#" + colour.lstrip("#"), shape or "single")
        if url.scheme() == "demo":                         # (a picture wikidemo drew, or the arrow between what a node was given and what it made)
            if url.path() == "_arrow":
                return arrow_image()
            img = QImage(os.path.join(wikidemo.DIR, url.path() + ".png"))
            return img if not img.isNull() else None
        if url.scheme() == "diagram" and url.path() in wikidata.DIAGRAMS:
            return diagram_image(url.path())
        if url.scheme() == "shot":                         # (a screenshot wikishots drew: sharp at the screen's pixel ratio)
            return shot_image(url.path(), self.devicePixelRatioF(), self.zoom, self.viewport().width() - 40)
        return super().loadResource(kind, url)


class WikiWindow(QWidget):
    """settings: a function giving the QSettings the page's zoom is kept in (wiki_zoom), or None. open_settings(page, field): opens
    設定 at a page, pointing at a setting (the pages' [[set:page/field|..]] links); None leaves those links doing nothing."""
    def __init__(self, settings=None, open_settings=None):
        super().__init__(None, Qt.Window)
        self.setAttribute(Qt.WA_QuitOnClose, False)     # (F1 over the project manager: the wiki was the last window, closing it quit)
        self.settings = settings
        self.open_settings = open_settings
        self.setWindowTitle(tr("離線維基"))
        self.resize(1000, 680)
        self.back, self.forward, self.page = [], [], "home"
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("搜尋節點、參數、說明…"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._searched)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemClicked.connect(lambda item, _: self.show_page(item.data(0, Qt.UserRole)))
        branchdrag.follow(self.tree, lambda item, first: self.show_page(item.data(0, Qt.UserRole), remember=first))    # (dragged down the list: each page passed)
        self.found = QListWidget()
        self.found.itemClicked.connect(lambda item: self.show_page(item.data(Qt.UserRole)))
        branchdrag.follow(self.found, lambda item, first: self.show_page(item.data(Qt.UserRole), remember=first))
        self.found.hide()
        left = QWidget()
        col = QVBoxLayout(left)
        col.setContentsMargins(0, 0, 0, 0)
        col.addWidget(self.search)
        col.addWidget(self.tree, 1)
        col.addWidget(self.found, 1)
        self.view = Browser()
        self.view.setOpenLinks(False)
        self.view.document().setDefaultStyleSheet(STYLE)
        self.view.anchorClicked.connect(lambda url: self.show_page(wiki.page_of(url.toString())))
        self.base_size = self.view.font().pointSizeF()          # (-1 when the style gives it in pixels)
        self.base_pixels = self.view.font().pixelSize()
        try:
            self.view.zoom = float(settings().value("wiki_zoom", ZOOM)) if settings else ZOOM
        except (TypeError, ValueError):
            self.view.zoom = ZOOM
        self.view.viewport().installEventFilter(self)
        self.smaller, self.bigger = QPushButton("A−"), QPushButton("A+")
        for b, step in ((self.smaller, -1), (self.bigger, 1)):
            b.setToolTip(tr("縮小", "wiki") if step < 0 else tr("放大", "wiki"))
            b.clicked.connect(lambda _=False, step=step: self.zoom_by(step))
        for keys, step in ((("Ctrl+=", "Ctrl++"), 1), (("Ctrl+-",), -1), (("Ctrl+0",), 0)):
            for k in keys:
                QShortcut(QKeySequence(k), self, lambda step=step: self.zoom_by(step))
        self.back_btn, self.fwd_btn = QPushButton(tr("◀ 上一頁")), QPushButton(tr("下一頁 ▶"))
        self.back_btn.clicked.connect(lambda: self._step(self.back, self.forward))
        self.fwd_btn.clicked.connect(lambda: self._step(self.forward, self.back))
        bar = QHBoxLayout()
        bar.addWidget(self.back_btn)
        bar.addWidget(self.fwd_btn)
        bar.addStretch(1)
        bar.addWidget(self.smaller)
        bar.addWidget(self.bigger)
        right = QWidget()
        col = QVBoxLayout(right)
        col.setContentsMargins(0, 0, 0, 0)
        col.addLayout(bar)
        col.addWidget(self.view, 1)
        split = QSplitter()
        split.addWidget(left)
        split.addWidget(right)
        split.setSizes([280, 720])
        lay = QVBoxLayout(self)
        lay.addWidget(split)
        self.items = {}
        self._fill(self.tree.invisibleRootItem(), wiki.tree())
        self.zoom_list()
        self.show_page("home", remember=False)

    def _fill(self, parent, nodes):
        for pid, title, children in nodes:
            item = QTreeWidgetItem(parent, [title])
            item.setData(0, Qt.UserRole, pid)
            self.items.setdefault(pid, item)
            self._fill(item, children)
        if parent is self.tree.invisibleRootItem():
            for sec in wikidata.LEVELS + (wikidata.REFERENCE,):           # (the levels open; the reference's subjects closed)
                self.items[sec].setExpanded(True)
            for pid in wikidata.SECTIONS[wikidata.REFERENCE][2] + ["nodes", "fx"]:
                self.items[pid].setExpanded(False)

    def show_page(self, pid, remember=True):
        if not pid:
            return
        if pid.startswith(wiki.KEY_LINK):               # (a key: 設定 ▸ 快速鍵 with its command picked, the page drawn again after)
            if self.open_settings:
                self.open_settings("shortcuts", "command:" + pid[len(wiki.KEY_LINK):])
                self.refresh()
            return
        if pid.startswith(wiki.SET_LINK):               # (not a page: 設定 opens there; the page is drawn again after, with what changed)
            if self.open_settings:
                self.open_settings(*wiki.setting_target(pid))
                self.refresh()
            return
        if remember and pid != self.page:
            self.back.append(self.page)
            self.forward.clear()
        self.page = pid
        kind, text = wiki.render(pid)
        self.view.document().setDefaultFont(self.zoomed(self.view.font()))
        if kind == "markdown":
            self.view.setMarkdown(text)
        else:
            self.view.setHtml(text)
        self.back_btn.setEnabled(bool(self.back))
        self.fwd_btn.setEnabled(bool(self.forward))
        item = self.items.get(pid)
        if item is not None:
            self.tree.setCurrentItem(item)

    def eventFilter(self, obj, event):
        if obj is self.view.viewport() and event.type() == QEvent.Wheel and event.modifiers() & Qt.ControlModifier:
            if event.angleDelta().y():
                self.zoom_by(1 if event.angleDelta().y() > 0 else -1)
            return True                                 # (Ctrl+wheel: the page's zoom, not QTextBrowser's own)
        return super().eventFilter(obj, event)

    def refresh(self):
        """The page drawn again where it was (a setting it tells of may have changed)."""
        bar = self.view.verticalScrollBar()
        at = bar.value()
        self.show_page(self.page, remember=False)
        bar.setValue(at)

    def zoomed(self, font, zoom=None):
        """`font` at the interface's usual size times the page's zoom (or `zoom`)."""
        font = QFont(font)
        zoom = self.view.zoom if zoom is None else zoom
        if self.base_size > 0:
            font.setPointSizeF(self.base_size * zoom)
        else:
            font.setPixelSize(max(1, round(self.base_pixels * zoom)))
        return font

    def zoom_list(self):
        """The tree and the search results grow with the page, but only half as fast (they are only names)."""
        for w in (self.tree, self.found, self.search):
            w.setFont(self.zoomed(w.font(), 1 + (self.view.zoom - 1) / 2))
        self.smaller.setEnabled(self.view.zoom > ZOOMS[0])
        self.bigger.setEnabled(self.view.zoom < ZOOMS[-1])

    def zoom_by(self, step):
        """One size bigger (1), smaller (-1) or back to the usual (0): the page is drawn again where it was."""
        now = min(range(len(ZOOMS)), key=lambda i: abs(ZOOMS[i] - self.view.zoom))
        zoom = ZOOM if step == 0 else ZOOMS[max(0, min(len(ZOOMS) - 1, now + step))]
        if zoom == self.view.zoom:
            return
        bar = self.view.verticalScrollBar()
        at = bar.value() / bar.maximum() if bar.maximum() else 0.0
        self.view.zoom = zoom
        if self.settings:
            self.settings().setValue("wiki_zoom", zoom)
        self.show_page(self.page, remember=False)
        self.zoom_list()
        bar.setValue(round(at * bar.maximum()))

    def _step(self, source, other):
        if source:
            other.append(self.page)
            self.show_page(source.pop(), remember=False)

    def _searched(self, text):
        self.found.clear()
        text = text.strip()
        self.tree.setVisible(not text)
        self.found.setVisible(bool(text))
        for pid, title, hit in wiki.search(text):
            item = QListWidgetItem(title + (f"\n    {hit[:50]}" if hit else ""))
            item.setData(Qt.UserRole, pid)
            self.found.addItem(item)
