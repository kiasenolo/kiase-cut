"""The timeline on the 使用習慣 page: the real one (its look, wheel, glide, middle-button drag and Ctrl+middle zoom), with a
made-up project of clips without names, zooming around the centre chosen on the page (before OK). The dashed line is that
centre: where the pointer is, the playhead (which a left press or drag moves there), or the fixed place, which dragging the
line itself moves (atChanged). Nothing in it can be edited: a left or right press anywhere else does nothing, and no key,
drop or menu reaches it."""
from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy

from .. import project
from . import habits
from .timeline import AUDIO_H, RULER_H, TRACK_H, Timeline

US = 1_000_000
GRAB_PX = 6                                      # how near the line a press takes it


def _clip(cid, kind, start_s, dur_s):
    c = {"id": cid, "type": kind, "name": "", "start_us": int(start_s * US), "duration_us": int(dur_s * US),
         "source_start_us": 0, "transform": {"x": 0.0, "y": 0.0, "scale": 1.0, "rotation": 0.0, "opacity": 1.0}}
    if kind == "audio":
        c.update(media={"path": "", "duration_us": int(60 * US)}, volume=1.0)
    else:
        c["media"] = {"path": "", "width": 1920, "height": 1080}
    return c


def demo_project():
    p = project.new()
    p["tracks"] = [
        {"id": "v2", "kind": "video", "name": " ", "clips": [_clip("t1", "text", 2, 5), _clip("t2", "text", 11, 6)]},
        {"id": "v1", "kind": "video", "name": " ", "clips": [_clip("a", "video", 0, 6.5), _clip("b", "image", 6.5, 6.5),
                                                              _clip("c", "video", 13, 7)]},
        {"id": "a1", "kind": "audio", "name": " ", "clips": [_clip("m", "audio", 0, 20)]},
    ]
    project.refresh_duration(p)
    return project.link(p)


class ZoomPreview(Timeline):
    atChanged = Signal(int)
    HEIGHT = RULER_H + 2 * TRACK_H + AUDIO_H + 6

    def __init__(self, parent=None):
        super().__init__()
        if parent is not None:
            self.setParent(parent)
        self.zoom_habit = {"zoom_anchor": habits.POINTER, "zoom_at": 0}
        self.pointer = None
        self.dragging_line = False
        self.seeking = False
        self.setFocusPolicy(Qt.NoFocus)
        self.setAcceptDrops(False)
        self.setMouseTracking(True)
        self.hscroll_habit = False
        self.setFixedHeight(self.HEIGHT)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.set_project(demo_project())
        self.pos = round(8 * self.fps)                   # (in view, for 播放頭)

    def sizeHint(self):
        from PySide6.QtCore import QSize
        return QSize(600, self.height())

    @staticmethod
    def clip_label(c):
        return ""                                    # (clips as they look, without words)

    def set_hscroll(self, on):
        """The 橫向捲軸 as ticked on the page (before OK): it shows under the tracks, which keep their height."""
        self.hscroll_habit = bool(on)
        self.setFixedHeight(self.HEIGHT + (self.HBAR_H if on else 0))
        self.update_hbar()
        self.update()

    def set_mode(self, mode, at):
        self.zoom_habit = {"zoom_anchor": mode, "zoom_at": int(at)}
        self.update()

    @property
    def mode(self):
        return self.zoom_habit["zoom_anchor"]

    def anchor_x(self):
        """Where it zooms around now (None: the pointer is not over the track area)."""
        if self.mode == habits.FIXED:
            return habits.zoom_x(0, self.header_w, self.width(), self.zoom_habit)
        if self.mode == habits.PLAYHEAD:
            x = self._x(self.pos / self.fps)
            if self.header_w <= x <= self.width():
                return x
        return self.pointer if self.pointer is not None and self.pointer >= self.header_w else None

    def _near_line(self, x):
        return self.mode == habits.FIXED and abs(x - self.anchor_x()) <= GRAB_PX

    def _set_at(self, x):
        span = max(1.0, self.width() - self.header_w)
        at = int(round(max(0.0, min(100.0, (x - self.header_w) / span * 100))))
        if at != self.zoom_habit["zoom_at"]:
            self.zoom_habit["zoom_at"] = at
            self.atChanged.emit(at)
        self.update()

    # --- only looking: the view moves, nothing is edited -------------------------------------------
    def _seek(self, x):
        self.pos = max(0, round(self._sec(max(self.header_w, x)) * self.fps))
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self._near_line(e.position().x()):
            self.dragging_line = True
            return
        if e.button() == Qt.LeftButton and self.mode == habits.PLAYHEAD and e.position().x() >= self.header_w:
            self.seeking = True
            self._seek(e.position().x())
            return
        if e.button() == Qt.MiddleButton:
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        self.pointer = e.position().x()
        if self.dragging_line:
            self._set_at(self.pointer)
            return
        if self.seeking:
            self._seek(self.pointer)
            return
        if self.drag:                                    # (a middle-button pan or zoom)
            super().mouseMoveEvent(e)
        else:
            self.setCursor(Qt.SizeHorCursor if self._near_line(self.pointer) else Qt.ArrowCursor)
        self.update()

    def mouseReleaseEvent(self, e):
        if self.seeking:
            self.seeking = False
            return
        if self.dragging_line:
            self.dragging_line = False
            return
        if self.drag:
            super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton and not self._near_line(e.position().x()):
            self.zoom_fit()

    def contextMenuEvent(self, e):
        e.accept()

    def keyPressEvent(self, e):
        e.ignore()

    def leaveEvent(self, e):
        self.pointer = None
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, e):
        super().paintEvent(e)
        x = self.anchor_x()
        if x is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#e8a33d"), 2 if self.dragging_line else 1.5, Qt.DashLine))
        p.drawLine(QPointF(x, 0), QPointF(x, self.height()))
        p.end()
