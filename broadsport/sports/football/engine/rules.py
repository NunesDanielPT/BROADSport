"""Regras do futebol (Leis do Jogo IFAB, como na UEFA e na Liga Portugal).

Cada competição é um preset: duração das partes, prolongamento, penáltis, substituições.
Para acrescentar uma competição, junte uma entrada a PRESETS.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class FootballRules:
    name: str
    periods: int = 2
    period_minutes: int = 45
    extra_time: bool = False          # prolongamento se empatar (eliminatórias)
    extra_periods: int = 2
    extra_minutes: int = 15
    penalties: bool = False           # desempate por penáltis depois do prolongamento
    shootout_kicks: int = 5           # 5 a cada equipa, depois morte súbita
    max_subs: int = 5                 # substituições por equipa (IFAB: até 5)
    sub_windows: int = 3              # oportunidades de substituir durante o jogo (o intervalo não conta)
    extra_sub_in_et: bool = True      # +1 substituição (e +1 janela) no prolongamento
    players_on_pitch: int = 11
    bench_size: int = 12              # UEFA: até 12 suplentes; Liga Portugal: 9
    yellows_for_red: int = 2          # dois amarelos = vermelho
    count_down: bool = False
    stop_clock: bool = False          # relógio parado (futsal)
    track_fouls: bool = False         # faltas acumuladas por parte (futsal)
    foul_limit: int = 5

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "FootballRules":
        allowed = FootballRules.__dataclass_fields__.keys()
        return FootballRules(**{k: v for k, v in (d or {}).items() if k in allowed})


PRESETS: dict[str, FootballRules] = {
    "liga": FootballRules("Campeonato (Liga Portugal / ligas UEFA) — 2×45, 9 suplentes", bench_size=9),
    "uefa_grupo": FootballRules("UEFA — fase de liga / grupos — 2×45, 12 suplentes"),
    "uefa_ko": FootballRules("UEFA — eliminatória (prolongamento e penáltis)", extra_time=True, penalties=True),
    "taca": FootballRules("Taça de Portugal / Taça da Liga — prolongamento e penáltis", extra_time=True,
                          penalties=True, bench_size=9),
    "amigavel": FootballRules("Particular — substituições livres", max_subs=11, sub_windows=11, bench_size=12),
    "jovens": FootballRules("Formação — 2×40", period_minutes=40, bench_size=9),
}
