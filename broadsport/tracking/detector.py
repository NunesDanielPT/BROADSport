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


def find_model(filename: str) -> Path | None:
    for folder in (models_dir(), bundled_models_dir()):
        p = folder / filename
        if p.exists():
            return p
    return None


def create_detector(model_file: str, use_gpu: bool = True):
    path = find_model(model_file)
    if path:
        try:
            return YoloOnnxDetector(path, use_gpu)
        except Exception:
            log.exception("Modelo ONNX não carregou; a usar HOG")
    return HogDetector()
