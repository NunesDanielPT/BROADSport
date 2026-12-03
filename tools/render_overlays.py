"""Gera imagens PNG de todos os grafismos de ténis com dados de exemplo.

Útil para ver o aspeto depois de mudar um tema ou um overlay, sem placa de vídeo:
    python tools/render_overlays.py [pasta_destino] [tema]
"""

from __future__ import annotations

import os
import random
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from broadsport.overlays.base import OverlayManager, composite  # noqa: E402
from broadsport.overlays.theme import load_theme  # noqa: E402
from broadsport.sports.tennis.graphics.overlays import ALL_OVERLAYS  # noqa: E402
from broadsport.sports.tennis.graphics.presenter import TennisPresenter  # noqa: E402
from broadsport.sports.tennis.engine.scoring import A, B, PRESETS, PointKind, TennisMatch  # noqa: E402

SAMPLE_PLAYERS = [
    {"first_name": "João", "last_name": "Silva", "short_name": "J. SILVA", "country_code": "POR",
     "birth_date": "1998-03-14", "height_cm": 188, "weight_kg": 80, "turned_pro": 2017, "plays": "Destro", "ranking": 24,
     "titles": 3, "career_high": 18, "coach": "Rui Costa"},
    {"first_name": "Marco", "last_name": "Rossi", "short_name": "M. ROSSI", "country_code": "ITA",
     "birth_date": "2001-08-02", "height_cm": 193, "weight_kg": 86, "turned_pro": 2019, "plays": "Canhoto", "ranking": 11,
     "titles": 6, "career_high": 7},
]


def sample_background(w, h):
    """Fundo que imita um campo de ténis visto da câmara principal."""
    img = np.zeros((h, w, 4), np.uint8)
    img[..., 3] = 255
    img[:, :, 0], img[:, :, 1], img[:, :, 2] = 60, 110, 170       # bancadas
    pts = np.array([[w * 0.2, h * 0.32], [w * 0.8, h * 0.32], [w * 0.98, h * 0.95], [w * 0.02, h * 0.95]], np.int32)
    cv2.fillPoly(img, [pts], (80, 120, 60, 255))
    cv2.polylines(img, [pts], True, (255, 255, 255, 255), 3)
    cv2.line(img, (int(w * 0.11), int(h * 0.6)), (int(w * 0.89), int(h * 0.6)), (230, 230, 230, 255), 4)
    return img


def sample_match() -> TennisMatch:
    random.seed(4)
    m = TennisMatch(PRESETS["atp_bo3"], first_server=A)
    kinds = [PointKind.NORMAL] * 5 + [PointKind.WINNER, PointKind.UNFORCED_ERROR, PointKind.OUT, PointKind.NET]
    while len(m.sets) < 2 or sum(m.current_set.games) < 7:
        w = A if random.random() < (0.56 if m.server == A else 0.42) else B
        k = random.choice(kinds)
        if random.random() < 0.06 and w == m.server:
            k = PointKind.ACE
        m.add_point(w, serve=1 if random.random() < 0.65 else 2, kind=k)
    m.add_point(B); m.add_point(B); m.add_point(B)
    return m


def fake_heatmap(near_baseline: bool):
    g = np.zeros((24, 48), np.float32)
    rng = np.random.default_rng(1 if near_baseline else 2)
    for _ in range(3000):
        x = rng.normal(5 if near_baseline else 42, 2.2)
        y = rng.normal(12, 4.5)
        if 0 <= x < 48 and 0 <= y < 24:
            g[int(y), int(x)] += 1
    return g


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "overlay-previews")
    out.mkdir(parents=True, exist_ok=True)
    app = QGuiApplication.instance() or QGuiApplication(sys.argv)  # noqa: F841
    theme = load_theme(sys.argv[2] if len(sys.argv) > 2 else "default")
    w, h = 1920, 1080
    mgr = OverlayManager(theme, w, h)
    for cls in ALL_OVERLAYS:
        mgr.add(cls())
    pres = TennisPresenter(mgr)
    pres.players = SAMPLE_PLAYERS
    pres.event = {"tournament": "Estoril Open", "round": "Quartos de final", "court": "Campo Central"}
    pres.h2h = (2, 1)
    pres.movement = {"distance_m": [1834.0, 2210.0], "heatmaps": [fake_heatmap(True), fake_heatmap(False)]}
    m = sample_match()
    pres.push_all(m)
    pres.push_stats(m)
    pres.push_player_intro(0)
    mgr.get("message").update_data(text="Interrupção por chuva", subtext="O encontro será retomado às 16h30")
    mgr.get("serve_speed").update_data(kmh=212, name="J. SILVA")
    bg = sample_background(w, h)

    scenes = {
        "01_marcador": ["scorebug", "tournament_bug", "highlight"],
        "02_apresentacao_jogador": ["scorebug", "player_intro"],
        "03_apresentacao_encontro": ["matchup"],
        "04_estatisticas": ["scorebug", "stats"],
        "05_mapa_calor": ["heatmap"],
        "06_resultado": ["result"],
        "07_mensagem_velocidade": ["scorebug", "message", "serve_speed"],
    }
    for name, ids in scenes.items():
        for ov in mgr.overlays.values():
            ov.anim.target_on = ov.id in ids
            ov.anim.started = -1e9
        if "highlight" in ids:
            mgr.get("highlight").update_data(label="BREAK POINT", name=pres.names()[1 - m.server])
        frame, bbox = mgr.render(now=0.0)
        img = composite(bg, frame, bbox)
        cv2.imwrite(str(out / f"{name}.png"), img[:, :, :3])
        print("->", out / f"{name}.png")


if __name__ == "__main__":
    main()
