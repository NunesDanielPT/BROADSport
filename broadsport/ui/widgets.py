"""Peças de interface partilhadas por todos os ecrãs."""

from __future__ import annotations

import logging
import threading
import traceback
from typing import Any, Callable

import numpy as np
from PySide6.QtCore import QObject, QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QImage, QMouseEvent, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from .style import ACCENT

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Trabalho em segundo plano (pesquisas na internet, procurar NDI, ...)
# ---------------------------------------------------------------------------

class _Bridge(QObject):
    done = Signal(object)
    failed = Signal(str)


_alive: set[_Bridge] = set()


def run_async(fn: Callable[[], Any], on_done: Callable[[Any], None] | None = None,
              on_error: Callable[[str], None] | None = None) -> None:
    """Corre fn() numa thread e chama on_done/on_error na thread da interface."""
    bridge = _Bridge()
    _alive.add(bridge)
    if on_done:
        bridge.done.connect(on_done)
    if on_error:
        bridge.failed.connect(on_error)
    bridge.done.connect(lambda *_: _alive.discard(bridge))
    bridge.failed.connect(lambda *_: _alive.discard(bridge))

    def work():
        try:
            result = fn()
        except Exception as exc:
            log.debug("run_async: %s", traceback.format_exc())
            bridge.failed.emit(str(exc))
            return
        bridge.done.emit(result)

    threading.Thread(target=work, daemon=True).start()


# ---------------------------------------------------------------------------
# Peças simples
# ---------------------------------------------------------------------------

def label(text: str, obj: str | None = None, wrap: bool = False) -> QLabel:
    lb = QLabel(text)
    if obj:
        lb.setObjectName(obj)
    lb.setWordWrap(wrap)
    return lb


def button(text: str, on_click: Callable | None = None, obj: str | None = None, tooltip: str = "") -> QPushButton:
    b = QPushButton(text)
    if obj:
        b.setObjectName(obj)
    if on_click:
        b.clicked.connect(on_click)
    if tooltip:
        b.setToolTip(tooltip)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


def restyle(w: QWidget, obj: str) -> None:
    w.setObjectName(obj)
    w.style().unpolish(w)
    w.style().polish(w)


class OverlayButton(QPushButton):
    """Botão TAKE/CLEAR de um grafismo: fica vermelho quando está no ar."""

    def __init__(self, text: str, overlay_id: str, manager, before_take: Callable | None = None):
        super().__init__(text)
        self.overlay_id, self.manager, self.before_take = overlay_id, manager, before_take
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(38)
        self.clicked.connect(self._toggle)

    def _toggle(self):
        ov = self.manager.get(self.overlay_id)
        if ov is None:
            return
        if not ov.is_on and self.before_take:
            self.before_take()
        self.manager.toggle(self.overlay_id)
        self.refresh()

    def refresh(self):
        ov = self.manager.get(self.overlay_id)
        restyle(self, "OnAir" if ov and ov.is_on else "")


class ComingSoonPage(QWidget):
    def __init__(self, info):
        super().__init__()
        self.setObjectName("Page")
        lay = QVBoxLayout(self)
        lay.addStretch()
        for txt, obj in ((f"{info.icon}  {info.name}", "H1"), ("Em breve", "H2"), (info.description, "Muted")):
            lb = label(txt, obj, wrap=True)
            lb.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(lb)
        lay.addStretch()


def bgra_to_qimage(bgra: np.ndarray) -> QImage:
    h, w = bgra.shape[:2]
    arr = np.ascontiguousarray(bgra)
    img = QImage(arr.data, w, h, w * 4, QImage.Format.Format_ARGB32)
    return img.copy()


class PreviewWidget(QLabel):
    """Monitor do programa (vídeo + grafismo). Opcionalmente desenha o tracking.
    Em modo calibração, cada clique marca um canto do campo."""

    clicked = Signal(float, float)    # coordenadas normalizadas 0..1

    def __init__(self, engine, fps: int = 15):
        super().__init__()
        self.engine = engine
        self.decorate: Callable[[np.ndarray], np.ndarray] | None = None
        self.setMinimumSize(480, 270)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("background:#000; border:1px solid #2A3342; border-radius:6px;")
        self._img_rect = None
        self.points: list[tuple[float, float]] = []   # pontos de calibração a mostrar
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(int(1000 / fps))

    def refresh(self):
        if not self.isVisible():
            return
        try:
            img = self.engine.preview(max_width=max(320, self.width()))
            if self.decorate:
                img = self.decorate(img)
        except Exception:
            log.exception("preview")
            return
        qimg = bgra_to_qimage(img)
        pix = QPixmap.fromImage(qimg).scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                             Qt.TransformationMode.SmoothTransformation)
        if self.points:
            p = QPainter(pix)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(Qt.GlobalColor.yellow, 2))
            pts = [QPointF(x * pix.width(), y * pix.height()) for x, y in self.points]
            for i, pt in enumerate(pts):
                p.drawEllipse(pt, 6, 6)
                p.drawText(pt + QPointF(8, -8), str(i + 1))
                if i:
                    p.drawLine(pts[i - 1], pt)
            if len(pts) == 4:
                p.drawLine(pts[3], pts[0])
            p.end()
        self._img_rect = ((self.width() - pix.width()) / 2, (self.height() - pix.height()) / 2,
                          pix.width(), pix.height())
        self.setPixmap(pix)

    def mousePressEvent(self, ev: QMouseEvent):
        if self._img_rect:
            x0, y0, w, h = self._img_rect
            x = (ev.position().x() - x0) / w
            y = (ev.position().y() - y0) / h
            if 0 <= x <= 1 and 0 <= y <= 1:
                self.clicked.emit(x, y)
        super().mousePressEvent(ev)


class Card(QFrame):
    """Cartão clicável do menu de desportos."""

    clicked = Signal()

    def __init__(self, icon: str, title: str, subtitle: str, color: str, ready: bool):
        super().__init__()
        self.setObjectName("Card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(230, 190)
        lay = QVBoxLayout(self)
        bar = QFrame()
        bar.setFixedHeight(6)
        bar.setStyleSheet(f"background:{color}; border-radius:3px;")
        lay.addWidget(bar)
        ic = label(icon)
        ic.setStyleSheet("font-size: 46px;")
        lay.addWidget(ic)
        lay.addWidget(label(title, "H2"))
        sub = label(subtitle, "Muted", wrap=True)
        lay.addWidget(sub)
        lay.addStretch()
        if not ready:
            tag = label("EM BREVE")
            tag.setStyleSheet(f"color:{ACCENT}; font-weight:700; letter-spacing:1px;")
            lay.addWidget(tag)
            self.setStyleSheet("QFrame#Card { opacity: 0.6; }")

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(ev)
