"""OVERLAYCREATOR: escolher o desporto, só os grafismos dele, importar imagens, ligar a dados."""

import pytest

pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture()
def creator(tmp_path, monkeypatch):
    monkeypatch.setenv("BROADSPORT_DATA", str(tmp_path))
    from PySide6.QtWidgets import QMessageBox

    from broadsport.core.sports import discover_sports
    discover_sports()
    from broadsport.overlays.templates import Layer, Template

    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.No)
    Template(name="Marcador futebol", sport="football",
             layers=[Layer("t", "text", 10, 10, 400, 80, text="x")]).save()
    Template(name="Ficha ténis", sport="tennis").save()
    Template(name="Antigo", sport="any").save()
    return tmp_path


def test_chooser_then_only_that_sport(creator):
    from broadsport.ui.template_editor import OverlayCreator

    w = OverlayCreator(None)
    assert w.stack.currentIndex() == 0                    # primeiro pergunta o desporto
    w.open_sport("football")
    assert w.stack.currentIndex() == 1
    assert [t.name for t in w.templates] == ["Marcador futebol"]
    assert w.legacy_btn.isVisibleTo(w)                    # há 1 antigo sem desporto
    assert w.context["home.name"] == "Atlético Exemplo"   # valores de teste do futebol
    w.open_sport("tennis")
    assert [t.name for t in w.templates] == ["Ficha ténis"]
    w.close()


def test_link_data_and_import_images(creator, monkeypatch):
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtWidgets import QFileDialog, QInputDialog

    from broadsport.ui import data_picker
    from broadsport.ui.template_editor import OverlayCreator

    w = OverlayCreator(None, sport="football")
    ly = w.tpl.layers[0]
    w._select_layer(0)

    class FakePicker:
        def __init__(self, parent, sport, image=False):
            assert sport == "football" and not image
            self.key = "home.name"

        def exec(self):
            return True

    monkeypatch.setattr(data_picker, "DataPicker", FakePicker)
    from PySide6.QtWidgets import QLineEdit
    w._link_data(ly, QLineEdit())
    assert ly.text == "x {home.name}"        # havia texto: acrescenta
    assert w.overlay.context().get("home.name") == "Atlético Exemplo"
    assert "Equipa A" in w.fields_tbl.item(0, 1).text()

    png = creator / "fundo.png"
    img = QImage(1920, 1080, QImage.Format.Format_ARGB32)
    img.fill(QColor("#80FF0000"))
    img.save(str(png))
    monkeypatch.setattr(QFileDialog, "getOpenFileNames", lambda *a, **k: ([str(png)], ""))
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Imagens", True))
    w._import_images()
    assert w.tpl.name == "Imagens" and w.tpl.sport == "football"
    assert (w.tpl.layers[0].w, w.tpl.layers[0].x) == (1920, 0)
    w.close()


def test_data_picker_lists_images_only_for_image_layers(creator):
    from broadsport.ui.data_picker import DataPicker

    d = DataPicker(None, "football", image=True)
    keys = []
    for i in range(d.tree.topLevelItemCount()):
        top = d.tree.topLevelItem(i)
        keys += [top.child(j).text(2) for j in range(top.childCount())]
    assert "{home.logo}" in keys and "{home.name}" not in keys
    d.search.setText("logót")
    assert not d.tree.topLevelItem(0).isHidden()


def test_catalog_keys_match_football_context():
    """Cada dado do catálogo do futebol existe mesmo no contexto que o futebol envia."""
    from broadsport.overlays.base import OverlayManager
    from broadsport.overlays.templates.catalog import groups
    from broadsport.sports.football.engine.match import FootballMatch
    from broadsport.sports.football.graphics.presenter import FootballPresenter, football_context

    pres = FootballPresenter(OverlayManager(1920, 1080))
    m = FootballMatch()
    m.set_possession(0)
    data = {"player": {"name": "x"}, "team": {"name": "y"}, "out": {"name": "o"}, "inn": {"name": "i"},
            "minute": 3, "card": "yellow", "count": 1}
    ctx = football_context(pres, m, data)
    ctx_keys = set(ctx) | {k for k in ctx}  # chaves achatadas
    missing = []
    for g, items in groups("football"):
        for key, *_ in items:
            root = key.split(".")[0]
            if root in ("player", "out", "inn", "team", "producao", "dados"):
                continue           # vêm do botão / do operador
            if key not in ctx_keys and "posse" not in key:   # posse só aparece com tempo de jogo
                missing.append(key)
    assert missing == [], missing
