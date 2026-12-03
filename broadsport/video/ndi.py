"""NDI (entrada e saída) através da biblioteca oficial NDI, sem dependências Python.

Requer o "NDI Runtime" (ou NDI Tools) instalado no Windows. A biblioteca é
procurada em:
  1. variável de ambiente NDI_RUNTIME_DIR_V6 / V5 / V4 (o instalador da NDI cria-as);
  2. pasta do programa (Processing.NDI.Lib.x64.dll ao lado do .exe);
  3. caminho do sistema.

Estruturas copiadas dos cabeçalhos oficiais Processing.NDI.*.h (SDK NDI 5/6).
"""

from __future__ import annotations

import ctypes as C
import logging
import os
import sys
import time
from pathlib import Path

import numpy as np

from .base import VideoFrame, VideoInput, VideoOutput

log = logging.getLogger(__name__)

FOURCC_BGRA = int.from_bytes(b"BGRA", "little")
FOURCC_BGRX = int.from_bytes(b"BGRX", "little")
FOURCC_UYVY = int.from_bytes(b"UYVY", "little")
FRAME_PROGRESSIVE = 1
FRAME_TYPE_VIDEO = 1
RECV_COLOR_BGRX_BGRA = 0
RECV_BANDWIDTH_HIGHEST = 100
TIMECODE_SYNTHESIZE = 0x7FFFFFFFFFFFFFFF


class NDIlib_source_t(C.Structure):
    _fields_ = [("p_ndi_name", C.c_char_p), ("p_url_address", C.c_char_p)]


class NDIlib_find_create_t(C.Structure):
    _fields_ = [("show_local_sources", C.c_bool), ("p_groups", C.c_char_p), ("p_extra_ips", C.c_char_p)]


class NDIlib_recv_create_v3_t(C.Structure):
    _fields_ = [("source_to_connect_to", NDIlib_source_t), ("color_format", C.c_int), ("bandwidth", C.c_int),
                ("allow_video_fields", C.c_bool), ("p_ndi_recv_name", C.c_char_p)]


class NDIlib_send_create_t(C.Structure):
    _fields_ = [("p_ndi_name", C.c_char_p), ("p_groups", C.c_char_p), ("clock_video", C.c_bool),
                ("clock_audio", C.c_bool)]


class NDIlib_audio_frame_v2_t(C.Structure):
    _fields_ = [("sample_rate", C.c_int), ("no_channels", C.c_int), ("no_samples", C.c_int),
                ("timecode", C.c_int64), ("p_data", C.POINTER(C.c_float)), ("channel_stride_in_bytes", C.c_int),
                ("p_metadata", C.c_char_p), ("timestamp", C.c_int64)]


class NDIlib_video_frame_v2_t(C.Structure):
    _fields_ = [("xres", C.c_int), ("yres", C.c_int), ("FourCC", C.c_int), ("frame_rate_N", C.c_int),
                ("frame_rate_D", C.c_int), ("picture_aspect_ratio", C.c_float), ("frame_format_type", C.c_int),
                ("timecode", C.c_int64), ("p_data", C.POINTER(C.c_uint8)), ("line_stride_in_bytes", C.c_int),
                ("p_metadata", C.c_char_p), ("timestamp", C.c_int64)]


_lib = None


def _candidates() -> list[str]:
    names = ["Processing.NDI.Lib.x64.dll"] if sys.platform == "win32" else (
        ["libndi.dylib"] if sys.platform == "darwin" else ["libndi.so.6", "libndi.so.5", "libndi.so"])
    paths = []
    for var in ("NDI_RUNTIME_DIR_V6", "NDI_RUNTIME_DIR_V5", "NDI_RUNTIME_DIR_V4"):
        d = os.environ.get(var)
        if d:
            paths += [str(Path(d) / n) for n in names]
    exe_dir = Path(sys.executable).parent
    paths += [str(exe_dir / n) for n in names]
    paths += names
    return paths


def load() -> C.CDLL:
    global _lib
    if _lib is not None:
        return _lib
    last = None
    for cand in _candidates():
        try:
            lib = C.CDLL(cand)
            break
        except OSError as exc:
            last = exc
    else:
        raise RuntimeError("NDI não encontrado. Instale o 'NDI Runtime' ou as 'NDI Tools' (ndi.video).") from last

    lib.NDIlib_initialize.restype = C.c_bool
    lib.NDIlib_find_create_v2.restype = C.c_void_p
    lib.NDIlib_find_create_v2.argtypes = [C.POINTER(NDIlib_find_create_t)]
    lib.NDIlib_find_wait_for_sources.restype = C.c_bool
    lib.NDIlib_find_wait_for_sources.argtypes = [C.c_void_p, C.c_uint32]
    lib.NDIlib_find_get_current_sources.restype = C.POINTER(NDIlib_source_t)
    lib.NDIlib_find_get_current_sources.argtypes = [C.c_void_p, C.POINTER(C.c_uint32)]
    lib.NDIlib_find_destroy.argtypes = [C.c_void_p]
    lib.NDIlib_recv_create_v3.restype = C.c_void_p
    lib.NDIlib_recv_create_v3.argtypes = [C.POINTER(NDIlib_recv_create_v3_t)]
    lib.NDIlib_recv_destroy.argtypes = [C.c_void_p]
    lib.NDIlib_recv_capture_v2.restype = C.c_int
    lib.NDIlib_recv_capture_v2.argtypes = [C.c_void_p, C.POINTER(NDIlib_video_frame_v2_t), C.c_void_p, C.c_void_p,
                                           C.c_uint32]
    lib.NDIlib_recv_free_video_v2.argtypes = [C.c_void_p, C.POINTER(NDIlib_video_frame_v2_t)]
    lib.NDIlib_send_create.restype = C.c_void_p
    lib.NDIlib_send_create.argtypes = [C.POINTER(NDIlib_send_create_t)]
    lib.NDIlib_send_destroy.argtypes = [C.c_void_p]
    lib.NDIlib_send_send_video_v2.argtypes = [C.c_void_p, C.POINTER(NDIlib_video_frame_v2_t)]
    lib.NDIlib_send_send_audio_v2.argtypes = [C.c_void_p, C.POINTER(NDIlib_audio_frame_v2_t)]
    if not lib.NDIlib_initialize():
        raise RuntimeError("O NDI não arrancou (CPU sem suporte?).")
    _lib = lib
    return lib


def available() -> bool:
    try:
        load()
        return True
    except Exception:
        return False


def list_sources(timeout_ms: int = 1500) -> list[str]:
    lib = load()
    cfg = NDIlib_find_create_t(True, None, None)
    finder = lib.NDIlib_find_create_v2(C.byref(cfg))
    if not finder:
        return []
    try:
        deadline = time.monotonic() + timeout_ms / 1000
        while time.monotonic() < deadline:
            lib.NDIlib_find_wait_for_sources(finder, 200)
        n = C.c_uint32(0)
        arr = lib.NDIlib_find_get_current_sources(finder, C.byref(n))
        return [arr[i].p_ndi_name.decode("utf-8", "replace") for i in range(n.value)]
    finally:
        lib.NDIlib_find_destroy(finder)


class NdiInput(VideoInput):
    name = "ndi"

    def __init__(self, source_name: str):
        super().__init__()
        self.source_name = source_name
        self._recv = None

    def run(self) -> None:
        lib = load()
        src = NDIlib_source_t(self.source_name.encode("utf-8"), None)
        cfg = NDIlib_recv_create_v3_t(src, RECV_COLOR_BGRX_BGRA, RECV_BANDWIDTH_HIGHEST, False,
                                      b"BROADSport")
        self._recv = lib.NDIlib_recv_create_v3(C.byref(cfg))
        if not self._recv:
            raise RuntimeError(f"Não foi possível ligar à fonte NDI '{self.source_name}'.")
        vf = NDIlib_video_frame_v2_t()
        while not self.stopping:
            t = lib.NDIlib_recv_capture_v2(self._recv, C.byref(vf), None, None, 200)
            if t != FRAME_TYPE_VIDEO:
                continue
            try:
                h, w, stride = vf.yres, vf.xres, vf.line_stride_in_bytes or vf.xres * 4
                buf = np.ctypeslib.as_array(vf.p_data, shape=(h * stride,))
                img = buf.reshape(h, stride // 4, 4)[:, :w].copy()
                if vf.FourCC == FOURCC_BGRX:
                    img[:, :, 3] = 255
                self.publish(VideoFrame(img, vf.frame_rate_N, vf.frame_rate_D))
            finally:
                lib.NDIlib_recv_free_video_v2(self._recv, C.byref(vf))

    def close(self) -> None:
        if self._recv:
            load().NDIlib_recv_destroy(self._recv)
            self._recv = None


class NdiOutput(VideoOutput):
    """Envia BGRA com alfa: o recetor NDI (vMix, ATEM via NDI, OBS, Tricaster...) usa o alfa como key."""

    name = "ndi"

    def __init__(self, ndi_name: str, fps_num: int = 25, fps_den: int = 1, clock: bool = False):
        self.ndi_name = ndi_name
        # clock=True: o próprio NDI segura cada envio até à hora certa do frame — imagens a intervalos
        # certinhos (animações fluidas no OBS/vMix). Só numa saída, senão cada uma esperava pela sua vez.
        self.clock = clock
        self.fps_num, self.fps_den = fps_num, fps_den
        self._send = None
        self._keep = None

    def open(self) -> None:
        lib = load()
        cfg = NDIlib_send_create_t(self.ndi_name.encode("utf-8"), None, bool(self.clock), False)
        self._send = lib.NDIlib_send_create(C.byref(cfg))
        if not self._send:
            raise RuntimeError("Não foi possível criar a saída NDI.")

    wants_straight_alpha = True  # o NDI usa alfa "direto" (não pré-multiplicado)

    def send(self, bgra: np.ndarray, premultiplied: bool = False) -> None:
        if not self._send:
            return
        frame = np.ascontiguousarray(bgra)
        h, w = frame.shape[:2]
        vf = NDIlib_video_frame_v2_t(
            w, h, FOURCC_BGRA, self.fps_num, self.fps_den, w / h, FRAME_PROGRESSIVE, TIMECODE_SYNTHESIZE,
            frame.ctypes.data_as(C.POINTER(C.c_uint8)), w * 4, None, 0)
        load().NDIlib_send_send_video_v2(self._send, C.byref(vf))
        self._keep = frame

    def send_audio(self, planar: np.ndarray, sample_rate: int = 48000) -> None:
        if not self._send or planar.size == 0:
            return
        data = np.ascontiguousarray(planar, dtype=np.float32)
        ch, n = data.shape
        af = NDIlib_audio_frame_v2_t(sample_rate, ch, n, TIMECODE_SYNTHESIZE,
                                     data.ctypes.data_as(C.POINTER(C.c_float)), n * 4, None, 0)
        load().NDIlib_send_send_audio_v2(self._send, C.byref(af))
        self._keep_audio = data

    def close(self) -> None:
        if self._send:
            load().NDIlib_send_destroy(self._send)
            self._send = None
