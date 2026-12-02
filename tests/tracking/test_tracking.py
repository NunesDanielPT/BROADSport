import numpy as np

import broadsport.sports.tennis  # noqa: F401  (regista o campo de ténis)
from broadsport.tracking.court import Calibration
from broadsport.tracking.detector import Detection
from broadsport.tracking.tracker import NetSportTracker
from broadsport.video.base import VideoFrame

W, H = 1920, 1080
# trapézio como uma câmara principal de ténis: perto-esq, perto-dir, longe-dir, longe-esq
CORNERS = [[0.05, 0.92], [0.95, 0.92], [0.76, 0.35], [0.24, 0.35]]


def make_cal():
    return Calibration("tennis", CORNERS)


def test_homography_maps_corners():
    cal = make_cal()
    px = np.array([[x * W, y * H] for x, y in CORNERS], np.float32)
    court = cal.to_court(px, W, H)
    assert np.allclose(court, cal.court_points(), atol=1e-3)
    back = cal.to_image(court, W, H)
    assert np.allclose(back, px, atol=1e-2)


def test_inside_area_ignores_umpire_chair():
    cal = make_cal()
    pts = np.array([[-2, 5], [11.885, -1.5], [11.885, 5], [30, 5]], np.float32)
    assert cal.inside_area(pts).tolist() == [True, False, True, False]


def det_at(cal, xm, ym, score=0.9):
    fx, fy = cal.to_image(np.array([[xm, ym]]), W, H)[0]
    return Detection(fx - 30, fy - 180, fx + 30, fy, score)


def test_tracker_distance_and_sides():
    cal = make_cal()
    near = {"side": 0}
    tr = NetSportTracker(cal, side_of_near=lambda: near["side"])
    frame = VideoFrame(np.zeros((H, W, 4), np.uint8))
    t = 0.0
    # A perto (x de -1 a 2 m), B longe (x fixo 24 m)
    for i in range(31):
        frame.timestamp = t
        dets = [det_at(cal, -1 + i * 0.1, 5.0), det_at(cal, 24.0, 5.5), det_at(cal, 11.9, -2.0)]  # + árbitro
        tr.process(frame, dets)
        t += 0.08
    a, b = tr.players
    assert 2.0 < a.distance_m < 3.2         # andou ~3 m (suavização perde um bocadinho)
    assert b.distance_m < 0.2               # parado
    assert a.heat.sum() > 0 and b.heat.sum() > 0
    # B aparece à direita no mapa (colunas da metade direita)
    cols = b.heat.shape[1]
    assert b.heat[:, cols // 2:].sum() == b.heat.sum()

    # trocam de campo: agora B está perto da câmara
    near["side"] = 1
    for i in range(5):
        frame.timestamp = t
        tr.process(frame, [det_at(cal, 1.0, 5.0), det_at(cal, 23.0, 5.0)])
        t += 0.08
    # o mapa de B continua à direita (espelhado), o de A à esquerda
    assert b.heat[:, : cols // 2].sum() == 0
    assert a.heat[:, cols // 2:].sum() == 0


def test_rejects_impossible_jump():
    cal = make_cal()
    tr = NetSportTracker(cal, side_of_near=lambda: 0)
    frame = VideoFrame(np.zeros((H, W, 4), np.uint8))
    frame.timestamp = 0.0
    tr.process(frame, [det_at(cal, 0.0, 2.0)])
    frame.timestamp = 0.04
    tr.process(frame, [det_at(cal, 0.0, 9.0)])   # 7 m em 40 ms
    assert tr.players[0].distance_m == 0
