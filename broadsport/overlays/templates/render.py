"""Desenhar um template no ar: TemplateOverlay (linha de tempo do TAKE/CLEAR) e draw_layer (cada camada)."""

from __future__ import annotations

import time
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPen

from ..base import Overlay
from ..draw import _load_image, fit_font, text, text_width
from .animation import apply_effect, layer_keys_at, layer_state, rotate_about_center, timeline_time
from .fields import fill_fields
from .model import Layer, Template


def timeline_end(tpl: Template) -> float:
    """Até quando (segundos após o TAKE) há animações a correr."""
    if tpl.has_loop():
        return float("inf")          # o loop anima enquanto estiver no ar
    ends = [tpl.in_duration(), tpl.keys_end()]
    for ly in tpl.layers:
        if ly.auto_out:
            ends.append(ly.auto_out.get("delay", 0) + ly.auto_out.get("duration", 0))
    return max(ends)


class TemplateOverlay(Overlay):
    """Overlay com linha de tempo própria: cada camada anima-se sozinha."""

    slide_px = 0
    layer = 35

    def __init__(self, template: Template):
        super().__init__()
        self.template = template
        self.id = f"tpl:{template.name}"
        self.name = template.name
        self.group = template.group or None
        self.auto_clear_s = template.auto_clear_s
        self.manual: dict[str, str] = {}
        self._take_t: float | None = None
        self._clear_t: float | None = None

    def set_manual(self, key: str, value: str) -> None:
        self.manual[key] = value
        self._data_version += 1

    def set_template(self, template: Template) -> None:
        self.template = template
        self._data_version += 1

    # -- linha de tempo --------------------------------------------------------
    def set_on(self, on: bool, now: float, duration: float) -> None:
        super().set_on(on, now, duration)
        if on:
            self._take_t, self._clear_t = now, None
        elif self._take_t is not None:
            self._clear_t = now

    def progress(self, now, duration) -> float:
        return 1.0 if self.visible(now, duration) else 0.0

    def visible(self, now, duration) -> bool:
        if self.anim.target_on:
            return True
        return self._clear_t is not None and now - self._clear_t < self.template.out_duration() + 0.05

    def animating(self, now, duration) -> bool:
        if self.anim.target_on and self._take_t is not None:
            return now - self._take_t < timeline_end(self.template) + 0.05
        return self.visible(now, duration)

    def anim_key(self, now, duration):
        if not self.animating(now, duration):
            return "on" if self.anim.target_on else "off"
        return round(now, 3)

    def context(self) -> dict[str, Any]:
        ctx = dict(self.data)
        ctx.update({k: v for k, v in self.manual.items() if v != ""})
        return ctx

    # -- desenho -----------------------------------------------------------------
    def draw(self, p, w, h, theme, s):
        # a hora do frame que está a ser desenhado (a saída anda certinha de 1/fps em 1/fps)
        now = getattr(self, "_frame_now", None) or time.monotonic()
        t_in = now - self._take_t if self._take_t is not None else None
        t_out = now - self._clear_t if self._clear_t is not None else None
        self.draw_at(p, w, h, theme, t_in, t_out)

    def draw_preview(self, p, w, h, theme, s):
        # "no ar" depois de todas as entradas, mas antes de saídas automáticas
        settle = self.template.in_duration() + 0.01
        self.draw_at(p, w, h, theme, settle, None)

    def draw_at(self, p: QPainter, w: int, h: int, theme, t_in: float | None, t_out: float | None) -> None:
        tpl = self.template
        sx, sy = w / tpl.width, h / tpl.height
        s = min(sx, sy)
        canvas = QRectF(0, 0, w, h)
        ctx = self.context()
        t_line = timeline_time(tpl, t_in)
        for ly in tpl.layers:
            if not ly.visible:
                continue
            prog, effect = layer_state(ly, t_in, t_out)
            if prog <= 0.001:
                continue
            kv = layer_keys_at(ly, t_line)
            x, y = kv.get("x", ly.x), kv.get("y", ly.y)
            rect = QRectF(x * sx, y * sy, ly.w * sx, ly.h * sy)
            p.save()
            p.setOpacity(p.opacity() * ly.opacity * max(0.0, min(1.0, kv.get("opacity", 1.0))))
            if prog < 0.999:
                apply_effect(p, effect, max(0.0, prog), rect, canvas, s)
            sc = kv.get("scale", 1.0)
            if abs(sc - 1.0) > 1e-4:
                c = rect.center()
                p.translate(c)
                p.scale(max(sc, 0.001), max(sc, 0.001))
                p.translate(-c)
            if "reveal" in kv:
                r = QRectF(rect)
                r.setWidth(rect.width() * max(0.0, min(1.0, kv["reveal"])))
                p.setClipRect(r, Qt.ClipOperation.IntersectClip)
            rotate_about_center(p, rect, ly.rotation + kv.get("rotation", 0.0))
            try:
                draw_layer(p, ly, rect, ctx, theme, s, tpl)
            finally:
                p.restore()


# ---------------------------------------------------------------------------
# Cada tipo de camada
# ---------------------------------------------------------------------------

def draw_layer(p: QPainter, ly: Layer, rect: QRectF, ctx: dict, theme, s: float, tpl: Template) -> None:
    if ly.type == "rect":
        _draw_shape(p, ly, rect, s)
    elif ly.type == "image":
        _draw_image(p, ly, rect, ctx, tpl)
    else:
        _draw_text(p, ly, rect, ctx, theme, s)


def _brush(ly: Layer, rect: QRectF) -> QBrush:
    if len(ly.gradient) >= 2:
        g = QLinearGradient(QPointF(rect.left() + rect.width() * ly.grad_start[0],
                                    rect.top() + rect.height() * ly.grad_start[1]),
                            QPointF(rect.left() + rect.width() * ly.grad_end[0],
                                    rect.top() + rect.height() * ly.grad_end[1]))
        for pos, col in ly.gradient:
            g.setColorAt(float(pos), QColor(col))
        return QBrush(g)
    return QBrush(QColor(ly.fill))


def _draw_shape(p: QPainter, ly: Layer, rect: QRectF, s: float) -> None:
    p.save()
    p.setBrush(_brush(ly, rect))
    if ly.stroke and ly.stroke_width > 0:
        p.setPen(QPen(QColor(ly.stroke), ly.stroke_width * s))
    else:
        p.setPen(Qt.PenStyle.NoPen)
    if ly.shape == "ellipse":
        p.drawEllipse(rect)
    elif ly.radius:
        p.drawRoundedRect(rect, ly.radius * s, ly.radius * s)
    else:
        p.drawRect(rect)
    p.restore()


def _draw_image(p: QPainter, ly: Layer, rect: QRectF, ctx: dict, tpl: Template) -> None:
    src = tpl.resolve(fill_fields(ly.src, ctx, ly.fallback))
    img = _load_image(src) if src else None
    if img is None and ly.fallback:            # campo vazio: imagem original do template
        img = _load_image(tpl.resolve(ly.fallback))
    if img is None:
        return
    target = rect
    if ly.keep_aspect and img.width() and img.height():
        k = min(rect.width() / img.width(), rect.height() / img.height())
        tw, th = img.width() * k, img.height() * k
        target = QRectF(rect.center().x() - tw / 2, rect.center().y() - th / 2, tw, th)
    p.save()
    p.setClipRect(rect, Qt.ClipOperation.IntersectClip)
    p.drawImage(target, img)
    p.restore()


def _draw_text(p: QPainter, ly: Layer, rect: QRectF, ctx: dict, theme, s: float) -> None:
    value = fill_fields(ly.text, ctx, ly.fallback)
    if ly.uppercase:
        value = value.upper()
    weight = QFont.Weight(int(ly.weight))
    px = ly.size * s
    if ly.font:
        f = QFont(ly.font)
        f.setPixelSize(max(1, int(px)))
        f.setWeight(weight)
        f.setItalic(ly.italic)
        if ly.fit:
            while px > 8 and text_width(value, f) > rect.width():
                px -= 1
                f.setPixelSize(int(px))
    else:
        f = fit_font(theme, value, rect.width(), px, weight) if ly.fit else theme.font(px, weight)
    h_align = {"center": Qt.AlignmentFlag.AlignHCenter, "right": Qt.AlignmentFlag.AlignRight}.get(
        ly.align, Qt.AlignmentFlag.AlignLeft)
    v_align = {"top": Qt.AlignmentFlag.AlignTop, "bottom": Qt.AlignmentFlag.AlignBottom}.get(
        ly.valign, Qt.AlignmentFlag.AlignVCenter)
    text(p, rect, value, f, QColor(ly.color), h_align | v_align, elide=not ly.fit)
