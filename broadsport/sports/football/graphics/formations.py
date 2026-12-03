"""Esquemas táticos: posição de cada um dos 11 no campo (para o grafismo do onze).

Coordenadas 0..1 num meio-campo visto de lado: x = da baliza (0) para a frente (1),
y = da esquerda (0) para a direita (1) do ataque. O guarda-redes é sempre o primeiro.
A ordem dos jogadores no onze segue as linhas: GR, defesas (da direita para a esquerda),
médios, avançados — como na lista da Preparação.
"""

from __future__ import annotations

FORMATIONS = ["4-3-3", "4-4-2", "4-2-3-1", "4-1-4-1", "4-3-1-2", "4-4-1-1", "3-5-2", "3-4-3", "5-3-2",
              "5-4-1", "4-5-1", "3-4-2-1", "4-1-2-1-2"]


def positions(formation: str) -> list[tuple[float, float]]:
    """[(x, y), ...] para os 11 (GR + linhas da formação). Formação inválida -> 4-3-3."""
    try:
        lines = [int(n) for n in formation.split("-")]
        if sum(lines) != 10 or not lines:
            raise ValueError
    except ValueError:
        lines = [4, 3, 3]
    pts = [(0.06, 0.5)]
    n = len(lines)
    for i, count in enumerate(lines):
        x = 0.25 + (0.68 * i / max(1, n - 1)) if n > 1 else 0.6
        for k in range(count):
            # da direita para a esquerda (lateral direito primeiro)
            y = 0.5 if count == 1 else 0.88 - 0.76 * k / (count - 1)
            if count == 2:
                y = 0.68 - 0.36 * k
            pts.append((x, y))
    return pts


def line_of(formation: str, index: int) -> int:
    """Em que linha (0 = GR) está o jogador `index` do onze."""
    try:
        lines = [int(n) for n in formation.split("-")]
    except ValueError:
        lines = [4, 3, 3]
    if index == 0:
        return 0
    acc = 0
    for i, c in enumerate(lines, 1):
        acc += c
        if index <= acc:
            return i
    return len(lines)


def auto_xi(squad: list[dict], formation: str) -> tuple[list[dict], list[dict]]:
    """Onze automático a partir do plantel (GR + defesas + médios + avançados conforme a formação).
    Devolve (onze, suplentes). O operador acerta depois à mão."""
    try:
        lines = [int(n) for n in formation.split("-")]
    except ValueError:
        lines = [4, 3, 3]
    need = {"DEF": lines[0], "AVA": lines[-1] if len(lines) > 1 else 0}
    need["MED"] = 10 - need["DEF"] - need["AVA"]
    pool = [p for p in squad if p.get("active", 1)]
    xi = []
    gks = [p for p in pool if p.get("position") == "GR"]
    if gks:
        xi.append(gks[0])
    for pos in ("DEF", "MED", "AVA"):
        xi += [p for p in pool if p.get("position") == pos and p not in xi][:need[pos]]
    for p in pool:                       # completar se faltar alguém numa posição
        if len(xi) >= 11:
            break
        if p not in xi and p.get("position") != "GR":
            xi.append(p)
    bench = [p for p in pool if p not in xi]
    return xi[:11], bench
