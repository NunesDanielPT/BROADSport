"""O jogo de futebol: equipas, onzes, eventos e tudo o que se calcula a partir deles.

Tudo é uma lista de eventos (golo, cartão, substituição, falta, canto…). O resultado, os
marcadores, os cartões, quem está em campo e as estatísticas calculam-se sempre a partir da
lista — por isso apagar ou repor um evento (LOGS) acerta tudo sozinho.

Regras automáticas (Leis do Jogo):
  - 2.º amarelo ao mesmo jogador = vermelho (expulso);
  - expulso ou substituído não volta a entrar; substituições limitadas por número e janelas
    (o intervalo e o intervalo do prolongamento não contam como janela);
  - penáltis: 5 para cada lado, decide logo que já não dá para recuperar; depois morte súbita.
"""

from __future__ import annotations

import copy
import time
from dataclasses import asdict, dataclass, field

from .clock import MatchClock
from .rules import PRESETS, FootballRules

HOME, AWAY = 0, 1

KINDS = {
    "goal": "Golo", "penalty_goal": "Golo de penálti", "own_goal": "Autogolo", "penalty_miss": "Penálti falhado",
    "yellow": "Cartão amarelo", "second_yellow": "2.º amarelo (expulso)", "red": "Cartão vermelho",
    "sub": "Substituição", "foul": "Falta", "corner": "Canto", "offside": "Fora de jogo",
    "shot": "Remate", "shot_on": "Remate enquadrado", "save": "Defesa", "var": "VAR",
    "shootout_goal": "Penálti (desempate) — golo", "shootout_miss": "Penálti (desempate) — falhado",
    "period_start": "Início", "period_end": "Fim da parte",
}
GOAL_KINDS = ("goal", "penalty_goal", "own_goal")


@dataclass
class Event:
    kind: str
    team: int
    player: dict | None = None        # {id, number, name, short} (cópia, para não mudar se a ficha mudar)
    player2: dict | None = None       # assistência (golo) ou quem entra (substituição)
    minute: str = ""
    period: int = 1
    second: float = 0.0               # segundos de jogo
    detail: str = ""                  # ex.: VAR "Golo anulado", tipo de falta
    t: float = field(default_factory=time.time)
    deleted: bool = False

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "Event":
        allowed = Event.__dataclass_fields__.keys()
        return Event(**{k: v for k, v in d.items() if k in allowed})


def pdesc(p: dict | None) -> str:
    if not p:
        return ""
    return f"{p.get('number', '')} {p.get('short') or p.get('name', '')}".strip()


class FootballMatch:
    def __init__(self, rules: FootballRules | None = None):
        self.rules = rules or PRESETS["liga"]
        self.clock = MatchClock(self.rules)
        self.teams = [{"name": "CASA", "short": "CAS", "color": "#C8102E", "color2": "#FFFFFF"},
                      {"name": "FORA", "short": "FOR", "color": "#1D4ED8", "color2": "#FFFFFF"}]
        self.lineups = [{"formation": "4-3-3", "starting": [], "bench": [], "coach": ""},
                        {"formation": "4-3-3", "starting": [], "bench": [], "coach": ""}]
        self.events: list[Event] = []
        self.possession_log: list[tuple[float, int]] = []   # (segundo de jogo, equipa) quando a posse muda

    # -- eventos ------------------------------------------------------------------------
    def active(self) -> list[Event]:
        return [e for e in self.events if not e.deleted]

    def add(self, kind: str, team: int, player: dict | None = None, player2: dict | None = None,
            detail: str = "") -> Event:
        """Regista um lance. Converte o 2.º amarelo em expulsão e valida substituições/expulsos."""
        if kind == "sub":
            ok, why = self.can_substitute(team, player, player2)
            if not ok:
                raise ValueError(why)
        if player and self.is_sent_off(team, player) and kind not in ("var",):
            raise ValueError(f"{pdesc(player)} já foi expulso.")
        if kind == "yellow" and player and self.yellows(team, player) >= self.rules.yellows_for_red - 1:
            kind = "second_yellow"
        if kind == "sub" and self.clock.in_break and not detail:
            detail = "intervalo"           # no intervalo não gasta janela
        ev = Event(kind, team, _snap(player), _snap(player2), self.clock.minute_label(), self.clock.period,
                   self.clock.match_seconds(), detail)
        self.events.append(ev)
        return ev

    def undo(self) -> Event | None:
        act = self.active()
        if not act:
            return None
        act[-1].deleted = True
        return act[-1]

    def delete(self, index: int) -> None:
        self.events[index].deleted = True

    def restore(self, index: int) -> None:
        self.events[index].deleted = False

    # -- resultado ------------------------------------------------------------------------
    def score(self) -> tuple[int, int]:
        s = [0, 0]
        for e in self.active():
            if e.kind in ("goal", "penalty_goal"):
                s[e.team] += 1
            elif e.kind == "own_goal":
                s[1 - e.team] += 1
        return s[0], s[1]

    def scorers(self, team: int) -> list[str]:
        """["J. Silva 23', 67' (g.p.)", "Autogolo de X 80'"] — para o resultado ao intervalo / final."""
        by_player: dict[str, list[str]] = {}
        order: list[str] = []
        for e in self.active():
            if e.kind in ("goal", "penalty_goal") and e.team == team:
                key = (e.player or {}).get("short") or (e.player or {}).get("name") or "?"
                tag = e.minute + (" (g.p.)" if e.kind == "penalty_goal" else "")
            elif e.kind == "own_goal" and e.team != team:
                key = f"{(e.player or {}).get('short') or (e.player or {}).get('name') or '?'} (a.g.)"
                tag = e.minute
            else:
                continue
            if key not in by_player:
                by_player[key] = []
                order.append(key)
            by_player[key].append(tag)
        return [f"{k} {', '.join(by_player[k])}" for k in order]

    # -- cartões e jogadores em campo ------------------------------------------------------
    def yellows(self, team: int, player: dict) -> int:
        return sum(1 for e in self.active() if e.team == team and e.kind == "yellow" and _same(e.player, player))

    def is_sent_off(self, team: int, player: dict) -> bool:
        return any(e.team == team and e.kind in ("red", "second_yellow") and _same(e.player, player)
                   for e in self.active())

    def red_cards(self, team: int) -> int:
        return sum(1 for e in self.active() if e.team == team and e.kind in ("red", "second_yellow"))

    def on_pitch(self, team: int) -> list[dict]:
        """Quem está em campo agora (onze inicial, com substituições e expulsões)."""
        cur = [copy.deepcopy(p) for p in self.lineups[team].get("starting", [])]
        for e in self.active():
            if e.team != team:
                continue
            if e.kind == "sub":
                cur = [p for p in cur if not _same(p, e.player)]
                if e.player2:
                    cur.append(dict(e.player2))
            elif e.kind in ("red", "second_yellow"):
                cur = [p for p in cur if not _same(p, e.player)]
        return cur

    def bench_available(self, team: int) -> list[dict]:
        used = [e.player2 for e in self.active() if e.team == team and e.kind == "sub"]
        return [p for p in self.lineups[team].get("bench", [])
                if not any(_same(p, u) for u in used) and not self.is_sent_off(team, p)]

    def subs_used(self, team: int) -> int:
        return sum(1 for e in self.active() if e.team == team and e.kind == "sub")

    def sub_windows_used(self, team: int) -> int:
        """Janelas usadas: substituições no mesmo minuto/paragem contam como uma; no intervalo não contam."""
        windows = set()
        for e in self.active():
            if e.team == team and e.kind == "sub" and not self._in_break_at(e):
                windows.add((e.period, e.minute))
        return len(windows)

    def _in_break_at(self, e: Event) -> bool:
        return e.detail == "intervalo"

    def max_subs(self) -> int:
        extra = 1 if self.clock.period > self.rules.periods and self.rules.extra_sub_in_et else 0
        return self.rules.max_subs + extra

    def can_substitute(self, team: int, out: dict | None, inn: dict | None) -> tuple[bool, str]:
        if not out or not inn:
            return False, "Escolha quem sai e quem entra."
        if self.subs_used(team) >= self.max_subs():
            return False, f"Já fez as {self.max_subs()} substituições."
        if not any(_same(p, out) for p in self.on_pitch(team)):
            return False, f"{pdesc(out)} não está em campo."
        if any(_same(p, inn) for p in self.on_pitch(team)):
            return False, f"{pdesc(inn)} já está em campo."
        if any(e.team == team and e.kind == "sub" and _same(e.player, inn) for e in self.active()):
            return False, f"{pdesc(inn)} já foi substituído e não pode voltar."
        if not self.clock.in_break:
            windows = self.rules.sub_windows + (1 if self.clock.period > self.rules.periods
                                                and self.rules.extra_sub_in_et else 0)
            same_stop = any(e.team == team and e.kind == "sub" and e.period == self.clock.period
                            and e.minute == self.clock.minute_label() for e in self.active())
            if not same_stop and self.sub_windows_used(team) >= windows:
                return False, f"Já usou as {windows} paragens para substituir (só no intervalo)."
        return True, ""

    # -- estatísticas -------------------------------------------------------------------------
    def count(self, team: int, *kinds: str) -> int:
        return sum(1 for e in self.active() if e.team == team and e.kind in kinds)

    def fouls_in_period(self, team: int) -> int:
        return sum(1 for e in self.active() if e.team == team and e.kind == "foul" and e.period == self.clock.period)

    def set_possession(self, team: int) -> None:
        self.possession_log.append((self.clock.match_seconds(), team))

    def possession(self) -> tuple[int, int] | None:
        if not self.possession_log:
            return None
        tot = [0.0, 0.0]
        log = self.possession_log + [(self.clock.match_seconds(), -1)]
        for (t0, team), (t1, _) in zip(log, log[1:]):
            if team in (0, 1) and t1 > t0:
                tot[team] += t1 - t0
        s = sum(tot)
        if s <= 0:
            return None
        a = round(100 * tot[0] / s)
        return a, 100 - a

    def stats(self) -> list[tuple[str, str, str]]:
        poss = self.possession()
        rows = [("Golos", *[str(x) for x in self.score()])]
        if poss:
            rows.append(("Posse de bola", f"{poss[0]}%", f"{poss[1]}%"))
        for label, kinds in (("Remates", ("shot", "shot_on", "goal", "penalty_goal", "penalty_miss")),
                             ("Remates enquadrados", ("shot_on", "goal", "penalty_goal")),
                             ("Cantos", ("corner",)), ("Faltas", ("foul",)), ("Foras de jogo", ("offside",)),
                             ("Defesas do guarda-redes", ("save",)), ("Cartões amarelos", ("yellow", "second_yellow")),
                             ("Cartões vermelhos", ("red", "second_yellow"))):
            rows.append((label, str(self.count(0, *kinds)), str(self.count(1, *kinds))))
        return rows

    # -- penáltis (desempate) -------------------------------------------------------------------
    def shootout(self) -> list[list[bool]]:
        out: list[list[bool]] = [[], []]
        for e in self.active():
            if e.kind in ("shootout_goal", "shootout_miss"):
                out[e.team].append(e.kind == "shootout_goal")
        return out

    def shootout_winner(self) -> int | None:
        k = self.rules.shootout_kicks
        a, b = self.shootout()
        ga, gb = sum(a), sum(b)
        if len(a) <= k and len(b) <= k:          # ainda nos 5: decide se já não dá para apanhar
            if ga > gb + (k - len(b)):
                return HOME
            if gb > ga + (k - len(a)):
                return AWAY
            return None
        if len(a) == len(b) and ga != gb:        # morte súbita: mesmo número de remates
            return HOME if ga > gb else AWAY
        return None

    def shootout_next(self) -> int:
        a, b = self.shootout()
        return HOME if len(a) <= len(b) else AWAY

    # -- gravar -----------------------------------------------------------------------------------
    def to_dict(self) -> dict:
        return {"rules": self.rules.to_dict(), "teams": self.teams, "lineups": self.lineups,
                "events": [e.to_dict() for e in self.events], "clock": self.clock.to_dict(),
                "possession": self.possession_log}

    @staticmethod
    def from_dict(d: dict) -> "FootballMatch":
        m = FootballMatch(FootballRules.from_dict(d.get("rules")) if d.get("rules") else None)
        m.teams = d.get("teams") or m.teams
        m.lineups = d.get("lineups") or m.lineups
        m.events = [Event.from_dict(e) for e in d.get("events", [])]
        m.clock.load_dict(d.get("clock") or {})
        m.possession_log = [tuple(x) for x in d.get("possession", [])]
        return m


def _snap(p: dict | None) -> dict | None:
    if not p:
        return None
    return {k: p.get(k) for k in ("id", "number", "name", "short", "pos") if p.get(k) not in (None, "")}


def _same(a: dict | None, b: dict | None) -> bool:
    if not a or not b:
        return False
    if a.get("id") and b.get("id"):
        return a["id"] == b["id"]
    return a.get("number") == b.get("number") and a.get("name") == b.get("name")
