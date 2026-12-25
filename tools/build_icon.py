"""Render the Windows icon from the editable DSR vector at each target size."""
from pathlib import Path
from struct import pack

from PyQt5.QtCore import QBuffer, QIODevice
from PyQt5.QtGui import QImage, QPainter
from PyQt5.QtSvg import QSvgRenderer


SIZES = (16, 20, 24, 28, 30, 32, 36, 40, 48, 60, 64, 72, 80, 96, 128, 256)


def render_icon(source):
    svg = QSvgRenderer(str(source))
    if not svg.isValid():
        raise ValueError(f"Invalid icon source: {source}")
    directory = bytearray(pack("<HHH", 0, 1, len(SIZES)))
    frames = bytearray()
    # ICO has a 6-byte header and one 16-byte directory entry per image.
    offset = 6 + 16 * len(SIZES)
    for size in SIZES:
        image = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
        image.fill(0)
        painter = QPainter(image)
        svg.render(painter)
        painter.end()
        buf = QBuffer()
        if not buf.open(QIODevice.WriteOnly) or not image.save(buf, "PNG"):
            raise OSError(f"Cannot encode {size}px icon")
        data = bytes(buf.data())
        # Width and height are one byte each. Zero encodes 256 pixels.
        side = size % 256
        directory.extend(pack("<BBBBHHII", side, side, 0, 0, 1, 32,
                              len(data), offset + len(frames)))
        frames.extend(data)
    return directory + frames


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / "DSR" / "taskbar.svg"
    path.with_suffix(".ico").write_bytes(render_icon(path))
