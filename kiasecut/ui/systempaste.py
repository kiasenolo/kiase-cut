"""Ctrl+V on the timeline: what the system clipboard holds - clips copied here (told by a mark put there with them, so
the latest copy wins), files copied in a file manager, a picture or words."""
import atexit
import datetime
import os
import re

from PySide6.QtCore import QMimeData, QStandardPaths
from PySide6.QtGui import QGuiApplication, QImage

from .. import library

CLIPS_MIME = "application/x-kiasecut-clips"
IMAGE_NAME = "%Y-%m-%d_%H-%M-%S_past-image.png"


def mark_clips():
    """Clips were just copied: the system clipboard says so, in place of what it held."""
    md = QMimeData()
    md.setData(CLIPS_MIME, b"1")
    QGuiApplication.clipboard().setMimeData(md)
    atexit.unregister(_release)
    atexit.register(_release)


def _release():
    """PySide crashes on exit while the clipboard still holds a QMimeData made here: the mark is taken back first."""
    if QGuiApplication.instance() is not None:
        md = QGuiApplication.clipboard().mimeData()
        if md is not None and md.hasFormat(CLIPS_MIME):
            QGuiApplication.clipboard().clear()


def read(md):
    """("files", paths) / ("image", QImage) / ("text", words) of clipboard data md, or (None, None): copied clips, or
    nothing to make a clip of."""
    if md is None or md.hasFormat(CLIPS_MIME):
        return None, None
    paths = [u.toLocalFile() for u in md.urls() if u.isLocalFile()]
    paths = [p for p in paths if os.path.exists(p)]
    if paths:
        return "files", paths
    text = md.text() if md.hasText() else ""
    # a picture copied in a browser comes with its address as text; words copied in an office program with a picture of them
    if md.hasImage() and (not text.strip() or re.fullmatch(r"\s*(https?|file|data):\S+\s*", text)):
        image = QImage(md.imageData())
        if not image.isNull():
            return "image", image
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ").strip("\n")
    if text.strip():
        return "text", text
    return None, None


def unsaved_dir():
    """Where a pasted picture of a project without a folder is kept until the first save copies it into Media (not the
    cache: 清除專案緩存 must not lose it)."""
    return os.path.join(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation), "pasted")


def save_image(image, directory, now=None):
    """The clipboard's picture as a new PNG in directory; its path. OSError when it cannot be written."""
    os.makedirs(directory, exist_ok=True)
    name = library.unique_name(directory, (now or datetime.datetime.now()).strftime(IMAGE_NAME))
    path = os.path.join(directory, name).replace("\\", "/")
    if not image.save(path, "PNG"):
        raise OSError(path)
    return path
