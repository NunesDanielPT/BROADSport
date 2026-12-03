"""OVERLAYCREATOR fase B: keyframes, loop, linha de tempo e Play/Pausa."""

import pytest

pytest.importorskip("PySide6.QtWidgets")


def test_keyframes_interpolate_and_loop():
    from broadsport.overlays.templates import (Layer, Template, apply_preset, delete_keys_at, key_value,
                                               layer_keys_at, set_key, timeline_time)

    ly = Layer("a", "rect", 100, 100, 200, 50)
    set_key(ly, "x", 0.0, 0.0, "linear")
    set_key(ly, "x", 1.0, 100.0, "linear")
    assert key_value(ly.keys["x"], 0.5) == pytest.approx(50)
    assert key_value(ly.keys["x"], 5) == 100 and key_value(ly.keys["x"], -1) == 0
    set_key(ly, "x", 1.0, 120.0, "linear")              # mesmo instante: muda, não duplica
    assert len(ly.keys["x"]) == 2
    t = Template("t", layers=[ly])
    assert t.in_duration() == 1.0
    t.loop_start, t.loop_end = 1.0, 3.0
    assert t.has_loop() and timeline_time(t, 2.0) == 2.0 and timeline_time(t, 4.0) == pytest.approx(2.0)
    apply_preset(ly, "pulse", 1.0, 0.5)
    assert layer_keys_at(ly, 1.5)["scale"] == pytest.approx(1.06)
    assert delete_keys_at(ly, 1.0) >= 2
    d = t.to_dict()
    t2 = Template("t2", layers=[Layer.from_dict(x) for x in d["layers"]])
    assert t2.layers[0].keys == ly.keys


def test_keyframes_draw_and_loop_keeps_animating():
    import time

    from PySide6.QtGui import QImage, QPainter

    from broadsport.overlays.templates import Layer, Template, TemplateOverlay, set_key
    from broadsport.overlays.theme import Theme

    ly = Layer("a", "rect", 0, 0, 100, 100, fill="#FFFFFFFF")
    ly.anim_in = {"effect": "none", "delay": 0, "duration": 0, "ease": "linear"}
    set_key(ly, "x", 0.0, 0.0, "linear")
    set_key(ly, "x", 1.0, 1000.0, "linear")
    tpl = Template("t", layers=[ly])
    ov = TemplateOverlay(tpl)

    def white_at(t_in, x):
        img = QImage(1920, 1080, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        ov.draw_at(p, 1920, 1080, Theme(), t_in, None)
        p.end()
        return img.pixelColor(x, 50).alpha() > 200

    assert white_at(0.0, 50) and not white_at(0.0, 550)
    assert white_at(0.5, 550) and not white_at(0.5, 50)
    tpl.loop_start, tpl.loop_end = 0.0, 1.0
    now = time.monotonic()
    ov.set_on(True, now - 100, 0.3)
    assert ov.animating(now, 0.3)                       # com loop anima sempre no ar


def test_editor_timeline_play_and_drag(tmp_path, monkeypatch):
    monkeypatch.setenv("BROADSPORT_DATA", str(tmp_path))
    from broadsport.core.sports import discover_sports
    from broadsport.overlays.templates import Layer, Template

    discover_sports()
    Template(name="Anim", sport="football",
             layers=[Layer("caixa", "rect", 100, 800, 600, 120)]).save()
    from broadsport.ui.template_editor import OverlayCreator

    w = OverlayCreator(None, sport="football")
    w._select_layer(0)
    ly = w.tpl.layers[0]
    w._preset.setCurrentIndex(w._preset.findData("slide_left"))
    w._set_time(0.0)
    w._key_preset()
    assert "x" in ly.keys and ly.keys["x"][0][1] == 100 - 300
    assert w.timeline.key_times(ly)                     # ◆ na linha de tempo
    w._set_time(0.0)
    assert w._shown_pos(ly)[0] == -200
    w._drag_layer(ly, -150, 800)                        # arrastar com keyframes = keyframe no instante
    assert ly.keys["x"][0][1] == -150 and ly.x == 100
    w.loop_chk.setChecked(True)
    w.loop_a.setValue(0.5)
    w.loop_b.setValue(1.5)
    assert w.tpl.has_loop()
    w._play()
    assert w._anim_timer.isActive()
    w._t0 -= 5                                           # 5 s depois: continua dentro do loop
    w._anim_step()
    assert 0.5 <= w.t <= 1.5
    w._pause()
    w._play_out()
    w._t0 -= 99
    w._anim_step()
    assert not w._anim_timer.isActive()
    w._save(reload=False)
    t2 = Template.load(w.tpl.folder)
    assert t2.has_loop() and t2.layers[0].keys["x"][0][1] == -150
    w.close()
