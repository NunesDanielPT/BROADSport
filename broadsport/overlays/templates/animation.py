"""Animações das camadas: curvas (ease), progresso no tempo e efeitos.

Cada camada tem:
    anim_in   entrada  {"effect", "delay", "duration", "ease"}
    anim_out  saída    (a mesma coisa, ao contrário)
    auto_out  opcional: sai sozinha X segundos depois do TAKE

Vários efeitos ao mesmo tempo: junte-os com "+", ex.: "fade+fly_left".

Para criar um efeito novo: acrescente o nome em EFFECTS e o código em apply_effect().
"""

from __future__ import annotations

import math

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter

from .model import Layer

# nome do efeito -> descrição (aparece no editor)
EFFECTS = {
    "none": "Sem animação",
    "fade": "Fade",
    "slide_left": "Desliza da esquerda (curto)", "slide_right": "Desliza da direita (curto)",
    "slide_up": "Desliza de cima (curto)", "slide_down": "Desliza de baixo (curto)",
    "fly_left": "Voa da esquerda (fora do ecrã)", "fly_right": "Voa da direita (fora do ecrã)",
    "fly_top": "Voa de cima (fora do ecrã)", "fly_bottom": "Voa de baixo (fora do ecrã)",
    "wipe_left": "Revela da esquerda", "wipe_right": "Revela da direita",
    "wipe_up": "Revela de baixo para cima", "wipe_down": "Revela de cima para baixo",
    "wipe_center": "Revela do centro", "wipe_center_x": "Revela do centro (horizontal)",
    "wipe_center_y": "Revela do centro (vertical)",
    "scale": "Zoom", "pop": "Zoom com ressalto", "zoomfade": "Zoom de 2× com fade",
    "rotate": "Roda uma volta",
}
EASINGS = ["linear", "out_cubic", "in_cubic", "in_out_cubic", "out_back", "out_bounce"]


def ease(name: str, t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    if name == "linear":
        return t
    if name == "in_cubic":
        return t ** 3
    if name == "in_out_cubic":
        return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2
    if name == "out_back":
        c1, c3 = 1.70158, 2.70158
        return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2
    if name == "out_bounce":
        n1, d1 = 7.5625, 2.75
        if t < 1 / d1:
            return n1 * t * t
        if t < 2 / d1:
            t -= 1.5 / d1
            return n1 * t * t + 0.75
        if t < 2.5 / d1:
            t -= 2.25 / d1
            return n1 * t * t + 0.9375
        t -= 2.625 / d1
        return n1 * t * t + 0.984375
    return 1 - (1 - t) ** 3   # out_cubic


def _segment(a: dict, t: float) -> float:
    """Progresso 0..1 de uma animação de entrada `a` no instante t (segundos)."""
    if a.get("effect", "fade") == "none" or a.get("duration", 0) <= 0:
        return 1.0 if t >= a.get("delay", 0) else 0.0
    return ease(a.get("ease", "out_cubic"), (t - a.get("delay", 0)) / a["duration"])


def layer_state(ly: Layer, t_in: float | None, t_out: float | None) -> tuple[float, str]:
    """(progresso 0..1, efeito a aplicar). t_in = segundos desde o TAKE; t_out = desde o CLEAR (ou None)."""
    if t_out is not None:
        return 1.0 - _segment(ly.anim_out, t_out), ly.anim_out.get("effect", "fade")
    if t_in is None:
        return 0.0, ly.anim_in.get("effect", "fade")
    ao = ly.auto_out
    if ao and t_in >= ao.get("delay", 0):
        return 1.0 - _segment({**ao, "delay": 0}, t_in - ao.get("delay", 0)), ao.get("effect", "fade")
    return _segment(ly.anim_in, t_in), ly.anim_in.get("effect", "fade")


def apply_effect(p: QPainter, effect: str, prog: float, rect: QRectF, canvas: QRectF, s: float) -> None:
    """Prepara o painter para desenhar a camada a meio da animação (prog 0 = escondida, 1 = no sítio)."""
    for eff in effect.split("+"):
        _apply_one(p, eff.strip(), prog, rect, canvas, s)


def _apply_one(p: QPainter, effect: str, prog: float, rect: QRectF, canvas: QRectF, s: float) -> None:
    inv = 1 - prog
    if effect == "fade":
        p.setOpacity(p.opacity() * prog)
    elif effect.startswith("slide_"):
        p.setOpacity(p.opacity() * min(1.0, prog * 1.6))
        off = inv * 120 * s
        dx, dy = {"slide_left": (-off, 0), "slide_right": (off, 0), "slide_up": (0, -off),
                  "slide_down": (0, off)}.get(effect, (0, 0))
        p.translate(dx, dy)
    elif effect.startswith("fly_"):
        # parte de fora do ecrã até à posição final (como o Fly do vMix)
        dx = dy = 0.0
        if "left" in effect:
            dx = -(rect.right() - canvas.left())
        if "right" in effect:
            dx = canvas.right() - rect.left()
        if "top" in effect:
            dy = -(rect.bottom() - canvas.top())
        if "bottom" in effect:
            dy = canvas.bottom() - rect.top()
        p.translate(dx * inv, dy * inv)
    elif effect.startswith("wipe_"):
        r = QRectF(rect)
        if effect == "wipe_left":
            r.setWidth(rect.width() * prog)
        elif effect == "wipe_right":
            r.setLeft(rect.right() - rect.width() * prog)
        elif effect == "wipe_up":
            r.setTop(rect.bottom() - rect.height() * prog)
        elif effect == "wipe_down":
            r.setHeight(rect.height() * prog)
        else:
            c = rect.center()
            w = rect.width() * (prog if effect in ("wipe_center", "wipe_center_x") else 1)
            h = rect.height() * (prog if effect in ("wipe_center", "wipe_center_y") else 1)
            r = QRectF(c.x() - w / 2, c.y() - h / 2, w, h)
        p.setClipRect(r, Qt.ClipOperation.IntersectClip)
    elif effect in ("scale", "pop", "zoomfade"):
        if effect == "zoomfade":
            k = 2.0 - prog
            p.setOpacity(p.opacity() * prog)
        else:
            k = prog if effect == "scale" else ease("out_back", prog)
            p.setOpacity(p.opacity() * min(1.0, prog * 2))
        c = rect.center()
        p.translate(c)
        p.scale(max(k, 0.001), max(k, 0.001))
        p.translate(-c)
    elif effect == "rotate":
        c = rect.center()
        p.translate(c)
        p.rotate(-360 * inv)
        p.translate(-c)
        p.setOpacity(p.opacity() * min(1.0, prog * 2))


def rotate_about_center(p: QPainter, rect: QRectF, degrees: float) -> None:
    if degrees and not math.isclose(degrees % 360, 0):
        c = rect.center()
        p.translate(c)
        p.rotate(degrees)
        p.translate(-c)
