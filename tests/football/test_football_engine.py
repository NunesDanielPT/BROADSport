"""Futebol: resultado, cartões, substituições, penáltis, relógio e recuperação."""

from broadsport.sports.football.engine.match import AWAY, HOME, FootballMatch
from broadsport.sports.football.engine.rules import PRESETS
from broadsport.sports.football.engine.external import parse_line


def squad(prefix, n=11, start=1):
    return [{"id": f"{prefix}{i}", "number": i, "name": f"{prefix} Jogador {i}", "short": f"{prefix}{i}"}
            for i in range(start, start + n)]


def make(preset="liga"):
    m = FootballMatch(PRESETS[preset])
    m.lineups[HOME].update(starting=squad("C"), bench=squad("C", 9, 12))
    m.lineups[AWAY].update(starting=squad("F"), bench=squad("F", 9, 12))
    m.clock.start()
    return m


def test_score_scorers_and_own_goal():
    m = make()
    p9 = m.lineups[HOME]["starting"][8]
    m.add("goal", HOME, p9)
    m.add("penalty_goal", HOME, p9)
    m.add("own_goal", AWAY, m.lineups[AWAY]["starting"][3])
    assert m.score() == (3, 0)
    sc = m.scorers(HOME)
    assert sc[0].startswith("C9 1', 1' (g.p.)") and "(a.g.)" in sc[1]
    m.undo()
    assert m.score() == (2, 0)
    m.restore(len(m.events) - 1)
    assert m.score() == (3, 0)


def test_second_yellow_is_red_and_player_leaves():
    m = make()
    p = m.lineups[AWAY]["starting"][5]
    m.add("yellow", AWAY, p)
    ev = m.add("yellow", AWAY, p)
    assert ev.kind == "second_yellow" and m.is_sent_off(AWAY, p) and m.red_cards(AWAY) == 1
    assert len(m.on_pitch(AWAY)) == 10
    try:
        m.add("foul", AWAY, p)
        raise AssertionError("expulso não pode")
    except ValueError:
        pass


def test_substitution_limits_and_windows():
    m = make()
    st, bench = m.lineups[HOME]["starting"], m.lineups[HOME]["bench"]
    m.clock.set_elapsed(60 * 10)
    m.add("sub", HOME, st[10], bench[0])
    m.add("sub", HOME, st[9], bench[1])          # mesma paragem: mesma janela
    assert m.sub_windows_used(HOME) == 1 and len(m.on_pitch(HOME)) == 11
    try:
        m.add("sub", HOME, bench[0], st[10])     # quem saiu não volta
        raise AssertionError
    except ValueError:
        pass
    m.clock.set_elapsed(60 * 20)
    m.add("sub", HOME, st[8], bench[2])
    m.clock.set_elapsed(60 * 30)
    m.add("sub", HOME, st[7], bench[3])
    m.clock.set_elapsed(60 * 40)
    try:
        m.add("sub", HOME, st[6], bench[4])      # 4.ª janela: não
        raise AssertionError
    except ValueError as exc:
        assert "paragens" in str(exc)
    m.clock.end_period()
    m.add("sub", HOME, st[6], bench[4])          # no intervalo pode (5.ª substituição)
    try:
        m.add("sub", HOME, st[5], bench[5])      # 6.ª: não
        raise AssertionError
    except ValueError as exc:
        assert "5 substituições" in str(exc)


def test_shootout_early_decision_and_sudden_death():
    m = make("uefa_ko")
    for home, away in ((1, 0), (1, 0), (1, 0)):
        m.add("shootout_goal" if home else "shootout_miss", HOME)
        m.add("shootout_goal" if away else "shootout_miss", AWAY)
    assert m.shootout_winner() == HOME           # 3-0 com 2 por marcar: decidido
    m2 = make("uefa_ko")
    for _ in range(5):
        m2.add("shootout_goal", HOME)
        m2.add("shootout_goal", AWAY)
    assert m2.shootout_winner() is None
    m2.add("shootout_goal", HOME)
    m2.add("shootout_miss", AWAY)
    assert m2.shootout_winner() == HOME


def test_clock_labels_and_recovery():
    m = make()
    m.clock.set_elapsed(45 * 60 + 130)
    assert m.clock.display() == ("45:00", "+2:10") and m.clock.minute_label() == "45+3'"
    m.clock.next_period()
    m.clock.start()
    m.clock.set_elapsed(60 * 12 + 5)
    assert m.clock.display()[0] == "57:05" and m.clock.minute_label() == "58'"
    d = m.to_dict()
    d["clock"]["saved_at"] -= 30                  # o programa esteve 30 s em baixo com o relógio a andar
    back = FootballMatch.from_dict(d)
    assert back.clock.running and 60 * 12 + 34 < back.clock.elapsed() < 60 * 12 + 37


def test_external_clock_parser():
    assert parse_line("12:34") == {"seconds": 754, "period": None, "running": None}
    assert parse_line("47:12 2")["period"] == 2
    assert parse_line('{"time": "90:00", "period": 2, "running": false}')["running"] is False
    assert parse_line("lixo") is None
