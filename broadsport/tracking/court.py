"""Campos (medidas oficiais) e calibração câmara -> campo.

A calibração faz-se na imagem da câmara principal: clicar nos 4 cantos do campo
(por qualquer ordem, à volta) e nas 2 pontas da REDE. Com a rede sabe-se quais
são as linhas de fundo, seja qual for o ângulo da câmara (de frente, de lado, em
diagonal). Com isso calcula-se uma homografia que converte um ponto da imagem
(os pés do jogador) numa posição em metros no campo.

Sistema de coordenadas do campo: x ao longo do comprimento, da linha de fundo do
LADO 1 (x=0) até à linha de fundo do LADO 2 (x=L); y na largura (0..W).
O jogo diz em que lado está cada jogador (e troca nas mudanças de campo).
A "área fora do campo" (margens em metros, atrás das linhas de fundo e dos lados)
é onde o tracking ainda procura os jogadores.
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
    width: float            # m
    margin_length: float    # zona atrás da linha de fundo incluída no tracking
    margin_width: float     # zona lateral incluída no tracking
    grid: tuple[int, int] = (24, 48)   # linhas x colunas do mapa de calor
    # zona a ignorar (árbitro de cadeira junto à rede): meia-largura em x à volta da rede
    ignore_net_x: float = 2.5


# Cada desporto regista as medidas do seu campo no próprio __init__.py com register_court().
COURTS: dict[str, CourtSpec] = {}


def register_court(sport_id: str, spec: CourtSpec) -> None:
    COURTS[sport_id] = spec


@dataclass
class Calibration:
    sport: str = ""
    # cantos na imagem (normalizados 0..1), já ordenados: lado1-a, lado1-b, lado2-b, lado2-a
    image_points: list[list[float]] = field(default_factory=list)
    net_points: list[list[float]] = field(default_factory=list)   # as 2 pontas da rede (para conferir)
    margin_length: float | None = None    # área fora do campo atrás das linhas de fundo (m); None = do desporto
    margin_width: float | None = None     # área fora do campo dos lados (m)

    def margins(self) -> tuple[float, float]:
        s = self.spec
        return (s.margin_length if self.margin_length is None else self.margin_length,
                s.margin_width if self.margin_width is None else self.margin_width)

    def net_error_m(self, img_w: int = 1920, img_h: int = 1080) -> float | None:
        """Distância (m) entre a rede clicada e o meio do campo calculado. Grande = cantos mal marcados."""
        if not self.valid or len(self.net_points) != 2:
            return None
        pts = np.array([[x * img_w, y * img_h] for x, y in self.net_points], np.float32)
        xs = self.to_court(pts, img_w, img_h)[:, 0]
        return float(np.max(np.abs(xs - self.spec.length / 2)))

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
        ml, mw = self.margins()
        x, y = xy[:, 0], xy[:, 1]
        ok = (x > -ml) & (x < s.length + ml) & (y > -mw) & (y < s.width + mw)
        if s.ignore_net_x:
            near_net = np.abs(x - s.length / 2) < s.ignore_net_x
            outside_sides = (y < 0) | (y > s.width)
            ok &= ~(near_net & outside_sides)
        return ok

    # -- ordenar os cliques ----------------------------------------------------------
    @staticmethod
    def order_corners(corners, net, side1_first: bool = True):
        """Cantos clicados por qualquer ordem + pontas da rede -> cantos na ordem da calibração.

        A rede liga as duas linhas LATERAIS; as outras duas arestas são as linhas de fundo.
        Lado 1 = a linha de fundo mais em baixo na imagem (normalmente a mais perto da câmara);
        side1_first=False troca os lados. Devolve None se a rede não estiver sobre duas arestas opostas.
        """
        c = np.asarray(corners, np.float64)
        if len(c) != 4 or len(net) != 2:
            return None
        centre = c.mean(axis=0)
        ang = np.arctan2(c[:, 1] - centre[1], c[:, 0] - centre[0])
        c = c[np.argsort(ang)]                       # à volta do campo

        def seg_dist(pt, a, b):
            ab, ap = b - a, pt - a
            t = np.clip(np.dot(ap, ab) / max(np.dot(ab, ab), 1e-12), 0, 1)
            return float(np.linalg.norm(ap - t * ab))

        nets = np.asarray(net, np.float64)
        edges = [(i, (i + 1) % 4) for i in range(4)]
        side = [min(range(4), key=lambda k: seg_dist(n, c[edges[k][0]], c[edges[k][1]])) for n in nets]
        if side[0] == side[1] or (side[0] - side[1]) % 2:
            return None                              # a rede tem de tocar em duas laterais opostas
        base = [k for k in range(4) if k not in side]             # as duas linhas de fundo
        lowest = max(base, key=lambda k: c[edges[k][0]][1] + c[edges[k][1]][1])
        b1 = lowest if side1_first else next(k for k in base if k != lowest)
        i = edges[b1][0]
        return [c[(i + k) % 4].tolist() for k in range(4)]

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
