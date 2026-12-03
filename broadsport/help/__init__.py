"""Ajuda ▸ Tutorial: conteúdo em Markdown (content/*.md) e imagens (img/*.png).

As imagens são geradas pelo próprio programa: `python tools/make_tutorial_images.py`.
Para acrescentar um tópico: escreva um .md em content/ e junte-o a TOPICS.
"""

from __future__ import annotations

import sys
from pathlib import Path


def help_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "broadsport" / "help"
    return Path(__file__).resolve().parent


# (categoria, [(título, ficheiro) ou (título, [subtópicos])])
TOPICS: list[tuple[str, list]] = [
    ("Início", [
        ("Bem-vindo", "01-bem-vindo.md"),
        ("Os desportos", "02-desportos.md"),
        ("Primeiros passos", "03-primeiros-passos.md"),
        ("Definições em detalhe", "04-definicoes.md"),
        ("Cuidados a ter", "05-cuidados.md"),
        ("OVERLAYCREATOR (criar grafismos)", "06-overlaycreator.md"),
    ]),
    ("Ténis", [
        ("Visão geral: Preparação e Live", "10-tenis-visao.md"),
        ("Preparar jogos", "11-tenis-preparar.md"),
        ("Base de dados", "12-tenis-base-de-dados.md"),
        ("Testes (barras e mil ciclos)", "13-tenis-testes.md"),
        ("Tracking", "14-tenis-tracking.md"),
        ("Grafismo", [
            ("Os grafismos do programa", "15-tenis-grafismo-defaults.md"),
            ("Mudar o que sai em cada botão", "16-tenis-grafismo-botoes.md"),
            ("O editor", "17-tenis-grafismo-editor.md"),
            ("Importar PSD e GTZIP", "18-tenis-grafismo-importar.md"),
        ]),
        ("Operação no Live", "19-tenis-live.md"),
        ("Correções e LOGS", "20-tenis-correcoes.md"),
        ("Se o programa for abaixo", "21-tenis-recuperacao.md"),
    ]),
    ("Padel", [
        ("O padel no BROADSport", "30-padel.md"),
    ]),
    ("Futebol", [
        ("Equipas e preparação do jogo", "40-futebol-preparar.md"),
        ("Operação no Live", "41-futebol-live.md"),
        ("Grafismos (Detalhado e Simples)", "42-futebol-grafismos.md"),
        ("Relógio externo", "43-futebol-relogio.md"),
    ]),
    ("Futsal", [
        ("O futsal no BROADSport", "50-futsal.md"),
    ]),
    ("Em breve", [
        ("Outros desportos", "90-em-breve.md"),
    ]),
]


def read(name: str) -> str:
    try:
        return (help_dir() / "content" / name).read_text(encoding="utf-8")
    except OSError:
        return f"# {name}\n\n(tópico em falta)"


def all_files() -> list[str]:
    out = []

    def walk(items):
        for _title, target in items:
            if isinstance(target, list):
                walk(target)
            else:
                out.append(target)
    for _cat, items in TOPICS:
        walk(items)
    return out
