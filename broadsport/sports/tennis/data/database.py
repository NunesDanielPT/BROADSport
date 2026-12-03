"""Base de dados do ténis: jogadores (com skills), torneios e encontros.

Ficheiro: %APPDATA%\\BROADSport\\bases-de-dados\\tennis.sqlite

Para acrescentar um campo ao jogador:
  1. acrescente a coluna em SCHEMA (para bases novas);
  2. acrescente `self.add_column_if_missing("players", "campo", "TEXT")` em migrate() (bases antigas);
  3. acrescente o campo em PLAYER_FIELDS para aparecer no formulário.
"""

from __future__ import annotations

from pathlib import Path

import json
from datetime import date, datetime
from typing import Any

from broadsport.core.database import SportDatabase

SCHEMA = """
CREATE TABLE IF NOT EXISTS players (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name      TEXT NOT NULL DEFAULT '',
    last_name       TEXT NOT NULL DEFAULT '',
    short_name      TEXT DEFAULT '',          -- nome curto no marcador (ex.: SINNER)
    country_code    TEXT DEFAULT '',          -- código de 3 letras (POR, ITA, ESP...)
    nationality     TEXT DEFAULT '',          -- nome do país como vem da ATP (Portugal, Spain...)
    birth_date      TEXT DEFAULT '',          -- AAAA-MM-DD
    birth_place     TEXT DEFAULT '',
    height_cm       INTEGER,
    weight_kg       INTEGER,
    plays           TEXT DEFAULT '',          -- Destro / Canhoto
    backhand        TEXT DEFAULT '',          -- Uma mão / Duas mãos
    turned_pro      INTEGER,
    ranking         INTEGER,
    ranking_points  INTEGER,
    career_high     INTEGER,
    titles          INTEGER,
    coach           TEXT DEFAULT '',
    photo_path      TEXT DEFAULT '',
    atp_id          TEXT DEFAULT '',          -- id do site ATP (ex.: s0ag)
    tour            TEXT DEFAULT 'ATP',       -- ATP / WTA / ITF / Padel / Clube
    skills          TEXT DEFAULT '{}',        -- JSON livre: {"estilo": "Agressivo do fundo", "superficie": "Terra"}
    notes           TEXT DEFAULT '',
    updated_at      TEXT DEFAULT ''
);
CREATE UNIQUE INDEX IF NOT EXISTS ix_players_atp ON players(atp_id) WHERE atp_id <> '';
CREATE INDEX IF NOT EXISTS ix_players_name ON players(last_name, first_name);

CREATE TABLE IF NOT EXISTS tournaments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    city        TEXT DEFAULT '',
    surface     TEXT DEFAULT '',            -- Terra batida / Piso duro / Relva / Indoor
    category    TEXT DEFAULT '',            -- Grand Slam, ATP 1000, Challenger...
    year        INTEGER,
    logo_path   TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS matches (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    uid             TEXT UNIQUE,            -- identificador para importar sem duplicar
    played_at       TEXT DEFAULT '',
    tournament_id   INTEGER REFERENCES tournaments(id),
    round           TEXT DEFAULT '',
    court           TEXT DEFAULT '',
    player_a_id     INTEGER REFERENCES players(id),
    player_b_id     INTEGER REFERENCES players(id),
    data            TEXT DEFAULT '{}',      -- formato + lista de pontos (TennisMatch.to_dict)
    tracking        TEXT DEFAULT '{}',      -- distâncias e mapas de calor
    score_line      TEXT DEFAULT '',
    winner          INTEGER,
    finished        INTEGER DEFAULT 0,
    status          TEXT DEFAULT 'finished', -- prepared (preparado) | live (a decorrer) | finished (terminado)
    setup           TEXT DEFAULT '{}',      -- preparação: formato, quem serve, cabeças de série, árbitro, comentadores...
    sort_order      INTEGER DEFAULT 0       -- ordem na lista de jogos preparados
);
"""

# Campos mostrados no formulário do jogador: (coluna, rótulo, tipo)
PLAYER_FIELDS: list[tuple[str, str, str]] = [
    ("first_name", "Nome próprio", "text"),
    ("last_name", "Apelido", "text"),
    ("short_name", "Nome no marcador", "text"),
    ("country_code", "País (3 letras)", "text"),
    ("nationality", "País (nome)", "text"),
    ("birth_date", "Data de nascimento (AAAA-MM-DD)", "text"),
    ("birth_place", "Naturalidade", "text"),
    ("height_cm", "Altura (cm)", "int"),
    ("weight_kg", "Peso (kg)", "int"),
    ("plays", "Mão", "text"),
    ("backhand", "Esquerda", "text"),
    ("turned_pro", "Profissional desde", "int"),
    ("ranking", "Ranking", "int"),
    ("ranking_points", "Pontos ranking", "int"),
    ("career_high", "Melhor ranking", "int"),
    ("titles", "Títulos", "int"),
    ("coach", "Treinador", "text"),
    ("tour", "Circuito", "text"),
    ("atp_id", "ID ATP", "text"),
    ("photo_path", "Fotografia", "file"),
    ("notes", "Notas", "multiline"),
]


class TennisDatabase(SportDatabase):
    SPORT_ID = "tennis"
    SCHEMA = SCHEMA
    TABLES = {
        "players": ("atp_id",),
        "tournaments": ("name", "year"),
        "matches": ("uid",),
    }

    def __init__(self, path=None, sport_id: str = "tennis"):
        # o padel reutiliza esta base mas num ficheiro próprio
        self.SPORT_ID = sport_id
        super().__init__(path)

    def migrate(self) -> None:
        # colunas acrescentadas em versões novas (bases criadas antes ficam atualizadas)
        self.add_column_if_missing("players", "nationality", "TEXT DEFAULT ''")
        self.add_column_if_missing("matches", "status", "TEXT DEFAULT 'finished'")
        self.add_column_if_missing("matches", "setup", "TEXT DEFAULT '{}'")
        self.add_column_if_missing("matches", "sort_order", "INTEGER DEFAULT 0")
        self.add_column_if_missing("tournaments", "logo", "TEXT DEFAULT ''")

    def _merge_rows(self, table, keys, rows):
        if table == "players":
            # com ID ATP funde pelo ID; sem ID funde pelo nome completo (para não duplicar)
            with_id = [r for r in rows if r.get("atp_id")]
            without = [r for r in rows if not r.get("atp_id")]
            return (super()._merge_rows(table, ("atp_id",), with_id)
                    + super()._merge_rows(table, ("first_name", "last_name"), without))
        return super()._merge_rows(table, keys, rows)

    # -- jogadores -------------------------------------------------------------
    def search_players(self, text: str, limit: int = 20) -> list[dict]:
        like = f"%{text.strip()}%"
        return self.query(
            """SELECT * FROM players
               WHERE first_name LIKE ? OR last_name LIKE ? OR (first_name || ' ' || last_name) LIKE ?
                     OR short_name LIKE ?
               ORDER BY COALESCE(ranking, 99999), last_name LIMIT ?""",
            (like, like, like, like, limit),
        )

    def get_player(self, player_id: int) -> dict | None:
        rows = self.query("SELECT * FROM players WHERE id = ?", (player_id,))
        return rows[0] if rows else None

    def save_player(self, data: dict[str, Any]) -> int:
        data = dict(data)
        data["updated_at"] = datetime.now().isoformat(timespec="seconds")
        if isinstance(data.get("skills"), dict):
            data["skills"] = json.dumps(data["skills"], ensure_ascii=False)
        cols = {r["name"] for r in self.query("PRAGMA table_info(players)")}
        data = {k: v for k, v in data.items() if k in cols}
        pid = data.pop("id", None)
        if not pid and data.get("atp_id"):
            found = self.query("SELECT id FROM players WHERE atp_id = ?", (data["atp_id"],))
            pid = found[0]["id"] if found else None
        if pid:
            sets = ", ".join(f"{k} = ?" for k in data)
            self.execute(f"UPDATE players SET {sets} WHERE id = ?", [*data.values(), pid])
            return int(pid)
        names = ", ".join(data)
        marks = ", ".join("?" for _ in data)
        return int(self.execute(f"INSERT INTO players ({names}) VALUES ({marks})", list(data.values())))

    def delete_player(self, player_id: int) -> None:
        self.execute("DELETE FROM players WHERE id = ?", (player_id,))

    def all_players(self) -> list[dict]:
        return self.query("SELECT * FROM players ORDER BY COALESCE(ranking, 99999), last_name")

    # -- encontros ---------------------------------------------------------------
    def save_match(self, uid: str, match_data: dict, *, player_a_id=None, player_b_id=None,
                   tournament_id=None, round_name="", court="", tracking=None, score_line="",
                   winner=None, finished=False, status: str | None = None) -> int:
        """Grava o andamento do jogo (pontos, tracking, resultado). Não mexe na preparação (setup/ordem)."""
        status = status or ("finished" if finished else "live")
        payload = (datetime.now().isoformat(timespec="seconds"), tournament_id, round_name, court,
                   player_a_id, player_b_id, json.dumps(match_data), json.dumps(tracking or {}),
                   score_line, winner, int(finished), status)
        existing = self.query("SELECT id FROM matches WHERE uid = ?", (uid,))
        if existing:
            self.execute(
                """UPDATE matches SET played_at=?, tournament_id=?, round=?, court=?, player_a_id=?, player_b_id=?,
                   data=?, tracking=?, score_line=?, winner=?, finished=?, status=? WHERE uid=?""",
                (*payload, uid),
            )
            return existing[0]["id"]
        return self.execute(
            """INSERT INTO matches (played_at, tournament_id, round, court, player_a_id, player_b_id, data,
               tracking, score_line, winner, finished, status, uid) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (*payload, uid),
        )

    # -- jogos preparados ----------------------------------------------------------
    def create_plan(self, setup: dict | None = None, player_a_id=None, player_b_id=None) -> str:
        """Novo jogo preparado (ainda sem pontos). Devolve o uid."""
        import uuid

        uid = uuid.uuid4().hex
        order = (self.query("SELECT COALESCE(MAX(sort_order), 0) + 1 AS n FROM matches")[0]["n"])
        self.execute(
            """INSERT INTO matches (uid, played_at, player_a_id, player_b_id, setup, status, sort_order, finished)
               VALUES (?, ?, ?, ?, ?, 'prepared', ?, 0)""",
            (uid, datetime.now().isoformat(timespec="seconds"), player_a_id, player_b_id,
             json.dumps(setup or {}, ensure_ascii=False), order))
        return uid

    def update_plan(self, uid: str, setup: dict, player_a_id=None, player_b_id=None) -> None:
        t_id = self.save_tournament(setup["tournament"]) if setup.get("tournament") else None
        self.execute(
            """UPDATE matches SET setup=?, player_a_id=?, player_b_id=?, tournament_id=?, round=?, court=?
               WHERE uid=?""",
            (json.dumps(setup, ensure_ascii=False), player_a_id, player_b_id, t_id, setup.get("round", ""),
             setup.get("court", ""), uid))

    def get_match(self, uid: str) -> dict | None:
        rows = self.query("SELECT * FROM matches WHERE uid = ?", (uid,))
        if not rows:
            return None
        row = rows[0]
        for key in ("setup", "data", "tracking"):
            try:
                row[key] = json.loads(row.get(key) or "{}")
            except ValueError:
                row[key] = {}
        return row

    def plans(self, include_finished: bool = False) -> list[dict]:
        """Jogos preparados / a decorrer (e terminados, se pedido), pela ordem de jogo."""
        where = "" if include_finished else "WHERE m.status IN ('prepared', 'live')"
        rows = self.query(
            f"""SELECT m.uid, m.status, m.setup, m.score_line, m.sort_order, m.winner,
                      pa.first_name || ' ' || pa.last_name AS player_a, pa.short_name AS short_a,
                      pb.first_name || ' ' || pb.last_name AS player_b, pb.short_name AS short_b
               FROM matches m
               LEFT JOIN players pa ON pa.id = m.player_a_id
               LEFT JOIN players pb ON pb.id = m.player_b_id
               {where}
               ORDER BY CASE m.status WHEN 'live' THEN 0 WHEN 'prepared' THEN 1 ELSE 2 END, m.sort_order, m.id""")
        for r in rows:
            try:
                r["setup"] = json.loads(r.get("setup") or "{}")
            except ValueError:
                r["setup"] = {}
        return rows

    def reset_match(self, uid: str) -> None:
        """Recomeçar um jogo: apaga pontos, tracking e resultado; fica preparado (a preparação mantém-se)."""
        self.execute("""UPDATE matches SET data='{}', tracking='{}', score_line='', winner=NULL, finished=0,
                        status='prepared' WHERE uid=?""", (uid,))

    def set_status(self, uid: str, status: str) -> None:
        self.execute("UPDATE matches SET status=?, finished=? WHERE uid=?", (status, int(status == "finished"), uid))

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
        return self.create_plan(src["setup"], src.get("player_a_id"), src.get("player_b_id"))

    def delete_match(self, uid: str) -> None:
        self.execute("DELETE FROM matches WHERE uid = ?", (uid,))

    def recent_matches(self, limit: int = 50) -> list[dict]:
        return self.query(
            """SELECT m.*, pa.first_name || ' ' || pa.last_name AS player_a, pb.first_name || ' ' || pb.last_name AS player_b,
                      t.name AS tournament
               FROM matches m
               LEFT JOIN players pa ON pa.id = m.player_a_id
               LEFT JOIN players pb ON pb.id = m.player_b_id
               LEFT JOIN tournaments t ON t.id = m.tournament_id
               ORDER BY m.played_at DESC LIMIT ?""",
            (limit,),
        )

    def head_to_head(self, a_id: int, b_id: int) -> tuple[int, int]:
        rows = self.query(
            """SELECT player_a_id, winner FROM matches WHERE finished = 1 AND winner IS NOT NULL AND
               ((player_a_id = ? AND player_b_id = ?) OR (player_a_id = ? AND player_b_id = ?))""",
            (a_id, b_id, b_id, a_id),
        )
        wa = sum(1 for r in rows if (r["winner"] == 0) == (r["player_a_id"] == a_id))
        return wa, len(rows) - wa

    # -- torneios ------------------------------------------------------------------
    def tournaments(self) -> list[dict]:
        return self.query("SELECT * FROM tournaments ORDER BY year DESC, name")

    def save_tournament(self, name: str, **kw) -> int:
        found = self.query("SELECT id FROM tournaments WHERE name = ? AND COALESCE(year,0) = COALESCE(?,0)",
                           (name, kw.get("year")))
        if found:
            return found[0]["id"]
        cols = ["name", *kw.keys()]
        return self.execute(f"INSERT INTO tournaments ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})",
                            [name, *kw.values()])


    # -- logótipo do evento (ex.: OPEN BELÉM) ----------------------------------------
    def tournament_logo(self, name: str) -> str:
        if not name:
            return ""
        rows = self.query("SELECT logo FROM tournaments WHERE name = ? AND COALESCE(logo, '') != '' "
                          "ORDER BY id DESC LIMIT 1", (name,))
        logo = rows[0]["logo"] if rows else ""
        return logo if logo and Path(logo).exists() else ""

    def set_tournament_logo(self, name: str, source: str) -> str:
        """Copia a imagem para a pasta de dados (logotipos/) e liga-a ao torneio. '' tira o logótipo."""
        if not name:
            return ""
        dest = ""
        if source:
            import shutil

            from broadsport.core.paths import data_dir

            folder = data_dir() / "logotipos"
            folder.mkdir(parents=True, exist_ok=True)
            safe = "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-") or "evento"
            dest = str(folder / f"{safe}{Path(source).suffix.lower() or '.png'}")
            if Path(source).resolve() != Path(dest).resolve():
                shutil.copyfile(source, dest)
        t_id = self.save_tournament(name)
        self.execute("UPDATE tournaments SET logo = ? WHERE name = ?", (dest, name))
        return dest if t_id else ""


def player_display_name(p: dict | None) -> str:
    if not p:
        return ""
    return f"{p.get('first_name', '')} {p.get('last_name', '')}".strip()


def player_short(p: dict | None) -> str:
    if not p:
        return ""
    if p.get("short_name"):
        return p["short_name"]
    return (p.get("last_name") or p.get("first_name") or "").upper()


def age_from(birth: str | None) -> int | None:
    try:
        d = date.fromisoformat((birth or "")[:10])
    except ValueError:
        return None
    today = date.today()
    return today.year - d.year - ((today.month, today.day) < (d.month, d.day))
