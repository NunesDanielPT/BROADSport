"""Campos {…} dos templates: ligar texto e imagens aos dados do jogo.

    "{player.last_name}"      -> "Borges"
    "{player.height_cm}cm"    -> "185cm"

Se NENHUM dos campos de um texto tiver valor, usa-se o texto por defeito da
camada (Layer.fallback) — é o que mostra o GTZIP/PSD original.
"""

from __future__ import annotations

import re
from typing import Any

FIELD_RE = re.compile(r"\{([^{}\s][^{}]*)\}")


def fields_in(value: str) -> list[str]:
    return FIELD_RE.findall(value or "")


def fill_fields(value: str, ctx: dict[str, Any], fallback: str | None = None) -> str:
    """Troca cada {campo} pelo valor em ctx. Sem nenhum valor disponível devolve `fallback` (se houver)."""
    names = fields_in(value)
    if fallback is not None and names and not any(str(ctx.get(n, "")) != "" for n in names):
        return fallback
    return FIELD_RE.sub(lambda m: str(ctx.get(m.group(1), "")), value or "")


def flatten(d: dict, prefix: str = "") -> dict[str, Any]:
    """{'player_a': {'last_name': 'Silva'}} -> {'player_a.last_name': 'Silva'}"""
    out: dict[str, Any] = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flatten(v, key + "."))
        elif v is not None:
            out[key] = v
    return out
