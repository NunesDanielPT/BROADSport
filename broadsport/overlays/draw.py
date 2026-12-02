"""Funções de desenho reutilizáveis pelos overlays de todos os desportos."""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen

from .theme import Theme

ALIGN_L = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
ALIGN_C = Qt.AlignmentFlag.AlignCenter
ALIGN_R = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter


def panel(p: QPainter, rect: QRectF, color: QColor, radius: float = 0.0, gradient_to: QColor | None = None) -> None:
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    if gradient_to is not None:
        g = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        g.setColorAt(0, color)
        g.setColorAt(1, gradient_to)
        p.setBrush(QBrush(g))
    else:
        p.setBrush(color)
    if radius:
        p.drawRoundedRect(rect, radius, radius)
    else:
        p.drawRect(rect)
    p.restore()


def text(p: QPainter, rect: QRectF, value: str, font: QFont, color: QColor, align=ALIGN_L, elide: bool = True) -> None:
    p.save()
    p.setFont(font)
    p.setPen(color)
    if elide:
        value = QFontMetricsF(font).elidedText(value, Qt.TextElideMode.ElideRight, rect.width())
    p.drawText(rect, int(align), value)
    p.restore()


def text_width(value: str, font: QFont) -> float:
    return QFontMetricsF(font).horizontalAdvance(value)


def fit_font(theme: Theme, value: str, max_w: float, px: float, weight=QFont.Weight.DemiBold,
             min_px: float = 10) -> QFont:
    """Diminui a letra até o texto caber na largura."""
    f = theme.font(px, weight)
    while px > min_px and text_width(value, f) > max_w:
        px -= 1
        f = theme.font(px, weight)
    return f


def country_chip(p: QPainter, rect: QRectF, code: str, theme: Theme) -> None:
    if not code:
        return
    panel(p, rect, theme.color("primary_light"), rect.height() * 0.15)
    text(p, rect, code.upper()[:3], theme.font(rect.height() * 0.55, QFont.Weight.Bold), theme.color("text"), ALIGN_C)


def serve_dot(p: QPainter, center: QPointF, r: float, theme: Theme) -> None:
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(theme.color("accent"))
    p.drawEllipse(center, r, r)
    p.restore()


@lru_cache(maxsize=64)
def _load_image(path: str) -> QImage | None:
    img = QImage(path)
    return None if img.isNull() else img


def photo(p: QPainter, rect: QRectF, path: str | None, theme: Theme, radius: float = 0.0,
          placeholder: str = "") -> bool:
    """Desenha uma foto recortada para encher o retângulo. Sem foto, mostra as iniciais."""
    img = _load_image(path) if path else None
    if img is None:
        panel(p, rect, theme.color("primary_light"), radius)
        if placeholder:
            text(p, rect, placeholder, theme.font(rect.height() * 0.32, QFont.Weight.Bold),
                 theme.color("text_muted"), ALIGN_C)
        return False
    p.save()
    clip = QPainterPath()
    clip.addRoundedRect(rect, radius, radius)
    p.setClipPath(clip)
    scale = max(rect.width() / img.width(), rect.height() / img.height())
    w, h = img.width() * scale, img.height() * scale
    target = QRectF(rect.center().x() - w / 2, rect.top(), w, h)  # alinhar ao topo (caras)
    p.drawImage(target, img)
    p.restore()
    return True


def comparison_bar(p: QPainter, rect: QRectF, a: float, b: float, theme: Theme) -> None:
    """Barra dividida A|B proporcional aos valores (para a tabela de estatísticas)."""
    total = a + b
    frac = 0.5 if total <= 0 else a / total
    mid = rect.left() + rect.width() * frac
    panel(p, QRectF(rect.left(), rect.top(), mid - rect.left(), rect.height()), theme.color("player_a"))
    panel(p, QRectF(mid, rect.top(), rect.right() - mid, rect.height()), theme.color("player_b"))


def outline(p: QPainter, rect: QRectF, color: QColor, width: float = 2.0, radius: float = 0.0) -> None:
    p.save()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(color, width))
    p.drawRoundedRect(rect, radius, radius)
    p.restore()
