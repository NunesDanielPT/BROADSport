"""Grafismos de produção comuns a todos os desportos: árbitro, comentadores, identificação do veículo, drone.

Os dados vêm do painel "Produção" (broadsport/ui/production_panel.py) e ficam guardados nas definições.
"""

from __future__ import annotations

import time

from PySide6.QtCore import QRectF
from PySide6.QtGui import QFont

from .base import Overlay
from .draw import ALIGN_C, ALIGN_L, panel, text, text_width

W = QFont.Weight


class _LowerThird(Overlay):
    layer = 30
    group = "lower"
    label_key = ""

    def lines(self) -> tuple[str, str]:
        return "", ""

    def draw(self, p, w, h, t, s):
        title, name = self.lines()
        if not name:
            return
        x, y = t.pos("lower_third", w, h, (8, 78))
        f1, f2 = t.font(20 * s, W.DemiBold), t.font(40 * s, W.Bold)
        bw = max(text_width(title, f1), text_width(name, f2)) + 80 * s
        r = QRectF(x, y, bw, 104 * s)
        panel(p, r, t.color("panel"), 6 * s)
        panel(p, QRectF(r.left(), r.top(), 10 * s, r.height()), t.color("accent"))
        text(p, QRectF(r.left() + 34 * s, r.top() + 10 * s, bw, 30 * s), title.upper(), f1, t.color("accent"))
        text(p, QRectF(r.left() + 34 * s, r.top() + 40 * s, bw, 54 * s), name.upper(), f2, t.color("text"))


class RefereeCard(_LowerThird):
    id = "referee"
    name = "Árbitro"

    def lines(self):
        return self.data.get("role") or "Árbitro", self.data.get("name", "")


class CommentatorsCard(_LowerThird):
    id = "commentators"
    name = "Comentadores"

    def lines(self):
        names = [n for n in self.data.get("names", []) if n]
        return ("Comentário" if len(names) == 1 else "Comentadores"), "  ·  ".join(names)


class IdentCard(Overlay):
    """Identificação do veículo para a continuidade: nome do OBVAN, evento/local e relógio."""

    id = "ident"
    name = "Identificação"
    layer = 60
    group = "center"

    def draw(self, p, w, h, t, s):
        d = self.data
        obvan = (d.get("obvan") or "").upper()
        if not obvan:
            return
        lines = [x for x in (d.get("line2", ""), d.get("line3", "")) if x]
        bw, bh = 1000 * s, (170 + 52 * len(lines) + 60) * s
        r = QRectF((w - bw) / 2, (h - bh) / 2, bw, bh)
        panel(p, r, t.color("panel"), 10 * s)
        panel(p, QRectF(r.left(), r.top(), bw, 10 * s), t.color("accent"))
        text(p, QRectF(r.left(), r.top() + 30 * s, bw, 110 * s), obvan, t.font(84 * s, W.Bold), t.color("text"), ALIGN_C)
        y = r.top() + 150 * s
        for ln in lines:
            text(p, QRectF(r.left(), y, bw, 48 * s), ln, t.font(34 * s, W.Normal), t.color("text_muted"), ALIGN_C)
            y += 52 * s
        text(p, QRectF(r.left(), r.bottom() - 62 * s, bw, 50 * s), time.strftime("%H:%M:%S"),
             t.font(38 * s, W.Bold), t.color("accent"), ALIGN_C)

    def anim_key(self, now, duration):
        return (super().anim_key(now, duration), int(time.time()))   # o relógio muda a cada segundo


class DroneBug(Overlay):
    id = "drone"
    name = "Imagem de drone"
    layer = 41

    def draw(self, p, w, h, t, s):
        label = (self.data.get("text") or "IMAGEM DE DRONE").upper()
        f = t.font(22 * s, W.Bold)
        bw = text_width(label, f) + 40 * s
        x, y = t.pos("tournament_bug", w, h, (95, 6))
        r = QRectF(x - bw, y + 84 * s, bw, 40 * s)
        panel(p, r, t.color("panel"), 5 * s)
        text(p, r.adjusted(20 * s, 0, 0, 0), label, f, t.color("text"), ALIGN_L)


ALL_PRODUCTION_OVERLAYS = [RefereeCard, CommentatorsCard, IdentCard, DroneBug]
