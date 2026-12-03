"""API-Football: importar e atualizar plantel (respostas simuladas — sem internet)."""

from datetime import date

import pytest

from broadsport.sports.football.data import apifootball as af
from broadsport.sports.football.data.database import FootballDatabase


class FakeApi(af.ApiFootball):
    def __init__(self, squad):
        super().__init__("chave-de-teste")
        self.squad_rows = squad
        self.calls = []

    def get(self, endpoint, **params):
        self.calls.append((endpoint, params))
        if endpoint != "status":
            self.used += 1
        if endpoint == "teams":
            return {"response": [{"team": {"id": 99, "name": "Clube Teste", "code": "CTE", "country": "Portugal",
                                           "founded": 1950, "logo": ""},
                                  "venue": {"name": "Estádio Teste", "city": "Vila"}}]}
        if endpoint == "players/squads":
            return {"response": [{"team": {"id": 99}, "players": self.squad_rows}]}
        if endpoint == "players":
            return {"paging": {"current": 1, "total": 1}, "response": [
                {"player": {"id": 1, "firstname": "João", "lastname": "Guarda", "nationality": "Portugal",
                            "birth": {"date": "1999-05-01"}, "height": "190 cm", "weight": "85 kg"}}]}
        if endpoint == "coachs":
            return {"response": [{"name": "A. Mister", "firstname": "António", "lastname": "Mister", "photo": "",
                                  "career": [{"team": {"id": 99}, "start": "2024-07-01", "end": None}]}]}
        if endpoint == "status":
            return {"response": {"account": {"firstname": "Daniel", "lastname": "N"},
                                 "subscription": {"plan": "Free", "end": "2027-01-01T00:00:00+00:00", "active": True},
                                 "requests": {"current": 3, "limit_day": 100}}}
        raise AssertionError(endpoint)


SQUAD = [{"id": 1, "name": "J. Guarda", "age": 27, "number": 1, "position": "Goalkeeper", "photo": ""},
         {"id": 2, "name": "P. Defesa", "age": 24, "number": 4, "position": "Defender", "photo": ""},
         {"id": 3, "name": "R. Ponta", "age": 30, "number": 9, "position": "Attacker", "photo": ""}]


@pytest.fixture
def db(tmp_path):
    return FootballDatabase(tmp_path / "f.sqlite")


def test_season():
    assert af.current_season(date(2026, 12, 3)) == 2026
    assert af.current_season(date(2027, 3, 1)) == 2026
    assert af.current_season(date(2027, 7, 1)) == 2027


def test_import_and_refresh(db):
    api = FakeApi(list(SQUAD))
    rep = af.import_team(db, api, 99, season=2026, download=lambda _u: "")
    assert rep["added"] == 3 and rep["updated"] == 0
    team = db.get_team(rep["team_id"])
    assert team["name"] == "Clube Teste" and team["short_name"] == "CTE" and team["api_id"] == 99
    assert team["coach"] == "António Mister" and team["stadium"] == "Estádio Teste"
    players = {p["api_id"]: p for p in db.players(team["id"])}
    gk = players[1]
    assert gk["position"] == "GR" and gk["first_name"] == "João" and gk["last_name"] == "Guarda"
    assert gk["height_cm"] == 190 and gk["weight_kg"] == 85 and gk["birth_date"] == "1999-05-01"
    assert players[3]["position"] == "AVA" and players[3]["last_name"] == "Ponta"

    # o operador muda o nome na camisola; o n.º 4 sai, entra o n.º 10, o 9 muda de número
    db.save_player({"id": players[3]["id"], "short_name": "RPONTA"})
    api.squad_rows = [SQUAD[0], dict(SQUAD[2], number=11),
                      {"id": 5, "name": "N. Novo", "age": 19, "number": 10, "position": "Midfielder", "photo": ""}]
    rep = af.import_team(db, api, 99, season=2026, download=lambda _u: "")
    assert (rep["added"], rep["updated"], rep["left"]) == (1, 2, 1)
    players = {p["api_id"]: p for p in db.players(team["id"])}
    assert len(db.teams()) == 1
    assert players[2]["active"] == 0                       # saiu: guardado, fora do plantel
    assert players[3]["number"] == 11 and players[3]["short_name"] == "RPONTA"
    assert players[5]["position"] == "MED"


def test_status_and_errors():
    st = FakeApi([]).status()
    assert st["plan"] == "Free" and st["used"] == 3 and st["limit"] == 100 and st["end"] == "2027-01-01"
    with pytest.raises(af.ApiError):
        af.ApiFootball("").get("teams")

    class Bad(af.ApiFootball):
        def get(self, endpoint, **p):
            return super().get(endpoint, **p)
    import io
    import json
    import urllib.request

    def fake_open(req, timeout=0):
        return io.BytesIO(json.dumps({"errors": {"token": "Error/Missing application key."},
                                      "response": []}).encode())
    orig = urllib.request.urlopen
    urllib.request.urlopen = fake_open
    try:
        with pytest.raises(af.ApiError, match="chave"):
            Bad("x").search_teams("Benfica")
    finally:
        urllib.request.urlopen = orig
