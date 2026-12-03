"""Seguimento de jogadores em desportos de rede (ténis/padel): uma pessoa por meio-campo.

Para cada frame analisado:
  1. deteta pessoas;
  2. converte os pés de cada pessoa para metros no campo (calibração);
  3. em cada meio-campo escolhe a pessoa mais coerente com a posição anterior
     (ignora apanha-bolas, juízes de linha e árbitro);
  4. acumula distância percorrida e mapa de calor.

Os dados são guardados por JOGADOR (A/B), não por lado do campo: quando trocam
de campo, o motor de pontuação diz quem está de cada lado (side_of_near).
No mapa de calor o jogador A aparece sempre à esquerda e o B à direita.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Callable

import cv2
import numpy as np

from broadsport.video.base import VideoFrame

from .court import Calibration
from .detector import Detection, create_detector

log = logging.getLogger(__name__)

MAX_SPEED_MS = 9.0         # m/s — acima disto é salto de deteção, não corrida
MIN_STEP_M = 0.12          # ruído: movimentos menores não contam
SMOOTH = 0.45              # suavização da posição (0..1, maior = mais reativo)


@dataclass
class PlayerTrack:
    pos: np.ndarray | None = None          # posição suavizada (m), coordenadas do campo
    last_t: float = 0.0
    distance_m: float = 0.0
    heat: np.ndarray = field(default_factory=lambda: np.zeros((24, 48), np.float32))
    last_box: Detection | None = None


class NetSportTracker:
    def __init__(self, calibration: Calibration, side_of_near: Callable[[], int],
                 model_file: str = "", use_gpu: bool = True, every_n: int = 2, conf: float = 0.35,
                 device_id: int = 0):
        self.cal = calibration
        self.device_id = device_id
        self.error = ""            # último problema (aparece no painel de tracking)
        self.frames_in = 0         # imagens recebidas da entrada desde que o tracking foi ligado
        self.side_of_near = side_of_near
        self.model_file, self.use_gpu = model_file, use_gpu
        self.every_n, self.conf = max(1, every_n), conf
        rows, cols = calibration.spec.grid
        self.players = [PlayerTrack(heat=np.zeros((rows, cols), np.float32)),
                        PlayerTrack(heat=np.zeros((rows, cols), np.float32))]
        self.detector = None
        self.paused = False
        self.enabled = False
        self.detector_name = ""
        self.last_detections: list[Detection] = []
        self.analysis_fps = 0.0
        self._latest: VideoFrame | None = None
        self._n = 0
        self._lock = threading.Lock()
        self._evt = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # -- ligação ao motor ---------------------------------------------------
    def on_frame(self, frame: VideoFrame) -> None:
        """Chamado pela entrada de vídeo: guarda e acorda a thread de análise (não bloqueia)."""
        self._n += 1
        if self.enabled:
            self.frames_in += 1
        if not self.enabled or self._n % self.every_n:
            return
        with self._lock:
            self._latest = frame
        self._evt.set()

    def status_text(self) -> str:
        """Linha de estado para o operador: diz porque é que não está a analisar, se não estiver."""
        if not self.enabled:
            return "Desligado" if self.cal.valid else "Desligado · campo por calibrar (Preparação ▸ Tracking)"
        if not self.cal.valid:
            return "⚠ Campo por calibrar (Preparação ▸ Tracking)"
        if not self.detector_name:
            return "A carregar o detetor de jogadores…"
        if self.frames_in == 0:
            return f"{self.detector_name} · ⚠ sem imagem da entrada (verifique Definições ▸ Entrada de vídeo)"
        if self.paused:
            return f"{self.detector_name} · em pausa"
        txt = f"{self.detector_name} · {self.analysis_fps:.1f} análises/s · {len(self.last_detections)} pessoas"
        return txt + (f"\n⚠ {self.error}" if self.error else "")

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            self.enabled = True
            return
        self.enabled = True
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="tracking", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self.enabled = False
        self._stop.set()
        self._evt.set()

    def reset(self) -> None:
        for p in self.players:
            p.pos, p.distance_m, p.last_box = None, 0.0, None
            p.heat[:] = 0

    def _loop(self) -> None:
        if self.detector is None:
            try:
                self.detector = create_detector(self.model_file, self.use_gpu, self.device_id)
            except Exception as exc:      # nunca deixar a thread morrer calada
                log.exception("Detetor")
                self.error = f"detetor: {exc}"
                from .detector import HogDetector
                self.detector = HogDetector()
            self.detector_name = getattr(self.detector, "name", "detetor")
        n, t0 = 0, time.monotonic()
        while not self._stop.is_set():
            self._evt.wait(0.5)
            self._evt.clear()
            with self._lock:
                frame, self._latest = self._latest, None
            if frame is None or self.paused or not self.cal.valid:
                continue
            try:
                self.process(frame)
                self.error = ""
            except Exception as exc:
                log.exception("Tracking")
                self.error = str(exc)
            n += 1
            if n >= 10:
                now = time.monotonic()
                self.analysis_fps = n / (now - t0)
                n, t0 = 0, now

    # -- análise ---------------------------------------------------------------
    def process(self, frame: VideoFrame, detections: list[Detection] | None = None) -> None:
        h, w = frame.height, frame.width
        if detections is None:
            bgr = cv2.cvtColor(frame.bgra, cv2.COLOR_BGRA2BGR)
            detections = self.detector.detect(bgr, self.conf)
        self.last_detections = detections
        if not detections:
            return
        feet = np.array([d.foot for d in detections], np.float32)
        court = self.cal.to_court(feet, w, h)
        inside = self.cal.inside_area(court)
        L = self.cal.spec.length
        near_player = self.side_of_near()
        if near_player != getattr(self, "_last_near", near_player):
            for p in self.players:           # mudança de campo: não contar a travessia como um passo
                p.pos = None
        self._last_near = near_player
        for half in (0, 1):  # 0 = metade do LADO 1, 1 = metade do LADO 2
            mask = inside & ((court[:, 0] < L / 2) if half == 0 else (court[:, 0] >= L / 2))
            idx = np.flatnonzero(mask)
            if idx.size == 0:
                continue
            player = near_player if half == 0 else 1 - near_player
            tr = self.players[player]
            if tr.pos is not None:
                d = np.linalg.norm(court[idx] - tr.pos, axis=1)
                best = idx[int(np.argmin(d - 0.5 * np.array([detections[i].score for i in idx])))]
            else:
                best = idx[int(np.argmax([detections[i].score for i in idx]))]
            self._update(tr, court[best], frame.timestamp, detections[best], mirrored=(half == 1) != (player == 1))

    def _update(self, tr: PlayerTrack, xy: np.ndarray, t: float, det: Detection, mirrored: bool) -> None:
        tr.last_box = det
        if tr.pos is None:
            tr.pos, tr.last_t = xy.copy(), t
        else:
            dt = max(1e-3, t - tr.last_t)
            new = tr.pos + SMOOTH * (xy - tr.pos)
            step = float(np.linalg.norm(new - tr.pos))
            if step / dt > MAX_SPEED_MS:   # salto impossível: provavelmente outra pessoa
                tr.last_t = t
                return
            if step >= MIN_STEP_M:
                tr.distance_m += step
                tr.pos = new
            tr.last_t = t
        self._add_heat(tr, tr.pos, mirrored)

    def _add_heat(self, tr: PlayerTrack, xy: np.ndarray, mirrored: bool) -> None:
        s = self.cal.spec
        x, y = float(xy[0]), float(xy[1])
        if mirrored:  # orientar: jogador A sempre à esquerda (x pequeno), B à direita
            x, y = s.length - x, s.width - y
        rows, cols = tr.heat.shape
        ml, mw = self.cal.margins()
        gx = (x + ml) / (s.length + 2 * ml) * cols
        gy = (y + mw) / (s.width + 2 * mw) * rows
        if 0 <= gx < cols and 0 <= gy < rows:
            tr.heat[int(gy), int(gx)] += 1.0

    # -- dados para os grafismos --------------------------------------------------
    def movement_payload(self) -> dict:
        return {
            "distance_m": [p.distance_m for p in self.players],
            "heatmaps": [p.heat.copy() for p in self.players],
            "margin_m": self.cal.margins(),
        }

    def to_dict(self) -> dict:
        return {"distance_m": [p.distance_m for p in self.players],
                "heatmaps": [p.heat.round(1).tolist() for p in self.players]}

    def load_dict(self, d: dict) -> None:
        for p, dist, heat in zip(self.players, d.get("distance_m", []), d.get("heatmaps", [])):
            p.distance_m = float(dist)
            arr = np.asarray(heat, np.float32)
            if arr.shape == p.heat.shape:
                p.heat = arr

    def side_names(self) -> tuple[str, str]:
        """("A", "B") se o jogador A está no lado 1 agora; ("B", "A") ao contrário."""
        return ("A", "B") if self.side_of_near() == 0 else ("B", "A")

    def debug_draw(self, bgra: np.ndarray) -> np.ndarray:
        """Desenha linhas do campo calibrado e caixas dos jogadores (para o preview do operador)."""
        img = bgra.copy()
        h, w = img.shape[:2]
        if self.cal.valid:
            draw_calibration(img, self.cal, names=self.side_names())
        colors = [(237, 128, 47, 255), (74, 153, 242, 255)]
        for i, p in enumerate(self.players):
            b = p.last_box
            if b:
                cv2.rectangle(img, (int(b.x1), int(b.y1)), (int(b.x2), int(b.y2)), colors[i], 3)
                cv2.putText(img, "A" if i == 0 else "B", (int(b.x1), int(b.y1) - 8), cv2.FONT_HERSHEY_SIMPLEX, 1.0,
                            colors[i], 2, cv2.LINE_AA)
        return img


def draw_calibration(img: np.ndarray, cal, names: tuple[str, str] | None = None) -> None:
    """Desenha (por cima de uma imagem BGRA) o campo, a rede, a área fora do campo e os lados 1 / 2."""
    h, w = img.shape[:2]
    s = cal.spec
    L, W = s.length, s.width
    ml, mw = cal.margins()
    outer = cal.to_image(np.array([[-ml, -mw], [-ml, W + mw], [L + ml, W + mw], [L + ml, -mw]], np.float32), w, h)
    _dashed_poly(img, outer, (0, 150, 255, 255))
    court = cal.to_image(np.array([[0, 0], [0, W], [L, W], [L, 0]], np.float32), w, h)
    cv2.polylines(img, [court.astype(np.int32)], True, (0, 255, 255, 255), 2, cv2.LINE_AA)
    net = cal.to_image(np.array([[L / 2, -0.9], [L / 2, W + 0.9]], np.float32), w, h)
    cv2.line(img, tuple(net[0].astype(int)), tuple(net[1].astype(int)), (255, 255, 255, 255), 4, cv2.LINE_AA)
    if len(cal.net_points) == 2:
        for x, y in cal.net_points:
            cv2.circle(img, (int(x * w), int(y * h)), 7, (255, 255, 0, 255), 2, cv2.LINE_AA)
    cols = [(237, 128, 47, 255), (74, 153, 242, 255)]     # lado 1 azul, lado 2 laranja (BGR)
    for k, xm in enumerate((L / 4, 3 * L / 4)):
        c = cal.to_image(np.array([[xm, W / 2]], np.float32), w, h)[0]
        txt = f"LADO {k + 1}" + (f" - {names[k]}" if names else "")
        size = max(0.6, w / 1600)
        (tw, th), _ = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, size, 2)
        org = (int(c[0] - tw / 2), int(c[1] + th / 2))
        pad = int(8 * size)
        cv2.rectangle(img, (org[0] - pad, org[1] - th - pad), (org[0] + tw + pad, org[1] + pad), cols[k], -1)
        cv2.putText(img, txt, org, cv2.FONT_HERSHEY_SIMPLEX, size, (255, 255, 255, 255), 2, cv2.LINE_AA)


def _dashed_poly(img, pts, color, dash=14):
    pts = np.asarray(pts, np.float32)
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        n = max(1, int(np.linalg.norm(b - a) / dash))
        for k in range(0, n, 2):
            p0 = a + (b - a) * (k / n)
            p1 = a + (b - a) * (min(k + 1, n) / n)
            cv2.line(img, tuple(p0.astype(int)), tuple(p1.astype(int)), color, 2, cv2.LINE_AA)
