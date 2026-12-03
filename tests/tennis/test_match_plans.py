"""Jogos preparados com antecedência: criar, ordenar, passar a live, gravar pontos, terminar."""

from broadsport.sports.tennis.data.database import TennisDatabase
from broadsport.sports.tennis.engine.scoring import A, TennisMatch


def test_plans_lifecycle(tmp_path):
    db = TennisDatabase(tmp_path / "t.sqlite")
    a = db.save_player({"first_name": "Nuno", "last_name": "Borges"})
    b = db.save_player({"first_name": "Carlos", "last_name": "Alcaraz"})
    u1 = db.create_plan({"preset": "atp_bo3", "tournament": "Estoril Open", "round": "Final"}, a, b)
    u2 = db.create_plan({"preset": "one_set", "court": "Campo 2"})
    u3 = db.duplicate_plan(u1)
    assert [p["uid"] for p in db.plans()] == [u1, u2, u3]
    db.move_plan(u3, -2)
    assert [p["uid"] for p in db.plans()] == [u3, u1, u2]

    db.update_plan(u2, {"preset": "one_set", "court": "Campo 3", "referee": "Carlos Ramos"}, a, None)
    m2 = db.get_match(u2)
    assert m2["setup"]["referee"] == "Carlos Ramos" and m2["court"] == "Campo 3" and m2["player_a_id"] == a

    # a decorrer: aparece primeiro e os pontos ficam gravados sem perder a preparação
    db.set_status(u1, "live")
    m = TennisMatch()
    m.add_point(A)
    db.save_match(u1, m.to_dict(), player_a_id=a, player_b_id=b, score_line=m.score_line(), status="live")
    assert db.plans()[0]["uid"] == u1 and db.plans()[0]["status"] == "live"
    back = db.get_match(u1)
    assert back["setup"]["tournament"] == "Estoril Open"
    assert TennisMatch.from_dict(back["data"]).point_labels() == ("15", "0")

    # terminado: sai da lista de preparados
    db.set_status(u1, "finished")
    assert u1 not in [p["uid"] for p in db.plans()]
    assert u1 in [p["uid"] for p in db.plans(include_finished=True)]
    db.delete_match(u2)
    assert db.get_match(u2) is None


def test_old_database_gets_new_columns(tmp_path):
    import sqlite3

    path = tmp_path / "old.sqlite"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE matches (id INTEGER PRIMARY KEY AUTOINCREMENT, uid TEXT UNIQUE, played_at TEXT, "
                "tournament_id INTEGER, round TEXT, court TEXT, player_a_id INTEGER, player_b_id INTEGER, data TEXT, "
                "tracking TEXT, score_line TEXT, winner INTEGER, finished INTEGER DEFAULT 0)")
    con.execute("INSERT INTO matches (uid, finished) VALUES ('velho', 1)")
    con.commit()
    con.close()
    db = TennisDatabase(path)
    assert db.get_match("velho")["status"] == "finished"
    assert db.plans() == []
