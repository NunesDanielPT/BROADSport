"""Futebol: equipas e jogadores na base, exemplos, jogos preparados."""

import pytest


@pytest.fixture()
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("BROADSPORT_DATA", str(tmp_path))
    from broadsport.sports.football.data.database import FootballDatabase

    return FootballDatabase(tmp_path / "f.sqlite")


def test_examples_and_lineup(db):
    pytest.importorskip("PySide6.QtGui")
    from broadsport.sports.football.data.database import lineup_entry
    from broadsport.sports.football.data.samples import create_examples

    ids = create_examples(db)
    assert len(ids) == 2 and create_examples(db) == ids           # não duplica
    t = db.get_team(ids[0])
    assert t["short_name"] == "AEX" and t["logo"].endswith(".png")
    squad = db.players(ids[0])
    assert len(squad) == 22 and squad[0]["position"] == "GR"
    e = lineup_entry(squad[0])
    assert e["number"] == 1 and e["short"]
    assert db.competition_logo("Liga Exemplo")


def test_plans(db):
    a = db.save_team({"name": "A", "short_name": "AAA"})
    b = db.save_team({"name": "B", "short_name": "BBB"})
    uid = db.create_plan({"competition": "Taça", "round": "Final"}, a, b)
    db.update_plan(uid, {"competition": "Taça", "round": "Final", "stadium": "Jamor"}, a, b)
    p = db.plans()[0]
    assert p["home_short"] == "AAA" and p["setup"]["stadium"] == "Jamor"
    db.save_match(uid, {"events": []}, "2-1", 0, "finished")
    assert db.plans() == [] and db.head_to_head(a, b) == (1, 0, 0)
    db.reset_match(uid)
    assert db.get_match(uid)["status"] == "prepared"
