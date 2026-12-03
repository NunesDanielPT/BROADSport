from broadsport.sports._shared.team.clock import GameClock, TeamMatch
from broadsport.sports._shared.team.clock import TeamSportRules
from broadsport.sports.futsal import RULES as FUTSAL

FOOTBALL = TeamSportRules("Futebol", periods=2, period_minutes=45, extra_time_minutes=15)   # motor partilhado (futsal)


def test_football_clock_second_half_and_stoppage():
    c = GameClock(FOOTBALL)
    c.set_elapsed(30 * 60)
    assert c.display() == ("30:00", "")
    assert c.minute_label() == "31'"
    c.set_elapsed(46 * 60 + 13)
    assert c.display() == ("45:00", "+1:13")
    assert c.minute_label() == "45+2'"
    c.next_period()
    c.set_elapsed(5)
    assert c.display() == ("45:05", "")


def test_score_and_fouls():
    m = TeamMatch(FUTSAL)
    m.add_event("goal", 0, "Ricardinho")
    m.add_event("own_goal", 0)
    m.add_event("penalty_goal", 1)
    assert m.score() == (1, 2)
    for _ in range(3):
        m.add_event("foul", 1)
    assert m.fouls(1) == 3
    m.clock.next_period()
    assert m.fouls(1) == 0
    m.undo()
    assert len(m.events) == 5
