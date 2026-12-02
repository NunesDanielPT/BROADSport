"""Gera o ícone do BROADSport (packaging/icon.png 256x256 e icon.ico)."""
import os, sys
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QLinearGradient, QPainter, QBrush

app = QGuiApplication.instance() or QGuiApplication(sys.argv)
S = 256
img = QImage(S, S, QImage.Format.Format_ARGB32_Premultiplied)
img.fill(Qt.GlobalColor.transparent)
p = QPainter(img)
p.setRenderHint(QPainter.RenderHint.Antialiasing)
g = QLinearGradient(0, 0, 0, S)
g.setColorAt(0, QColor("#16355F")); g.setColorAt(1, QColor("#0B1F3A"))
p.setBrush(QBrush(g)); p.setPen(Qt.PenStyle.NoPen)
p.drawRoundedRect(QRectF(8, 8, S - 16, S - 16), 52, 52)
# mini marcador
p.setBrush(QColor("#D4FF3A")); p.drawRoundedRect(QRectF(150, 70, 62, 116), 10, 10)
p.setBrush(QColor("#FFFFFF")); p.drawRoundedRect(QRectF(46, 82, 88, 18), 9, 9)
p.setBrush(QColor("#A9B8CC")); p.drawRoundedRect(QRectF(46, 156, 70, 18), 9, 9)
f = QFont("DejaVu Sans"); f.setPixelSize(64); f.setBold(True); p.setFont(f)
p.setPen(QColor("#0B1F3A")); p.drawText(QRectF(150, 70, 62, 116), Qt.AlignmentFlag.AlignCenter, "B")
p.setBrush(QColor("#D4FF3A")); p.setPen(Qt.PenStyle.NoPen); p.drawEllipse(QRectF(46, 116, 30, 30))
p.end()
out = Path(__file__).resolve().parents[1] / "packaging"
img.save(str(out / "icon.png"))
img.save(str(out / "icon.ico"))
print("ok")
