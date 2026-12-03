"""Sinais de teste para a continuidade/realização: barras de cor com identificação e tom de 1 kHz ("mil ciclos").

Imagem
------
- Barras EBU 75 % (100/0/75/0) com a identificação do veículo (OBVAN), o evento, o texto do áudio e o relógio.
- Ou só identificação (slate) sobre fundo escuro, ou preto.

Áudio (48 kHz)
--------------
Número de canais à escolha (2, 4, 8, 16). Modos:
    all     tom em todos os canais
    left    tom só nos canais ímpares (1, 3, 5… = esquerdos); os pares ficam em silêncio
    right   tom só nos canais pares (2, 4, 6… = direitos)
    ebu     tom em todos, mas os esquerdos têm um corte de 250 ms a cada 3 s (identificação EBU de L/R)
    single  tom só num canal (SignalSettings.channel)
Nível em dBFS (EBU: -18 dBFS; SMPTE: -20 dBFS).
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter

SAMPLE_RATE = 48000
AUDIO_MODES = {
    "all": "Todos os canais",
    "left": "Só esquerdo (canais 1, 3, 5…)",
    "right": "Só direito (canais 2, 4, 6…)",
    "ebu": "Identificação EBU (esquerdo com cortes)",
    "single": "Só um canal",
}
PICTURES = {"bars": "Barras EBU + identificação", "slate": "Só identificação", "black": "Preto"}


@dataclass
class SignalSettings:
    picture: str = "bars"
    obvan: str = "OBVAN"
    line2: str = ""                 # evento / local
    line3: str = ""                 # contacto / notas
    audio_enabled: bool = True
    channels: int = 2
    mode: str = "all"
    channel: int = 1                # para o modo "single" (1 = primeiro)
    frequency: float = 1000.0
    level_dbfs: float = -18.0
    show_clock: bool = True


# ---------------------------------------------------------------------------
# Imagem
# ---------------------------------------------------------------------------

EBU_BARS = [(191, 191, 191), (191, 191, 0), (0, 191, 191), (0, 191, 0), (191, 0, 191), (191, 0, 0), (0, 0, 191),
            (0, 0, 0)]   # 75 %: branco, amarelo, ciano, verde, magenta, vermelho, azul, preto


def audio_label(cfg: SignalSettings) -> str:
    if not cfg.audio_enabled:
        return "SEM ÁUDIO"
    mode = {"all": "TODOS OS CANAIS", "left": "SÓ ESQUERDO", "right": "SÓ DIREITO", "ebu": "IDENT. EBU L/R",
            "single": f"SÓ CANAL {cfg.channel}"}.get(cfg.mode, cfg.mode)
    freq = f"{cfg.frequency / 1000:g} kHz" if cfg.frequency >= 1000 else f"{cfg.frequency:g} Hz"
    return f"{freq}  {cfg.level_dbfs:g} dBFS  ·  {cfg.channels} CANAIS  ·  {mode}"


def render_picture(cfg: SignalSettings, width: int = 1920, height: int = 1080) -> np.ndarray:
    """Imagem de teste em BGRA (opaca)."""
    img = QImage(width, height, QImage.Format.Format_ARGB32)
    img.fill(QColor(0, 0, 0))
    p = QPainter(img)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    s = height / 1080
    if cfg.picture == "bars":
        bw = width / len(EBU_BARS)
        for i, (r, g, b) in enumerate(EBU_BARS):
            p.fillRect(QRectF(i * bw, 0, bw + 1, height), QColor(r, g, b))
    elif cfg.picture == "slate":
        p.fillRect(QRectF(0, 0, width, height), QColor(16, 22, 32))
    if cfg.picture in ("bars", "slate"):
        box = QRectF(width * 0.18, height * 0.30, width * 0.64, height * 0.40)
        p.fillRect(box, QColor(0, 0, 0, 225))
        p.setPen(QColor(255, 255, 255))
        f = QFont("Arial")
        f.setBold(True)
        f.setPixelSize(int(92 * s))
        p.setFont(f)
        p.drawText(QRectF(box.left(), box.top() + 20 * s, box.width(), 120 * s), Qt.AlignmentFlag.AlignCenter,
                   (cfg.obvan or "OBVAN").upper())
        f.setBold(False)
        f.setPixelSize(int(40 * s))
        p.setFont(f)
        y = box.top() + 150 * s
        for line in (cfg.line2, cfg.line3):
            if line:
                p.drawText(QRectF(box.left(), y, box.width(), 52 * s), Qt.AlignmentFlag.AlignCenter, line)
                y += 54 * s
        f.setPixelSize(int(30 * s))
        p.setFont(f)
        p.setPen(QColor(212, 255, 58))
        p.drawText(QRectF(box.left(), box.bottom() - 100 * s, box.width(), 44 * s), Qt.AlignmentFlag.AlignCenter,
                   audio_label(cfg))
        if cfg.show_clock:
            p.setPen(QColor(255, 255, 255))
            f.setPixelSize(int(44 * s))
            f.setBold(True)
            p.setFont(f)
            p.drawText(QRectF(box.left(), box.bottom() - 56 * s, box.width(), 50 * s), Qt.AlignmentFlag.AlignCenter,
                       time.strftime("%H:%M:%S"))
    p.end()
    arr = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(height, img.bytesPerLine() // 4, 4)
    return arr[:, :width].copy()


# ---------------------------------------------------------------------------
# Áudio
# ---------------------------------------------------------------------------

class ToneGenerator:
    """Gera blocos de áudio contínuos (sem cliques entre blocos) em float32 planar [canal][amostra]."""

    def __init__(self, cfg: SignalSettings):
        self.cfg = cfg
        self.pos = 0            # amostras já geradas (fase contínua)

    def amplitude(self) -> float:
        return 10 ** (self.cfg.level_dbfs / 20.0)

    def channel_mask(self) -> np.ndarray:
        n, mode = max(1, self.cfg.channels), self.cfg.mode
        idx = np.arange(n)
        if mode == "left":
            return (idx % 2 == 0).astype(np.float32)
        if mode == "right":
            return (idx % 2 == 1).astype(np.float32)
        if mode == "single":
            return (idx == max(0, self.cfg.channel - 1)).astype(np.float32)
        return np.ones(n, np.float32)

    def next(self, n_samples: int) -> np.ndarray:
        cfg = self.cfg
        t = (self.pos + np.arange(n_samples)) / SAMPLE_RATE
        self.pos += n_samples
        tone = (self.amplitude() * np.sin(2 * math.pi * cfg.frequency * t)).astype(np.float32)
        if not cfg.audio_enabled:
            tone[:] = 0
        out = np.outer(self.channel_mask(), tone).astype(np.float32)
        if cfg.mode == "ebu" and cfg.audio_enabled:
            # esquerdos: corte de 250 ms a cada 3 s (o corte fica no início de cada período)
            cut = (t % 3.0) < 0.25
            out[0::2, cut] = 0.0
        return out


class FrameAudioClock:
    """Quantas amostras mandar em cada imagem (ex.: 1920 a 25 fps; 1601/1602 alternadas a 29,97)."""

    def __init__(self, fps_num: int, fps_den: int):
        self.fps_num, self.fps_den = fps_num, fps_den
        self.frames = 0
        self.sent = 0

    def samples_for_next_frame(self) -> int:
        self.frames += 1
        target = (self.frames * SAMPLE_RATE * self.fps_den) // self.fps_num
        n = int(target - self.sent)
        self.sent = target
        return n
