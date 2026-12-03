"""Calibrar o campo para o tracking (Preparação ▸ Tracking).

Passos (na imagem da câmara principal, a que vai ser analisada):
  1. clicar nos 4 CANTOS exteriores do campo — por qualquer ordem, à volta do campo;
  2. clicar nas 2 pontas da REDE (onde a rede toca as linhas laterais).
Com a rede o programa sabe quais são as linhas de fundo, seja qual for o ângulo da câmara.
Depois: arrastar qualquer ponto para afinar, escolher a ÁREA FORA DO CAMPO (metros atrás das
linhas de fundo e dos lados, onde os jogadores ainda contam) e, se for preciso, trocar Lado 1 ↔ Lado 2.
O desenho mostra o resultado: campo (amarelo), rede calculada (branco), área fora (laranja tracejado),
LADO 1 (azul) e LADO 2 (laranja). Em que lado está cada jogador escolhe-se em cada jogo.
"""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QPainter, QPen, QPixmap
from PySide6.QtWidgets import QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QVBoxLayout

from broadsport.tracking.court import Calibration
from broadsport.tracking.tracker import draw_calibration
from broadsport.ui.widgets import bgra_to_qimage, button, label


class ClickImage(QLabel):
    """Imagem onde se clica e arrasta pontos (cantos a amarelo, rede a azul-claro)."""

    def __init__(self, img: np.ndarray):
        super().__init__()
        self.base_img = img
        self.overlay_img: np.ndarray | None = None
        self.corners: list[tuple[float, float]] = []
        self.net: list[tuple[float, float]] = []
        self.setMinimumSize(960, 540)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMouseTracking(True)
        self.on_change = None
        self._drag: tuple[str, int] | None = None
        self._geom = (0, 0, 1, 1)

    def resizeEvent(self, e):
        self.redraw()
        super().resizeEvent(e)

    def redraw(self):
        src = self.overlay_img if self.overlay_img is not None else self.base_img
        pix = QPixmap.fromImage(bgra_to_qimage(src)).scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                                             Qt.TransformationMode.SmoothTransformation)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for pts, col, tag in ((self.corners, Qt.GlobalColor.yellow, "C"), (self.net, Qt.GlobalColor.cyan, "R")):
            p.setPen(QPen(col, 3))
            for i, (x, y) in enumerate(pts):
                pt = QPointF(x * pix.width(), y * pix.height())
                p.drawEllipse(pt, 8, 8)
                p.drawText(pt + QPointF(11, -11), f"{tag}{i + 1}")
        if len(self.net) == 2:
            p.setPen(QPen(Qt.GlobalColor.cyan, 2, Qt.PenStyle.DashLine))
            a, b = self.net
            p.drawLine(QPointF(a[0] * pix.width(), a[1] * pix.height()), QPointF(b[0] * pix.width(), b[1] * pix.height()))
        p.end()
        self._geom = ((self.width() - pix.width()) / 2, (self.height() - pix.height()) / 2, pix.width(), pix.height())
        self.setPixmap(pix)

    def _norm(self, ev) -> tuple[float, float]:
        x0, y0, w, h = self._geom
        return (ev.position().x() - x0) / w, (ev.position().y() - y0) / h

    def _hit(self, x, y):
        x0, y0, w, h = self._geom
        for kind, pts in (("c", self.corners), ("n", self.net)):
            for i, (px, py) in enumerate(pts):
                if abs((px - x) * w) < 12 and abs((py - y) * h) < 12:
                    return kind, i
        return None

    def mousePressEvent(self, ev):
        x, y = self._norm(ev)
        if not (0 <= x <= 1 and 0 <= y <= 1):
            return
        hit = self._hit(x, y)
        if hit:
            self._drag = hit
            return
        if len(self.corners) < 4:
            self.corners.append((x, y))
        elif len(self.net) < 2:
            self.net.append((x, y))
        else:
            return
        self._changed()

    def mouseMoveEvent(self, ev):
        x, y = self._norm(ev)
        if self._drag:
            kind, i = self._drag
            pts = self.corners if kind == "c" else self.net
            pts[i] = (min(max(x, 0.0), 1.0), min(max(y, 0.0), 1.0))
            self._changed()
        else:
            self.setCursor(Qt.CursorShape.SizeAllCursor if self._hit(x, y) else Qt.CursorShape.CrossCursor)

    def mouseReleaseEvent(self, ev):
        self._drag = None

    def _changed(self):
        if self.on_change:
            self.on_change()
        self.redraw()


class CalibrationDialog(QDialog):
    def __init__(self, engine, sport: str = "tennis", parent=None):
        super().__init__(parent)
        self.sport = sport
        self.side1_first = True
        self.calibration: Calibration | None = None
        self.setWindowTitle("Calibrar campo")
        lay = QVBoxLayout(self)
        frame = engine.latest_input()
        img = frame.bgra if frame is not None else engine.program_frame()
        self.img_size = (img.shape[1], img.shape[0])
        lay.addWidget(label(
            "1) Clique nos 4 CANTOS exteriores do campo (por qualquer ordem, à volta).  "
            "2) Clique nas 2 pontas da REDE (onde toca nas linhas laterais).  "
            "Arraste qualquer ponto para afinar. Use a câmara principal, a que vai ser analisada.", wrap=True))
        self.hint = label("", "Status")
        lay.addWidget(self.hint)
        self.img = ClickImage(img)
        self.img.on_change = self._update
        old = Calibration.load(sport)
        if old.valid:
            self.img.corners = [tuple(p) for p in old.image_points]
            self.img.net = [tuple(p) for p in old.net_points]
        lay.addWidget(self.img, 1)

        opts = QHBoxLayout()
        f = QFormLayout()
        ml0, mw0 = old.margins() if old.sport else (None, None)
        self.m_len, self.m_wid = QDoubleSpinBox(), QDoubleSpinBox()
        for sp, val in ((self.m_len, ml0), (self.m_wid, mw0)):
            sp.setRange(0, 15)
            sp.setSingleStep(0.5)
            sp.setSuffix(" m")
            sp.setValue(val if val is not None else 0)
            sp.valueChanged.connect(self._update)
        f.addRow("Área fora do campo — atrás das linhas de fundo", self.m_len)
        f.addRow("Área fora do campo — dos lados", self.m_wid)
        opts.addLayout(f)
        opts.addStretch()
        opts.addWidget(button("Trocar Lado 1 ↔ Lado 2", self._swap_sides))
        lay.addLayout(opts)

        row = QHBoxLayout()
        row.addWidget(button("Recomeçar", self._reset))
        row.addWidget(button("Refazer só a rede", self._reset_net))
        row.addStretch()
        row.addWidget(button("Cancelar", self.reject))
        self.save_btn = button("Guardar calibração", self._save, "Primary")
        row.addWidget(self.save_btn)
        lay.addLayout(row)
        self.resize(1320, 940)
        self._update()

    # -- estado -----------------------------------------------------------------------------
    def _build(self) -> Calibration | None:
        if len(self.img.corners) != 4 or len(self.img.net) != 2:
            return None
        ordered = Calibration.order_corners(self.img.corners, self.img.net, self.side1_first)
        if ordered is None:
            return None
        return Calibration(self.sport, ordered, [list(p) for p in self.img.net],
                           self.m_len.value(), self.m_wid.value())

    def _update(self, *_):
        nc, nn = len(self.img.corners), len(self.img.net)
        cal = self._build()
        self.img.overlay_img = None
        ok = False
        if nc < 4:
            msg = f"Clique no canto {nc + 1} de 4 do campo (linhas exteriores)."
        elif nn < 2:
            msg = f"Agora clique na ponta {nn + 1} de 2 da REDE (onde a rede toca na linha lateral)."
        elif cal is None:
            msg = "⚠ A rede tem de ficar sobre as duas linhas LATERAIS. Arraste os pontos ou refaça a rede."
        else:
            over = self.img.base_img.copy()
            draw_calibration(over, cal)
            self.img.overlay_img = over
            err = cal.net_error_m(*self.img_size)
            if err is not None and err > 1.5:
                msg = (f"⚠ A rede clicada está a {err:.1f} m do meio do campo calculado: confirme os cantos "
                       "(devem ser os cantos EXTERIORES, das linhas de pares).")
            else:
                msg = ("✔ Confira: linha branca = rede, amarelo = campo, laranja tracejado = área fora do campo. "
                       "LADO 1 a azul, LADO 2 a laranja.")
            ok = True
        self.hint.setText(msg)
        self.save_btn.setEnabled(ok)
        self.img.redraw()

    def _swap_sides(self):
        self.side1_first = not self.side1_first
        self._update()

    def _reset(self):
        self.img.corners, self.img.net = [], []
        self._update()

    def _reset_net(self):
        self.img.net = []
        self._update()

    def _save(self):
        cal = self._build()
        if cal is None:
            return
        cal.save()
        self.calibration = cal
        self.accept()
