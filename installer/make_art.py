"""Draws the app icon (.ico) and the setup wizard's pictures in the Classic theme's colours.
usage: python make_art.py OUT_DIR"""
import importlib.machinery
import importlib.util
import os
import struct
import sys

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QApplication

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_loader(          # (named loader: Linux's Python doesn't know .pyw)
    "journal", importlib.machinery.SourceFileLoader("journal", os.path.join(HERE, "..", "journal.pyw")))
J = importlib.util.module_from_spec(spec)
spec.loader.exec_module(J)
C = J.THEMES["classic"]


def png_bytes(img):
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def write_ico(path, sizes=(256, 128, 64, 48, 32, 24, 16)):
    """An .ico holding PNG images at each size, so it stays sharp everywhere."""
    blobs = [png_bytes(J.make_icon(s, image=True)) for s in sizes]
    head = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries = b""
    for s, blob in zip(sizes, blobs):
        entries += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
    with open(path, "wb") as f:
        f.write(head + entries + b"".join(blobs))


def cover(w, h, k):
    """A Classic book cover: chestnut leather, gold stitching, brass corners and a ribbon."""
    img = QImage(w, h, QImage.Format.Format_RGB32)
    p = QPainter(img)
    p.setRenderHints(J.AA)
    p.scale(k, k)
    w, h = w / k, h / k
    g = QRadialGradient(QPointF(w * .45, h * .35), h * .9)
    g.setColorAt(0, QColor(C["leather_light"]))
    g.setColorAt(.6, QColor(C["leather"]))
    g.setColorAt(1, QColor(C["leather_dark"]))
    p.fillRect(QRectF(0, 0, w, h), g)
    pen = QPen(QColor(C["stitch"]), 1.3)
    pen.setDashPattern([4, 3])
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QRectF(9.5, 9.5, w - 19, h - 19), 4, 4)
    p.setPen(Qt.PenStyle.NoPen)
    for cx, cy, sx, sy in ((0, 0, 1, 1), (w, 0, -1, 1), (0, h, 1, -1), (w, h, -1, -1)):   # brass corners
        tri = QPainterPath(QPointF(cx, cy))
        tri.lineTo(cx + sx * 26, cy)
        tri.lineTo(cx, cy + sy * 26)
        tri.closeSubpath()
        bg = QLinearGradient(QPointF(cx, cy), QPointF(cx + sx * 18, cy + sy * 18))
        bg.setColorAt(0, QColor(C["brass"]).lighter(125))
        bg.setColorAt(1, QColor(C["brass"]).darker(130))
        p.fillPath(tri, bg)
    label = QRectF(w * .1, h * .42, w * .8, h * .15)                # a cream label on the cover
    p.setBrush(QColor(C["paper"]))
    p.setPen(QPen(QColor(C["brass"]), 1.2))
    p.drawRoundedRect(label, 3, 3)
    p.setPen(QPen(QColor(C["page_line"]), .8))
    p.drawRoundedRect(label.adjusted(3.5, 3.5, -3.5, -3.5), 2, 2)
    f = QFont("Segoe Script")
    f.setPointSizeF(12.5)
    p.setFont(f)
    p.setPen(QColor(C["ink"]))
    p.drawText(label, Qt.AlignmentFlag.AlignCenter, "My Journal")
    rib = QPainterPath(QPointF(w * .7, 0))                           # the ribbon bookmark
    rib.lineTo(w * .7 + 14, 0)
    rib.lineTo(w * .7 + 14, h * .3)
    rib.lineTo(w * .7 + 7, h * .3 - 8)
    rib.lineTo(w * .7, h * .3)
    rib.closeSubpath()
    rg = QLinearGradient(QPointF(w * .7, 0), QPointF(w * .7 + 14, 0))
    rg.setColorAt(0, QColor(C["ribbon"]).darker(120))
    rg.setColorAt(.5, QColor(C["ribbon"]).lighter(115))
    rg.setColorAt(1, QColor(C["ribbon"]).darker(120))
    p.fillPath(rib, rg)
    p.end()
    return img


def corner_icon(size, k):
    img = QImage(size, size, QImage.Format.Format_RGB32)
    img.fill(QColor(C["leather"]))                                   # sits on the leather header strip
    p = QPainter(img)
    p.setRenderHints(J.AA)
    icon = J.make_icon(int(52 * k), image=True)
    p.drawImage(QPointF((size - icon.width()) / 2, (size - icon.height()) / 2), icon)
    p.end()
    return img


if __name__ == "__main__":
    out = sys.argv[1]
    if "--png" in sys.argv:                       # Linux: the icon as PNGs, one per size the menus use
        app = QApplication(sys.argv)
        for size in (16, 24, 32, 48, 64, 128, 256, 512):
            J.make_icon(size, image=True).save(os.path.join(out, f"icon-{size}.png"))
        sys.exit(0)
    os.makedirs(out, exist_ok=True)
    app = QApplication(sys.argv)
    write_ico(os.path.join(out, "icon.ico"))
    for k, tag in ((1, ""), (2, "-2x")):     # sharp on high-DPI screens too; 202x386 is the modern wizard's picture area
        cover(202 * k, 386 * k, k).save(os.path.join(out, f"wizard-large{tag}.bmp"))
        corner_icon(58 * k, k).save(os.path.join(out, f"wizard-small{tag}.bmp"))
    print("art written to", out)
