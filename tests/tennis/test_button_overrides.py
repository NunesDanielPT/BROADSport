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
    import time
    time.sleep(0.6)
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
    import time
    time.sleep(0.6)                 # deixar a animação de entrada começar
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


def test_player_card_side_and_player_and_corrections(ws):
    from broadsport.overlays.templates.override import ButtonOverride
    from broadsport.sports.tennis.graphics import buttons as gbtn
    from broadsport.sports.tennis.graphics.starters import create_editable
    from broadsport.sports.tennis.ui.correction_dialog import CorrectionDialog

    w, _ = ws
    db = w.db
    a = db.save_player({"first_name": "Carlos", "last_name": "Alcaraz", "country_code": "ESP"})
    b = db.save_player({"first_name": "Alex", "last_name": "de Minaur", "country_code": "AUS"})
    w.prep._new()
    w.prep.form.pick[0].set_player(db.get_player(a))
    w.prep.form.pick[1].set_player(db.get_player(b))
    w.prep._flush()
    w.prep._go_live()
    live, mgr = w.live, w.engine.overlays

    def bbox():
        mgr.take("player_card")
        mgr.overlays["player_card"]._on_since = 0
        import time
        time.sleep(0.8)
        _, box = mgr.render()
        mgr.clear("player_card")
        return box

    live.card_player.setCurrentIndex(1)
    live.card_pos.setCurrentIndex(0)
    live._push_card()
    assert mgr.get("player_card").data["player"]["last_name"] == "de Minaur"
    left = bbox()
    live.card_pos.setCurrentIndex(1)
    right = bbox()
    assert right[0] > left[0] + 500            # passou para a direita

    tpl = create_editable("player_card", "tennis")
    gbtn.assign(w.engine.settings, "tennis", "player_card", tpl.name)
    live.apply_overrides()
    live._push_card()
    ov = mgr.get("player_card")
    assert isinstance(ov, ButtonOverride) and ov.context()["player.name"] == "Alex de Minaur"
    assert ov._mirror_dx() > 500

    # correções a partir da janela
    live._point(0)
    live._point(1)
    dlg = CorrectionDialog(lambda: live.match, live.pres.names(), live._after_change)
    dlg._do(lambda: live.match.remove_last_point_of(1))
    assert live.match.point_labels() == ("15", "0")
    dlg._do(lambda: live.match.add_game(1))
    assert live.match.current_set.games == [0, 1]
    assert dlg.table.rowCount() == len(live.match.active_indexes())
    saved = w.db.get_match(live.uid)["data"]["records"]
    assert len(saved) == len(live.match.records)          # gravado logo


def test_logs_dialog_delete_and_restore(ws):
    from broadsport.sports.tennis.ui.logs_dialog import LogsDialog

    w, _ = ws
    w.prep._new()
    w.prep._flush()
    w.prep._go_live()
    live = w.live
    live.fault_btn.setChecked(True)
    live._toggle_fault()
    live._point(0)                     # ponto com falta no 1.º serviço
    live._point(1)
    w.engine.overlays.take("scorebug")
    dlg = LogsDialog(lambda: live.match, live.pres.names(), live.ops, live._after_change)
    kinds = [e["kind"] for e in dlg.entries]
    assert kinds.count("point") == 2 and kinds.count("fault") == 1 and "gfx" in kinds
    row = next(i for i, e in enumerate(dlg.entries) if e["kind"] == "point" and e["index"] == 1)
    dlg.table.selectRow(row)
    dlg._toggle()                                       # apagar o ponto do B
    assert live.match.point_labels() == ("15", "0")
    row = next(i for i, e in enumerate(dlg.entries) if e["kind"] == "point" and e["index"] == 1)
    assert dlg.entries[row]["deleted"]
    dlg.table.selectRow(row)
    dlg._toggle()                                       # repor
    assert live.match.point_labels() == ("15", "15")
    row = next(i for i, e in enumerate(dlg.entries) if e["kind"] == "fault")
    dlg.table.selectRow(row)
    dlg._toggle()                                       # apagar a falta
    assert live.match.records[0].serve == 1
    saved = w.db.get_match(live.uid)
    assert saved["tracking"]["ops"] and saved["data"]["records"][0]["fault_deleted"]


def test_swap_sides_in_live(ws):
    w, _ = ws
    w.prep._new()
    w.prep._flush()
    w.prep._go_live()
    live = w.live
    assert live.match.player_on_near_side == 0
    live.tracker.players[0].distance_m = 100.0
    live._swap_sides()
    assert live.match.player_on_near_side == 1
    assert live.tracker.players[1].distance_m == 100.0          # os metros já feitos passam para o outro
    assert w.db.get_match(live.uid)["data"]["a_starts_near"] is False
    for _ in range(4):                                         # 1.º jogo ganho -> mudança de campo
        live._point(0)
    assert live.match.player_on_near_side == 0


def test_multiview_choice_per_match(ws):
    from broadsport.ui.multiview import MultiviewWindow

    w, _ = ws
    w.prep._new()
    w.prep.form.multiview_items = ["pgm", "scorebug", "pvp"]
    w.prep.form._emit()
    w.prep._flush()
    assert w.db.get_match(w.prep.uid)["setup"]["multiview"] == ["pgm", "scorebug", "pvp"]
    w.prep._go_live()
    assert w.engine.settings.multiview.items == ["pgm", "scorebug", "pvp"]
    win = MultiviewWindow(w.engine, w.engine.settings.multiview, None)
    assert [k if isinstance(k, str) else k.id for _, k in win.tiles()] == ["pgm", "scorebug", "pvp"]
    win.timer.stop()
    win.close()


def test_multiview_only_shows_overlays_with_a_button(ws):
    from broadsport.ui.main_window import _button_overlays
    from broadsport.ui.multiview_choose import available_tiles

    w, _ = ws
    mgr = w.engine.overlays
    mgr.in_use_fn = lambda: _button_overlays(w)
    ids = [t for t, _ in available_tiles(w.engine)]
    assert "pvp" in ids and "player_card" in ids and "scorebug" in ids
    templates = [t for t in mgr.overlays if t.startswith("tpl:")]
    selected = w.live.custom.take_btn.overlay_id
    assert all(t not in ids for t in templates if t != selected)   # templates não escolhidos não aparecem
    mgr.add(type(mgr.get("message"))())                             # um grafismo sem botão
    mgr.overlays["solto"] = mgr.overlays.pop("message")
    mgr.overlays["solto"].id = "solto"
    assert "solto" not in [t for t, _ in available_tiles(w.engine)]
    mgr.take("solto")
    assert "solto" in [t for t, _ in available_tiles(w.engine)]     # mas se estiver no ar, aparece
