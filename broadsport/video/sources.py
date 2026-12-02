"""Entradas sem hardware: padrão de teste e ficheiro de vídeo (ensaios, testar o tracking)."""

from __future__ import annotations

import time

import cv2
import numpy as np

from .base import VideoFrame, VideoInput


class TestPatternInput(VideoInput):
    name = "teste"

    def __init__(self, width=1920, height=1080, fps=25):
        super().__init__()
        self.w, self.h, self.fps = width, height, fps

    def run(self) -> None:
        base = np.zeros((self.h, self.w, 4), np.uint8)
        base[..., 3] = 255
        bars = [(192, 192, 192), (0, 192, 192), (192, 192, 0), (0, 192, 0), (192, 0, 192), (0, 0, 192),
                (192, 0, 0)]
        bw = self.w // len(bars)
        for i, c in enumerate(bars):
            base[: int(self.h * 0.67), i * bw:(i + 1) * bw, :3] = c
        base[int(self.h * 0.67):, :, :3] = (40, 40, 40)
        n = 0
        period = 1.0 / self.fps
        nxt = time.monotonic()
        while not self.stopping:
            img = base.copy()
            cv2.putText(img, f"BROADSport  {time.strftime('%H:%M:%S')}  #{n}", (60, int(self.h * 0.85)),
                        cv2.FONT_HERSHEY_SIMPLEX, self.h / 600, (255, 255, 255, 255), 2, cv2.LINE_AA)
            x = int((n * 8) % self.w)
            img[int(self.h * 0.7):int(self.h * 0.72), x:x + 80, :3] = 255
            self.publish(VideoFrame(img, self.fps, 1))
            n += 1
            nxt += period
            time.sleep(max(0.0, nxt - time.monotonic()))


class FileInput(VideoInput):
    name = "ficheiro"

    def __init__(self, path: str, loop: bool = True):
        super().__init__()
        self.path, self.loop = path, loop

    def run(self) -> None:
        cap = cv2.VideoCapture(self.path)
        if not cap.isOpened():
            raise RuntimeError(f"Não foi possível abrir o vídeo: {self.path}")
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        period = 1.0 / fps
        nxt = time.monotonic()
        try:
            while not self.stopping:
                ok, bgr = cap.read()
                if not ok:
                    if not self.loop:
                        break
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                bgra = cv2.cvtColor(bgr, cv2.COLOR_BGR2BGRA)
                self.publish(VideoFrame(bgra, int(round(fps * 1000)), 1000))
                nxt += period
                time.sleep(max(0.0, nxt - time.monotonic()))
        finally:
            cap.release()
