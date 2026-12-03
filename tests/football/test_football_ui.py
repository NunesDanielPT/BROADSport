"""Futebol: preparar (equipas de exemplo, onzes) ▸ Live ▸ lances ▸ falha ▸ retomar ▸ terminar ▸ PDF."""

import socket
import time

import pytest

pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("BROADSPORT_DATA", str(tmp_path))
    from PySide6.QtWidgets import QApplication, QMessageBox

    app = QApplication.instance()
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    return app, tmp_path


def _ws(settings):
    from broadsport.sports.football.ui.workspace import FootballWorkspace
    from broadsport.video.engine import BroadcastEngine

    return FootballWorkspace(BroadcastEngine(settings))


def test_full_match_flow(env):
    app, tmp = env
    from broadsport.core.settings import load_settings
    from broadsport.sports.football.engine.match import AWAY, HOME

    settings = load_settings()
    ws = _ws(settings)
    ws.prep.teams._examples()
    teams = ws.db.teams()
    assert len(teams) == 2
    ws.prep._new()
    f = ws.prep.form
    f.lineups[0].team.setCurrentIndex(f.lineups[0].team.findData(teams[0]["id"]))
    f.lineups[1].team.setCurrentIndex(f.lineups[1].team.findData(teams[1]["id"]))
    f.lineups[1].formation.setCurrentText("4-4-2")
    f.lineups[1]._auto()
    f.off["referee"].setText("Artur Soares")
    f.clock_port.setValue(0)
    ws.prep._flush()
    setup = ws.db.get_match(ws.prep.uid)["setup"]
    assert len(setup["lineups"][0]["starting"]) == 11 and setup["lineups"][0]["starting"][0]["pos"] == "GR"
    assert sum(1 for p in setup["lineups"][1]["starting"] if p["pos"] == "AVA") == 2
    uid = ws.prep.uid

    ws.prep._go_live()
    live = ws.live
    assert ws.mode == "live" and live.pres.teams[0]["short"] == "AEX"
    live._toggle_clock()
    live.match.clock.set_elapsed(60 * 23)
    live.panels[HOME].players.setCurrentRow(9)
    live.mark(HOME, "goal")
    assert live.match.score() == (1, 0) and ws.engine.overlays.get("goal").is_on
    live.panels[AWAY].players.setCurrentRow(3)
    live.mark(AWAY, "yellow")
    live.mark(AWAY, "yellow")                       # 2.º amarelo -> expulso
    assert live.match.red_cards(AWAY) == 1 and live.panels[AWAY].players.count() == 10
    live.mark(AWAY, "corner")
    live.mark(AWAY, "goal")                         # sem jogador escolhido: não marca
    assert live.match.score() == (1, 0)
    m = live.match
    out, inn = m.on_pitch(HOME)[10], m.bench_available(HOME)[0]
    ev = m.add("sub", HOME, out, inn)
    live.pres.push_event(m, ev)
    live._after_change()
    assert inn["id"] in [p["id"] for p in m.on_pitch(HOME)]
    ws.engine.overlays.take("scorebug")
    live._save()

    # falha: nova instância retoma no Live com o relógio a andar
    settings2 = load_settings()
    ws2 = _ws(settings2)
    assert ws2.mode == "live" and ws2.live.match.score() == (1, 0)
    assert ws2.live.match.clock.running and ws2.live.match.clock.elapsed() >= 60 * 23
    assert ws2.engine.overlays.get("scorebug").is_on

    # LOGS: undo e repor
    ws2.live._undo()
    assert ws2.live.match.subs_used(HOME) == 0
    ws2.live.match.restore(len(ws2.live.match.events) - 1)
    assert ws2.live.match.subs_used(HOME) == 1

    ws2.live._leave(True)
    row = ws2.db.get_match(uid)
    assert row["status"] == "finished" and row["score_line"] == "1-0" and row["winner"] == HOME
    from broadsport.sports.football.report import export_pdf

    pdf = export_pdf(ws2.db, uid, tmp / "r.pdf")
    assert pdf.read_bytes()[:4] == b"%PDF"
    ws.shutdown()
    ws2.shutdown()


def test_external_clock_udp(env):
    from broadsport.sports.football.engine.external import ExternalClockListener

    got = []
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    lst = ExternalClockListener(got.append, port, "udp")
    lst.start()
    time.sleep(0.3)
    c = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    for _ in range(5):
        c.sendto(b"47:12 2\n", ("127.0.0.1", port))
        time.sleep(0.1)
        if got:
            break
    lst.stop()
    assert got and got[0]["seconds"] == 47 * 60 + 12 and got[0]["period"] == 2


def test_teams_tab_api_buttons(env):
    from broadsport.core.settings import load_settings

    ws = _ws(load_settings())
    tab = ws.prep.teams
    tab._examples()
    assert not tab.update_btn.isEnabled()       # equipas de exemplo não vêm da API
    t = ws.db.teams()[0]
    ws.db.save_team({"id": t["id"], "api_id": 211})
    tab.refresh(t["id"])
    assert tab.update_btn.isEnabled()


def test_production_panel_comes_from_match(env):
    from broadsport.core.settings import load_settings

    ws = _ws(load_settings())
    ws.prep.teams._examples()
    ws.prep._new()
    uid = ws.prep.uid if hasattr(ws.prep, "uid") else None
    plans = ws.db.plans()
    uid = uid or plans[-1]["uid"]
    row = ws.db.get_match(uid)
    setup = dict(row["setup"] or {}, referee="Árbitro Teste", commentator1="Com Um", competition="Liga X",
                 round="J1")
    ws.db.update_plan(uid, setup, row.get("home_id"), row.get("away_id"))
    live = ws.live
    assert live.load(uid)
    pp = live.production
    assert pp.referee.text() == "Árbitro Teste" and pp.c1.text() == "Com Um"
    assert pp.line2.text().startswith("Liga X · J1")
    assert live.mgr.get("referee").data["role"] == "Árbitro"     # nada de "árbitro de cadeira"
    pp.c2.setText("Com Dois")
    pp._changed()
    assert ws.db.get_match(uid)["setup"]["commentator2"] == "Com Dois"


def test_lineup_buttons_in_graphics_column(env):
    from broadsport.core.settings import load_settings

    ws = _ws(load_settings())
    ws.prep.teams._examples()
    ws.prep._new()
    uid = ws.db.plans()[-1]["uid"]
    t = ws.db.teams()
    ws.db.update_plan(uid, ws.db.get_match(uid)["setup"], t[0]["id"], t[1]["id"])
    live = ws.live
    assert live.load(uid)
    assert live.lineup_home_btn.text().startswith("Onze / esquema — ")
    live.lineup_away_btn.click()
    ov = live.mgr.get("lineup")
    assert ov.is_on and ov.data.get("team_side") == 1
    live.lineup_away_btn.click()
    assert not ov.is_on
