"""啟動畫面: while the program starts, one of the pictures in images/boot-up/ (picked at random) in a 943 x 376
window, with the version beside the "KiaseCut" the picture holds and how far starting has come at the bottom left.
It closes as the main window appears, or as soon as any dialog shows before that (a message, 要不要看入門？, 復原, the
project manager): the picture stays on top of other windows, and on Windows it covered them.

The places are those of the template the pictures are made from (5030 x 2010, black bars at top and bottom), so
everything here is in the template's pixels. The progress words are always English, whatever the interface's
language (they suit the font). step() says how far starting is; without a start-up picture (tests,
the command line) it does nothing."""
import math
import os
import random
import time

from PySide6.QtCore import QEvent, QObject, QRectF, QSettings, QSize, Qt, QTimer
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QFontMetricsF, QImage, QImageReader, QPainter, QPainterPath,
                           QPixmap, QTransform)
from PySide6.QtWidgets import QApplication, QDialog, QWidget

from .. import __version__, commitid

PACKAGE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PICTURES = os.path.join(os.path.dirname(PACKAGE), "images", "boot-up")
FONT_FILE = os.path.join(PACKAGE, "look", "fonts", "HackNerdFont-Regular.ttf")
KINDS = (".png", ".jpg", ".jpeg", ".webp")

SIZE = QSize(943, 376)
TEMPLATE_W, TEMPLATE_H = 5030, 2010
BAR = 297                                    # the height of the black bars
LEFT = 130                                   # the template's guide: where the title and the progress start
VERSION_AT = (927, 192)                      # the version's start and baseline, after the title
STATUS_AT = (127, 1890)                      # the progress line's
SMALL = 72.7                                 # their text size
TITLE_AT, TITLE = (LEFT - 8, 207), 164.7     # the title, drawn here only when there is no picture
SLANT = math.tan(math.radians(14))           # the template's slanted text
OVERSIZE = 10                                # outlines are made this much larger (a font's size is whole pixels)

SETTING = "splash_extra"                     # 多欣賞幾秒 (設定): seconds the picture stays after the window is up
EXTRA_MAX = 10

_current = None


def extra_seconds():
    try:
        return max(0, min(EXTRA_MAX, int(QSettings("KiaseCut", "KiaseCut").value(SETTING, 0))))
    except (TypeError, ValueError):
        return 0


def pictures(folder=PICTURES):
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return []
    return [os.path.join(folder, n) for n in names if n.lower().endswith(KINDS)]


SMALL_FOLDER = "small"                       # the same pictures at SMALL_W x SMALL_H: decoding them takes a tenth of the time
SMALL_W, SMALL_H = 1886, 752


def smaller(path, size):
    """The scaled copy of path (images/boot-up/small/) when it is not smaller than size, else path."""
    copy = os.path.join(os.path.dirname(path), SMALL_FOLDER, os.path.basename(path))
    if size.width() <= SMALL_W and size.height() <= SMALL_H and os.path.isfile(copy):
        return copy
    return path


def load_picture(paths, size):
    """One of paths, picked at random, scaled to size; a null image when none can be read. Only the picked one is read."""
    for path in random.sample(paths, len(paths)):
        reader = QImageReader(smaller(path, size))
        reader.setAutoTransform(True)
        image = reader.read()
        if not image.isNull():
            return image.scaled(size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    return QImage()


def _family():
    ident = QFontDatabase.addApplicationFont(FONT_FILE)
    names = QFontDatabase.applicationFontFamilies(ident) if ident >= 0 else []
    return names[0] if names else "monospace"


class Splash(QWidget):
    """A plain widget with the splash-screen window flag, not a QSplashScreen: QSplashScreen.show() holds the program
    for a second before anything is on the screen (Qt 6.12, every platform plugin), a widget shows at once."""

    def __init__(self, ratio=1.0):
        ratio = max(1.0, ratio)
        pixels = QSize(round(SIZE.width() * ratio), round(SIZE.height() * ratio))
        image = load_picture(pictures(), pixels)
        self.plain = image.isNull()
        if self.plain:
            image = QImage(pixels, QImage.Format_RGB32)
            image.fill(QColor("black"))
        self.pixmap = QPixmap.fromImage(image)
        self.pixmap.setDevicePixelRatio(ratio)
        super().__init__(None, Qt.SplashScreen | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self.setFixedSize(SIZE)
        screen = QApplication.primaryScreen()
        if screen:
            self.move(screen.geometry().center() - self.rect().center())
        self.family = _family()
        commit = commitid.commit_id()
        self.version = f"{__version__}-{commit}" if commit else __version__
        self.status = ""

    lingering = False
    then = None

    def mousePressEvent(self, event):            # (a click would put it away while the program is still starting)
        event.accept()
        if self.lingering:
            self.end()

    def keyPressEvent(self, event):
        if self.lingering:
            self.end()
        else:
            event.ignore()

    def linger(self, seconds, then):
        """Stay `seconds` more (a timer, the program goes on), a click or key ends it; then closes and calls then()."""
        self.lingering = True
        self.then = then
        self.set_status(100, "Ready")
        self.setFocusPolicy(Qt.StrongFocus)
        self.activateWindow()
        self.setFocus()
        QTimer.singleShot(seconds * 1000, self.end)

    def end(self):
        global _current
        if not self.lingering:
            return
        self.lingering = False
        self.close()
        self.deleteLater()
        if _current is self:
            _current = None
            _unwatch()
        self.then()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self.pixmap)
        self.drawContents(painter)
        painter.end()

    def finish(self, window):
        """Close once window is up on the screen (as QSplashScreen.finish did, for up to a second)."""
        handle = window.windowHandle()
        deadline = time.monotonic() + 1.0
        while handle is not None and not handle.isExposed() and time.monotonic() < deadline:
            QApplication.processEvents()
        self.close()

    def set_status(self, percent, text):
        self.status = f"{int(percent)}% {text}"
        self.repaint()                           # (starting holds the event loop: painted right away)

    def _outline(self, text, at, size, width=None):
        """text slanted, its baseline starting at `at`; cut short with … when wider than width."""
        font = QFont(self.family)
        font.setPixelSize(round(size * OVERSIZE))
        font.setHintingPreference(QFont.PreferNoHinting)
        if width:
            text = QFontMetricsF(font).elidedText(text, Qt.ElideRight, width * OVERSIZE)
        path = QPainterPath()
        path.addText(0, 0, font, text)
        place = QTransform(1 / OVERSIZE, 0, -SLANT / OVERSIZE, 1 / OVERSIZE, at[0], at[1])
        return place.map(path)

    def drawContents(self, painter):
        painter.setRenderHint(QPainter.Antialiasing)
        painter.scale(SIZE.width() / TEMPLATE_W, SIZE.height() / TEMPLATE_H)
        white = QColor("white")
        if self.plain:
            painter.fillRect(QRectF(0, BAR, TEMPLATE_W, TEMPLATE_H - 2 * BAR), QColor(24, 24, 24))
            painter.fillPath(self._outline("KiaseCut", TITLE_AT, TITLE), white)
        painter.fillPath(self._outline(self.version, VERSION_AT, SMALL), white)
        if self.status:
            painter.fillPath(self._outline(self.status, STATUS_AT, SMALL, TEMPLATE_W - 2 * LEFT), white)


class _DialogWatch(QObject):
    """While the picture is up: a dialog showing (any QDialog, so QMessageBox and QFileDialog too) puts it away first."""

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Show and isinstance(obj, QDialog) and obj.isWindow() and _current is not None:
            _yield()
        return False


_watch = None


def _unwatch():
    global _watch
    if _watch is not None:
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(_watch)
        _watch = None


def _yield():
    """A dialog shows: the picture goes now (多欣賞幾秒 ends too, and what was to follow it runs)."""
    global _current
    current = _current
    if current is None:
        return
    if current.lingering:
        current.end()                            # (closes, forgets it, calls then())
    else:
        _current = None
        current.close()
        current.deleteLater()
    _unwatch()


def show():
    """Put the start-up picture up (after the QApplication exists)."""
    global _current, _watch
    screen = QApplication.primaryScreen()
    _current = Splash(screen.devicePixelRatio() if screen else 1.0)
    _current.show()
    _watch = _DialogWatch()
    QApplication.instance().installEventFilter(_watch)
    QApplication.processEvents()                 # (once, before there is anything else to run: it gets painted)


def step(percent, text):
    if _current is not None:
        _current.set_status(percent, text)


def finish(window):
    """Close the start-up picture, window being up."""
    global _current
    if _current is not None and not _current.lingering:
        _current.finish(window)
        _current.deleteLater()
        _current = None
        _unwatch()


def after(then):
    """Call then() (show the main window) once the picture is done: now, or after 多欣賞幾秒 (a timer, a click or a key)."""
    seconds = extra_seconds()
    if _current is None or not seconds:
        then()
    else:
        _current.linger(seconds, then)
