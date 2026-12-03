"""Placas Blackmagic DeckLink (entrada, saída e keyer) através do driver Desktop Video.

Como funciona
-------------
- Usa a biblioteca de tipos COM que o "Blackmagic Desktop Video" instala no Windows
  (DeckLinkAPI). O módulo Python `comtypes` gera as interfaces a partir dela, por
  isso funciona com a versão de driver que estiver instalada.
- Todo o trabalho COM corre numa única thread dedicada (modo MTA). A interface
  do Qt corre noutra thread (STA) e não pode partilhar objetos COM com esta.

Modos de saída
--------------
- Fill + Key externo: a placa envia o grafismo (fill) numa saída SDI e o alfa (key)
  noutra (ex.: DeckLink Duo 2, 4K Extreme, 8K Pro). Liga-se à mesa (ATEM, etc.) como
  upstream/downstream key.
- Keyer interno: a placa compõe o grafismo por cima do vídeo que entra nela.
- Programa: o BROADSport compõe tudo e a placa envia o vídeo final.

A TESTAR EM HARDWARE: esta parte foi escrita a partir do SDK oficial mas precisa
de ser validada numa máquina com placa (ver docs/HARDWARE.md).
"""

from __future__ import annotations

import ctypes as C
import logging
import queue
import sys
import threading
from concurrent.futures import Future
from typing import Any, Callable

import numpy as np

from .base import VIDEO_MODES, VideoFrame, VideoInput, VideoOutput

log = logging.getLogger(__name__)

LIBID = "{D864517A-EDD5-466D-867D-C819F1C052BB}"
BMD_FORMAT_8BIT_YUV = int.from_bytes(b"2vuy", "big")
BMD_FORMAT_8BIT_BGRA = int.from_bytes(b"BGRA", "big")
BMD_VIDEO_INPUT_ENABLE_FORMAT_DETECTION = 1
BMD_BUFFER_ACCESS_WRITE = 2
BMD_AUDIO_48K = 48000
BMD_AUDIO_32BIT = 32
BMD_AUDIO_CONTINUOUS = 0
VALID_AUDIO_CHANNELS = (2, 8, 16, 32, 64)


# ---------------------------------------------------------------------------
# Thread COM dedicada
# ---------------------------------------------------------------------------

class _ComThread:
    _instance: "_ComThread | None" = None

    def __init__(self) -> None:
        self.q: queue.Queue = queue.Queue()
        self.mod = None
        self.error: Exception | None = None
        self.thread = threading.Thread(target=self._loop, name="decklink-com", daemon=True)
        self.thread.start()

    @classmethod
    def get(cls) -> "_ComThread":
        if cls._instance is None:
            cls._instance = _ComThread()
        return cls._instance

    def _loop(self) -> None:
        try:
            sys.coinit_flags = 0  # COINIT_MULTITHREADED, antes de importar comtypes
            import comtypes  # noqa: F401
            import comtypes.client as cc

            self.mod = cc.GetModule(self._typelib_version())
        except Exception as exc:
            self.error = exc
        while True:
            fn, fut = self.q.get()
            if fn is None:
                break
            try:
                fut.set_result(fn())
            except Exception as exc:
                fut.set_exception(exc)

    @staticmethod
    def _typelib_version() -> tuple[str, int, int]:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, rf"TypeLib\{LIBID}") as k:
            versions = []
            i = 0
            while True:
                try:
                    versions.append(winreg.EnumKey(k, i))
                except OSError:
                    break
                i += 1
        if not versions:
            raise RuntimeError("Biblioteca DeckLinkAPI não registada")

        def key(v: str):
            major, _, minor = v.partition(".")
            return int(major, 16), int(minor or "0", 16)

        major, minor = key(max(versions, key=key))
        return LIBID, major, minor

    def call(self, fn: Callable[[], Any], timeout: float = 10.0) -> Any:
        if self.error:
            raise RuntimeError(f"DeckLink indisponível: {self.error}. Instale o Blackmagic Desktop Video.")
        fut: Future = Future()
        self.q.put((fn, fut))
        return fut.result(timeout=timeout)


def _com() -> _ComThread:
    if sys.platform != "win32":
        raise RuntimeError("As placas DeckLink só são suportadas no Windows nesta versão.")
    return _ComThread.get()


def _iter_devices(mod):
    import comtypes.client as cc

    it = cc.CreateObject(mod.CDeckLinkIterator, interface=mod.IDeckLinkIterator)
    while True:
        try:
            dev = it.Next()
        except Exception:
            break
        if not dev:
            break
        yield dev


def list_devices() -> list[dict]:
    """[{index, name, model, has_input, has_output, has_keyer}]"""

    def work():
        mod = _com().mod
        out = []
        for i, dev in enumerate(_iter_devices(mod)):
            info = {"index": i, "name": dev.GetDisplayName(), "model": dev.GetModelName()}
            for key, iface in (("has_input", "IDeckLinkInput"), ("has_output", "IDeckLinkOutput"),
                               ("has_keyer", "IDeckLinkKeyer")):
                try:
                    dev.QueryInterface(getattr(mod, iface))
                    info[key] = True
                except Exception:
                    info[key] = False
            out.append(info)
        return out

    return _com().call(work)


def available() -> bool:
    try:
        return bool(list_devices())
    except Exception:
        return False


def _device(index: int):
    mod = _com().mod
    for i, dev in enumerate(_iter_devices(mod)):
        if i == index:
            return dev
    raise RuntimeError(f"Placa DeckLink n.º {index + 1} não encontrada.")


def _frame_bytes(mod, frame) -> tuple[int, Any]:
    """Ponteiro para os bytes do frame (compatível com SDK antigo e novo)."""
    try:
        return int(frame.GetBytes()), None
    except AttributeError:
        buf = frame.QueryInterface(mod.IDeckLinkVideoBuffer)
        buf.StartAccess(BMD_BUFFER_ACCESS_WRITE)
        return int(buf.GetBytes()), buf


# ---------------------------------------------------------------------------
# Saída
# ---------------------------------------------------------------------------

class DeckLinkOutput(VideoOutput):
    name = "decklink"

    def __init__(self, device_index: int, mode_key: str, keying: str | None = None):
        """keying: None (programa), 'external' (fill+key) ou 'internal' (keyer da placa)."""
        self.device_index = device_index
        self.mode = VIDEO_MODES[mode_key]
        self.keying = keying
        self._out = None
        self._keyer = None
        self._audio_channels = 0

    def open(self) -> None:
        def work():
            mod = _com().mod
            dev = _device(self.device_index)
            self._out = dev.QueryInterface(mod.IDeckLinkOutput)
            self._out.EnableVideoOutput(self.mode.decklink_code, 0)
            if self.keying:
                self._keyer = dev.QueryInterface(mod.IDeckLinkKeyer)
                self._keyer.Enable(1 if self.keying == "external" else 0)
                self._keyer.SetLevel(255)

        _com().call(work)

    def send(self, bgra: np.ndarray, premultiplied: bool = True) -> None:
        if self._out is None:
            return
        m = self.mode
        frame = bgra
        if frame.shape[1] != m.width or frame.shape[0] != m.height:
            import cv2
            frame = cv2.resize(frame, (m.width, m.height), interpolation=cv2.INTER_AREA)
        frame = np.ascontiguousarray(frame)

        def work():
            mod = _com().mod
            vf = self._out.CreateVideoFrame(m.width, m.height, m.width * 4, BMD_FORMAT_8BIT_BGRA, 0)
            ptr, buf = _frame_bytes(mod, vf)
            C.memmove(ptr, frame.ctypes.data, frame.nbytes)
            if buf is not None:
                buf.EndAccess(BMD_BUFFER_ACCESS_WRITE)
            self._out.DisplayVideoFrameSync(vf)

        _com().call(work, timeout=2.0)

    def send_audio(self, planar: np.ndarray, sample_rate: int = 48000) -> None:
        """Áudio embebido no SDI (32 bits, 48 kHz). A placa só aceita 2, 8, 16… canais: completa com silêncio."""
        if self._out is None or planar.size == 0:
            return
        ch, n = planar.shape
        want = next((c for c in VALID_AUDIO_CHANNELS if c >= ch), 16)
        if want != ch:
            pad = np.zeros((want, n), np.float32)
            pad[: min(ch, want)] = planar[:want]
            planar = pad
        interleaved = np.ascontiguousarray(
            (np.clip(planar.T, -1, 1) * 2147483647).astype(np.int32))   # [amostra][canal]

        def work():
            if self._audio_channels != want:
                if self._audio_channels:
                    self._out.DisableAudioOutput()
                self._out.EnableAudioOutput(BMD_AUDIO_48K, BMD_AUDIO_32BIT, want, BMD_AUDIO_CONTINUOUS)
                self._audio_channels = want
            self._out.WriteAudioSamplesSync(interleaved.ctypes.data, n)

        try:
            _com().call(work, timeout=1.0)
        except Exception:
            log.exception("Áudio DeckLink")

    def close(self) -> None:
        def work():
            if self._audio_channels:
                try:
                    self._out.DisableAudioOutput()
                except Exception:
                    pass
                self._audio_channels = 0
            if self._keyer is not None:
                try:
                    self._keyer.Disable()
                except Exception:
                    pass
            if self._out is not None:
                try:
                    self._out.DisableVideoOutput()
                except Exception:
                    pass
            self._out = self._keyer = None

        try:
            _com().call(work)
        except Exception:
            log.exception("Erro a fechar a saída DeckLink")


# ---------------------------------------------------------------------------
# Entrada
# ---------------------------------------------------------------------------

class DeckLinkInput(VideoInput):
    name = "decklink"

    def __init__(self, device_index: int, mode_key: str):
        super().__init__()
        self.device_index = device_index
        self.mode = VIDEO_MODES[mode_key]
        self._input = None
        self._callback = None

    def run(self) -> None:
        import time

        def work():
            import comtypes

            mod = _com().mod
            owner = self

            class Callback(comtypes.COMObject):
                _com_interfaces_ = [mod.IDeckLinkInputCallback]

                def VideoInputFormatChanged(self, events, new_mode, flags):
                    try:
                        code = new_mode.GetDisplayMode()
                        owner._input.PauseStreams()
                        owner._input.EnableVideoInput(code, BMD_FORMAT_8BIT_YUV,
                                                      BMD_VIDEO_INPUT_ENABLE_FORMAT_DETECTION)
                        owner._input.FlushStreams()
                        owner._input.StartStreams()
                    except Exception:
                        log.exception("Mudança de formato DeckLink")
                    return 0

                def VideoInputFrameArrived(self, video, audio):
                    try:
                        if video:
                            owner._on_frame(mod, video)
                    except Exception:
                        log.exception("Frame DeckLink")
                    return 0

            dev = _device(self.device_index)
            self._input = dev.QueryInterface(mod.IDeckLinkInput)
            self._callback = Callback()
            self._input.SetCallback(self._callback)
            self._input.EnableVideoInput(self.mode.decklink_code, BMD_FORMAT_8BIT_YUV,
                                         BMD_VIDEO_INPUT_ENABLE_FORMAT_DETECTION)
            self._input.StartStreams()

        _com().call(work)
        while not self.stopping:
            time.sleep(0.2)

    def _on_frame(self, mod, video) -> None:
        import cv2

        w, h, row = video.GetWidth(), video.GetHeight(), video.GetRowBytes()
        try:
            ptr = int(video.GetBytes())
        except AttributeError:
            buf = video.QueryInterface(mod.IDeckLinkVideoBuffer)
            buf.StartAccess(1)
            ptr = int(buf.GetBytes())
            buf.EndAccess(1)
        raw = np.ctypeslib.as_array(C.cast(ptr, C.POINTER(C.c_uint8)), shape=(h * row,))
        uyvy = raw.reshape(h, row)[:, : w * 2].reshape(h, w, 2).copy()
        bgra = cv2.cvtColor(uyvy, cv2.COLOR_YUV2BGRA_UYVY)
        self.publish(VideoFrame(bgra, self.mode.fps_num, self.mode.fps_den))

    def close(self) -> None:
        def work():
            if self._input is not None:
                try:
                    self._input.StopStreams()
                    self._input.DisableVideoInput()
                    self._input.SetCallback(None)
                except Exception:
                    pass
            self._input = None
            self._callback = None

        try:
            _com().call(work)
        except Exception:
            pass
