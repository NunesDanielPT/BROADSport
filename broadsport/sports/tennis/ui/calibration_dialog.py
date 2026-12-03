"""Calibrar o campo: clicar nos 4 cantos na imagem da câmara (para o tracking)."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QVBoxLayout)

from broadsport.tracking.court import Calibration
from broadsport.ui.widgets import bgra_to_qimage, button, label


# ---------------------------------------------------------------------------
# Calibração do campo
# ---------------------------------------------------------------------------

class ClickImage(QLabel):
    def __init__(self, img: np.ndarray):
        super().__init__()
        self.base = QPixmap.fromImage(bgra_to_qimage(img))
        self.points: list[tuple[float, float]] = []
        self.setMinimumSize(960, 540)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.on_change = None

    def resizeEvent(self, e):
        self.redraw()
        super().resizeEvent(e)

    def redraw(self):
        pix = self.base.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(Qt.GlobalColor.yellow, 3))
        pts = [QPointF(x * pix.width(), y * pix.height()) for x, y in self.points]
        for i, pt in enumerate(pts):
            p.drawEllipse(pt, 7, 7)
            p.drawText(pt + QPointF(10, -10), str(i + 1))
            if i:
                p.drawLine(pts[i - 1], pt)
        if len(pts) == 4:
            p.drawLine(pts[3], pts[0])
        p.end()
        self._geom = ((self.width() - pix.width()) / 2, (self.height() - pix.height()) / 2, pix.width(), pix.height())
        self.setPixmap(pix)

    def mousePressEvent(self, ev):
        x0, y0, w, h = self._geom
        x, y = (ev.position().x() - x0) / w, (ev.position().y() - y0) / h
        if 0 <= x <= 1 and 0 <= y <= 1 and len(self.points) < 4:
            self.points.append((x, y))
            self.redraw()
            if self.on_change:
                self.on_change()


class CalibrationDialog(QDialog):
    ORDER = ["canto PERTO-ESQUERDA (linha de fundo mais perto da câmara, lado esquerdo)",
             "canto PERTO-DIREITA", "canto LONGE-DIREITA (linha de fundo do lado de lá)", "canto LONGE-ESQUERDA"]

    def __init__(self, engine, sport: str = "tennis", parent=None):
        super().__init__(parent)
        self.sport = sport
        self.setWindowTitle("Calibrar campo")
        lay = QVBoxLayout(self)
        frame = engine.latest_input()
        img = frame.bgra if frame is not None else engine.program_frame()
        lay.addWidget(label("Clique nos 4 cantos EXTERIORES do campo (linhas de pares), pela ordem indicada. "
                            "Use a câmara principal, a mesma que vai ser analisada.", wrap=True))
        self.hint = label("", "Status")
        lay.addWidget(self.hint)
        self.img = ClickImage(img)
        self.img.on_change = self._update
        old = Calibration.load(sport)
        if old.valid:
            self.img.points = [tuple(p) for p in old.image_points]
        lay.addWidget(self.img, 1)
        row = QHBoxLayout()
        row.addWidget(button("Recomeçar", self._reset))
        row.addStretch()
        row.addWidget(button("Cancelar", self.reject))
        self.save_btn = button("Guardar calibração", self._save, "Primary")
        row.addWidget(self.save_btn)
        lay.addLayout(row)
        self.resize(1280, 860)
        self._update()

    def _reset(self):
        self.img.points = []
        self.img.redraw()
        self._update()

    def _update(self):
        n = len(self.img.points)
        self.hint.setText(f"Clique no {self.ORDER[n]}" if n < 4 else "Pronto. Confirme que o contorno bate certo com o campo.")
        self.save_btn.setEnabled(n == 4)

    def _save(self):
        cal = Calibration(self.sport, [list(p) for p in self.img.points])
        cal.save()
        self.calibration = cal
        self.accept()
