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
