"""Tipos comuns de vídeo: frame, formatos, entrada e saída.

Todas as entradas entregam frames BGRA (numpy HxWx4 uint8) e todas as saídas
recebem BGRA. Assim o resto do programa não precisa de saber se o vídeo vem
de NDI, DeckLink ou de um ficheiro.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class VideoMode:
    key: str            # identificador usado nas definições ("1080i50")
    label: str
    width: int
    height: int
    fps_num: int
    fps_den: int
    interlaced: bool = False
    decklink_code: int = 0   # BMDDisplayMode

    @property
    def fps(self) -> float:
        return self.fps_num / self.fps_den


def _fourcc(s: str) -> int:
    return int.from_bytes(s.encode("ascii"), "big")


VIDEO_MODES: dict[str, VideoMode] = {m.key: m for m in [
    VideoMode("1080i50", "1080i 50", 1920, 1080, 25, 1, True, _fourcc("Hi50")),
    VideoMode("1080p25", "1080p 25", 1920, 1080, 25, 1, False, _fourcc("Hp25")),
    VideoMode("1080p50", "1080p 50", 1920, 1080, 50, 1, False, _fourcc("Hp50")),
    VideoMode("1080i5994", "1080i 59.94", 1920, 1080, 30000, 1001, True, _fourcc("Hi59")),
    VideoMode("1080p2997", "1080p 29.97", 1920, 1080, 30000, 1001, False, _fourcc("Hp29")),
    VideoMode("1080p30", "1080p 30", 1920, 1080, 30, 1, False, _fourcc("Hp30")),
    VideoMode("1080p5994", "1080p 59.94", 1920, 1080, 60000, 1001, False, _fourcc("Hp59")),
    VideoMode("1080p60", "1080p 60", 1920, 1080, 60, 1, False, _fourcc("Hp60")),
    VideoMode("720p50", "720p 50", 1280, 720, 50, 1, False, _fourcc("hp50")),
    VideoMode("2160p25", "2160p 25 (4K)", 3840, 2160, 25, 1, False, _fourcc("4k25")),
    VideoMode("2160p50", "2160p 50 (4K)", 3840, 2160, 50, 1, False, _fourcc("4k50")),
]}


@dataclass
class VideoFrame:
    bgra: np.ndarray                  # HxWx4 uint8
    fps_num: int = 25
    fps_den: int = 1
    timestamp: float = field(default_factory=time.monotonic)

    @property
    def width(self) -> int:
        return self.bgra.shape[1]

    @property
    def height(self) -> int:
        return self.bgra.shape[0]


class VideoInput:
    """Entrada de vídeo. Corre numa thread própria e guarda o último frame."""

    name = "entrada"

    def __init__(self) -> None:
        self._latest: VideoFrame | None = None
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self.error: str | None = None
        self.frames_received = 0
        self.on_frame = None        # callback opcional (frame) — chamado na thread da entrada

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._run_safe, name=f"in-{self.name}", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
        self.close()

    def _run_safe(self) -> None:
        try:
            self.run()
        except Exception as exc:  # nunca deixar a thread morrer em silêncio
            import logging
            logging.getLogger(__name__).exception("Entrada de vídeo parou")
            self.error = str(exc)

    def run(self) -> None:
        raise NotImplementedError

    def close(self) -> None:
        pass

    def publish(self, frame: VideoFrame) -> None:
        with self._lock:
            self._latest = frame
        self.frames_received += 1
        cb = self.on_frame
        if cb:
            cb(frame)

    def latest(self) -> VideoFrame | None:
        with self._lock:
            return self._latest

    @property
    def stopping(self) -> bool:
        return self._stop.is_set()


class VideoOutput:
    """Saída de vídeo. send() recebe BGRA; key_alpha indica se o alfa é para usar como key."""

    name = "saida"
    wants_straight_alpha = False   # True = o engine envia alfa direto em vez de pré-multiplicado

    def open(self) -> None:
        pass

    def send(self, bgra: np.ndarray, premultiplied: bool = True) -> None:
        raise NotImplementedError

    def send_audio(self, planar: np.ndarray, sample_rate: int = 48000) -> None:
        """Áudio float32 planar [canal][amostra], valores -1..1. Por defeito a saída não tem áudio."""

    def close(self) -> None:
        pass
