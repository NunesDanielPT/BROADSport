"""O botão "Apresentação do encontro" passa a pôr no ar o PLAYER VS PLAYER do utilizador,
com os dados (nomes, fotos, logótipo do evento) a virem da base de dados pelo nome das camadas."""

import pytest

pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture()
def ws(tmp_path, monkeypatch):
    monkeypatch.setenv("BROADSPORT_DATA", str(tmp_path))
    from PySide6.QtWidgets import QMessageBox

    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    from broadsport.core.settings import load_settings
    from broadsport.sports.tennis.ui.workspace import TennisWorkspace
    from broadsport.video.engine import BroadcastEngine

    w = TennisWorkspace(BroadcastEngine(load_settings()))
    yield w, tmp_path
    w.shutdown()


def _logo(path):
    from PySide6.QtGui import QColor, QImage

    img = QImage(200, 80, QImage.Format.Format_ARGB32)
    img.fill(QColor("#D4FF3A"))
    img.save(str(path))
    return path


def test_user_pvp_on_matchup_button(ws):
    from broadsport.overlays.templates import Layer, Template
    from broadsport.overlays.templates.override import ButtonOverride

    w, tmp = ws
    db = w.db
    a = db.save_player({"first_name": "Nuno", "last_name": "Borges", "country_code": "POR", "ranking": 38})
    b = db.save_player({"first_name": "Carlos", "last_name": "Alcaraz", "country_code": "ESP", "ranking": 1})
    # grafismo do utilizador, como vem de um GTZIP: camadas com nomes, sem {campos}
    tpl = Template("PLAYER VS PLAYER", sport="tennis", layers=[
        Layer("NOME_A", text="Nome 1"), Layer("NOME_B", text="Nome 2"), Layer("RANKING_B", text="#00"),
        Layer("LOGO", type="image", src=""), Layer("RONDA", text="Ronda"), Layer("Fundo", type="rect")])
    tpl.save()

    w.prep._new()
    f = w.prep.form
    f.pick[0].set_player(db.get_player(a))
    f.pick[1].set_player(db.get_player(b))
    f.tournament.setCurrentText("OPEN BELÉM")
    f.round.setCurrentText("Final")
    db.set_tournament_logo("OPEN BELÉM", str(_logo(tmp / "belem.png")))
    w.prep._flush()

    # preparação ▸ Grafismos: botão P vs P -> PLAYER VS PLAYER
    w.prep._fill_overrides()      # (ao abrir o separador Grafismos)
    cb = w.prep.override_combo["matchup"]
    cb.setCurrentIndex(cb.findData("PLAYER VS PLAYER"))
    assert w.engine.settings.graphics_overrides["tennis:matchup"] == "PLAYER VS PLAYER"

    w.prep._go_live()
    ov = w.engine.overlays.get("matchup")
    assert isinstance(ov, ButtonOverride)
    ctx = ov.context()
    assert ctx["player_a.name"] == "Nuno Borges" and ctx["player_b.ranking"] == 1
    assert ctx["event.logo"].endswith(".png") and ctx["event.round"] == "Final"
    # as camadas foram ligadas pelo nome (o texto original ficou como fallback)
    from broadsport.overlays.templates.override import find_template
    saved = find_template("PLAYER VS PLAYER", "tennis")
    by_id = {ly.id: ly for ly in saved.layers}
    assert by_id["NOME_A"].text == "{player_a.name}" and by_id["NOME_A"].fallback == "Nome 1"
    assert by_id["LOGO"].src == "{event.logo}" and by_id["RONDA"].text == "{event.round}"
    assert "★" in next(b for b in w.live.ov_buttons if b.overlay_id == "matchup").text()

    w.engine.overlays.take("matchup")
    img, _ = w.engine.overlays.render()
    assert img[..., 3].max() > 0

    # voltar ao original
    cb.setCurrentIndex(0)
    assert not isinstance(w.engine.overlays.get("matchup"), ButtonOverride)
    assert w.engine.overlays.get("matchup").data.get("logo", "").endswith(".png")


def test_editable_versions_presets_and_pvp(ws):
    from broadsport.overlays.templates.override import ButtonOverride
    from broadsport.sports.tennis.graphics import buttons as gbtn
    from broadsport.sports.tennis.graphics.starters import STARTERS, create_editable

    w, tmp = ws
    db = w.db
    a = db.save_player({"first_name": "Nuno", "last_name": "Borges", "country_code": "POR"})
    b = db.save_player({"first_name": "Jannik", "last_name": "Sinner", "country_code": "ITA"})
    w.prep._new()
    w.prep.form.pick[0].set_player(db.get_player(a))
    w.prep.form.pick[1].set_player(db.get_player(b))
    w.prep._flush()
    w.prep._go_live()
    mgr = w.engine.overlays

    # o P vs P original existe e desenha
    mgr.take("pvp")
    assert mgr.get("pvp").data["player_a"]["last_name"] == "Borges"
    img, _ = mgr.render()
    assert img[..., 3].max() > 0
    mgr.clear_all()

    # todas as versões editáveis desenham com os dados do jogo
    st = w.engine.settings
    for oid in STARTERS:
        tpl = create_editable(oid, "tennis")
        gbtn.assign(st, "tennis", oid, tpl.name)
    w.live.apply_overrides()
    for oid in STARTERS:
        ov = mgr.get(oid)
        assert isinstance(ov, ButtonOverride), oid
        mgr.take(oid)
        mgr.render()
        mgr.clear(oid)
    assert mgr.get("pvp").context()["player_b.country_name"]

    # presets: guardar, mudar, voltar a carregar
    gbtn.save_preset(st, "tennis", "OPEN BELÉM")
    gbtn.assign(st, "tennis", "pvp", "")
    assert "tennis:pvp" not in st.graphics_overrides
    assert gbtn.load_preset(st, "tennis", "OPEN BELÉM")
    assert st.graphics_overrides["tennis:pvp"].startswith("Player vs Player")
    gbtn.delete_preset(st, "tennis", "OPEN BELÉM")
    assert gbtn.presets(st, "tennis") == {}
