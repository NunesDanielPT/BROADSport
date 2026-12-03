"""Trocar o grafismo de um botão pelo grafismo do utilizador.

Exemplo: o botão "Apresentação do encontro" (id "matchup") passa a pôr no ar o
PLAYER VS PLAYER do utilizador (template importado de GTZIP/PSD ou feito no editor),
continuando a receber os nomes, fotos, bandeiras, rankings e logótipo do evento
da base de dados.

Como funciona: no gestor de overlays, o overlay original é substituído por um
`ButtonOverride` com o MESMO id. Quem atualizava o original (o presenter do desporto)
continua a chamar `update_data(...)`; aqui esses dados passam pela função
`context_fn(dados)` do desporto, que devolve os {campos} do template
(player_a.name, player_b.photo_path, event.logo, score.line, ...).

As escolhas ficam em settings.graphics_overrides: {"tennis:matchup": "PLAYER VS PLAYER"}.
"""

from __future__ import annotations

from typing import Callable

from .model import Template, list_templates
from .render import TemplateOverlay


class ButtonOverride(TemplateOverlay):
    def __init__(self, template: Template, original, context_fn: Callable[[dict], dict]):
        super().__init__(template)
        self.id = original.id
        self.original = original
        self.name = f"{original.name} ★ {template.name}"
        self.layer = original.layer
        self.group = template.group or original.group
        self.auto_clear_s = template.auto_clear_s or original.auto_clear_s
        self.context_fn = context_fn
        self.src_data: dict = dict(original.data)
        self.refresh_context()

    def update_data(self, **data) -> None:
        self.src_data.update(data)
        self.refresh_context()

    def refresh_context(self) -> None:
        try:
            ctx = self.context_fn(self.src_data)
        except Exception:   # um campo estragado não pode deitar o grafismo abaixo
            return
        if ctx != self.data:
            self.data = ctx
            self._data_version += 1


def original_of(ov):
    return ov.original if isinstance(ov, ButtonOverride) else ov


def find_template(name: str, sport: str) -> Template | None:
    return next((t for t in list_templates(sport) if t.name == name), None)


def apply_overrides(mgr, sport: str, overrides: dict, ids, context_fn) -> dict[str, str]:
    """Põe em cada botão `ids` o grafismo escolhido (ou volta ao original). Devolve {id: nome do template}."""
    active: dict[str, str] = {}
    for oid in ids:
        current = mgr.get(oid)
        if current is None:
            continue
        original = original_of(current)
        name = overrides.get(f"{sport}:{oid}", "")
        tpl = find_template(name, sport) if name else None
        if tpl is not None:
            if isinstance(current, ButtonOverride) and current.template.name == name:
                current.set_template(tpl)            # pode ter sido editado no editor
                current.refresh_context()
                active[oid] = name
                continue
            new = ButtonOverride(tpl, original, context_fn)
            active[oid] = name
        else:
            new = original
        if new is not current:
            was_on = current.is_on
            if was_on:
                mgr.clear(oid)
            if isinstance(new, ButtonOverride):
                new.src_data = dict(original.data)
                new.refresh_context()
            else:
                new.data = dict(getattr(current, "src_data", new.data))
                new._data_version += 1
            mgr.add(new)
    return active
