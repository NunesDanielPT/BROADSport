"""Campos (medidas oficiais) e calibração câmara -> campo.

A calibração é feita clicando nos 4 cantos do campo na imagem da câmara principal.
Com isso calcula-se uma homografia que converte um ponto da imagem (os pés do
jogador) numa posição em metros no campo.

Sistema de coordenadas do campo: x ao longo do comprimento, a partir da linha
de fundo mais PERTO da câmara (x=0) até à linha de fundo do lado de lá (x=L);
y na largura, da esquerda (y=0) para a direita (y=W), vista da câmara.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import cv2
import numpy as np

from broadsport.core.paths import data_dir


@dataclass(frozen=True)
class CourtSpec:
    name: str
    length: float           # m
    width: float            # m (campo de pares no ténis)
    margin_length: float    # zona atrás da linha de fundo incluída no tracking
    margin_width: float     # zona lateral incluída no tracking
    grid: tuple[int, int] = (24, 48)   # linhas x colunas do mapa de calor
    # zona a ignorar (árbitro de cadeira junto à rede): meia-largura em x à volta da rede
    ignore_net_x: float = 2.5


COURTS = {
    "tennis": CourtSpec("Ténis", 23.77, 10.97, 5.0, 3.0),
    "padel": CourtSpec("Padel", 20.0, 10.0, 0.5, 0.5, grid=(20, 40), ignore_net_x=0.0),
    "football": CourtSpec("Futebol", 105.0, 68.0, 2.0, 2.0, grid=(34, 52), ignore_net_x=0.0),
    "futsal": CourtSpec("Futsal", 40.0, 20.0, 1.0, 1.0, grid=(20, 40), ignore_net_x=0.0),
}


@dataclass
class Calibration:
    sport: str = "tennis"
    # cantos na imagem (normalizados 0..1): perto-esq, perto-dir, longe-dir, longe-esq
    image_points: list[list[float]] = field(default_factory=list)

    @property
    def spec(self) -> CourtSpec:
        return COURTS[self.sport]

    @property
    def valid(self) -> bool:
        return len(self.image_points) == 4

    def court_points(self) -> np.ndarray:
        L, W = self.spec.length, self.spec.width
        return np.array([[0, 0], [0, W], [L, W], [L, 0]], np.float32)

    def homography(self, img_w: int, img_h: int) -> np.ndarray:
        src = np.array([[x * img_w, y * img_h] for x, y in self.image_points], np.float32)
        return cv2.getPerspectiveTransform(src, self.court_points())

    def inverse(self, img_w: int, img_h: int) -> np.ndarray:
        return np.linalg.inv(self.homography(img_w, img_h))

    def to_court(self, pts_px: np.ndarray, img_w: int, img_h: int) -> np.ndarray:
        if len(pts_px) == 0:
            return np.zeros((0, 2), np.float32)
        H = self.homography(img_w, img_h)
        return cv2.perspectiveTransform(np.asarray(pts_px, np.float32).reshape(-1, 1, 2), H).reshape(-1, 2)

    def to_image(self, pts_m: np.ndarray, img_w: int, img_h: int) -> np.ndarray:
        Hi = self.inverse(img_w, img_h)
        return cv2.perspectiveTransform(np.asarray(pts_m, np.float32).reshape(-1, 1, 2), Hi).reshape(-1, 2)

    def inside_area(self, xy: np.ndarray) -> np.ndarray:
        s = self.spec
        x, y = xy[:, 0], xy[:, 1]
        ok = (x > -s.margin_length) & (x < s.length + s.margin_length) & \
             (y > -s.margin_width) & (y < s.width + s.margin_width)
        if s.ignore_net_x:
            near_net = np.abs(x - s.length / 2) < s.ignore_net_x
            outside_sides = (y < 0) | (y > s.width)
            ok &= ~(near_net & outside_sides)
        return ok

    # -- guardar ------------------------------------------------------------------
    @staticmethod
    def path(sport: str) -> Path:
        p = data_dir() / "calibracoes"
        p.mkdir(parents=True, exist_ok=True)
        return p / f"{sport}.json"

    def save(self) -> None:
        self.path(self.sport).write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, sport: str) -> "Calibration":
        f = cls.path(sport)
        if f.exists():
            try:
                return cls(**json.loads(f.read_text(encoding="utf-8")))
            except Exception:
                pass
        return cls(sport=sport)
