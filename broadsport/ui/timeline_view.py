"""OVERLAYCREATOR ▸ linha de tempo (por baixo do ecrã), ao estilo do After Effects / Loopic.

    ┌ régua (segundos) — clicar / arrastar mexe a cabeça de leitura ───────────────────────┐
    │ ENTRADA                 │ LOOP (repete no ar)        │   │ SAÍDA (no CLEAR)          │
    │ fundo    ████▊     ◆        ◆                                ████                    │
    │ título       ███████  ◆                                        ███                   │
    └───────────────────────────────────────────────────────────────────────────────────────┘

- Uma linha por camada (a mesma ordem da lista de camadas). Clicar numa linha escolhe a camada.
- Barra azul = animação de ENTRADA da camada: arrastar o meio muda quando começa (atraso),
  arrastar a ponta direita muda a duração. Barra laranja = SAÍDA (depois do CLEAR).
- ◆ = keyframes da camada (todas as propriedades nesse instante). Arrastar um ◆ muda-o de
  instante; duplo clique leva a cabeça de leitura até ele.
- Zona roxa = LOOP: enquanto o grafismo está no ar, a linha de tempo repete essa zona.

O tempo da SAÍDA não é absoluto: começa quando o operador faz CLEAR. Aqui aparece depois do
fim da entrada (ou do loop) só para se poder ver e afinar.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

NAME_W = 150
RULER_H = 26
ROW_H = 24
HOLD = 0.6            # espaço entre o fim da entrada/loop e a zona de saída

C_IN = QColor("#2F7DD8")
C_OUT = QColor("#E08A2E")
C_LOOP = QColor(150, 90, 220, 55)
C_KEY = QColor("#D4FF3A")
C_HEAD = QColor("#FF4D5E")


class TimelineView(QWidget):
    timeChanged = Signal(float)
    layerPicked = Signal(int)
    changed = Signal()            # mudou atrasos / durações / keyframes

    def __init__(self):
        super().__init__()
        self.tpl = None
        self.t = 0.0
        self.selected = -1
        self.setMinimumHeight(140)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self._drag = None          # ("head",) | ("in", i, kind, t0, delay0, dur0) | ("key", i, t_old)

    # -- escala --------------------------------------------------------------------
    def main_end(self) -> float:
        """Fim da parte "no ar" (entrada + keyframes, ou fim do loop)."""
        if not self.tpl:
            return 3.0
        ends = [self.tpl.in_duration(), self.tpl.keys_end(), 1.5]
        if self.tpl.has_loop():
            ends.append(self.tpl.loop_end)
        return max(ends)

    def out_start(self) -> float:
        return self.main_end() + HOLD

    def total(self) -> float:
        out = self.tpl.out_duration() if self.tpl else 0.5
        return self.out_start() + max(out, 0.3) + 0.3

    def _pps(self) -> float:
        return max(20.0, (self.width() - NAME_W - 12) / max(self.total(), 0.1))

    def x_of(self, t: float) -> float:
        return NAME_W + 4 + t * self._pps()

    def t_of(self, x: float) -> float:
        return max(0.0, (x - NAME_W - 4) / self._pps())

    def row_of(self, y: float) -> int:
        return int((y - RULER_H) // ROW_H)

    # -- dados ----------------------------------------------------------------------
    def set_template(self, tpl) -> None:
        self.tpl = tpl
        self.selected = -1
        n = len(tpl.layers) if tpl else 0
        self.setMinimumHeight(RULER_H + max(n, 3) * ROW_H + 6)
        self.update()

    def set_time(self, t: float) -> None:
        self.t = t
        self.update()

    def set_selected(self, i: int) -> None:
        self.selected = i
        self.update()

    @staticmethod
    def key_times(ly) -> list[float]:
        return sorted({round(k[0], 3) for track in ly.keys.values() for k in track})

    # -- desenho --------------------------------------------------------------------
    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#141920"))
        if not self.tpl:
            p.setPen(QColor("#6B7A90"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Abra ou crie um grafismo")
            return
        tpl = self.tpl
        f = QFont("Segoe UI")
        f.setPixelSize(11)
        p.setFont(f)
        # zonas
        top = RULER_H
        x_in_end = self.x_of(tpl.loop_start if tpl.has_loop() else self.main_end())
        p.fillRect(QRectF(NAME_W, 0, x_in_end - NAME_W, RULER_H), QColor(47, 125, 216, 50))
        if tpl.has_loop():
            p.fillRect(QRectF(self.x_of(tpl.loop_start), 0, self.x_of(tpl.loop_end) - self.x_of(tpl.loop_start),
                              H), C_LOOP)
        xo = self.x_of(self.out_start())
        p.fillRect(QRectF(xo, 0, W - xo, H), QColor(224, 138, 46, 28))
        p.setPen(QColor("#A9B8CC"))
        p.drawText(QRectF(NAME_W + 6, 0, 200, 14), Qt.AlignmentFlag.AlignLeft, "ENTRADA")
        if tpl.has_loop():
            p.drawText(QRectF(self.x_of(tpl.loop_start) + 4, 0, 200, 14), Qt.AlignmentFlag.AlignLeft,
                       "LOOP (repete no ar)")
        p.drawText(QRectF(xo + 4, 0, 200, 14), Qt.AlignmentFlag.AlignLeft, "SAÍDA (no CLEAR)")
        # régua
        step = 0.1 if self._pps() > 160 else 0.25 if self._pps() > 70 else 0.5
        n = int(self.total() / step) + 1
        for i in range(n + 1):
            t = i * step
            x = self.x_of(t)
            major = abs(t - round(t)) < 1e-6
            p.setPen(QColor("#3A4556") if not major else QColor("#6B7A90"))
            p.drawLine(QPointF(x, RULER_H - (9 if major else 4)), QPointF(x, RULER_H))
            if major and t < self.out_start() - 0.2:
                p.drawText(QRectF(x + 2, 12, 40, 14), Qt.AlignmentFlag.AlignLeft, f"{t:.0f}s")
        p.setPen(QColor("#2A3342"))
        p.drawLine(0, RULER_H, W, RULER_H)
        # linhas
        for i, ly in enumerate(tpl.layers):
            y = top + i * ROW_H
            if i == self.selected:
                p.fillRect(QRectF(0, y, W, ROW_H), QColor(212, 255, 58, 28))
            p.setPen(QColor("#E6EDF5") if ly.visible else QColor("#6B7A90"))
            icon = {"text": "T", "image": "▣", "rect": "■"}.get(ly.type, "?")
            p.drawText(QRectF(6, y, NAME_W - 10, ROW_H), Qt.AlignmentFlag.AlignVCenter, f"{icon}  {ly.id}")
            a = ly.anim_in
            if a.get("effect", "fade") != "none" and a.get("duration", 0) > 0:
                r = QRectF(self.x_of(a.get("delay", 0)), y + 5, max(4.0, a["duration"] * self._pps()), ROW_H - 10)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(C_IN)
                p.drawRoundedRect(r, 3, 3)
                p.setPen(QColor("white"))
                from broadsport.overlays.templates import EFFECTS
                eff = a.get("effect", "")
                p.drawText(r.adjusted(4, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter,
                           "+".join(EFFECTS.get(e, e).split(" (")[0] for e in eff.split("+")))
            o = ly.anim_out
            if o.get("effect", "fade") != "none" and o.get("duration", 0) > 0:
                r = QRectF(self.x_of(self.out_start() + o.get("delay", 0)), y + 5,
                           max(4.0, o["duration"] * self._pps()), ROW_H - 10)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(C_OUT)
                p.drawRoundedRect(r, 3, 3)
            for kt in self.key_times(ly):
                self._diamond(p, self.x_of(kt), y + ROW_H / 2)
            p.setPen(QColor("#1E2530"))
            p.drawLine(0, int(y + ROW_H), W, int(y + ROW_H))
        p.setPen(QColor("#2A3342"))
        p.drawLine(NAME_W, 0, NAME_W, H)
        # cabeça de leitura
        x = self.x_of(self.t)
        p.setPen(QPen(C_HEAD, 2))
        p.drawLine(QPointF(x, 0), QPointF(x, H))
        p.setBrush(C_HEAD)
        p.drawPolygon(QPolygonF([QPointF(x - 6, 0), QPointF(x + 6, 0), QPointF(x, 9)]))

    @staticmethod
    def _diamond(p: QPainter, x: float, y: float, r: float = 6):
        p.setPen(QPen(QColor("#0E1116"), 1))
        p.setBrush(C_KEY)
        p.drawPolygon(QPolygonF([QPointF(x, y - r), QPointF(x + r, y), QPointF(x, y + r), QPointF(x - r, y)]))

    # -- rato ------------------------------------------------------------------------
    def _hit(self, pos):
        """O que está debaixo do rato: ("key", i, t) | ("in", i, "move"/"end") | ("row", i) | ("ruler",)."""
        if not self.tpl:
            return None
        if pos.y() < RULER_H:
            return ("ruler",)
        i = self.row_of(pos.y())
        if not 0 <= i < len(self.tpl.layers):
            return None
        ly = self.tpl.layers[i]
        for kt in self.key_times(ly):
            if abs(self.x_of(kt) - pos.x()) <= 7:
                return ("key", i, kt)
        a = ly.anim_in
        if a.get("effect", "fade") != "none" and a.get("duration", 0) > 0:
            x0 = self.x_of(a.get("delay", 0))
            x1 = x0 + a["duration"] * self._pps()
            if abs(pos.x() - x1) <= 5:
                return ("in", i, "end")
            if x0 <= pos.x() <= x1:
                return ("in", i, "move")
        return ("row", i)

    def mousePressEvent(self, ev):
        pos = ev.position()
        hit = self._hit(pos)
        if hit is None:
            return
        if hit[0] == "ruler" or pos.x() < NAME_W and hit[0] != "row":
            self._drag = ("head",)
            self._move_head(pos.x())
            return
        i = hit[1]
        if i != self.selected:
            self.selected = i
            self.layerPicked.emit(i)
        if hit[0] == "key":
            self._drag = ("key", i, hit[2])
        elif hit[0] == "in":
            a = self.tpl.layers[i].anim_in
            self._drag = ("in", i, hit[2], self.t_of(pos.x()), a.get("delay", 0), a.get("duration", 0))
        elif pos.x() > NAME_W:
            self._drag = ("head",)
            self._move_head(pos.x())
        self.update()

    def mouseDoubleClickEvent(self, ev):
        hit = self._hit(ev.position())
        if hit and hit[0] == "key":
            self.t = hit[2]
            self.timeChanged.emit(self.t)
            self.update()

    def mouseMoveEvent(self, ev):
        pos = ev.position()
        if not self._drag:
            hit = self._hit(pos)
            cur = Qt.CursorShape.ArrowCursor
            if hit and hit[0] == "in":
                cur = Qt.CursorShape.SizeHorCursor if hit[2] == "end" else Qt.CursorShape.OpenHandCursor
            elif hit and hit[0] == "key":
                cur = Qt.CursorShape.PointingHandCursor
            self.setCursor(cur)
            return
        kind = self._drag[0]
        if kind == "head":
            self._move_head(pos.x())
        elif kind == "in":
            _k, i, part, t0, delay0, dur0 = self._drag
            a = self.tpl.layers[i].anim_in
            dt = self.t_of(pos.x()) - t0
            if part == "move":
                a["delay"] = round(max(0.0, delay0 + dt), 2)
            else:
                a["duration"] = round(max(0.05, dur0 + dt), 2)
            self.changed.emit()
            self.update()
        elif kind == "key":
            _k, i, t_old = self._drag
            t_new = round(self.t_of(pos.x()), 2)
            if abs(t_new - t_old) >= 0.01:
                ly = self.tpl.layers[i]
                for track in ly.keys.values():
                    for k in track:
                        if abs(k[0] - t_old) < 0.01:
                            k[0] = t_new
                    track.sort(key=lambda k: k[0])
                self._drag = ("key", i, t_new)
                self.changed.emit()
                self.update()

    def mouseReleaseEvent(self, ev):
        self._drag = None

    def _move_head(self, x: float):
        t = min(self.t_of(x), self.total())
        self.t = math.floor(t * 100) / 100
        self.timeChanged.emit(self.t)
        self.update()
