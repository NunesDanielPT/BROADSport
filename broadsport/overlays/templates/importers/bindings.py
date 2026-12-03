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
    if m and m.group(1) in NAMES:
        kind, value = NAMES[m.group(1)]
        side = "player_a" if m.group(2) in ("A", "1") else "player_b"
        return kind, value.replace("{player.", "{" + side + ".")
    return None
