"""Render an SVG into a multi-size Windows icon using the project's Qt and Pillow."""
import argparse
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer


ICON_SIZES = (16, 20, 24, 28, 32, 40, 48, 56, 64, 72, 80, 96, 128, 256)


def convert(source, destination):
    app = QGuiApplication.instance() or QGuiApplication([])
    renderer = QSvgRenderer(source)
    if not renderer.isValid():
        raise ValueError(f"Cannot read SVG: {source}")

    image = QImage(1024, 1024, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    renderer.render(painter)
    painter.end()

    icon = Image.fromqimage(image)
    os.makedirs(os.path.dirname(os.path.abspath(destination)), exist_ok=True)
    icon.save(destination, format="ICO", sizes=[(size, size) for size in ICON_SIZES])
    del app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="source SVG file")
    parser.add_argument("destination", help="destination ICO file")
    args = parser.parse_args()
    try:
        convert(args.source, args.destination)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
