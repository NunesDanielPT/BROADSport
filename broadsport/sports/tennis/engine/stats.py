"""Estatísticas de ténis calculadas a partir dos pontos do encontro.

Tudo o que se vê nas transmissões profissionais e que se consegue saber pela
marcação do operador. As estatísticas de movimento (distância percorrida,
mapa de calor) vêm do tracking e são juntadas em `movement`.

Para acrescentar uma estatística nova:
 1. calcule-a em compute_stats() (no dicionário de cada jogador);
 2. acrescente uma linha em STAT_ROWS para aparecer na tabela do grafismo.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .scoring import A, B, PointKind, TennisMatch, other


@dataclass
class PlayerStats:
    aces: int = 0
    double_faults: int = 0
    service_points: int = 0
    first_serves_in: int = 0
    first_serve_points_won: int = 0
    second_serve_points: int = 0
    second_serve_points_won: int = 0
    return_points: int = 0
    return_points_won: int = 0
    break_points_faced: int = 0
    break_points_saved: int = 0
    break_point_chances: int = 0
    break_points_converted: int = 0
    service_games_played: int = 0
    service_games_won: int = 0
    winners: int = 0
    unforced_errors: int = 0
    forced_errors: int = 0
    balls_out: int = 0
    net_errors: int = 0
    net_points: int = 0
    net_points_won: int = 0
    total_points_won: int = 0
    max_points_in_row: int = 0
    # movimento (preenchido pelo tracking)
    distance_m: float = 0.0
    heatmap: list[list[float]] = field(default_factory=list)


def pct(part: int, total: int) -> str:
    return f"{round(100 * part / total)}%" if total else "—"


def compute_stats(match: TennisMatch) -> tuple[PlayerStats, PlayerStats]:
    s = (PlayerStats(), PlayerStats())
    streak_side, streak = None, 0
    for ctx in match.contexts:
        r = ctx.record
        w, srv = r.winner, ctx.server
        rcv = other(srv)
        kind = PointKind(r.kind)
        if kind == PointKind.CORRECTION:      # acerto manual do marcador: não conta
            continue
        loser = other(w)

        s[w].total_points_won += 1
        if streak_side == w:
            streak += 1
        else:
            streak_side, streak = w, 1
        s[w].max_points_in_row = max(s[w].max_points_in_row, streak)

        # serviço / resposta
        s[srv].service_points += 1
        s[rcv].return_points += 1
        if w == rcv:
            s[rcv].return_points_won += 1
        if r.serve == 1 and kind != PointKind.DOUBLE_FAULT:
            s[srv].first_serves_in += 1
            if w == srv:
                s[srv].first_serve_points_won += 1
        else:
            s[srv].second_serve_points += 1
            if w == srv:
                s[srv].second_serve_points_won += 1

        if kind == PointKind.ACE:
            s[srv].aces += 1
        elif kind == PointKind.DOUBLE_FAULT:
            s[srv].double_faults += 1
        elif kind == PointKind.WINNER:
            s[w].winners += 1
        elif kind == PointKind.UNFORCED_ERROR:
            s[loser].unforced_errors += 1
        elif kind == PointKind.FORCED_ERROR:
            s[loser].forced_errors += 1
        elif kind == PointKind.OUT:
            s[loser].balls_out += 1
            s[loser].unforced_errors += 1
        elif kind == PointKind.NET:
            s[loser].net_errors += 1
            s[loser].unforced_errors += 1

        if r.at_net is not None:
            s[r.at_net].net_points += 1
            if r.at_net == w:
                s[r.at_net].net_points_won += 1

        # break points
        if ctx.break_point_for is not None:
            bp = ctx.break_point_for
            s[bp].break_point_chances += 1
            s[other(bp)].break_points_faced += 1
            if w == bp:
                s[bp].break_points_converted += 1
            else:
                s[other(bp)].break_points_saved += 1

        # jogos de serviço
        if ctx.game_won_by is not None and ctx.service_game:
            s[srv].service_games_played += 1
            if ctx.game_won_by == srv:
                s[srv].service_games_won += 1
    return s


# Linhas da tabela de estatísticas: (rótulo, função que devolve o texto para um jogador)
STAT_ROWS: list[tuple[str, callable]] = [
    ("Ases", lambda p: str(p.aces)),
    ("Duplas faltas", lambda p: str(p.double_faults)),
    ("1.º serviço", lambda p: pct(p.first_serves_in, p.service_points)),
    ("Pontos ganhos 1.º serviço", lambda p: pct(p.first_serve_points_won, p.first_serves_in)),
    ("Pontos ganhos 2.º serviço", lambda p: pct(p.second_serve_points_won, p.second_serve_points)),
    ("Break points ganhos", lambda p: f"{p.break_points_converted}/{p.break_point_chances}"),
    ("Winners", lambda p: str(p.winners)),
    ("Erros não forçados", lambda p: str(p.unforced_errors)),
    ("Bolas fora", lambda p: str(p.balls_out)),
    ("Pontos na rede", lambda p: f"{p.net_points_won}/{p.net_points}" if p.net_points else "—"),
    ("Pontos ganhos na resposta", lambda p: pct(p.return_points_won, p.return_points)),
    ("Total de pontos ganhos", lambda p: str(p.total_points_won)),
    ("Distância percorrida", lambda p: f"{p.distance_m / 1000:.2f} km" if p.distance_m >= 1000
     else (f"{p.distance_m:.0f} m" if p.distance_m else "—")),
]

# Conjuntos prontos para os overlays (o operador escolhe no ecrã)
STAT_SETS: dict[str, list[str]] = {
    "Serviço": ["Ases", "Duplas faltas", "1.º serviço", "Pontos ganhos 1.º serviço",
                "Pontos ganhos 2.º serviço"],
    "Resumo do encontro": ["Ases", "Duplas faltas", "1.º serviço", "Break points ganhos", "Winners",
                           "Erros não forçados", "Total de pontos ganhos"],
    "Erros": ["Erros não forçados", "Bolas fora", "Duplas faltas"],
    "Completo": [r[0] for r in STAT_ROWS],
    "Movimento": ["Distância percorrida", "Pontos na rede", "Total de pontos ganhos"],
}


def stat_table(match: TennisMatch, rows: list[str] | None = None,
               extra: tuple[PlayerStats, PlayerStats] | None = None) -> list[tuple[str, str, str]]:
    a, b = compute_stats(match)
    if extra:
        a.distance_m, b.distance_m = extra[0].distance_m, extra[1].distance_m
    wanted = rows or [r[0] for r in STAT_ROWS]
    lookup = dict(STAT_ROWS)
    return [(label, lookup[label](a), lookup[label](b)) for label in wanted if label in lookup]


__all__ = ["PlayerStats", "compute_stats", "stat_table", "STAT_ROWS", "STAT_SETS", "pct", "A", "B"]
