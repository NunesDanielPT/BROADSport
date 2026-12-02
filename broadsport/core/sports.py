"""Registo de desportos.

Cada desporto é um "módulo" que vive em broadsport/sports/<nome>/ e regista-se
com o decorador @register_sport. O ecrã inicial mostra automaticamente todos os
desportos registados — não é preciso mexer na interface para acrescentar um novo.

Ver docs/ADICIONAR-DESPORTO.md para o passo a passo.
"""

from __future__ import annotations

import importlib
import logging
import pkgutil
from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:  # só para o editor; evita importar Qt no motor
    from PySide6.QtWidgets import QWidget
    from broadsport.video.engine import BroadcastEngine

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class SportInfo:
    id: str                 # identificador curto, sem espaços (ex.: "tennis")
    name: str               # nome mostrado (ex.: "Ténis")
    icon: str               # emoji ou caminho para ícone
    color: str              # cor do cartão no menu (#RRGGBB)
    ready: bool = True      # False = aparece como "Em breve"
    description: str = ""
    order: int = 100        # ordem no menu


class SportModule:
    """Classe base de um desporto. Cada desporto cria a sua subclasse."""

    info: SportInfo

    def create_workspace(self, engine: "BroadcastEngine") -> "QWidget":
        """Devolve o ecrã de trabalho deste desporto (pontuação, overlays, base de dados)."""
        raise NotImplementedError

    def database_file(self) -> str:
        """Nome do ficheiro de base de dados deste desporto (cada desporto tem a sua)."""
        return f"{self.info.id}.sqlite"


_REGISTRY: dict[str, SportModule] = {}


def register_sport(cls: type[SportModule]) -> type[SportModule]:
    inst = cls()
    if inst.info.id in _REGISTRY:
        log.warning("Desporto '%s' registado duas vezes", inst.info.id)
    _REGISTRY[inst.info.id] = inst
    return cls


def discover_sports() -> list[SportModule]:
    """Importa todos os pacotes em broadsport/sports para que se registem."""
    import broadsport.sports as pkg

    for mod in pkgutil.iter_modules(pkg.__path__):
        if mod.name.startswith("_"):   # _shared = motores partilhados, não é um desporto
            continue
        try:
            importlib.import_module(f"{pkg.__name__}.{mod.name}")
        except Exception:
            log.exception("Falhou o carregamento do desporto '%s'", mod.name)
    return all_sports()


def all_sports() -> list[SportModule]:
    return sorted(_REGISTRY.values(), key=lambda s: (not s.info.ready, s.info.order, s.info.name))


def get_sport(sport_id: str) -> SportModule | None:
    return _REGISTRY.get(sport_id)


class ComingSoonSport(SportModule):
    """Desporto ainda sem implementação — aparece no menu como 'Em breve'."""

    def create_workspace(self, engine):  # pragma: no cover - UI
        from broadsport.ui.widgets import ComingSoonPage

        return ComingSoonPage(self.info)


def coming_soon(id: str, name: str, icon: str, color: str, order: int = 500, description: str = "") -> Callable:
    """Atalho para registar um desporto 'em breve' numa linha."""

    info = SportInfo(id=id, name=name, icon=icon, color=color, ready=False, order=order, description=description)
    cls = type(f"ComingSoon_{id}", (ComingSoonSport,), {"info": info})
    return register_sport(cls)
