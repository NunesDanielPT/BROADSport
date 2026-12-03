"""Deteção de pessoas na imagem.

Dois motores:
  - YoloOnnxDetector: modelo YOLO em formato ONNX (YOLOv8 / YOLO11), corre na
    placa gráfica (DirectML no Windows, CUDA se existir) ou no CPU. Muito melhor.
  - HogDetector: detetor clássico do OpenCV, sem modelo nem GPU. Fraco, mas
    funciona logo — serve para testar a cadeia toda.

Modelo: coloque o ficheiro .onnx em %APPDATA%\\BROADSport\\modelos (ver models/README.md).
ATENÇÃO À LICENÇA: os modelos YOLO da Ultralytics são AGPL-3.0. Para vender o
software, use um modelo com licença comercial ou compre a licença Ultralytics.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from broadsport.core.paths import bundled_models_dir, models_dir

log = logging.getLogger(__name__)

BUNDLED_MODEL = "yolox_s.onnx"     # vem com o programa (YOLOX, Apache-2.0)


@dataclass
class Detection:
    x1: float
    y1: float
    x2: float
    y2: float
    score: float

    @property
    def foot(self) -> tuple[float, float]:
        return (self.x1 + self.x2) / 2, self.y2


class HogDetector:
    name = "HOG (básico, CPU)"

    def __init__(self):
        self.hog = cv2.HOGDescriptor()
        self.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())

    def detect(self, bgr: np.ndarray, conf: float = 0.3) -> list[Detection]:
        h, w = bgr.shape[:2]
        scale = 960 / w if w > 960 else 1.0
        small = cv2.resize(bgr, (int(w * scale), int(h * scale))) if scale != 1 else bgr
        rects, weights = self.hog.detectMultiScale(small, winStride=(8, 8), padding=(8, 8), scale=1.05)
        out = []
        for (x, y, rw, rh), wt in zip(rects, np.ravel(weights) if len(weights) else []):
            if wt >= conf:
                out.append(Detection(x / scale, y / scale, (x + rw) / scale, (y + rh) / scale, float(wt)))
        return out


class YoloOnnxDetector:
    def __init__(self, model_path: Path, use_gpu: bool = True, input_size: int = 640):
        import onnxruntime as ort

        providers = []
        avail = ort.get_available_providers()
        if use_gpu:
            for p in ("CUDAExecutionProvider", "DmlExecutionProvider"):
                if p in avail:
                    providers.append(p)
        providers.append("CPUExecutionProvider")
        self.session = ort.InferenceSession(str(model_path), providers=providers)
        self.input_name = self.session.get_inputs()[0].name
        shape = self.session.get_inputs()[0].shape
        self.size = shape[2] if isinstance(shape[2], int) else input_size
        self.name = f"YOLO ONNX ({self.session.get_providers()[0].replace('ExecutionProvider', '')})"

    def detect(self, bgr: np.ndarray, conf: float = 0.35) -> list[Detection]:
        h, w = bgr.shape[:2]
        s = self.size
        r = min(s / w, s / h)
        nw, nh = int(round(w * r)), int(round(h * r))
        canvas = np.full((s, s, 3), 114, np.uint8)
        dx, dy = (s - nw) // 2, (s - nh) // 2
        canvas[dy:dy + nh, dx:dx + nw] = cv2.resize(bgr, (nw, nh), interpolation=cv2.INTER_LINEAR)
        blob = cv2.dnn.blobFromImage(canvas, 1 / 255.0, swapRB=True)
        out = self.session.run(None, {self.input_name: blob})[0]
        pred = out[0]
        if pred.shape[0] < pred.shape[1]:  # (84, N) -> (N, 84)
            pred = pred.T
        boxes, scores = pred[:, :4], pred[:, 4]  # classe 0 = pessoa
        keep = scores >= conf
        boxes, scores = boxes[keep], scores[keep]
        if len(boxes) == 0:
            return []
        cx, cy, bw, bh = boxes.T
        x1 = (cx - bw / 2 - dx) / r
        y1 = (cy - bh / 2 - dy) / r
        rects = np.stack([x1, y1, bw / r, bh / r], axis=1)
        idx = cv2.dnn.NMSBoxes(rects.tolist(), scores.tolist(), conf, 0.45)
        result = []
        for i in np.ravel(idx):
            x, y, ww, hh = rects[i]
            result.append(Detection(float(x), float(y), float(x + ww), float(y + hh), float(scores[i])))
        return result


class YoloxOnnxDetector:
    """YOLOX (Megvii, licença Apache-2.0 — pode ir dentro de software comercial).

    Vem com o programa (models/yolox_s.onnx). Corre na placa gráfica com DirectML
    (NVIDIA, AMD ou Intel no Windows), CUDA se existir, ou no CPU.
    """

    STRIDES = (8, 16, 32)

    def __init__(self, model_path: Path, use_gpu: bool = True, device_id: int = 0):
        self.session, self.device = _session(model_path, use_gpu, device_id)
        inp = self.session.get_inputs()[0]
        self.input_name = inp.name
        self.size = inp.shape[2] if isinstance(inp.shape[2], int) else 640
        self.name = f"YOLOX ({self.device})"
        grids, strides = [], []
        for st in self.STRIDES:
            n = self.size // st
            yv, xv = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
            grids.append(np.stack((xv, yv), 2).reshape(-1, 2))
            strides.append(np.full((n * n, 1), st))
        self._grids = np.concatenate(grids).astype(np.float32)
        self._strides = np.concatenate(strides).astype(np.float32)

    def detect(self, bgr: np.ndarray, conf: float = 0.35) -> list[Detection]:
        h, w = bgr.shape[:2]
        s = self.size
        r = min(s / w, s / h)
        canvas = np.full((s, s, 3), 114, np.uint8)
        canvas[: int(h * r), : int(w * r)] = cv2.resize(bgr, (int(w * r), int(h * r)), interpolation=cv2.INTER_LINEAR)
        blob = canvas.transpose(2, 0, 1)[None].astype(np.float32)
        out = self.session.run(None, {self.input_name: blob})[0][0]
        if out.shape[0] != self._grids.shape[0]:
            return []
        xy = (out[:, :2] + self._grids) * self._strides
        wh = np.exp(out[:, 2:4]) * self._strides
        scores = out[:, 4] * out[:, 5]          # objeto × classe "pessoa"
        keep = scores >= conf
        if not keep.any():
            return []
        xy, wh, scores = xy[keep] / r, wh[keep] / r, scores[keep]
        rects = np.concatenate([xy - wh / 2, wh], 1)
        idx = cv2.dnn.NMSBoxes(rects.tolist(), scores.tolist(), conf, 0.45)
        return [Detection(float(rects[i, 0]), float(rects[i, 1]), float(rects[i, 0] + rects[i, 2]),
                          float(rects[i, 1] + rects[i, 3]), float(scores[i])) for i in np.ravel(idx)]


def _session(model_path: Path, use_gpu: bool, device_id: int = 0):
    """Sessão ONNX na placa gráfica escolhida (DirectML no Windows / CUDA) ou no CPU. Devolve (sessão, descrição)."""
    import onnxruntime as ort

    avail = ort.get_available_providers()
    opts = ort.SessionOptions()
    attempts = []
    if use_gpu and "CUDAExecutionProvider" in avail:
        attempts.append(([("CUDAExecutionProvider", {"device_id": device_id}), "CPUExecutionProvider"], "CUDA"))
    if use_gpu and "DmlExecutionProvider" in avail:
        opts_dml = ort.SessionOptions()
        opts_dml.enable_mem_pattern = False          # obrigatório no DirectML
        opts_dml.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        attempts.append(([("DmlExecutionProvider", {"device_id": device_id}), "CPUExecutionProvider"],
                         f"GPU {device_id} DirectML", opts_dml))
    attempts.append((["CPUExecutionProvider"], "CPU"))
    last = None
    for att in attempts:
        providers, label = att[0], att[1]
        so = att[2] if len(att) > 2 else opts
        try:
            sess = ort.InferenceSession(str(model_path), so, providers=providers)
            if sess.get_providers()[0] == "CPUExecutionProvider":
                label = "CPU"
            return sess, label
        except Exception as exc:     # noqa: BLE001 — tenta o próximo motor
            log.warning("ONNX com %s falhou: %s", label, exc)
            last = exc
    raise RuntimeError(f"não foi possível abrir o modelo: {last}")


def find_model(filename: str) -> Path | None:
    for folder in (models_dir(), bundled_models_dir()):
        p = folder / filename
        if p.exists():
            return p
    return None


def create_detector(model_file: str, use_gpu: bool = True, device_id: int = 0):
    """Escolhe o melhor detetor disponível. Ordem: modelo escolhido nas definições, YOLOX que vem com o
    programa, HOG do OpenCV (último recurso)."""
    candidates = []
    if model_file:
        candidates.append(model_file)
    candidates.append(BUNDLED_MODEL)
    for name in candidates:
        path = find_model(name)
        if not path:
            continue
        try:
            if "yolox" in path.name.lower():
                return YoloxOnnxDetector(path, use_gpu, device_id)
            return YoloOnnxDetector(path, use_gpu)
        except Exception:
            log.exception("Modelo %s não carregou", path)
    log.warning("Sem modelo ONNX: a usar o detetor HOG (fraco)")
    return HogDetector()
