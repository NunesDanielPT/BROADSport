"""Catálogo de DADOS por desporto — o que o OVERLAYCREATOR mostra em "Ligar a dados…".

Cada entrada: (chave, rótulo, exemplo, tipo). A chave é o {campo} que fica na camada; no ar o
valor vem do jogo (equipa A/B, resultado, jogador escolhido no botão…). O exemplo é o valor
de teste que aparece no editor enquanto se desenha.

Os nomes têm de bater com o que cada desporto envia:
    futebol  sports/football/graphics/presenter.py  football_context()
    ténis    sports/tennis/graphics/presenter.py    template_context() + buttons.button_context()
Para acrescentar um dado: ponha-o no contexto do desporto E aqui (é isto que o utilizador vê).
"""

from __future__ import annotations

import re
import unicodedata

TEXT, IMAGE = "text", "image"


def _fslug(label: str) -> str:      # igual a football_context()
    return "".join(ch if ch.isalnum() else "_" for ch in label.lower()).strip("_")


def _tslug(label: str) -> str:      # igual a tennis presenter._slug()
    t = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")

# grupos comuns a todos os desportos
PRODUCAO = ("Produção", [
    ("producao.arbitro", "Árbitro", "Ana Ribeiro", TEXT),
    ("producao.comentador1", "Comentador 1", "Rui Costa", TEXT),
    ("producao.comentador2", "Comentador 2", "Inês Santos", TEXT),
    ("producao.obvan", "Veículo (OBVAN)", "OBVAN 3", TEXT),
])
OPERADOR = ("Escrito pelo operador no botão", [
    ("dados.text", "Texto / mensagem", "Mensagem de exemplo", TEXT),
    ("dados.subtext", "Texto pequeno", "Subtítulo", TEXT),
])


def _team(prefix: str, label: str, name: str, short: str) -> tuple:
    return (label, [
        (f"{prefix}.name", "Nome", name, TEXT),
        (f"{prefix}.short", "Sigla (3 letras)", short, TEXT),
        (f"{prefix}.logo", "Logótipo", "", IMAGE),
        (f"{prefix}.coach", "Treinador", "Carlos Mendes", TEXT),
        (f"{prefix}.coach_photo", "Foto do treinador", "", IMAGE),
        (f"{prefix}.stadium", "Estádio", "Estádio Municipal", TEXT),
        (f"{prefix}.color1", "Cor principal", "#C8102E", TEXT),
    ])


def _football_player(prefix: str, label: str) -> tuple:
    return (label, [
        (f"{prefix}.name", "Nome completo", "João Exemplo", TEXT),
        (f"{prefix}.short", "Nome na camisola", "EXEMPLO", TEXT),
        (f"{prefix}.number", "Número", "10", TEXT),
        (f"{prefix}.pos", "Posição (GR/DEF/MED/AVA)", "MED", TEXT),
        (f"{prefix}.role", "Posição detalhada", "Médio ofensivo", TEXT),
        (f"{prefix}.age", "Idade", "24", TEXT),
        (f"{prefix}.nationality", "Nacionalidade", "Portugal", TEXT),
        (f"{prefix}.height_cm", "Altura (cm)", "181", TEXT),
        (f"{prefix}.photo_path", "Foto", "", IMAGE),
    ])


FOOTBALL = [
    _team("home", "Equipa A (casa)", "Atlético Exemplo", "AEX"),
    _team("away", "Equipa B (visitante)", "União Demonstração", "UDM"),
    ("Resultado e tempo", [
        ("score.home", "Golos equipa A", "2", TEXT),
        ("score.away", "Golos equipa B", "1", TEXT),
        ("score.line", "Resultado (2-1)", "2-1", TEXT),
        ("clock", "Relógio", "67:12", TEXT),
        ("extra", "Compensação (+3)", "", TEXT),
        ("minute", "Minuto (67')", "67'", TEXT),
        ("phase", "Parte do jogo", "2.ª parte", TEXT),
        ("scorers.home", "Marcadores equipa A", "Exemplo 12' · Silva 55'", TEXT),
        ("scorers.away", "Marcadores equipa B", "Demo 30'", TEXT),
    ]),
    ("Competição", [
        ("event.competition", "Competição", "Liga Exemplo", TEXT),
        ("event.round", "Jornada / fase", "Jornada 12", TEXT),
        ("event.stadium", "Estádio do jogo", "Estádio Municipal", TEXT),
        ("event.date", "Data / hora", "03/12/2026 20:15", TEXT),
        ("event.logo", "Logótipo da competição", "", IMAGE),
    ]),
    _football_player("player", "Jogador (o do botão: golo, cartão, falta, ficha)"),
    ("Equipa do momento (a do jogador / lance)", [
        ("team.name", "Nome", "Atlético Exemplo", TEXT),
        ("team.short", "Sigla", "AEX", TEXT),
        ("team.logo", "Logótipo", "", IMAGE),
    ]),
    ("Lance", [
        ("dados.minute", "Minuto do lance", "67", TEXT),
        ("dados.card", "Cartão (yellow / red)", "yellow", TEXT),
        ("dados.count", "N.º de faltas", "3", TEXT),
    ]),
    _football_player("out", "Substituição — sai"),
    _football_player("inn", "Substituição — entra"),
    ("Estatísticas", [
        (f"stats.{_fslug(lab)}.{side}", f"{lab} — {'A' if side == 'home' else 'B'}", ex, TEXT)
        for lab, ex in (("Golos", "2"), ("Remates", "9"), ("Remates enquadrados", "4"), ("Cantos", "5"),
                        ("Faltas", "11"), ("Foras de jogo", "2"), ("Defesas do guarda-redes", "3"),
                        ("Cartões amarelos", "2"), ("Cartões vermelhos", "0"), ("Posse de bola", "54%"))
        for side in ("home", "away")
    ]),
    ("Equipa de arbitragem", [
        ("arbitragem.referee", "Árbitro", "Ana Ribeiro", TEXT),
        ("arbitragem.assistant1", "Assistente 1", "Bruno Dias", TEXT),
        ("arbitragem.assistant2", "Assistente 2", "Carla Neves", TEXT),
        ("arbitragem.fourth", "4.º árbitro", "Diogo Faria", TEXT),
        ("arbitragem.var", "VAR", "Eva Lopes", TEXT),
    ]),
    PRODUCAO,
    OPERADOR,
]


def _tennis_player(prefix: str, label: str, first: str, last: str, cc: str) -> tuple:
    return (label, [
        (f"{prefix}.name", "Nome completo", f"{first} {last}", TEXT),
        (f"{prefix}.first_name", "Primeiro nome", first, TEXT),
        (f"{prefix}.last_name", "Apelido", last, TEXT),
        (f"{prefix}.short", "Nome curto (marcador)", last.upper(), TEXT),
        (f"{prefix}.country_name", "País", "Portugal", TEXT),
        (f"{prefix}.country_code", "Código do país", cc, TEXT),
        (f"{prefix}.flag_path", "Bandeira", "", IMAGE),
        (f"{prefix}.photo_path", "Foto", "", IMAGE),
        (f"{prefix}.age", "Idade", "26", TEXT),
        (f"{prefix}.birth_year", "Ano de nascimento", "2000", TEXT),
        (f"{prefix}.height_cm", "Altura (cm)", "185", TEXT),
        (f"{prefix}.ranking", "Ranking", "42", TEXT),
        (f"{prefix}.career_high", "Melhor ranking", "18", TEXT),
        (f"{prefix}.plays", "Mão", "Destro", TEXT),
        (f"{prefix}.coach", "Treinador", "Paulo Treinador", TEXT),
        (f"{prefix}.titles", "Títulos", "3", TEXT),
        (f"{prefix}.seed", "Cabeça de série", "4", TEXT),
    ])


TENNIS = [
    _tennis_player("player_a", "Jogador A", "Tomás", "Exemplo", "POR"),
    _tennis_player("player_b", "Jogador B", "Marco", "Demonstração", "ESP"),
    _tennis_player("player", "Jogador escolhido no botão (A ou B)", "Tomás", "Exemplo", "POR"),
    ("Resultado", [
        ("score.line", "Resultado por sets", "6-4 3-2", TEXT),
        ("score.points_a", "Pontos A", "30", TEXT), ("score.points_b", "Pontos B", "15", TEXT),
        ("score.games_a", "Jogos A (set atual)", "3", TEXT), ("score.games_b", "Jogos B (set atual)", "2", TEXT),
        ("score.sets_a", "Sets ganhos A", "1", TEXT), ("score.sets_b", "Sets ganhos B", "0", TEXT),
        ("score.set1_a", "Set 1 — A", "6", TEXT), ("score.set1_b", "Set 1 — B", "4", TEXT),
        ("score.set2_a", "Set 2 — A", "3", TEXT), ("score.set2_b", "Set 2 — B", "2", TEXT),
        ("score.server", "A servir", "EXEMPLO", TEXT),
        ("score.status", "Momento (break point…)", "BREAK POINT", TEXT),
        ("score.winner", "Vencedor", "", TEXT),
        ("score.title", "Título do resultado", "RESULTADO FINAL", TEXT),
        ("duration", "Duração do jogo", "1h 24m", TEXT),
    ]),
    ("Torneio", [
        ("event.tournament", "Torneio", "Open Exemplo", TEXT),
        ("event.round", "Ronda", "Meias-finais", TEXT),
        ("event.court", "Campo", "Court Central", TEXT),
        ("event.logo", "Logótipo do torneio", "", IMAGE),
    ]),
    ("Estatísticas", [
        (f"stats.{_tslug(lab)}.{s_}", f"{lab} — {s_.upper()}", ex, TEXT)
        for lab, ex in (("Ases", "5"), ("Duplas faltas", "2"), ("1.º serviço", "64%"),
                        ("Pontos ganhos 1.º serviço", "71%"), ("Pontos ganhos 2.º serviço", "52%"),
                        ("Break points ganhos", "2/5"), ("Winners", "18"), ("Erros não forçados", "12"),
                        ("Bolas fora", "9"), ("Pontos na rede", "8/11"), ("Total de pontos ganhos", "74"),
                        ("Distância percorrida", "2.35 km"))
        for s_ in ("a", "b")
    ]),
    ("Confrontos diretos", [("h2h.a", "Vitórias A", "3", TEXT), ("h2h.b", "Vitórias B", "1", TEXT)]),
    PRODUCAO,
    OPERADOR,
]

CATALOG: dict[str, list] = {"football": FOOTBALL, "futsal": FOOTBALL, "tennis": TENNIS, "padel": TENNIS}


def groups(sport: str) -> list[tuple[str, list[tuple[str, str, str, str]]]]:
    """Grupos de dados do desporto (os comuns, se o desporto ainda não tem catálogo)."""
    return CATALOG.get(sport) or [PRODUCAO, OPERADOR]


def examples(sport: str) -> dict[str, str]:
    """Valores de teste para o editor (só os que têm texto)."""
    return {k: ex for _g, items in groups(sport) for k, _l, ex, _t in items if ex}


def label_of(sport: str, key: str) -> str:
    for g, items in groups(sport):
        for k, lab, _e, _t in items:
            if k == key:
                return f"{g} ▸ {lab}"
    return ""
