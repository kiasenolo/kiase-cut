"""匯出's drawing and writing (window.export_files says what, and asks what is to be asked first): each file on a thread, so that the window
goes on drawing itself; one that takes longer than PATIENCE_MS shows how far it is, with a way to stop.

Nothing is edited meanwhile (the progress is modal, and till it shows the keys and clicks wait), so the thread reads the document
itself, no copy of it. It takes turns on the card with the canvas's own drawing (gpu.ui_lock). One renderer draws them all: each
new one made its own OpenGL context and worked every filter out again (15 - 30 ms a layer with an effect).

The thread is the one that draws the other artboards (canvas.Painter), which lasts as long as the program: what is kept for each thread
(vector.py's QRawFonts) is found by the thread's number, and a thread begun for each export got the number, and the dead fonts, of the last."""
import os

from PySide6.QtCore import QEventLoop, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QProgressDialog

from kiasecut import gpu, render
from kiasecut.i18n import tr

from . import boardpaint, canvas, vectorout

MAX_PX, MAX_SIDE = 200_000_000, 16384      # a PNG / JPG / WEBP bigger than this is not made (told: 太大)
PATIENCE_MS = 400


class _Work(QObject):
    at = Signal(int)                                    # the file begun
    finished = Signal()

    def __init__(self, count, step, end):
        super().__init__()
        self.count, self.step, self.end = count, step, end
        self.stopped, self.done, self.error = False, False, None

    def run(self):
        try:
            for i in range(self.count):
                if self.stopped:
                    break
                self.at.emit(i)
                with gpu.ui_lock:
                    self.step(i)
        except BaseException as exc:                    # (raised again where it was asked for: work())
            self.error = exc
        finally:
            self.end()
            self.done = True
            self.finished.emit()


def work(win, count, step, end):
    """step(0), step(1) ... on a thread, then end() there; comes back once it is done (or stopped: after the step it was in)."""
    job = _Work(count, step, end)
    loop = QEventLoop()
    job.finished.connect(loop.quit)
    patience = QTimer(singleShot=True, interval=PATIENCE_MS)
    patience.timeout.connect(loop.quit)
    canvas.painter().pool.submit(job.run)
    patience.start()
    loop.exec(QEventLoop.ExcludeUserInputEvents)
    patience.stop()
    if not job.done:
        prog = QProgressDialog(tr("匯出中…"), tr("停止"), 0, count, win)
        prog.setWindowModality(Qt.ApplicationModal)
        prog.setMinimumDuration(0)
        prog.setAutoClose(False)
        prog.setAutoReset(False)
        job.at.connect(prog.setValue)
        prog.canceled.connect(lambda: setattr(job, "stopped", True))
        prog.show()
        while not job.done:
            loop.exec()
        prog.canceled.disconnect()
        prog.close()
        prog.deleteLater()
    if job.error is not None:
        raise job.error


class Exporter(QObject):
    """jobs: [(target (window.export_targets), row, format, path)]. written: the paths written; failed: [(name, why)]."""

    def __init__(self, win, dpi, failed):
        super().__init__(win)
        self.win, self.dpi = win, dpi
        self.written, self.failed = [], failed
        self.plans = {}
        self.renderer = None

    def run(self, jobs):
        try:
            work(self.win, len(jobs), lambda i: self.one(*jobs[i]), self.end)
        finally:
            self.deleteLater()
        return self.written

    def end(self):
        """(on the thread: what the renderer has of the card goes where it was made)"""
        self.renderer = None
        self.plans.clear()

    def one(self, target, row, fmt, path):
        name = os.path.basename(path)
        if self.renderer is None:
            self.renderer = render.Renderer()
        if fmt in ("svg", "pdf"):
            try:
                (vectorout.write_svg if fmt == "svg" else vectorout.write_pdf)(path, self.plan(target), target[2])
            except OSError as exc:
                self.failed.append((name, exc.strerror or str(exc)))
                return
            self.written.append(path)
            return
        view, k = target[1], float(row["scale"])
        if view["width"] * k * view["height"] * k > MAX_PX or max(view["width"], view["height"]) * k > MAX_SIDE:
            self.failed.append((name, tr("太大")))
            return
        if self.save(self.picture(target, k, fmt), path, fmt):
            self.written.append(path)
        else:
            self.failed.append((name, tr("無法寫入")))

    def plan(self, target):
        clip, board = target[3], target[4]
        key = id(clip) if board is None else id(board)
        if key not in self.plans:
            self.plans[key] = self.win._vector_plan(clip, board, self.dpi, renderer=self.renderer)[0]
        return self.plans[key]

    def picture(self, target, k, fmt):
        """The target at k times its size: an artboard on its fill, a JPG on white (it has no see-through)."""
        _name, view, crop, _clip, board = target
        was, gpu.enabled = gpu.enabled, False
        try:
            img = self.renderer.render(view, 0, round(view["width"] * k), round(view["height"] * k), alpha=True)
        finally:
            gpu.enabled = was
        if board is not None:
            img = boardpaint.picture(board, img)
        if fmt == "jpg":
            under = QImage(img.size(), QImage.Format_ARGB32_Premultiplied)
            under.fill(Qt.white)
            p = QPainter(under)
            p.drawImage(0, 0, img)
            p.end()
            img = under
        if crop is not None:
            img = img.copy(round(crop.x() * k), round(crop.y() * k), max(1, round(crop.width() * k)), max(1, round(crop.height() * k)))
        return img

    @staticmethod
    def save(img, path, fmt):
        """Written whole or not at all: whether it was."""
        tmp = f"{path}.{os.getpid()}.tmp"
        try:
            if img.save(tmp, fmt.upper()):
                os.replace(tmp, path)
                return True
        except OSError:
            pass
        if os.path.exists(tmp):
            os.remove(tmp)
        return False
