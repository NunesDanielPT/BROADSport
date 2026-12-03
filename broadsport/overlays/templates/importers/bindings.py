"""Ligação automática pelo NOME da camada (PSD ou GTZIP) aos dados do jogo.

Quando um template importado tem uma camada chamada, por exemplo, "ALTURA",
o texto passa a ser "{player.height_cm}cm" e o texto original fica como
"fallback" (aparece enquanto não houver jogador escolhido).

`player.*` é o jogador escolhido no painel de grafismos personalizados (A ou B).
`player_a.*` / `player_b.*` também existem para grafismos com os dois.

Para acrescentar nomes: junte uma linha em NAMES (o nome é comparado sem
acentos, sem pontuação e em maiúsculas).
"""

from __future__ import annotations

import re
import unicodedata

# nome normalizado -> ("text" | "image", valor com {campos})
NAMES: dict[str, tuple[str, str]] = {}


def _add(kind: str, value: str, *names: str) -> None:
    for n in names:
        NAMES[normalize(n)] = (kind, value)


def normalize(name: str) -> str:
    t = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().upper()
    t = re.sub(r"[^A-Z0-9]+", " ", t).strip()
    return re.sub(r"\s+(A|B|1|2)$", lambda m: " " + m.group(1), t)


_add("text", "{player.name}", "NOME", "NAME", "JOGADOR", "PLAYER", "NOME COMPLETO", "FULL NAME")
_add("text", "{player.first_name}", "PRIMEIRO NOME", "FIRST NAME", "NOME PROPRIO")
_add("text", "{player.last_name}", "APELIDO", "LAST NAME", "SURNAME")
_add("text", "{player.short}", "NOME CURTO", "SHORT NAME")
_add("text", "{player.country_name}", "PAIS", "COUNTRY", "NACIONALIDADE", "NATIONALITY")
_add("text", "{player.country_code}", "CODIGO PAIS", "COUNTRY CODE", "NAT")
_add("text", "{player.age}", "IDADE", "AGE")
_add("text", "{player.birth_year}", "NASCIDO EM", "NASCIMENTO", "ANO NASCIMENTO", "BORN", "BIRTH YEAR")
_add("text", "{player.birth_place}", "NATURALIDADE", "BIRTHPLACE", "LOCAL NASCIMENTO")
_add("text", "{player.height_cm}cm", "ALTURA", "HEIGHT")
_add("text", "{player.weight_kg}kg", "PESO", "WEIGHT")
_add("text", "{player.ranking}", "RANKING", "RANKING ATP", "RANK", "RANKING ATUAL")
_add("text", "{player.career_high}", "MELHOR RANKING", "CAREER HIGH", "RANKING MAXIMO")
_add("text", "{player.turned_pro}", "PROF DESDE", "PROFISSIONAL DESDE", "PROFISSIONAL", "TURNED PRO", "PRO DESDE")
_add("text", "{player.coach}", "TREINADOR", "COACH")
_add("text", "{player.plays}", "MAO", "JOGA", "PLAYS")
_add("text", "{player.backhand}", "ESQUERDA", "BACKHAND")
_add("text", "{player.titles}", "TITULOS", "TITLES")
_add("image", "{player.photo_path}", "FOTO", "FOTOGRAFIA", "PHOTO", "HEADSHOT", "IMAGEM JOGADOR")
_add("image", "{player.flag_path}", "BANDEIRA", "FLAG")

_add("text", "{player.seed}", "CABECA DE SERIE", "SEED", "SEMENTE")
# evento / torneio (iguais para os dois jogadores)
_add("image", "{event.logo}", "LOGO", "LOGOTIPO", "LOGO EVENTO", "LOGO TORNEIO", "EVENT LOGO", "TOURNAMENT LOGO",
     "LOGOTIPO EVENTO", "LOGOTIPO TORNEIO")
_add("text", "{event.tournament}", "TORNEIO", "EVENTO", "TOURNAMENT", "EVENT", "NOME TORNEIO", "NOME EVENTO")
_add("text", "{event.round}", "RONDA", "FASE", "ROUND")
_add("text", "{event.court}", "CAMPO", "COURT", "CORT")
# confrontos diretos: "H2H A" / "H2H B"
NAMES["H2H A"] = NAMES["CONFRONTOS A"] = NAMES["VITORIAS A"] = ("text", "{h2h.a}")
NAMES["H2H B"] = NAMES["CONFRONTOS B"] = NAMES["VITORIAS B"] = ("text", "{h2h.b}")
# marcador
_add("text", "{score.line}", "RESULTADO", "SCORE", "PARCIAIS")
_add("text", "{duration}", "DURACAO", "DURATION", "TEMPO DE JOGO")
# produção
_add("text", "{producao.arbitro}", "ARBITRO", "REFEREE", "UMPIRE", "NOME ARBITRO")
_add("text", "{producao.funcao_arbitro}", "FUNCAO ARBITRO", "FUNCAO")
_add("text", "{producao.comentador1}", "COMENTADOR", "COMENTADOR 1", "COMMENTATOR", "COMMENTATOR 1")
_add("text", "{producao.comentador2}", "COMENTADOR 2", "COMMENTATOR 2")
_add("text", "{producao.obvan}", "OBVAN", "VEICULO", "CARRO EXTERIORES")
# o que o operador escreve no botão (mensagem, velocidade de serviço)
_add("text", "{dados.text}", "MENSAGEM", "MESSAGE", "TEXTO")
_add("text", "{dados.subtext}", "SUBTEXTO", "TEXTO PEQUENO", "SUBTITLE")
_add("text", "{dados.kmh}", "VELOCIDADE", "SPEED", "KMH", "KM H")

NET_SPORTS = {"tennis", "padel", "any"}


def auto_binding(layer_name: str, sport: str = "any") -> tuple[str, str] | None:
    """('text', '{player.height_cm}cm') para uma camada chamada 'ALTURA'; None se não conhecer o nome."""
    if sport not in NET_SPORTS:
        return None
    n = normalize(layer_name)
    found = NAMES.get(n)
    if found:
        return found
    # "NOME A" / "NOME 2" -> jogador A/B
    m = re.match(r"(.+) (A|B|1|2)$", n)
    if m and m.group(1) in NAMES and "{player." in NAMES[m.group(1)][1]:
        kind, value = NAMES[m.group(1)]
        side = "player_a" if m.group(2) in ("A", "1") else "player_b"
        return kind, value.replace("{player.", "{" + side + ".")
    return None


def rebind_template(tpl, sport: str = "any") -> int:
    """Liga pelo nome as camadas de um template que ainda não têm {campos}. Devolve quantas ligou.

    Usado quando um grafismo do utilizador passa a ficar num botão (ex.: o seu PLAYER VS PLAYER
    no botão "Apresentação do encontro"): camadas "NOME A", "FOTO B", "LOGO", "RONDA"...
    passam a vir da base de dados. O conteúdo original fica como fallback.
    """
    n = 0
    for ly in tpl.layers:
        found = auto_binding(ly.id, sport)
        if not found:
            continue
        kind, value = found
        if kind == "text" and ly.type == "text" and "{" not in (ly.text or ""):
            ly.fallback, ly.text = ly.text, value
            n += 1
        elif kind == "image" and ly.type == "image" and "{" not in (ly.src or ""):
            ly.fallback, ly.src = ly.src, value
            n += 1
    return n
