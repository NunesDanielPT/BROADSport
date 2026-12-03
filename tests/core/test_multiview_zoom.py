"""Multiview ampliado: o grafismo é recortado à volta do desenho (só no multiview)."""

import pytest

pytest.importorskip("PySide6.QtWidgets")


def test_render_crop_and_toggle():
    from PySide6.QtWidgets import QApplication  # noqa: F401

    from broadsport.core.settings import AppSettings
    from broadsport.overlays.production import CommentatorsCard
    from broadsport.ui.multiview import MultiviewWindow, render_crop
    from broadsport.video.engine import BroadcastEngine

    eng = BroadcastEngine(AppSettings())
    ov = CommentatorsCard()
    eng.overlays.add(ov)
    assert render_crop(ov, eng.overlays) is None          # sem nomes: não desenha nada
    ov.update_data(names=["Ana Silva", "Rui Costa"])
    crop = render_crop(ov, eng.overlays)
    assert crop is not None and crop.width() < 1280 and crop.height() < 300   # só a barra, não o ecrã todo
    eng.settings.multiview.zoom = True
    win = MultiviewWindow(eng, eng.settings.multiview, None)
    assert win.zoom
    win.repaint()
    win.set_zoom(False)
    assert not win.zoom
    win.timer.stop()
    win.close()


def test_update_data_only_bumps_on_change():
    from broadsport.overlays.production import CommentatorsCard

    ov = CommentatorsCard()
    ov.update_data(names=["A"])
    v = ov._data_version
    ov.update_data(names=["A"])
    assert ov._data_version == v               # igual: a imagem em cache serve
    ov.update_data(names=["B"])
    assert ov._data_version == v + 1
    lst = ov.data["names"]
    lst.append("C")
    ov.update_data(names=lst)                  # mesma lista alterada no sítio: conta como mudança
    assert ov._data_version == v + 2


def test_straight_alpha_bbox_matches_full():
    import numpy as np

    from broadsport.overlays.base import unpremultiply

    a = np.zeros((40, 60, 4), np.uint8)
    a[10:20, 5:30] = (40, 80, 120, 128)
    assert (unpremultiply(a, (5, 10, 30, 20)) == unpremultiply(a)).all()


def test_solo_keys():
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent

    from broadsport.core.settings import AppSettings
    from broadsport.sports.football.graphics.overlays import ALL_OVERLAYS
    from broadsport.ui.multiview import MultiviewController, solo_key
    from broadsport.video.engine import BroadcastEngine

    eng = BroadcastEngine(AppSettings())
    for c in ALL_OVERLAYS:
        eng.overlays.add(c())
    eng.overlays.in_use_fn = lambda: [o.id for o in eng.overlays.overlays.values()]
    ctl = MultiviewController(eng)
    ctl.open_test_window(eng.settings.multiview)
    n = ctl.count()
    assert n > 12
    cs = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier
    ev = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_3, cs)
    assert solo_key(ev) == ("digit", 3)
    assert solo_key(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_3, Qt.KeyboardModifier.ControlModifier)) is None
    ctl.digit(3)
    assert ctl.solo == 3 and ctl.windows[0].solo == 3
    ctl.windows[0].grab()
    ctl.digit(3)                     # o mesmo outra vez: grelha
    assert ctl.solo == 0
    ctl._last_digit = (0, 0.0)
    ctl.digit(1)
    ctl.digit(2)                     # 1 e 2 seguidos = 12
    assert ctl.solo == 12
    ctl._last_digit = (0, 0.0)
    ctl.digit(0)
    assert ctl.solo == 10
    ctl.step(1)
    assert ctl.solo == 11
    ctl.show_solo(n)
    ctl.step(1)
    assert ctl.solo == 1
    ctl.handle(("grid", 0))
    assert ctl.solo == 0
    ctl.close()
