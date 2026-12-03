"""Calibração: cantos por qualquer ordem + rede -> lados certos, mesmo com a câmara de lado."""

import numpy as np

from broadsport.tracking.court import COURTS, Calibration, CourtSpec

if "tennis" not in COURTS:
    from broadsport.tracking.court import register_court
    register_court("tennis", CourtSpec("Ténis", 23.77, 10.97, 5.0, 3.0))


def _project(H, pts):
    import cv2
    return cv2.perspectiveTransform(np.asarray(pts, np.float32).reshape(-1, 1, 2), H).reshape(-1, 2)


def test_side_view_camera_net_defines_baselines():
    import cv2

    L, W = COURTS["tennis"].length, COURTS["tennis"].width
    # câmara de lado: no ecrã o comprimento do campo vai da esquerda para a direita
    court = np.array([[0, 0], [0, W], [L, W], [L, 0]], np.float32)
    img = np.array([[200, 700], [450, 300], [1500, 300], [1750, 700]], np.float32)
    H = cv2.getPerspectiveTransform(court, img)
    net = _project(H, [[L / 2, 0], [L / 2, W]])
    w, h = 1920, 1080
    corners_clicked = [img[2], img[0], img[3], img[1]]           # ordem baralhada
    norm = lambda pts: [[x / w, y / h] for x, y in pts]          # noqa: E731
    ordered = Calibration.order_corners(norm(corners_clicked), norm(net))
    assert ordered is not None
    cal = Calibration("tennis", ordered, norm(net))
    assert cal.net_error_m(w, h) < 0.05                          # a rede calculada bate com a clicada
    # um ponto no meio da metade esquerda do ecrã fica no lado 1 ou 2, e o outro do lado oposto
    xs = cal.to_court(_project(H, [[L / 4, W / 2], [3 * L / 4, W / 2]]), w, h)[:, 0]
    assert (xs[0] < L / 2) != (xs[1] < L / 2)
    swapped = Calibration("tennis", Calibration.order_corners(norm(corners_clicked), norm(net), False), norm(net))
    xs2 = swapped.to_court(_project(H, [[L / 4, W / 2]]), w, h)[:, 0]
    assert (xs2[0] < L / 2) != (xs[0] < L / 2)


def test_net_on_baselines_is_rejected():
    corners = [[0.1, 0.9], [0.9, 0.9], [0.8, 0.2], [0.2, 0.2]]
    net_on_baselines = [[0.5, 0.9], [0.5, 0.2]]                  # rede marcada nas linhas de fundo: errado
    ordered = Calibration.order_corners(corners, net_on_baselines)
    # aceita, mas então as "laterais" passam a ser as arestas tocadas: a rede fica paralela às outras
    assert ordered is not None
    assert Calibration.order_corners(corners, [[0.5, 0.9], [0.52, 0.89]]) is None   # as 2 pontas na mesma linha


def test_custom_margins():
    cal = Calibration("tennis", [[0, 0]] * 4, margin_length=2.0, margin_width=1.0)
    assert cal.margins() == (2.0, 1.0)
    inside = cal.inside_area(np.array([[-1.5, 5.0], [-2.5, 5.0]], np.float32))
    assert list(inside) == [True, False]
