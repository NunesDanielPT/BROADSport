"""Relógio e marcador para desportos de equipa (futebol, futsal, ...).

Futebol: 2 partes de 45 min, relógio corrido, tempo de compensação (+X) mostrado à parte.
Futsal: 2 partes de 20 min, relógio parado (o operador para/arranca), faltas
acumuladas por parte (a partir da 6.ª falta há livre direto sem barreira).
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class TeamSportRules:
    name: str
    periods: int = 2
    period_minutes: int = 45
    count_down: bool = False           # futsal/basquete costumam descer; futebol sobe
    stop_clock: bool = False           # relógio parado (futsal)
    track_fouls: bool = False
    foul_limit: int = 5                # a partir de limite+1 -> livre direto (futsal)
    extra_time_periods: int = 2
    extra_time_minutes: int = 15


RULES = {
    "football": TeamSportRules("Futebol"),
    "futsal": TeamSportRules("Futsal", period_minutes=20, count_down=False, stop_clock=True, track_fouls=True,
                             extra_time_minutes=5),
}


@dataclass
class MatchEvent:
    kind: str            # goal | own_goal | penalty_goal | yellow | red | sub | foul
    team: int            # 0 casa, 1 fora
    player: str = ""
    minute: str = ""     # "45+2'"
    period: int = 1
    t: float = field(default_factory=time.time)


class GameClock:
    def __init__(self, rules: TeamSportRules):
        self.rules = rules
        self.period = 1
        self._elapsed = 0.0          # segundos jogados na parte atual
        self._running_since: float | None = None
        self.added_minutes = 0       # compensação anunciada

    @property
    def running(self) -> bool:
        return self._running_since is not None

    def start(self) -> None:
        if not self.running:
            self._running_since = time.monotonic()

    def stop(self) -> None:
        if self.running:
            self._elapsed += time.monotonic() - self._running_since
            self._running_since = None

    def toggle(self) -> None:
        self.stop() if self.running else self.start()

    def elapsed(self) -> float:
        extra = time.monotonic() - self._running_since if self.running else 0.0
        return self._elapsed + extra

    def set_elapsed(self, seconds: float) -> None:
        was = self.running
        self.stop()
        self._elapsed = max(0.0, seconds)
        if was:
            self.start()

    @property
    def period_length(self) -> float:
        if self.period > self.rules.periods:
            return self.rules.extra_time_minutes * 60
        return self.rules.period_minutes * 60

    def period_offset(self) -> float:
        """Minutos de jogo antes desta parte (para o relógio do futebol mostrar 45:00 na 2.ª parte)."""
        r = self.rules
        if self.period <= r.periods:
            return (self.period - 1) * r.period_minutes * 60
        return r.periods * r.period_minutes * 60 + (self.period - r.periods - 1) * r.extra_time_minutes * 60

    def next_period(self) -> None:
        self.stop()
        self.period += 1
        self._elapsed = 0.0
        self.added_minutes = 0

    def display(self) -> tuple[str, str]:
        """(relógio principal, compensação) ex.: ('45:00', '+2:13')."""
        e = self.elapsed()
        length = self.period_length
        if self.rules.count_down:
            rem = max(0.0, length - e)
            return f"{int(rem // 60):02d}:{int(rem % 60):02d}", ""
        main = min(e, length) + self.period_offset()
        over = e - length
        extra = f"+{int(over // 60)}:{int(over % 60):02d}" if over > 0 else ""
        return f"{int(main // 60):02d}:{int(main % 60):02d}", extra

    def minute_label(self) -> str:
        e = self.elapsed()
        length = self.period_length
        base = int((min(e, length) + self.period_offset()) // 60) + 1
        if e > length:
            limit = int((length + self.period_offset()) // 60)
            return f"{limit}+{int((e - length) // 60) + 1}'"
        return f"{base}'"


class TeamMatch:
    def __init__(self, rules: TeamSportRules):
        self.rules = rules
        self.clock = GameClock(rules)
        self.teams = [{"name": "CASA", "short": "CAS", "color": "#C8102E"},
                      {"name": "FORA", "short": "FOR", "color": "#1D4ED8"}]
        self.events: list[MatchEvent] = []

    def add_event(self, kind: str, team: int, player: str = "") -> MatchEvent:
        ev = MatchEvent(kind, team, player, self.clock.minute_label(), self.clock.period)
        self.events.append(ev)
        return ev

    def undo(self) -> MatchEvent | None:
        return self.events.pop() if self.events else None

    def score(self) -> tuple[int, int]:
        s = [0, 0]
        for e in self.events:
            if e.kind in ("goal", "penalty_goal"):
                s[e.team] += 1
            elif e.kind == "own_goal":
                s[1 - e.team] += 1
        return s[0], s[1]

    def fouls(self, team: int) -> int:
        """Faltas acumuladas na parte atual."""
        return sum(1 for e in self.events if e.kind == "foul" and e.team == team and e.period == self.clock.period)

    def red_cards(self, team: int) -> int:
        return sum(1 for e in self.events if e.kind == "red" and e.team == team)

    def to_dict(self) -> dict:
        return {"rules": self.rules.name, "teams": self.teams, "events": [asdict(e) for e in self.events],
                "period": self.clock.period, "elapsed": self.clock.elapsed()}
