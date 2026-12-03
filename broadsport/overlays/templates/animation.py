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


# ---------------------------------------------------------------------------
# Keyframes (linha de tempo do OVERLAYCREATOR)
# ---------------------------------------------------------------------------
KEY_PROPS = {"x": "Posição X", "y": "Posição Y", "opacity": "Opacidade", "scale": "Escala",
             "rotation": "Rotação", "reveal": "Revelar (0–1)"}


def key_value(track: list, t: float):
    """Valor de uma propriedade no instante t (entre dois keyframes: curva do primeiro)."""
    if not track:
        return None
    pts = sorted(track, key=lambda k: k[0])
    if t <= pts[0][0]:
        return pts[0][1]
    for a, b in zip(pts, pts[1:]):
        if a[0] <= t <= b[0]:
            span = b[0] - a[0]
            f = ease(a[2] if len(a) > 2 else "in_out_cubic", (t - a[0]) / span) if span > 0 else 1.0
            return a[1] + (b[1] - a[1]) * f
    return pts[-1][1]


def timeline_time(tpl, t_in: float | None) -> float | None:
    """Tempo na linha de tempo: depois do fim do loop volta ao início do loop (enquanto está no ar)."""
    if t_in is None or not tpl.has_loop() or t_in < tpl.loop_end:
        return t_in
    span = tpl.loop_end - tpl.loop_start
    return tpl.loop_start + (t_in - tpl.loop_start) % span


def layer_keys_at(ly: Layer, t: float | None) -> dict:
    """{propriedade: valor} dos keyframes da camada no instante t."""
    if t is None or not ly.keys:
        return {}
    out = {}
    for prop, track in ly.keys.items():
        v = key_value(track, t)
        if v is not None:
            out[prop] = v
    return out


def set_key(ly: Layer, prop: str, t: float, value: float, curve: str = "in_out_cubic") -> None:
    """Cria ou muda o keyframe de `prop` no instante t (a 10 ms de outro = o mesmo)."""
    track = ly.keys.setdefault(prop, [])
    for k in track:
        if abs(k[0] - t) < 0.01:
            k[1] = value
            if len(k) > 2:
                k[2] = curve
            else:
                k.append(curve)
            return
    track.append([round(t, 3), value, curve])
    track.sort(key=lambda k: k[0])


def delete_keys_at(ly: Layer, t: float) -> int:
    n = 0
    for prop in list(ly.keys):
        before = len(ly.keys[prop])
        ly.keys[prop] = [k for k in ly.keys[prop] if abs(k[0] - t) >= 0.01]
        n += before - len(ly.keys[prop])
        if not ly.keys[prop]:
            del ly.keys[prop]
    return n


# animações prontas: geram keyframes a partir do instante t (duração d)
PRESETS = {
    "slide_left": "Desliza da esquerda", "slide_right": "Desliza da direita", "slide_up": "Sobe de baixo",
    "fade_in": "Aparece (fade)", "fade_out": "Desaparece (fade)", "reveal": "Revela da esquerda",
    "scale_in": "Cresce (escala)", "pulse": "Pulsa (bom para o loop)",
}


def apply_preset(ly: Layer, preset: str, t: float, d: float = 0.5, curve: str = "out_cubic") -> None:
    if preset in ("slide_left", "slide_right"):
        dx = -300 if preset == "slide_left" else 300
        set_key(ly, "x", t, ly.x + dx, curve)
        set_key(ly, "x", t + d, ly.x, curve)
        set_key(ly, "opacity", t, 0.0, curve)
        set_key(ly, "opacity", t + d, 1.0, curve)
    elif preset == "slide_up":
        set_key(ly, "y", t, ly.y + 120, curve)
        set_key(ly, "y", t + d, ly.y, curve)
        set_key(ly, "opacity", t, 0.0, curve)
        set_key(ly, "opacity", t + d, 1.0, curve)
    elif preset == "fade_in":
        set_key(ly, "opacity", t, 0.0, curve)
        set_key(ly, "opacity", t + d, 1.0, curve)
    elif preset == "fade_out":
        set_key(ly, "opacity", t, 1.0, curve)
        set_key(ly, "opacity", t + d, 0.0, curve)
    elif preset == "reveal":
        set_key(ly, "reveal", t, 0.0, curve)
        set_key(ly, "reveal", t + d, 1.0, curve)
    elif preset == "scale_in":
        set_key(ly, "scale", t, 0.0, "out_back")
        set_key(ly, "scale", t + d, 1.0, "out_back")
    elif preset == "pulse":
        set_key(ly, "scale", t, 1.0, "in_out_cubic")
        set_key(ly, "scale", t + d, 1.06, "in_out_cubic")
        set_key(ly, "scale", t + 2 * d, 1.0, "in_out_cubic")

