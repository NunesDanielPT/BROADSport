"""Preparação ▸ LIVE ▸ "crash" ▸ reabrir direto no LIVE ▸ terminar ▸ próximo jogo."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("BROADSPORT_DATA", str(tmp_path))
    from PySide6.QtWidgets import QApplication, QMessageBox

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    return app, tmp_path


def _workspace(settings):
    from broadsport.sports.tennis.ui.workspace import TennisWorkspace
    from broadsport.video.engine import BroadcastEngine

    return TennisWorkspace(BroadcastEngine(settings))


def test_prepare_live_crash_resume_finish(env):
    from broadsport.core.settings import load_settings
    from broadsport.sports.tennis.engine.scoring import A

    settings = load_settings()
    ws = _workspace(settings)
    db = ws.db
    a = db.save_player({"first_name": "Nuno", "last_name": "Borges", "short_name": "BORGES"})
    b = db.save_player({"first_name": "Carlos", "last_name": "Alcaraz", "short_name": "ALCARAZ"})
    c = db.save_player({"first_name": "Jannik", "last_name": "Sinner", "short_name": "SINNER"})

    # preparar 2 jogos com antecedência
    ws.prep._new()
    ws.prep.form.pick[0].set_player(db.get_player(a))
    ws.prep.form.pick[1].set_player(db.get_player(b))
    ws.prep.form.tournament.setCurrentText("Estoril Open")
    ws.prep.form.referee.setText("Carlos Ramos")
    ws.prep._flush()
    first = ws.prep.uid
    ws.prep._new()     # o segundo herda torneio e árbitro
    ws.prep.form.pick[0].set_player(db.get_player(c))
    ws.prep.form.pick[1].set_player(db.get_player(a))
    ws.prep._flush()
    second = ws.prep.uid
    assert db.get_match(second)["setup"]["tournament"] == "Estoril Open"
    assert [p["uid"] for p in db.plans()] == [first, second]

    # LIVE no primeiro jogo
    ws.prep.refresh_list(first)
    ws.prep._go_live()
    assert ws.mode == "live" and ws.live.uid == first
    assert settings.production.referee == "Carlos Ramos"
    ws.live._point(A)
    ws.live._point(A)
    ws.engine.overlays.take("scorebug")
    assert settings.session.mode == "live" and "scorebug" in settings.session.on_air

    # "crash": nada de shutdown — novo processo lê as definições do disco
    settings2 = load_settings()
    ws2 = _workspace(settings2)
    assert ws2.mode == "live" and ws2.live.uid == first
    assert ws2.live.match.point_labels() == ("30", "0")
    assert ws2.engine.overlays.get("scorebug").is_on
    assert ws2.live.pres.names()[0] == "BORGES"

    # terminar e voltar à preparação: fica selecionado o próximo jogo
    ws2.live._leave(True)
    assert ws2.mode == "prep" and ws2.prep.uid == second
    assert db.get_match(first)["status"] == "finished"
    assert settings2.session.mode == "prep" and not ws2.engine.overlays.get("scorebug").is_on
    assert ws2.prep.tabs.tabText(ws2.prep.tabs.count() - 1) == "Testes"
    ws2.shutdown()
    ws.shutdown()


def test_finished_match_stays_exports_pdf_and_restarts(env, tmp_path):
    from broadsport.core.settings import load_settings
    from broadsport.sports.tennis.engine.scoring import A, B
    from broadsport.sports.tennis.report import export_pdf

    ws = _workspace(load_settings())
    db = ws.db
    a = db.save_player({"first_name": "João", "last_name": "Silva"})
    b = db.save_player({"first_name": "Lucas", "last_name": "Moreau"})
    ws.prep._new()
    ws.prep.form.pick[0].set_player(db.get_player(a))
    ws.prep.form.pick[1].set_player(db.get_player(b))
    ws.prep.form.preset.setCurrentIndex(ws.prep.form.preset.findData("one_set"))
    ws.prep._flush()
    uid = ws.prep.uid
    ws.prep._go_live()
    for _ in range(24):
        ws.live._point(A)
    ws.live._point(B)                          # já terminou: não conta
    ws.live.tracker.players[0].distance_m = 812.0
    ws.live._leave(True)
    row = db.get_match(uid)
    assert row["status"] == "finished" and row["winner"] == 0
    assert uid in [p["uid"] for p in db.plans(include_finished=ws.prep.show_done.isChecked())]
    ws.prep.refresh_list(uid)
    assert ws.prep.done_box.isVisibleTo(ws.prep) and "terminou" in ws.prep.done_info.text()

    pdf = export_pdf(db, uid, tmp_path / "rel.pdf")
    assert pdf.stat().st_size > 2000 and pdf.read_bytes()[:4] == b"%PDF"

    ws.prep._restart_match()
    row = db.get_match(uid)
    assert row["status"] == "prepared" and row["data"] == {} and row["setup"]["preset"] == "one_set"
    ws.shutdown()
