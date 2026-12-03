"""Sistema de overlays: Overlay (um grafismo) e OverlayManager (TAKE/CLEAR, animação, imagem com alfa).

Cada grafismo é uma classe Overlay; o OverlayManager
desenha todos os que estão no ar numa imagem transparente (BGRA com alfa).

Ciclo de vida de um overlay:
    TAKE  -> entra com animação (fade + deslize)
    no ar -> redesenha sempre que os dados mudam (update_data)
    CLEAR -> sai com animação

Para criar um grafismo novo: subclasse de Overlay com um método draw().
Ver docs/OVERLAYS.md.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QPainter

from .theme import Theme


def ease_out_cubic(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


@dataclass
class AnimState:
    target_on: bool = False
    started: float = 0.0
    from_value: float = 0.0


class Overlay:
    id: str = "overlay"
    name: str = "Overlay"
    layer: int = 10              # camadas maiores ficam por cima
    group: str | None = None     # overlays do mesmo grupo substituem-se (ex.: tabelas ao centro)
    slide_px: float = 40.0       # deslocação na animação de entrada (px a 1080p)
    auto_clear_s: float = 0.0    # >0: sai sozinho depois de N segundos

    def __init__(self) -> None:
        self.data: dict = {}
        self.anim = AnimState()
        self._data_version = 0
        self._on_since = 0.0

    # -- controlo -----------------------------------------------------------
    def update_data(self, **data) -> None:
        # só conta como mudança se algo mudou: assim a imagem em cache (saída e multiview) é reaproveitada
        changed = False
        for k, v in data.items():
            old = self.data.get(k, _MISSING)
            try:
                diff = old is _MISSING or (old is v and isinstance(v, (list, dict, set))) or bool(old != v)
            except Exception:          # ex.: arrays numpy
                diff = True
            if diff:
                changed = True
                break
        self.data.update(data)
        if changed:
            self._data_version += 1

    def progress(self, now: float, duration: float) -> float:
        """0 = fora, 1 = totalmente no ar."""
        elapsed = (now - self.anim.started) / duration if duration > 0 else 1.0
        target = 1.0 if self.anim.target_on else 0.0
        if elapsed >= 1.0:
            return target
        return self.anim.from_value + (target - self.anim.from_value) * ease_out_cubic(elapsed)

    def set_on(self, on: bool, now: float, duration: float) -> None:
        current = self.progress(now, duration)
        self.anim = AnimState(target_on=on, started=now, from_value=current)
        if on:
            self._on_since = now

    @property
    def is_on(self) -> bool:
        return self.anim.target_on

    def animating(self, now: float, duration: float) -> bool:
        return (now - self.anim.started) < duration

    def visible(self, now: float, duration: float) -> bool:
        return self.anim.target_on or self.animating(now, duration)

    def anim_key(self, now: float, duration: float):
        """Muda quando a imagem do overlay tem de ser redesenhada (para a cache)."""
        return round(self.progress(now, duration), 3)

    # -- desenho ------------------------------------------------------------------
    def draw_preview(self, p: QPainter, w: int, h: int, theme: Theme, s: float) -> None:
        """Desenha o overlay como fica no ar, mesmo que não esteja (usado pelo multiview)."""
        self.draw(p, w, h, theme, s)

    def draw(self, p: QPainter, w: int, h: int, theme: Theme, s: float) -> None:
        """Desenhe aqui. `s` = escala (1.0 a 1080p). Coordenadas em píxeis do ecrã final."""
        raise NotImplementedError


class OverlayManager:
    """Guarda os overlays, faz TAKE/CLEAR e desenha a imagem final com alfa."""

    def __init__(self, theme: Theme, width: int = 1920, height: int = 1080):
        self.theme = theme
        self.width, self.height = width, height
        self.overlays: dict[str, Overlay] = {}
        self._lock = threading.RLock()
        self._cache_key = None
        self._cache: np.ndarray | None = None
        self._cache_bbox: tuple[int, int, int, int] | None = None
        self.listeners: list = []   # funções chamadas quando algo entra/sai do ar (para a UI)
        # quem diz que grafismos estão "em uso" (ligados a um botão do ecrã aberto); None = todos
        self.in_use_fn = None

    @property
    def duration(self) -> float:
        return self.theme.animation_ms / 1000.0

    def add(self, overlay: Overlay) -> Overlay:
        with self._lock:
            self.overlays[overlay.id] = overlay
        return overlay

    def in_use(self) -> list[Overlay]:
        """Grafismos ligados a algum botão do ecrã aberto, mais os que estão no ar (ex.: automáticos)."""
        ids = None
        if self.in_use_fn is not None:
            try:
                ids = set(self.in_use_fn())
            except Exception:   # ecrã a fechar: ficam só os que estão no ar
                ids = set()
        with self._lock:
            ovs = list(self.overlays.values())
        return [o for o in ovs if ids is None or o.id in ids or o.is_on]

    def get(self, oid: str) -> Overlay | None:
        return self.overlays.get(oid)

    def take(self, oid: str) -> None:
        with self._lock:
            ov = self.overlays[oid]
            now = time.monotonic()
            if ov.group:
                for other in self.overlays.values():
                    if other is not ov and other.group == ov.group and other.is_on:
                        other.set_on(False, now, self.duration)
            ov.set_on(True, now, self.duration)
        self._notify()

    def clear(self, oid: str) -> None:
        with self._lock:
            self.overlays[oid].set_on(False, time.monotonic(), self.duration)
        self._notify()

    def toggle(self, oid: str) -> bool:
        ov = self.overlays[oid]
        (self.clear if ov.is_on else self.take)(oid)
        return ov.is_on

    def clear_all(self) -> None:
        with self._lock:
            now = time.monotonic()
            for ov in self.overlays.values():
                if ov.is_on:
                    ov.set_on(False, now, self.duration)
        self._notify()

    def _notify(self) -> None:
        for fn in list(self.listeners):
            try:
                fn()
            except Exception:
                pass

    def set_resolution(self, width: int, height: int) -> None:
        with self._lock:
            self.width, self.height = width, height
            self._cache_key = None

    # -- desenho ------------------------------------------------------------------
    def render(self, now: float | None = None) -> tuple[np.ndarray, tuple[int, int, int, int] | None]:
        """Devolve (imagem BGRA pré-multiplicada HxWx4 uint8, caixa com conteúdo ou None)."""
        now = time.monotonic() if now is None else now
        dur = self.duration
        with self._lock:
            for ov in self.overlays.values():
                if ov.auto_clear_s and ov.is_on and now - ov._on_since > ov.auto_clear_s:
                    ov.set_on(False, now, dur)
                    self._notify()
            active = sorted((o for o in self.overlays.values() if o.visible(now, dur)), key=lambda o: o.layer)
            key = (self.width, self.height,
                   tuple((o.id, o._data_version, o.anim_key(now, dur)) for o in active))
            if key == self._cache_key and self._cache is not None:
                return self._cache, self._cache_bbox
            img = QImage(self.width, self.height, QImage.Format.Format_ARGB32_Premultiplied)
            img.fill(Qt.GlobalColor.transparent)
            if active:
                p = QPainter(img)
                p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
                                 | QPainter.RenderHint.SmoothPixmapTransform)
                s = self.height / 1080.0 * self.theme.scale
                for ov in active:
                    ov._frame_now = now           # a hora deste frame (animações por keyframes)
                    prog = ov.progress(now, dur)
                    if prog <= 0.001:
                        continue
                    p.save()
                    p.setOpacity(prog)
                    p.translate(0, (1 - prog) * ov.slide_px * s)
                    try:
                        ov.draw(p, self.width, self.height, self.theme, s)
                    except Exception as exc:  # um overlay com erro não pode derrubar a emissão
                        p.restore()
                        p.save()
                        p.setPen(Qt.GlobalColor.red)
                        p.drawText(QRectF(20, 20, 800, 40), f"Erro no overlay {ov.id}: {exc}")
                    p.restore()
                p.end()
            arr = qimage_to_bgra(img)
            bbox = alpha_bbox(arr)
            self._cache_key, self._cache, self._cache_bbox = key, arr, bbox
            return arr, bbox

    def any_visible(self) -> bool:
        now = time.monotonic()
        return any(o.visible(now, self.duration) for o in self.overlays.values())


def qimage_to_bgra(img: QImage) -> np.ndarray:
    """QImage ARGB32 (little-endian) já está em memória como B,G,R,A."""
    img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    ptr = img.constBits()
    arr = np.frombuffer(ptr, dtype=np.uint8, count=img.sizeInBytes()).reshape(img.height(), img.bytesPerLine() // 4, 4)
    return arr[:, : img.width()].copy()


def alpha_bbox(bgra: np.ndarray) -> tuple[int, int, int, int] | None:
    alpha = bgra[:, :, 3]
    try:
        import cv2
        x, y, w, h = cv2.boundingRect(np.ascontiguousarray(alpha))    # em C++, ~10x mais rápido
        return None if w == 0 or h == 0 else (x, y, x + w, y + h)
    except ImportError:
        pass
    rows = np.flatnonzero(alpha.any(axis=1))
    if rows.size == 0:
        return None
    cols = np.flatnonzero(alpha.any(axis=0))
    return int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1


_MISSING = object()


def unpremultiply(bgra: np.ndarray, bbox: tuple[int, int, int, int] | None = None) -> np.ndarray:
    """Converte alfa pré-multiplicado em alfa 'direto' (o que o NDI espera).

    Com `bbox` só trabalha na zona com grafismo (fora dela é tudo 0 e fica igual) — muito mais rápido.
    """
    if bbox is not None:
        out = np.zeros_like(bgra)
        x0, y0, x1, y1 = bbox
        out[y0:y1, x0:x1] = unpremultiply(bgra[y0:y1, x0:x1])
        return out
    # o Qt faz a conversão em C++ (SIMD): ~13x mais rápido que em numpy — conta nas animações
    arr = np.ascontiguousarray(bgra)
    h, w = arr.shape[:2]
    img = QImage(arr.data, w, h, w * 4, QImage.Format.Format_ARGB32_Premultiplied).convertToFormat(
        QImage.Format.Format_ARGB32)
    out = np.frombuffer(img.constBits(), np.uint8, count=img.sizeInBytes()).reshape(h, img.bytesPerLine() // 4, 4)
    return out[:, :w].copy()


def composite(background_bgra: np.ndarray, overlay_pm: np.ndarray,
              bbox: tuple[int, int, int, int] | None) -> np.ndarray:
    """Coloca o grafismo (pré-multiplicado) por cima do vídeo. Só processa a zona com conteúdo."""
    out = background_bgra.copy()
    if bbox is None:
        return out
    if out.shape[:2] != overlay_pm.shape[:2]:
        import cv2
        out = cv2.resize(out, (overlay_pm.shape[1], overlay_pm.shape[0]))
    x0, y0, x1, y1 = bbox
    fg = overlay_pm[y0:y1, x0:x1].astype(np.uint16)
    bg = out[y0:y1, x0:x1].astype(np.uint16)
    inv = 255 - fg[:, :, 3:4]
    blended = fg + (bg * inv + 127) // 255
    out[y0:y1, x0:x1, :3] = np.minimum(blended[:, :, :3], 255).astype(np.uint8)
    out[y0:y1, x0:x1, 3] = 255
    return out
