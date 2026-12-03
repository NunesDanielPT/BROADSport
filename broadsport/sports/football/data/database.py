"""Base de dados do futebol: competições, equipas, jogadores e jogos.

Ficheiro: %APPDATA%\\BROADSport\\bases-de-dados\\football.sqlite

  competições  nome, época, logótipo
  equipas      nome, nome curto (3 letras no marcador), cores, logótipo, treinador, estádio
  jogadores    equipa, número, nome, nome na camisola, posição, nacionalidade, nascimento,
               altura, pé, foto, capitão
  jogos        preparação (onzes, esquema, árbitros…) e o jogo (eventos, relógio)

Para acrescentar um campo: coluna em SCHEMA + add_column_if_missing() em migrate() +
o campo nos formulários (ui/teams_tab.py).
"""

from __future__ import annotations

import json
import shutil
import uuid
from datetime import date, datetime
from pathlib import Path

from broadsport.core.database import SportDatabase
from broadsport.core.paths import data_dir

POSITIONS = [("GR", "Guarda-redes"), ("DEF", "Defesa"), ("MED", "Médio"), ("AVA", "Avançado")]

SCHEMA = """
CREATE TABLE IF NOT EXISTS competitions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    season      TEXT DEFAULT '',
    logo        TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS teams (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    short_name  TEXT DEFAULT '',          -- 3 letras no marcador (ex.: SLB, FCP, SCP)
    city        TEXT DEFAULT '',
    stadium     TEXT DEFAULT '',
    founded     INTEGER,
    color1      TEXT DEFAULT '#C8102E',   -- cor principal (camisola)
    color2      TEXT DEFAULT '#FFFFFF',   -- cor secundária
    logo        TEXT DEFAULT '',
    coach       TEXT DEFAULT '',
    coach_photo TEXT DEFAULT '',
    country_code TEXT DEFAULT '',
    notes       TEXT DEFAULT '',
    updated_at  TEXT DEFAULT '',
    api_id      INTEGER                   -- id na API-Football (importar / atualizar plantel)
);
CREATE TABLE IF NOT EXISTS players (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    team_id     INTEGER REFERENCES teams(id) ON DELETE CASCADE,
    number      INTEGER,
    first_name  TEXT DEFAULT '',
    last_name   TEXT DEFAULT '',
    short_name  TEXT DEFAULT '',          -- nome na camisola / no grafismo
    position    TEXT DEFAULT 'MED',       -- GR / DEF / MED / AVA
    role        TEXT DEFAULT '',          -- posição detalhada (ex.: Lateral direito, Ponta de lança)
    country_code TEXT DEFAULT '',
    nationality TEXT DEFAULT '',
    birth_date  TEXT DEFAULT '',
    height_cm   INTEGER,
    weight_kg   INTEGER,
    foot        TEXT DEFAULT '',          -- Direito / Esquerdo / Ambos
    photo_path  TEXT DEFAULT '',
    captain     INTEGER DEFAULT 0,
    active      INTEGER DEFAULT 1,
    notes       TEXT DEFAULT '',
    api_id      INTEGER
);
CREATE TABLE IF NOT EXISTS matches (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    uid         TEXT UNIQUE,
    played_at   TEXT,
    competition TEXT DEFAULT '',
    round       TEXT DEFAULT '',
    stadium     TEXT DEFAULT '',
    home_id     INTEGER REFERENCES teams(id),
    away_id     INTEGER REFERENCES teams(id),
    setup       TEXT DEFAULT '{}',
    data        TEXT DEFAULT '{}',
    score_line  TEXT DEFAULT '',
    winner      INTEGER,
    status      TEXT DEFAULT 'prepared',  -- prepared | live | finished
    sort_order  INTEGER DEFAULT 0
);
"""


def player_label(p: dict | None) -> str:
    if not p:
        return ""
    return p.get("short_name") or p.get("last_name") or p.get("first_name") or ""


def player_full(p: dict | None) -> str:
    if not p:
        return ""
    return f"{p.get('first_name', '')} {p.get('last_name', '')}".strip() or p.get("short_name", "")


def age_from(birth: str | None) -> int | None:
    try:
        b = date.fromisoformat((birth or "")[:10])
    except ValueError:
        return None
    t = date.today()
    return t.year - b.year - ((t.month, t.day) < (b.month, b.day))


def lineup_entry(p: dict) -> dict:
    """O que um jogo guarda de cada jogador (cópia: o grafismo não muda se a ficha mudar a meio)."""
    return {"id": p.get("id"), "number": p.get("number"), "name": player_full(p), "short": player_label(p),
            "pos": p.get("position", ""), "captain": bool(p.get("captain"))}


class FootballDatabase(SportDatabase):
    SCHEMA = SCHEMA
    TABLES = {"competitions": ("name",), "teams": ("name",), "players": ("team_id", "number", "last_name"),
              "matches": ("uid",)}

    def __init__(self, path=None, sport_id: str = "football"):
        self.SPORT_ID = sport_id
        super().__init__(path)

    def migrate(self) -> None:
        self.add_column_if_missing("teams", "api_id", "INTEGER")
        self.add_column_if_missing("players", "api_id", "INTEGER")
        self.add_column_if_missing("players", "weight_kg", "INTEGER")

    # -- ficheiros de imagem (logótipos, fotos) ---------------------------------------------
    def store_image(self, source: str, kind: str, name: str) -> str:
        """Copia uma imagem para a pasta de dados e devolve o caminho guardado."""
        if not source:
            return ""
        folder = data_dir() / self.SPORT_ID / kind
        folder.mkdir(parents=True, exist_ok=True)
        safe = "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-") or "img"
        dest = folder / f"{safe}{Path(source).suffix.lower() or '.png'}"
        if Path(source).resolve() != dest.resolve():
            shutil.copyfile(source, dest)
        return str(dest)

    # -- competições -----------------------------------------------------------------------------
    def competitions(self) -> list[dict]:
        return self.query("SELECT * FROM competitions ORDER BY name")

    def save_competition(self, name: str, logo: str | None = None, season: str | None = None) -> int:
        row = self.query("SELECT id FROM competitions WHERE name=?", (name,))
        if row:
            if logo is not None:
                self.execute("UPDATE competitions SET logo=? WHERE id=?", (logo, row[0]["id"]))
            if season is not None:
                self.execute("UPDATE competitions SET season=? WHERE id=?", (season, row[0]["id"]))
            return row[0]["id"]
        return self.execute("INSERT INTO competitions (name, season, logo) VALUES (?,?,?)",
                            (name, season or "", logo or ""))

    def competition_logo(self, name: str) -> str:
        r = self.query("SELECT logo FROM competitions WHERE name=?", (name or "",))
        logo = r[0]["logo"] if r else ""
        return logo if logo and Path(logo).exists() else ""

    # -- equipas ------------------------------------------------------------------------------------
    def teams(self) -> list[dict]:
        return self.query("SELECT * FROM teams ORDER BY name")

    def get_team(self, team_id) -> dict | None:
        r = self.query("SELECT * FROM teams WHERE id=?", (team_id,))
        return r[0] if r else None

    def save_team(self, data: dict) -> int:
        data = dict(data)
        data["updated_at"] = datetime.now().isoformat(timespec="seconds")
        tid = data.pop("id", None)
        cols = [c for c in data if c in self._cols("teams")]
        if tid:
            self.execute(f"UPDATE teams SET {', '.join(c + '=?' for c in cols)} WHERE id=?",
                         [data[c] for c in cols] + [tid])
            return tid
        return self.execute(f"INSERT INTO teams ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})",
                            [data[c] for c in cols])

    def delete_team(self, team_id) -> None:
        self.execute("DELETE FROM players WHERE team_id=?", (team_id,))
        self.execute("DELETE FROM teams WHERE id=?", (team_id,))

    # -- jogadores -----------------------------------------------------------------------------------
    def players(self, team_id, active_only: bool = False) -> list[dict]:
        extra = " AND active=1" if active_only else ""
        return self.query(f"SELECT * FROM players WHERE team_id=?{extra} "
                          "ORDER BY CASE position WHEN 'GR' THEN 0 WHEN 'DEF' THEN 1 WHEN 'MED' THEN 2 ELSE 3 END, "
                          "number", (team_id,))

    def get_player(self, pid) -> dict | None:
        r = self.query("SELECT * FROM players WHERE id=?", (pid,))
        return r[0] if r else None

    def save_player(self, data: dict) -> int:
        data = dict(data)
        pid = data.pop("id", None)
        cols = [c for c in data if c in self._cols("players")]
        if pid:
            self.execute(f"UPDATE players SET {', '.join(c + '=?' for c in cols)} WHERE id=?",
                         [data[c] for c in cols] + [pid])
            return pid
        return self.execute(f"INSERT INTO players ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})",
                            [data[c] for c in cols])

    def delete_player(self, pid) -> None:
        self.execute("DELETE FROM players WHERE id=?", (pid,))

    def _cols(self, table: str) -> set[str]:
        return {r["name"] for r in self.query(f"PRAGMA table_info({table})")}

    # -- jogos (preparados / a decorrer / terminados) -------------------------------------------------
    def create_plan(self, setup: dict | None = None, home_id=None, away_id=None) -> str:
        uid = uuid.uuid4().hex
        order = self.query("SELECT COALESCE(MAX(sort_order), 0) + 1 AS n FROM matches")[0]["n"]
        self.execute("""INSERT INTO matches (uid, played_at, home_id, away_id, setup, status, sort_order)
                        VALUES (?,?,?,?,?, 'prepared', ?)""",
                     (uid, datetime.now().isoformat(timespec="seconds"), home_id, away_id,
                      json.dumps(setup or {}, ensure_ascii=False), order))
        return uid

    def update_plan(self, uid: str, setup: dict, home_id=None, away_id=None) -> None:
        if setup.get("competition"):
            self.save_competition(setup["competition"])
        self.execute("""UPDATE matches SET setup=?, home_id=?, away_id=?, competition=?, round=?, stadium=?
                        WHERE uid=?""",
                     (json.dumps(setup, ensure_ascii=False), home_id, away_id, setup.get("competition", ""),
                      setup.get("round", ""), setup.get("stadium", ""), uid))

    def get_match(self, uid: str) -> dict | None:
        rows = self.query("SELECT * FROM matches WHERE uid=?", (uid,))
        if not rows:
            return None
        row = rows[0]
        for k in ("setup", "data"):
            try:
                row[k] = json.loads(row.get(k) or "{}")
            except ValueError:
                row[k] = {}
        return row

    def plans(self, include_finished: bool = False) -> list[dict]:
        where = "" if include_finished else "WHERE m.status IN ('prepared', 'live')"
        rows = self.query(
            f"""SELECT m.uid, m.status, m.setup, m.score_line, m.sort_order, m.winner,
                       h.name AS home, h.short_name AS home_short, a.name AS away, a.short_name AS away_short
                FROM matches m LEFT JOIN teams h ON h.id = m.home_id LEFT JOIN teams a ON a.id = m.away_id
                {where}
                ORDER BY CASE m.status WHEN 'live' THEN 0 WHEN 'prepared' THEN 1 ELSE 2 END, m.sort_order, m.id""")
        for r in rows:
            try:
                r["setup"] = json.loads(r.get("setup") or "{}")
            except ValueError:
                r["setup"] = {}
        return rows

    def save_match(self, uid: str, data: dict, score_line: str = "", winner=None, status: str = "live") -> None:
        self.execute("UPDATE matches SET data=?, score_line=?, winner=?, status=? WHERE uid=?",
                     (json.dumps(data, ensure_ascii=False), score_line, winner, status, uid))

    def set_status(self, uid: str, status: str) -> None:
        self.execute("UPDATE matches SET status=? WHERE uid=?", (status, uid))

    def reset_match(self, uid: str) -> None:
        self.execute("UPDATE matches SET data='{}', score_line='', winner=NULL, status='prepared' WHERE uid=?",
                     (uid,))

    def move_plan(self, uid: str, delta: int) -> None:
        rows = [r["uid"] for r in self.plans()]
        if uid not in rows:
            return
        i = rows.index(uid)
        j = max(0, min(len(rows) - 1, i + delta))
        rows.insert(j, rows.pop(i))
        for n, u in enumerate(rows, 1):
            self.execute("UPDATE matches SET sort_order=? WHERE uid=?", (n, u))

    def duplicate_plan(self, uid: str) -> str | None:
        src = self.get_match(uid)
        if not src:
            return None
        return self.create_plan(src["setup"], src.get("home_id"), src.get("away_id"))

    def delete_match(self, uid: str) -> None:
        self.execute("DELETE FROM matches WHERE uid=?", (uid,))

    def head_to_head(self, a_id, b_id) -> tuple[int, int, int]:
        """(vitórias A, empates, vitórias B) nos jogos terminados entre as duas equipas."""
        rows = self.query("""SELECT home_id, winner FROM matches WHERE status='finished' AND
                             ((home_id=? AND away_id=?) OR (home_id=? AND away_id=?))""", (a_id, b_id, b_id, a_id))
        wa = sum(1 for r in rows if r["winner"] is not None and (r["home_id"] == a_id) == (r["winner"] == 0))
        draws = sum(1 for r in rows if r["winner"] is None)
        return wa, draws, len(rows) - wa - draws
