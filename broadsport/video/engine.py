"""Motor de emissão: liga a entrada, o grafismo e as saídas.

    entrada (NDI/DeckLink/ficheiro) ──► último frame ──► tracking (opcional)
                                             │
    OverlayManager (grafismo com alfa) ──────┴──► saídas: SÓ grafismo (NDI com alfa, fill+key DeckLink,
                                                   ou FILL e KEY em duas saídas)

O vídeo da entrada é só para o operador (preview/tracking): nunca sai para a régie.

A saída tem o seu próprio relógio (fps das definições): mesmo sem vídeo de
entrada o grafismo continua a sair, para nunca deixar a régie sem key.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Callable

import cv2
import numpy as np

from broadsport.core.settings import (AppSettings, OUT_DECKLINK_EXTERNAL_KEY, OUT_FILL, OUT_KEY, VIDEO_DECKLINK, VIDEO_FILE, VIDEO_NDI,
                                      VIDEO_TEST, VideoOutputSettings)
from broadsport.overlays.base import OverlayManager, composite, unpremultiply
from broadsport.overlays.theme import load_theme

from .base import VIDEO_MODES, VideoFrame, VideoInput, VideoOutput

log = logging.getLogger(__name__)


def build_input(s: AppSettings) -> VideoInput | None:
    vi = s.video_input
    if vi.kind == VIDEO_NDI and vi.ndi_source:
        from .ndi import NdiInput
        return NdiInput(vi.ndi_source)
    if vi.kind == VIDEO_DECKLINK:
        from .decklink import DeckLinkInput
        return DeckLinkInput(vi.decklink_device, vi.decklink_mode)
    if vi.kind == VIDEO_FILE and vi.file_path:
        from .sources import FileInput
        return FileInput(vi.file_path, vi.loop_file)
    if vi.kind == VIDEO_TEST:
        from .sources import TestPatternInput
        return TestPatternInput()
    return None


def build_output(o: VideoOutputSettings) -> VideoOutput | None:
    if not o.enabled:
        return None
    if o.kind == VIDEO_NDI:
        from .ndi import NdiOutput
        return NdiOutput(o.ndi_name, o.fps_num, o.fps_den)
    if o.kind == VIDEO_DECKLINK:
        from .decklink import DeckLinkOutput
        keying = "external" if o.mode == OUT_DECKLINK_EXTERNAL_KEY else None
        return DeckLinkOutput(o.decklink_device, o.decklink_mode, keying)
    return None


class _Skip(Exception):
    """Interno: salta o resto do ciclo de saída (o sinal de teste já foi enviado)."""


def fill_and_key(premul: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Separa o grafismo em dois sinais opacos: FILL (cores pré-multiplicadas sobre preto) e
    KEY (alfa em tons de cinzento). Na mesa: key "linear", pré-multiplicado ligado."""
    fill = premul.copy()
    fill[..., 3] = 255
    a = premul[..., 3]
    key = np.empty_like(premul)
    key[..., 0] = key[..., 1] = key[..., 2] = a
    key[..., 3] = 255
    return fill, key


class BroadcastEngine:
    def __init__(self, settings: AppSettings):
        self.settings = settings
        first = settings.outputs[0] if settings.outputs else VideoOutputSettings()
        if first.kind == VIDEO_DECKLINK and first.decklink_mode in VIDEO_MODES:
            m = VIDEO_MODES[first.decklink_mode]
            self.width, self.height, self.fps_num, self.fps_den = m.width, m.height, m.fps_num, m.fps_den
        else:
            self.width, self.height, self.fps_num, self.fps_den = first.width, first.height, first.fps_num, first.fps_den
        self.overlays = OverlayManager(load_theme(settings.theme), self.width, self.height)
        self.input: VideoInput | None = None
        self.outputs: list[tuple[VideoOutputSettings, VideoOutput]] = []
        self.status: dict[str, str] = {}
        self.output_fps = 0.0
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self.frame_listeners: list[Callable[[VideoFrame], None]] = []
        self._straight_cache: tuple[np.ndarray, np.ndarray] | None = None
        self._last_out = None
        self._thread = None
        self.dropped = 0
        self._split_cache: tuple[np.ndarray, tuple[np.ndarray, np.ndarray]] | None = None
        # sinal de teste (barras + 1 kHz): quando ativo substitui o grafismo em TODAS as saídas
        self.test_signal = None            # SignalSettings ou None
        self._test_tone = None
        self._test_clock = None
        self._test_frame: tuple[float, np.ndarray] | None = None
        self.local_audio = None            # callback opcional: recebe o áudio de teste (ouvir na placa de som)

    # -- arranque / paragem ---------------------------------------------------
    def start(self) -> None:
        self.stop()
        self._stop.clear()
        self.status.clear()
        try:
            self.input = build_input(self.settings)
            if self.input:
                self.input.on_frame = self._fan_out
                self.input.start()
                self.status["entrada"] = f"{self.input.name}: a ligar..."
        except Exception as exc:
            log.exception("Entrada")
            self.status["entrada"] = f"erro: {exc}"
            self.input = None
        self.outputs = []
        has_decklink = any(o.kind == VIDEO_DECKLINK for o in self.settings.outputs)
        clocked = False
        for o in self.settings.outputs:
            try:
                out = build_output(o)
                if out is not None and hasattr(out, "clock") and not has_decklink and not clocked:
                    out.clock = clocked = True       # o NDI marca o ritmo (ver _output_loop)
                if out:
                    out.open()
                    self.outputs.append((o, out))
                    self.status[f"saída {o.kind}"] = "ok"
            except Exception as exc:
                log.exception("Saída")
                self.status[f"saída {o.kind}"] = f"erro: {exc}"
        self._thread = threading.Thread(target=self._output_loop, name="output", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None
        if self.input:
            self.input.stop()
            self.input = None
        for _, out in self.outputs:
            try:
                out.close()
            except Exception:
                log.exception("Fechar saída")
        self.outputs = []

    def restart(self, settings: AppSettings | None = None) -> None:
        if settings:
            self.settings = settings
            self.overlays.theme = load_theme(settings.theme)
        self.start()

    # -- frames ---------------------------------------------------------------
    def _fan_out(self, frame: VideoFrame) -> None:
        for fn in list(self.frame_listeners):
            try:
                fn(frame)
            except Exception:
                log.exception("Listener de frame")

    def latest_input(self) -> VideoFrame | None:
        return self.input.latest() if self.input else None

    def _straight(self, pm: np.ndarray, bbox=None) -> np.ndarray:
        if self._straight_cache and self._straight_cache[0] is pm:
            return self._straight_cache[1]
        st = unpremultiply(pm, bbox) if bbox is not None else np.zeros_like(pm)
        self._straight_cache = (pm, st)
        return st

    def _split(self, pm: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """FILL + KEY da mesma imagem só se calculam uma vez (o grafismo parado não gasta CPU)."""
        if self._split_cache and self._split_cache[0] is pm:
            return self._split_cache[1]
        fk = fill_and_key(pm)
        self._split_cache = (pm, fk)
        return fk

    # -- sinal de teste -------------------------------------------------------------
    def start_test(self, cfg) -> None:
        from .testsignal import FrameAudioClock, ToneGenerator

        self._test_tone = ToneGenerator(cfg)
        self._test_clock = FrameAudioClock(self.fps_num, self.fps_den)
        self._test_frame = None
        self.test_signal = cfg

    def stop_test(self) -> None:
        self.test_signal = None
        self._test_tone = self._test_clock = None

    def _test_picture(self) -> np.ndarray:
        from .testsignal import render_picture

        now = time.monotonic()
        if self._test_frame is None or now - self._test_frame[0] >= 0.5:   # relógio atualiza 2x/s
            self._test_frame = (now, render_picture(self.test_signal, self.width, self.height))
        return self._test_frame[1]

    def _send_test(self) -> None:
        pic = self._test_picture()
        audio = self._test_tone.next(self._test_clock.samples_for_next_frame())
        for _cfg, out in self.outputs:
            out.send(pic, premultiplied=True)          # opaco: o key fica todo "cheio" e a régie vê as barras
            out.send_audio(audio)
        cb = self.local_audio
        if cb:
            try:
                cb(audio)
            except Exception:
                log.exception("áudio local")

    def _output_loop(self) -> None:
        """Um frame por período. As animações usam a HORA DO FRAME (não a hora a que se desenhou):
        cada frame avança exatamente 1/fps, mesmo que um demore mais a desenhar — fica fluido."""
        period = self.fps_den / self.fps_num
        paced_by_ndi = any(getattr(out, "clock", False) for _c, out in self.outputs)
        nxt = time.monotonic()
        count, t0 = 0, time.monotonic()
        self.dropped = 0
        while not self._stop.is_set():
            try:
                if self.test_signal is not None:
                    self._send_test()
                    raise _Skip
                fill, bbox = self.overlays.render(nxt)
                self._last_out = (fill, bbox)
                for cfg, out in self.outputs:
                    if cfg.mode in (OUT_FILL, OUT_KEY):
                        split = self._split(fill)
                        out.send(split[0] if cfg.mode == OUT_FILL else split[1], premultiplied=True)
                    else:  # NDI com alfa / DeckLink fill+key pelo keyer da placa
                        frame = self._straight(fill, bbox) if out.wants_straight_alpha else fill
                        out.send(frame, premultiplied=not out.wants_straight_alpha)
                if self.input:
                    self.status["entrada"] = (f"{self.input.name}: erro {self.input.error}" if self.input.error
                                              else f"{self.input.name}: {self.input.frames_received} frames")
            except _Skip:
                pass
            except Exception as exc:
                log.exception("Ciclo de saída")
                self.status["saída"] = f"erro: {exc}"
            count += 1
            if count >= 25:
                now = time.monotonic()
                self.output_fps = count / (now - t0)
                count, t0 = 0, now
            nxt += period
            now = time.monotonic()
            if paced_by_ndi:
                # o envio NDI já esperou pela hora do frame; só acertar se nos afastarmos do relógio
                if abs(nxt - now) > 0.25:
                    nxt = now
                continue
            delay = nxt - now
            if delay < -0.5:  # atrasou muito (PC ocupado): recomeçar o relógio
                self.dropped += int(-delay / period)
                nxt = now
            time.sleep(max(0.0, delay))

    def program_frame(self, fill: np.ndarray | None = None, bbox=None) -> np.ndarray:
        if self.test_signal is not None:     # o preview mostra o que está a sair
            return self._test_picture()
        if fill is None:
            last = self._last_out if self._thread is not None and self._thread.is_alive() else None
            # o preview mostra o último frame da saída: desenhar outra vez aqui, com outra hora,
            # estragava a cache e obrigava a saída a desenhar tudo de novo a meio das animações
            fill, bbox = last if last is not None else self.overlays.render()
        src = self.latest_input()
        if src is None:
            bg = np.zeros((self.height, self.width, 4), np.uint8)
            bg[..., 3] = 255
        else:
            bg = src.bgra
            if bg.shape[:2] != (self.height, self.width):
                bg = cv2.resize(bg, (self.width, self.height), interpolation=cv2.INTER_LINEAR)
        return composite(bg, fill, bbox)

    def preview(self, max_width: int = 960) -> np.ndarray:
        """Imagem pequena (BGRA) para o monitor de pré-visualização na interface."""
        img = self.program_frame()
        h, w = img.shape[:2]
        if w > max_width:
            img = cv2.resize(img, (max_width, int(h * max_width / w)), interpolation=cv2.INTER_AREA)
        return img
