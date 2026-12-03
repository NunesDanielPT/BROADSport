import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QGuiApplication  # noqa: E402

from broadsport.overlays.base import OverlayManager  # noqa: E402
from broadsport.overlays.templates import (Layer, Template, TemplateOverlay, fill_fields, flatten,  # noqa: E402
                                           import_psd, layer_state, list_templates, sample_template)
from broadsport.overlays.theme import Theme  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def qapp(tmp_path_factory):
    os.environ["BROADSPORT_DATA"] = str(tmp_path_factory.mktemp("data"))
    return QGuiApplication.instance() or QGuiApplication([])


def test_fields_and_flatten():
    ctx = flatten({"player_a": {"last_name": "Silva", "ranking": 24}, "score": {"sets_a": 1}})
    assert ctx == {"player_a.last_name": "Silva", "player_a.ranking": 24, "score.sets_a": 1}
    assert fill_fields("{player_a.last_name} #{player_a.ranking} {nada}", ctx) == "Silva #24 "
    t = sample_template()
    assert t.fields() == ["titulo", "subtitulo"]


def test_layer_animation_timeline():
    ly = Layer("x", anim_in={"effect": "fade", "delay": 0.2, "duration": 0.4, "ease": "linear"},
               anim_out={"effect": "fade", "delay": 0.0, "duration": 0.5, "ease": "linear"})
    assert layer_state(ly, 0.1, None)[0] == 0.0
    assert abs(layer_state(ly, 0.4, None)[0] - 0.5) < 1e-6
    assert layer_state(ly, 1.0, None)[0] == 1.0
    assert abs(layer_state(ly, 5.0, 0.25)[0] - 0.5) < 1e-6
    assert layer_state(ly, 5.0, 1.0)[0] == 0.0


def test_render_template_and_take_clear():
    t = sample_template()
    t.save()
    assert [x.name for x in list_templates()] == [t.name]
    mgr = OverlayManager(Theme(), 1920, 1080)
    ov = mgr.add(TemplateOverlay(t))
    ov.update_data(titulo="João Silva")
    ov.set_manual("subtitulo", "Portugal")
    mgr.take(ov.id)
    time.sleep(t.in_duration() + 0.1)
    img, bbox = mgr.render()
    assert bbox is not None
    x0, y0, x1, y1 = bbox
    assert 130 <= x0 <= 150 and 790 <= y0 <= 810       # o fundo do template
    mgr.clear(ov.id)
    assert ov.visible(time.monotonic(), 0.3)
    time.sleep(t.out_duration() + 0.15)
    img, bbox = mgr.render()
    assert bbox is None


def test_import_psd(tmp_path):
    from PIL import Image
    from psd_tools import PSDImage
    from psd_tools.api.layers import PixelLayer

    psd = PSDImage.new("RGBA", (1920, 1080))
    bar = Image.new("RGBA", (800, 120), (11, 31, 58, 230))
    psd.append(PixelLayer.frompil(bar, psd, "Fundo @in=wipe_left:0:0.5", top=850, left=100))
    photo = Image.new("RGBA", (120, 120), (200, 50, 50, 255))
    psd.append(PixelLayer.frompil(photo, psd, "{player_a.photo_path}", top=850, left=100))
    path = tmp_path / "terco.psd"
    psd.save(path)

    t = import_psd(path, "Terço inferior", sport="tennis")
    assert [ly.id for ly in t.layers] == ["fundo", "player_a_photo_path"]
    fundo, foto = t.layers
    assert (fundo.x, fundo.y, fundo.w, fundo.h) == (100, 850, 800, 120)
    assert fundo.anim_in["effect"] == "wipe_left" and fundo.anim_in["duration"] == 0.5
    assert (t.folder / fundo.src).exists()
    assert foto.src == "{player_a.photo_path}"
    assert "player_a.photo_path" in t.fields()
    t2 = Template.load(t.folder)
    assert t2.layers[0].anim_in == fundo.anim_in
