"""Traduções simples. Os textos estão em broadsport/locales/<lingua>.json.

Uso:  from broadsport.core.i18n import tr ;  tr("home.title")
Se a chave não existir na língua escolhida, usa português; se nem aí existir,
devolve a própria chave (assim nota-se logo o que falta traduzir).
"""

from __future__ import annotations

import json
from pathlib import Path

_LOCALES = Path(__file__).resolve().parents[1] / "locales"
_lang = "pt"
_cache: dict[str, dict[str, str]] = {}


def _load(lang: str) -> dict[str, str]:
    if lang not in _cache:
        f = _LOCALES / f"{lang}.json"
        _cache[lang] = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    return _cache[lang]


def set_language(lang: str) -> None:
    global _lang
    _lang = lang if (_LOCALES / f"{lang}.json").exists() else "pt"


def language() -> str:
    return _lang


def tr(key: str, **kwargs) -> str:
    text = _load(_lang).get(key) or _load("pt").get(key) or key
    return text.format(**kwargs) if kwargs else text
